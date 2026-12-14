"""Count the distinct students registered in each course."""

import argparse
from contextlib import closing
from functools import partial

from demo_common import STATISTICS_QUEUE, consume, open_database, run_cli

DATABASE = "statistics.sqlite3"


def init_db(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS enrollments (
            course_id TEXT NOT NULL, student_id TEXT NOT NULL, PRIMARY KEY (course_id, student_id)
        )
    """)


def process_registration(db, event):
    with db:
        db.execute("""
            INSERT INTO enrollments VALUES (?, ?)
            ON CONFLICT(course_id, student_id) DO NOTHING
        """, (event.course_id, event.student_id))
        count, = db.execute("SELECT COUNT(*) FROM enrollments WHERE course_id = ?",
                            (event.course_id,)).fetchone()
    return "PROCESSED", f"Enrollment={count}"


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    with closing(open_database(DATABASE)) as db:
        init_db(db)
        consume("STATISTICS", STATISTICS_QUEUE, partial(process_registration, db))


if __name__ == "__main__":
    raise SystemExit(run_cli("STATISTICS", main))
