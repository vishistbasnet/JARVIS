"""
Main JARVIS assistant.

Coordinates speech recognition, Gemini, tool calling,
safety confirmation, context management, and text-to-speech.
"""

from __future__ import annotations

import time
from types import SimpleNamespace

from ai.llm import create_llm_provider
from ai.tool_calling import GeminiToolCaller
from config import settings
from core.cancellation import CancellationHandler
from core.confirmation import ConfirmationManager
from core.context import ContextManager
from core.conversation_state import ConversationStateManager
from core.correction import CorrectionHandler
from core.errors import LLMError, SpeechError, TTSError
from core.follow_up import FollowUpHandler
from core.intent import ConversationIntent
from core.intent_detector import IntentDetector
from core.memory_extractor import MemoryExtractor
from core.memory_manager import MemoryManager
from core.memory_trigger import should_consider_memory
from core.plan_validator import PlanValidator
from core.planner import TaskPlanner
from core.task_executor import TaskExecutor
from speech.listener import SpeechListener
from core.app_intent import detect_close_app
from core.power_intent import detect_power_action
from speech.wake_word import (
    SleepMatcher,
    WakeWordGate,
    WakeWordMatcher,
    play_wake_sound,
)
from speech.speaker import SpeechSpeaker
from utils.logger import get_logger

logger = get_logger(__name__)


class Assistant:
    """Main JARVIS voice assistant."""

    def __init__(self) -> None:
        logger.info("Initializing JARVIS assistant...")

        self.listener = SpeechListener()
        self.wake_gate = self._build_wake_gate()
        self.llm = create_llm_provider()

        self.tool_caller = GeminiToolCaller()

        self.speaker = SpeechSpeaker()
        self.context = ContextManager(max_messages=10)

        self.memory = MemoryManager()
        self.memory_extractor = MemoryExtractor(
            llm=self.llm,
        )

        # Confirmation must exist before TaskExecutor.
        self.confirmation = ConfirmationManager()

        self.conversation_state = ConversationStateManager()

        self.intent_detector = IntentDetector()
        self.follow_up_handler = FollowUpHandler()
        self.correction_handler = CorrectionHandler()
        self.cancellation_handler = CancellationHandler()

        # Planning and execution.
        self.planner = TaskPlanner(
            llm=self.llm,
            available_actions=self.tool_caller.registry.list_tools(),
        )

        self.plan_validator = PlanValidator(
            allowed_actions=set(self.tool_caller.registry.list_tools())
        )

        self.task_executor = TaskExecutor(
            tool_router=self.tool_caller.router,
            confirmation_manager=self.confirmation,
            confirmation_callback=self._confirm_planned_action,
        )

        logger.info("JARVIS assistant initialized successfully.")

    def _build_wake_gate(self) -> WakeWordGate | None:
        """Create the wake-word gate, or None when the feature is off."""

        if not settings.wake_word_enabled:
            return None

        aliases = [a for a in settings.wake_word_aliases.split(",") if a.strip()]

        logger.info("Wake word enabled: %s", settings.wake_word)

        matcher = WakeWordMatcher(settings.wake_word, aliases)

        return WakeWordGate(
            listener=self.listener,
            matcher=matcher,
            sleep_matcher=SleepMatcher(
                matcher,
                [p for p in settings.wake_sleep_phrases.split(",") if p.strip()],
            ),
            on_sleep=lambda: self._speak_safely(
                f"Going to sleep. Say {settings.wake_word} when you need me."
            ),
            window_seconds=settings.wake_window_seconds,
            session_seconds=settings.wake_session_seconds,
            energy_threshold=settings.wake_energy_threshold,
            on_wake=play_wake_sound,
        )

    def _speak_safely(self, response: str) -> None:
        """
        Speak a response without allowing TTS failure to
        terminate the assistant.

        TTS is an optional output channel. If speech fails,
        the response is still printed so the assistant can
        continue.
        """

        try:
            self.speaker.speak(response)

        except TTSError as exc:
            logger.exception("Text-to-speech failed. Continuing without audio.")

            print()
            print("JARVIS:", response)
            print(f"[TTS unavailable: {exc}]")

        except Exception as exc:
            logger.exception("Unexpected TTS error. Continuing without audio.")
            print()
            print("JARVIS:", response)
            print(f"[TTS unavailable: {exc}]")

    def _prepare_conversation_message(
        self,
        user_text: str,
    ) -> tuple[str, ConversationIntent, bool]:
        """
        Prepare a user message for the main assistant pipeline.

        Returns:
            processed_message:
                Message that should be passed to the main pipeline.

            intent:
                Detected conversational intent.

            cancelled:
                Whether the current conversational request was cancelled.
        """

        if not hasattr(self, "intent_detector"):
            self.intent_detector = IntentDetector()

        if not hasattr(self, "follow_up_handler"):
            self.follow_up_handler = FollowUpHandler()

        if not hasattr(self, "correction_handler"):
            self.correction_handler = CorrectionHandler()

        if not hasattr(self, "cancellation_handler"):
            self.cancellation_handler = CancellationHandler()

        intent = self.intent_detector.detect(user_text)

        history = self.context.get_messages()

        previous_user_message = None

        for message in reversed(history):
            if message.role == "user":
                previous_user_message = message.content
                break

        if intent == ConversationIntent.CANCELLATION:
            result = self.cancellation_handler.handle(
                message=user_text,
                intent=intent,
            )

            return result.message, result.intent, result.cancelled

        if intent == ConversationIntent.CORRECTION:
            result = self.correction_handler.handle(
                corrected_message=user_text,
                original_message=previous_user_message,
                intent=intent,
            )

            return (
                result.corrected_message,
                result.intent,
                False,
            )

        if intent == ConversationIntent.FOLLOW_UP:
            result = self.follow_up_handler.handle(
                message=user_text,
                previous_message=previous_user_message,
                intent=intent,
            )

            return (
                result.message,
                result.intent,
                False,
            )

        return user_text, intent, False

    def process_once(self, duration: float | None = None) -> str:
        if duration is None:
            duration = settings.listen_seconds

        if not hasattr(self, "conversation_state"):
            self.conversation_state = ConversationStateManager()

        self.conversation_state.start()
        """Process one complete voice interaction."""

        logger.info("Waiting for user speech...")

        try:
            wake_gate = getattr(self, "wake_gate", None)

            if wake_gate is not None:
                result = wake_gate.listen(duration=duration)
            else:
                result = self.listener.listen(duration=duration)

        except SpeechError as exc:
            logger.exception("Speech input failed. Continuing without processing.")

            print(f"[Speech unavailable: {exc}]")

            return ""

        user_text = result.text.strip()
        turn_started = time.perf_counter()

        if not user_text:
            # With a wake word, silence is the normal idle state.
            if getattr(self, "wake_gate", None) is None:
                logger.warning("No speech was recognized.")
            return ""

        processing_message, conversation_intent, cancelled = (
            self._prepare_conversation_message(user_text)
        )

        logger.info(
            "Detected conversation intent: %s",
            conversation_intent.value,
        )

        if cancelled:
            self.context.add_user_message(user_text)

            response = processing_message
            self.context.add_assistant_message(response)
            self._speak_safely(response)

            logger.info("Conversation request cancelled.")
            return response

        logger.info("User said: %s", user_text)

        self.context.add_user_message(user_text)

        # Extract a memory only when the message is a suitable candidate.
        if should_consider_memory(user_text):
            logger.info("Message may contain a memory. Extracting...")

            try:
                memory = self.memory.remember_from_message(
                    user_message=user_text,
                    extractor=self.memory_extractor,
                )

                if memory is not None:
                    logger.info(
                        "Memory stored: [%s] %s",
                        memory.category,
                        memory.content,
                    )
                else:
                    logger.info("No memory extracted.")

            except Exception:
                logger.exception(
                    "Memory extraction failed. Continuing without saving memory."
                )

        # Retrieve relevant memories for every normal user request.
        # Retrieval must not depend on whether extraction was attempted.
        history = self.context.get_messages()
        memory_context = ""

        try:
            memory_context = self.memory.build_context(
                query=user_text,
                limit=5,
            )
        except Exception:
            logger.exception(
                "Memory retrieval failed. Continuing without memory context."
            )

        if memory_context:
            logger.info("Relevant memories found for this request.")
        else:
            logger.info("No relevant memories found.")

        logger.info(
            "Conversation context contains %d messages.",
            len(history),
        )
        if self._should_create_plan(user_text):
            response = self._process_planned_task(user_text)

            self.context.add_assistant_message(response)

            logger.info("Speaking JARVIS response...")
            self._speak_safely(response)

            logger.info("Planned voice interaction completed.")

            return response

        logger.info("Checking whether a tool is required...")

        direct_action = detect_power_action(user_text)
        direct_app = None if direct_action else detect_close_app(user_text)
        direct_call = None

        if direct_action is not None:
            # Do not let the LLM decide: it sometimes refuses these
            # commands, so confirmation would never be asked.
            logger.info("Power command detected locally: %s", direct_action)
            direct_call = SimpleNamespace(
                name="system_control",
                args={"action": direct_action},
            )
        elif direct_app is not None:
            logger.info("Close-app command detected locally: %s", direct_app)
            direct_call = SimpleNamespace(
                name="app_closer",
                args={"application": direct_app},
            )

        if direct_call is not None:
            gemini_response = None
            function_call = direct_call
        else:
            gemini_response, function_call = self.tool_caller.request_tool_call(
                processing_message,
                history=history[:-1],
            )

        if function_call is not None:
            logger.info(
                "Gemini selected tool: %s",
                function_call.name,
            )

            tool_result = self.tool_caller.execute_tool_call(function_call)

            logger.info("Tool result received.")

            if tool_result.get("status") == "confirmation_required":
                return self._handle_confirmation(
                    function_call=function_call,
                    duration=duration,
                )
            try:
                if direct_call is not None or self._can_use_fast_response(
                    function_call, tool_result
                ):
                    # Skip the second Gemini round trip for simple actions.
                    response = self._build_tool_fallback(tool_result=tool_result)
                else:
                    response = self.tool_caller.generate_final_response(
                        message=processing_message,
                        response=gemini_response,
                        tool_result=tool_result,
                    )
            except LLMError:
                logger.exception(
                    "Gemini final response failed after tool execution. "
                    "Using local fallback response."
                )

                response = self._build_tool_fallback(
                    tool_result=tool_result,
                )
        else:
            logger.info("No tool required. Using normal LLM response.")

            quick_answer = None

            if settings.single_call_chat and not memory_context:
                # The tool-check reply already answers plain conversation
                # (same persona, same history), so skip a second round trip.
                try:
                    text = gemini_response.text
                except Exception:
                    text = None

                if isinstance(text, str) and text.strip():
                    quick_answer = text.strip()

            if quick_answer is not None:
                response = quick_answer
            else:
                message = processing_message

                if memory_context:
                    message = (
                        f"{memory_context}\n\nUser request:\n"
                        f"{processing_message}"
                    )

                response = self.llm.chat(
                    message,
                    history=history[:-1],
                )

        self.context.add_assistant_message(response)

        thinking_done = time.perf_counter()

        logger.info("Speaking JARVIS response...")

        self._speak_safely(response)

        logger.info(
            "Timing: thinking=%.1fs speaking=%.1fs",
            thinking_done - turn_started,
            time.perf_counter() - thinking_done,
        )

        logger.info("Voice interaction completed.")

        return response

    FAST_RESPONSE_TOOLS = frozenset(
        {
            "system_control",
            "app_launcher",
            "app_closer",
            "file_launcher",
            "website_launcher",
        }
    )

    def _can_use_fast_response(self, function_call, tool_result) -> bool:
        """True when the tool's own message is enough to speak."""

        return (
            settings.fast_tool_responses
            and function_call.name in self.FAST_RESPONSE_TOOLS
            and isinstance(tool_result, dict)
            and tool_result.get("status") == "success"
            and isinstance(tool_result.get("message"), str)
            and bool(tool_result["message"].strip())
        )

    def _build_tool_fallback(
        self,
        tool_result,
    ) -> str:
        """
        Build a safe local response when Gemini cannot generate
        the final response after a tool has already executed.

        The response is based only on the actual tool result.
        """

        status = tool_result.get("status")

        if status == "success":
            message = tool_result.get("message")

            if message:
                return str(message)

            return "The requested action was completed successfully."

        if status == "error":
            message = tool_result.get("message")

            if message:
                return f"I couldn't complete the request. {message}"

            return "I couldn't complete the requested action."

        return (
            "The tool completed with an unexpected result, "
            "and I couldn't generate a final response."
        )

    def _handle_confirmation(
        self,
        function_call,
        duration: float,
    ) -> str:
        """Handle confirmation for a sensitive action."""

        arguments = function_call.args or {}

        action = str(arguments.get("action", "")).strip().lower()

        if not action:
            raise ValueError("Sensitive tool call did not provide an action.")

        logger.info(
            "Confirmation required for action: %s",
            action,
        )

        confirmation_message = self.confirmation.request_confirmation(action)

        self._speak_safely(confirmation_message)

        logger.info("Waiting for confirmation response...")

        # One retry if the answer was not heard or not understood, so a
        # missed "yes" does not force the whole command to be repeated.
        for attempt in range(2):
            try:
                result = self.listener.listen(
                    duration=duration,
                )

            except SpeechError as exc:
                logger.exception(
                    "Speech recognition failed while waiting for confirmation."
                )

                print()
                print("JARVIS: I couldn't hear your confirmation.")
                print(f"[Speech unavailable: {exc}]")

                return False

            confirmation_text = result.text.strip()

            logger.info(
                "Confirmation response: %s",
                confirmation_text,
            )

            confirmation_result = self.confirmation.process_response(
                confirmation_text
            )

            logger.info(
                "Confirmation result: %s",
                confirmation_result,
            )

            if confirmation_result["status"] != "unclear" or attempt == 1:
                break

            self._speak_safely(confirmation_result["message"])

        status = confirmation_result["status"]

        if status == "cancelled":
            response = f"{action.capitalize()} cancelled."

            self.context.add_assistant_message(response)
            self._speak_safely(response)

            return response

        if status == "unclear":
            response = confirmation_result["message"]

            self.context.add_assistant_message(response)
            self._speak_safely(response)

            return response

        if status != "confirmed":
            raise RuntimeError(f"Unexpected confirmation status: {status}")

        logger.info(
            "Confirmation accepted for action: %s",
            action,
        )

        return self._execute_confirmed_action(
            action=action,
        )

    def _execute_confirmed_action(
        self,
        action: str,
    ) -> str:
        """
        Execute an action after explicit confirmation.

        Gemini is not consulted again. The system-control
        tool is executed directly with explicit confirmation
        """

        logger.warning(
            "Executing confirmed sensitive action: %s",
            action,
        )

        tool = self.tool_caller.registry.get("system_control")

        try:
            tool_result = tool.execute(
                action=action,
                confirm=True,
            )
        except Exception as exc:
            logger.exception("Confirmed system action failed: %s", action)

            response = f"I couldn't {action} the computer. {exc}"

            self.context.add_assistant_message(response)
            self._speak_safely(response)

            return response

        logger.info(
            "Confirmed system action result: %s",
            tool_result,
        )

        if tool_result.get("status") != "success":
            response = tool_result.get(
                "message",
                f"Unable to execute {action}.",
            )

            self.context.add_assistant_message(response)
            self._speak_safely(response)

            return response

        response = tool_result.get(
            "message",
            f"{action.capitalize()} initiated.",
        )

        self.context.add_assistant_message(response)

        self._speak_safely(response)

        return response

    def _should_create_plan(self, message: str) -> bool:
        """Determine whether a request is likely multi-step."""

        text = message.lower().strip()

        planning_phrases = (
            " and then ",
            " then ",
            "after that",
            "followed by",
            "first ",
            "finally ",
            "step by step",
            "and open",
            "and search",
            "and summarize",
            "and tell me",
            "and send",
        )

        return any(phrase in f" {text} " for phrase in planning_phrases)

    def _process_planned_task(self, user_text: str) -> str:
        """Create, validate, and execute a multi-step task."""

        logger.info("Multi-step request detected. Creating task plan...")

        task = self.planner.create_plan(user_text)

        logger.info(
            "Task plan created with %d steps.",
            len(task.steps),
        )

        self.plan_validator.validate(task)

        logger.info("Task plan validated successfully.")

        try:
            task = self.task_executor.execute(task)

        except Exception as exc:
            logger.exception("Planned task execution failed.")

            return f"I couldn't complete the multi-step task. {exc}"

        completed_steps = sum(
            1 for step in task.steps if step.status.value == "completed"
        )

        return f"Task completed successfully. {completed_steps} step(s) completed."

    def _confirm_planned_action(self, action: str) -> bool:
        """Request voice confirmation for a dangerous planned action."""

        logger.info(
            "Planned task requires confirmation for action: %s",
            action,
        )

        prompt = self.confirmation.request_confirmation(action)
        self._speak_safely(prompt)

        try:
            heard = self.listener.listen()
        except Exception:
            logger.exception("Failed to capture confirmation response.")
            self.confirmation.cancel()
            return False

        # listen() returns a SpeechResult; process_response() returns a
        # dict such as {"status": "confirmed", ...}.
        result = self.confirmation.process_response(heard.text)
        status = result["status"]

        if status == "confirmed":
            logger.info(
                "User confirmed planned action: %s",
                action,
            )
            return True

        if status == "cancelled":
            logger.info(
                "User cancelled planned action: %s",
                action,
            )
            return False

        logger.info(
            "Confirmation response was unclear for action: %s",
            action,
        )

        self.confirmation.cancel()
        return False
