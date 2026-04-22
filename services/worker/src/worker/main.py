"""Worker entrypoint."""

from __future__ import annotations

import logging
import time

logger = logging.getLogger(__name__)


def process_message(message: dict[str, object]) -> None:
    """Process a single message from the queue."""
    logger.info("Processing message: %s", message.get("id", "unknown"))


def run() -> None:
    """Main loop — poll and process messages."""
    logging.basicConfig(level=logging.INFO)
    logger.info("Worker starting...")
    while True:
        # Placeholder: replace with real queue consumer (SQS, RabbitMQ, etc.)
        logger.info("Polling for messages...")
        time.sleep(5)


if __name__ == "__main__":
    run()
