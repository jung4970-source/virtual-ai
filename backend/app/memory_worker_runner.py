"""Standalone polling runner for durable memory extraction jobs."""

import asyncio
import logging
import signal

from app.memory_job_worker import process_one_memory_job

logger = logging.getLogger(__name__)


async def run_memory_worker(
    poll_interval_seconds: float = 2.0,
    stop_event: asyncio.Event | None = None,
) -> None:
    """Poll jobs until shutdown is requested."""

    if poll_interval_seconds <= 0:
        raise ValueError("poll_interval_seconds must be positive")

    if stop_event is None:
        stop_event = asyncio.Event()

    logger.info("Memory extraction worker started")

    while not stop_event.is_set():
        try:
            result = await process_one_memory_job()
        except Exception:
            logger.exception(
                "Unexpected memory extraction worker error"
            )
            result = {"status": "error"}

        if result.get("status") != "idle":
            if result.get("status") not in (
                "completed",
                "pending",
                "failed",
                "lease_lost",
            ):
                logger.warning(
                    "Memory worker result status: %s",
                    result.get("status"),
                )

            if result.get("status") in (
                "completed",
                "pending",
                "failed",
            ):
                continue

        try:
            await asyncio.wait_for(
                stop_event.wait(),
                timeout=poll_interval_seconds,
            )
        except asyncio.TimeoutError:
            pass

    logger.info("Memory extraction worker stopped")


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s %(levelname)s "
            "%(name)s %(message)s"
        ),
    )

    async def runner() -> None:
        stop_event = asyncio.Event()
        loop = asyncio.get_running_loop()

        for signame in ("SIGTERM", "SIGINT"):
            sig = getattr(signal, signame, None)

            if sig is None:
                continue

            try:
                loop.add_signal_handler(
                    sig,
                    stop_event.set,
                )
            except (NotImplementedError, RuntimeError):
                signal.signal(
                    sig,
                    lambda *_: stop_event.set(),
                )

        await run_memory_worker(
            poll_interval_seconds=2.0,
            stop_event=stop_event,
        )

    asyncio.run(runner())


if __name__ == "__main__":
    main()