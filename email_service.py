"""Simulate a registration confirmation email."""

from demo_common import consume, run_cli, subscriber_parser


def send_confirmation(event):
    return "PROCESSED", f"Confirmation email sent to {event.student_id} for {event.course_id} (simulated)"


def main():
    args = subscriber_parser(__doc__).parse_args()
    consume("EMAIL", "email.queue", send_confirmation, shared=args.shared)


if __name__ == "__main__":
    raise SystemExit(run_cli("EMAIL", main))
