"""Maintain tuition totals and optionally skip already processed events."""

from contextlib import closing
from functools import partial

from demo_common import consume, open_database, run_cli, subscriber_parser
from event import TUITION_PER_CREDIT

DATABASE = "tuition.sqlite3"


def init_db(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS tuition (
            student_id TEXT PRIMARY KEY, total INTEGER NOT NULL
        ) STRICT;
        CREATE TABLE IF NOT EXISTS processed_events (
            event_id TEXT PRIMARY KEY
        );
    """)


def process_registration(db, event, *, idempotent=True):
    with db:
        added = event.credits * TUITION_PER_CREDIT
        if idempotent:
            inserted = db.execute(
                "INSERT INTO processed_events VALUES (?) ON CONFLICT(event_id) DO NOTHING",
                (event.event_id,),
            ).rowcount
            if not inserted:
                added = 0
        if added:
            db.execute("""
                INSERT INTO tuition VALUES (?, ?)
                ON CONFLICT(student_id) DO UPDATE SET total = total + excluded.total
            """, (event.student_id, added))
        row = db.execute("SELECT total FROM tuition WHERE student_id = ?", (event.student_id,)).fetchone()
        total = row[0] if row else 0
    status = "PROCESSED" if added else "DUPLICATE"
    return status, f"credits={event.credits} Added={added:,} VND Total={total:,} VND"


def main():
    parser = subscriber_parser(__doc__)
    parser.add_argument("--no-idempotency", action="store_true", help="Charge again on duplicate delivery")
    args = parser.parse_args()
    with closing(open_database(DATABASE)) as db:
        init_db(db)
        process = partial(process_registration, db, idempotent=not args.no_idempotency)
        consume("TUITION", "tuition.queue", process, shared=args.shared)


if __name__ == "__main__":
    raise SystemExit(run_cli("TUITION", main))
