"""Record the distinct courses registered by each student."""

from contextlib import closing
from functools import partial

from demo_common import consume, open_database, run_cli, subscriber_parser

DATABASE = "timetable.sqlite3"


def init_db(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS timetable (
            student_id TEXT NOT NULL, course_id TEXT NOT NULL, PRIMARY KEY (student_id, course_id)
        )
    """)


def process_registration(db, event):
    with db:
        db.execute("""
            INSERT INTO timetable VALUES (?, ?)
            ON CONFLICT(student_id, course_id) DO NOTHING
        """, (event.student_id, event.course_id))
        rows = db.execute("SELECT course_id FROM timetable WHERE student_id = ? ORDER BY course_id",
                          (event.student_id,))
        courses = ", ".join(course for (course,) in rows)
    return "PROCESSED", f"Courses=[{courses}]"


def main():
    args = subscriber_parser(__doc__).parse_args()
    with closing(open_database(DATABASE)) as db:
        init_db(db)
        consume("TIMETABLE", "timetable.queue", partial(process_registration, db), shared=args.shared)


if __name__ == "__main__":
    raise SystemExit(run_cli("TIMETABLE", main))
