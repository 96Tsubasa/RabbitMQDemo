"""Delete this demo's queues, exchanges and SQLite files."""

import argparse

import registration
import statistics_service
import timetable_service
import tuition_service
from demo_common import (
    NORMAL_EXCHANGE, ORIGINAL_QUEUES, SHARED_EXCHANGE, SHARED_QUEUE, STATE_DIR,
    STATISTICS_QUEUE, VHOST, log, run_cli,
)
from management import request

QUEUES = (*ORIGINAL_QUEUES, SHARED_QUEUE, STATISTICS_QUEUE)
EXCHANGES = (NORMAL_EXCHANGE, SHARED_EXCHANGE)
DATABASES = (
    registration.DATABASE, tuition_service.DATABASE,
    timetable_service.DATABASE, statistics_service.DATABASE,
)


def reset():
    if STATE_DIR.resolve() != STATE_DIR:
        raise ValueError(f"State directory cannot be redirected: {STATE_DIR}")
    consumers = request(f"consumers/{VHOST}")
    if any(consumer["queue"]["name"] in QUEUES for consumer in consumers):
        raise ValueError("Stop the demo's running subscribers before resetting")
    for queue in QUEUES:
        request(f"queues/{VHOST}/{queue}?if-unused=true", method="DELETE", missing_ok=True)
    for exchange in EXCHANGES:
        request(f"exchanges/{VHOST}/{exchange}?if-unused=true", method="DELETE", missing_ok=True)
    remaining_queues = request(f"queues/{VHOST}")
    remaining_exchanges = request(f"exchanges/{VHOST}")
    if (any(queue["name"] in QUEUES for queue in remaining_queues)
            or any(exchange["name"] in EXCHANGES for exchange in remaining_exchanges)):
        raise ValueError("Demo topology is still in use; SQLite files were preserved")
    for database in DATABASES:
        for suffix in ("", "-journal", "-wal", "-shm"):
            (STATE_DIR / f"{database}{suffix}").unlink(missing_ok=True)
    log("RESET", "DONE", f"vhost={VHOST} cleared demo topology and SQLite state")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yes", action="store_true", help="Confirm clearing demo messages and databases")
    if not parser.parse_args().yes:
        parser.error("Pass --yes to confirm clearing demo state")
    reset()


if __name__ == "__main__":
    raise SystemExit(run_cli("RESET", main))
