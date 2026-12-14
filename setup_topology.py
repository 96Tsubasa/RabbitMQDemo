"""Create the original topology before publishing, even with subscribers offline."""

import argparse

from demo_common import (
    NORMAL_EXCHANGE, ORIGINAL_QUEUES, SHARED_EXCHANGE, SHARED_QUEUE,
    bind_queue, connect, declare_exchange, log, run_cli,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shared", action="store_true", help="Set up only the shared experiment")
    args = parser.parse_args()
    exchange = SHARED_EXCHANGE if args.shared else NORMAL_EXCHANGE
    queues = (SHARED_QUEUE,) if args.shared else ORIGINAL_QUEUES

    with connect() as connection:
        channel = connection.channel()
        declare_exchange(channel, exchange)
        for queue in queues:
            bind_queue(channel, exchange, queue)
            log("TOPOLOGY", "BOUND", f"exchange={exchange} queue={queue}")


if __name__ == "__main__":
    raise SystemExit(run_cli("TOPOLOGY", main))
