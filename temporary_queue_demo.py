"""Show that a persistent message disappears when its temporary queue is deleted."""

import argparse
from uuid import uuid4

import pika

from demo_common import connect, log, run_cli
from event import RegistrationEvent


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    event = RegistrationEvent(str(uuid4()), "SV001", "COURSE01", 3)
    with connect() as connection:
        channel = connection.channel()
        queue = channel.queue_declare("", exclusive=True, auto_delete=True).method.queue
        channel.confirm_delivery()
        channel.basic_publish("", queue, event.to_bytes(),
                              pika.BasicProperties(delivery_mode=2, message_id=event.event_id),
                              mandatory=True)
        ready = channel.queue_declare(queue, passive=True).method.message_count
        if ready != 1:
            raise ValueError(f"Expected one ready message, got {ready}")
        log("TEMP_QUEUE", "BEFORE", f"queue={queue} ready={ready} persistent=yes", event)
        delivery, properties, _ = next(channel.consume(queue, auto_ack=False, inactivity_timeout=5))
        if delivery is None or properties.message_id != event.event_id:
            raise ValueError("Expected the published message to reach the temporary consumer")
        log("TEMP_QUEUE", "DELIVERED", f"queue={queue} ACK=no closing consumer connection", event)

    with connect() as connection:
        try:
            connection.channel().queue_declare(queue, passive=True)
        except pika.exceptions.ChannelClosedByBroker as error:
            if error.reply_code != 404:
                raise
            log("TEMP_QUEUE", "PASS", f"queue={queue} broker=404 after owner disconnected", event)
        else:
            raise ValueError(f"Temporary queue still exists: {queue}")


if __name__ == "__main__":
    raise SystemExit(run_cli("TEMP_QUEUE", main))
