"""Publish, batch publish, or resend a course registration."""

import argparse
from contextlib import closing
from uuid import uuid4

import pika

from demo_common import (
    NORMAL_EXCHANGE, SHARED_EXCHANGE, connect, declare_exchange, log, open_database, run_cli,
)
from event import RegistrationEvent

DATABASE = "registration.sqlite3"


def publish(channel, exchange, event, body):
    try:
        channel.basic_publish(
            exchange=exchange,
            routing_key="",
            body=body,
            properties=pika.BasicProperties(
                content_type="application/json", content_encoding="utf-8",
                delivery_mode=2, message_id=event.event_id,
            ),
            mandatory=True,
        )
    except pika.exceptions.AMQPError as error:
        status = "UNROUTABLE" if isinstance(error, pika.exceptions.UnroutableError) else "UNCONFIRMED"
        log("REGISTRATION", status, f"exchange={exchange} credits={event.credits}", event)
        raise
    log("REGISTRATION", "PUBLISHED",
        f"credits={event.credits} exchange={exchange} confirm=ACK", event)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registration", nargs="*", metavar="STUDENT COURSE CREDITS")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--batch", action="append", nargs=3, metavar=("STUDENT", "COURSE", "CREDITS"))
    mode.add_argument("--resend", metavar="EVENT_ID", help="Resend the saved bytes to the original exchange")
    parser.add_argument("--shared", action="store_true", help="Publish new events to the shared exchange")
    args = parser.parse_args()
    if args.registration and (len(args.registration) != 3 or args.batch or args.resend):
        parser.error("Supply one STUDENT COURSE CREDITS group, --batch groups, or --resend EVENT_ID")
    if args.resend is not None and (not args.resend or args.shared):
        parser.error("--resend requires a nonempty ID and uses its saved exchange")
    if not (args.registration or args.batch or args.resend):
        parser.error("Supply a registration, --batch, or --resend")

    with closing(open_database(DATABASE)) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS events (
                event_id TEXT PRIMARY KEY, exchange TEXT NOT NULL,
                body BLOB NOT NULL, confirmed INTEGER NOT NULL DEFAULT 0
            )
        """)
        if args.resend:
            saved = db.execute(
                "SELECT exchange, body FROM events WHERE event_id = ?", (args.resend,)
            ).fetchone()
            if saved is None:
                raise ValueError(f"Unknown event ID: {args.resend}")
            exchange, body = saved
            events = [(RegistrationEvent.from_bytes(body), body)]
        else:
            exchange = SHARED_EXCHANGE if args.shared else NORMAL_EXCHANGE
            new_events = [
                RegistrationEvent(str(uuid4()), student, course, int(credits))
                for student, course, credits in (args.batch or [args.registration])
            ]
            events = [(event, event.to_bytes()) for event in new_events]

        with connect() as connection:
            channel = connection.channel()
            declare_exchange(channel, exchange)
            channel.confirm_delivery()
            for event, body in events:
                if not args.resend:
                    # Save the exact bytes before sending, in case the confirm is lost.
                    with db:
                        db.execute("INSERT INTO events (event_id, exchange, body) VALUES (?, ?, ?)",
                                   (event.event_id, exchange, body))
                publish(channel, exchange, event, body)
                with db:
                    db.execute("UPDATE events SET confirmed = 1 WHERE event_id = ?", (event.event_id,))


if __name__ == "__main__":
    raise SystemExit(run_cli("REGISTRATION", main))
