"""RabbitMQ setup shared by the publisher and subscribers."""

import json

import pika

EXCHANGE = "course.registration"
SHARED_EXCHANGE = "course.registration.shared"


def connect():
    return pika.BlockingConnection(
        pika.ConnectionParameters(host="127.0.0.1", virtual_host="course-demo")
    )


def consume(queue, process, shared=False):
    exchange = SHARED_EXCHANGE if shared else EXCHANGE
    if shared:
        queue = "shared.queue"

    def on_message(channel, delivery, properties, body):
        event = json.loads(body)
        print(f"Received {event['event_id']} | {event['student_id']} | {event['course_id']}")
        process(event)
        channel.basic_ack(delivery.delivery_tag)

    with connect() as connection:
        channel = connection.channel()
        channel.exchange_declare(exchange, exchange_type="fanout", durable=True)
        channel.queue_declare(queue, durable=True)
        channel.queue_bind(queue, exchange)
        channel.basic_qos(prefetch_count=1)
        channel.basic_consume(queue, on_message, auto_ack=False)
        print(f"Ready | {queue} <- {exchange}")
        try:
            channel.start_consuming()
        except KeyboardInterrupt:
            print("Stopped.")
