"""Local broker settings and behavior shared by the subscriber processes."""

import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import pika

from event import RegistrationEvent

ROOT = Path(__file__).resolve().parent
STATE_DIR = ROOT / "state"
HOST = "127.0.0.1"
VHOST = "course-demo"
USER = PASSWORD = "guest"
NORMAL_EXCHANGE = "course.registration"
SHARED_EXCHANGE = "course.registration.shared"
ORIGINAL_QUEUES = ("email.queue", "tuition.queue", "timetable.queue")
SHARED_QUEUE = "shared.queue"
STATISTICS_QUEUE = "statistics.queue"


def log(service, status, details, event=None):
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    prefix = f"[{timestamp}] [{service}] [{status}]"
    if event is not None:
        prefix += f" event_id={event.event_id} student={event.student_id} course={event.course_id}"
    print(f"{prefix} {details}", flush=True)


def open_database(filename):
    STATE_DIR.mkdir(exist_ok=True)
    return sqlite3.connect(STATE_DIR / filename)


def connect():
    return pika.BlockingConnection(pika.ConnectionParameters(
        host=HOST,
        virtual_host=VHOST,
        credentials=pika.PlainCredentials(USER, PASSWORD),
        connection_attempts=8,
        retry_delay=1,
        socket_timeout=3,
        stack_timeout=5,
        blocked_connection_timeout=10,
    ))


def declare_exchange(channel, exchange):
    channel.exchange_declare(exchange, exchange_type="fanout", durable=True)


def bind_queue(channel, exchange, queue):
    channel.queue_declare(queue, durable=True, exclusive=False, auto_delete=False)
    channel.queue_bind(queue, exchange)


def subscriber_parser(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--shared", action="store_true", help="Consume from shared.queue")
    return parser


def consume(service, queue, process, *, shared=False):
    exchange = SHARED_EXCHANGE if shared else NORMAL_EXCHANGE
    queue = SHARED_QUEUE if shared else queue

    def on_message(channel, delivery, _properties, body):
        try:
            event = RegistrationEvent.from_bytes(body)
        except ValueError as error:
            channel.basic_reject(delivery.delivery_tag, requeue=False)
            log(service, "INVALID", f"ACK=no reject=sent requeue=no error={error}")
            return

        try:
            status, details = process(event)
        except sqlite3.Error as error:
            channel.basic_nack(delivery.delivery_tag, requeue=True)
            log(service, "DB_ERROR", f"ACK=no NACK=sent requeue=yes error={error}", event)
            # Exit so a persistent database problem cannot create an immediate retry loop.
            raise

        channel.basic_ack(delivery.delivery_tag)
        log(service, status, f"{details} ACK=sent", event)

    with connect() as connection:
        channel = connection.channel()
        declare_exchange(channel, exchange)
        bind_queue(channel, exchange, queue)
        channel.basic_qos(prefetch_count=1)
        channel.basic_consume(queue, on_message, auto_ack=False)
        log(service, "READY", f"queue={queue} exchange={exchange} prefetch=1")
        channel.start_consuming()


def run_cli(service, main):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    try:
        main()
    except KeyboardInterrupt:
        log(service, "STOPPED", "Interrupted")
    except (pika.exceptions.AMQPError, sqlite3.Error, OSError, ValueError) as error:
        log(service, "FAILED", f"{type(error).__name__}: {error}")
        return 1
    return 0
