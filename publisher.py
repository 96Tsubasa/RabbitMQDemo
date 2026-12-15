"""Publish or resend a course registration from an interactive menu."""

import argparse
import json
from uuid import uuid4

import pika

from common import EXCHANGE, SHARED_EXCHANGE, connect


def publish(exchange, body):
    # Open a connection only when sending, so the menu can sit idle.
    with connect() as connection:
        channel = connection.channel()
        channel.exchange_declare(exchange, exchange_type="fanout", durable=True)
        channel.confirm_delivery()
        channel.basic_publish(
            exchange, "", body,
            properties=pika.BasicProperties(delivery_mode=2),
            mandatory=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shared", action="store_true", help="Publish to the shared experiment exchange")
    args = parser.parse_args()
    exchange = SHARED_EXCHANGE if args.shared else EXCHANGE
    history = {}
    print(f"Exchange: {exchange}")

    while True:
        choice = input("\n1. Publish  2. Resend  3. Exit\nChoice: ").strip()
        if choice == "3":
            return
        if choice == "1":
            student = input("Student ID: ").strip()
            course = input("Course ID: ").strip()
            try:
                credits = int(input("Credits: "))
                if not student or not course or credits < 1:
                    raise ValueError
            except ValueError:
                print("Enter both IDs and a positive whole number of credits.")
                continue
            event_id = str(uuid4())
            body = json.dumps({
                "event_id": event_id, "student_id": student,
                "course_id": course, "credits": credits,
            }).encode("utf-8")
        elif choice == "2":
            if not history:
                print("Publish an event first.")
                continue
            event_id = input("Previously published event ID: ").strip()
            if event_id not in history:
                print("Event ID not found in this session.")
                continue
            body = history[event_id]
        else:
            print("Choose 1, 2, or 3.")
            continue

        try:
            publish(exchange, body)
        except pika.exceptions.UnroutableError:
            print("No queue received the event. Start the subscribers first.")
            continue
        history[event_id] = body
        action = "Published" if choice == "1" else "Resent"
        print(f"{action} | event_id={event_id}")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
