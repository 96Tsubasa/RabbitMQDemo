"""Read queue and binding state from the local RabbitMQ Management API."""

import base64
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from demo_common import HOST, PASSWORD, USER, VHOST

UI_URL = f"http://{HOST}:15672"


def request(path, *, method="GET", missing_ok=False):
    auth = base64.b64encode(f"{USER}:{PASSWORD}".encode("ascii")).decode("ascii")
    query = Request(f"{UI_URL}/api/{path}", method=method, headers={"Authorization": f"Basic {auth}"})
    try:
        with urlopen(query, timeout=3) as response:
            body = response.read()
            return json.loads(body) if body else None
    except HTTPError as error:
        if missing_ok and error.code == 404:
            return None
        raise


def queue_info(name):
    return request(f"queues/{VHOST}/{name}", missing_ok=True)
