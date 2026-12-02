"""
JARVIS application entry point.

Starts the real JARVIS voice assistant and keeps it
running until the user stops the program.
"""

from __future__ import annotations

import sys

from core.assistant import Assistant
from utils.logger import get_logger
from utils.single_instance import SingleInstanceError, SingleInstanceLock

logger = get_logger(__name__)

MAX_CONSECUTIVE_FAILURES = 5


def run_assistant_loop(
    assistant,
    max_consecutive_failures: int = MAX_CONSECUTIVE_FAILURES,
) -> None:
    """
    Run assistant turns until interrupted.

    One failed turn (no internet, a bad planner response, a tool bug)
    must not end the whole assistant. The error is logged, the user is
    told, and listening continues. If turns keep failing back to back,
    something is fundamentally broken (for example a dead microphone),
    so the last error is re-raised instead of looping forever.
    """

    consecutive_failures = 0

    while True:
        try:
            assistant.process_once()
            consecutive_failures = 0

        except Exception:
            consecutive_failures += 1
            logger.exception(
                "Turn failed (%d/%d in a row).",
                consecutive_failures,
                max_consecutive_failures,
            )

            if consecutive_failures >= max_consecutive_failures:
                raise

            try:
                assistant._speak_safely(
                    "Sorry, something went wrong. Let's try again."
                )
            except Exception:
                logger.exception("Could not speak the error notice.")


def main() -> int:
    """Start and run JARVIS."""

    logger.info("Starting JARVIS...")

    lock = SingleInstanceLock()

    try:
        lock.acquire()
    except SingleInstanceError:
        print()
        print("=" * 60)
        print("JARVIS IS ALREADY RUNNING")
        print("=" * 60)
        print("Another JARVIS instance is already active on this")
        print("computer. Running two at once can cause voice commands")
        print("(including confirmation replies) to be picked up by the")
        print("wrong instance, so this instance will not start.")
        print("Close the other JARVIS window first.")
        print("=" * 60)
        print()
        return 1

    try:
        assistant = Assistant()

        # Load Whisper now so the first command is not slow.
        try:
            assistant.listener.load_model()
        except Exception:
            logger.exception("Could not preload the speech model.")

        print()
        print("=" * 60)
        print("JARVIS IS READY")
        print("=" * 60)
        print("Speak a command.")
        print("Press Ctrl+C to stop JARVIS.")
        print("=" * 60)
        print()

        run_assistant_loop(assistant)

    except KeyboardInterrupt:
        logger.info("JARVIS stopped by user.")
        print("\nJARVIS stopped.")
        return 0

    except Exception:
        logger.exception("JARVIS stopped because of an unexpected error.")
        print("\nJARVIS encountered an unexpected error.")
        print("Check the logs for details.")
        return 1

    finally:
        lock.release()


if __name__ == "__main__":
    sys.exit(main())