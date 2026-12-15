"""Calculate tuition and optionally ignore duplicate registrations."""

import argparse

from common import consume


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shared", action="store_true")
    parser.add_argument("--no-idempotency", action="store_true")
    args = parser.parse_args()
    totals = {}
    processed = set()

    def charge(event):
        student = event["student_id"]
        event_id = event["event_id"]
        total = totals.get(student, 0)
        if not args.no_idempotency and event_id in processed:
            print(f"Tuition: [DUPLICATE] Added=0 VND | Total={total:,} VND")
            return
        added = event["credits"] * 500_000
        totals[student] = total + added
        processed.add(event_id)
        print(f"Tuition: Added={added:,} VND | Total={totals[student]:,} VND")

    consume("tuition.queue", charge, shared=args.shared)


if __name__ == "__main__":
    main()
