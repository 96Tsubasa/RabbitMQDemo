"""Keep a list of courses for each student in memory."""

import argparse

from common import consume

courses_by_student = {}


def update_timetable(event):
    student = event["student_id"]
    courses = courses_by_student.setdefault(student, set())
    courses.add(event["course_id"])
    print(f"Timetable: {student} | {', '.join(sorted(courses))}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shared", action="store_true")
    args = parser.parse_args()
    consume("timetable.queue", update_timetable, shared=args.shared)
