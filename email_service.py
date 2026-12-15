"""Simulate sending a course registration confirmation."""

import argparse

from common import consume


def confirm(event):
    print(f"Email: Confirmation sent to {event['student_id']} for {event['course_id']} (simulated)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shared", action="store_true")
    args = parser.parse_args()
    consume("email.queue", confirm, shared=args.shared)
