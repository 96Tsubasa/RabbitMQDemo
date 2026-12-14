"""Run and verify one assignment scenario against RabbitMQ."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime

from demo_common import (
    NORMAL_EXCHANGE, ORIGINAL_QUEUES, ROOT, SHARED_QUEUE, STATISTICS_QUEUE, VHOST,
)
from management import UI_URL, queue_info, request

ORIGINAL = ("email", "tuition", "timetable")
EVENT_ID = re.compile(r"\bevent_id=(\S+)")


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


class Demo:
    def __init__(self, question, pause):
        stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S-%f")
        self.folder = ROOT / "evidence" / "runs" / f"q{question}-{stamp}"
        self.folder.mkdir(parents=True)
        self.transcript = self.folder / "summary.log"
        self.pause = pause
        self.running = {}
        self.offsets = {}
        self.snapshot_number = 0

    def tell(self, message):
        print(message, flush=True)
        with self.transcript.open("a", encoding="utf-8") as file:
            print(message, file=file)

    def command(self, script, *args):
        result = subprocess.run(
            [sys.executable, "-u", f"{script}.py", *args], cwd=ROOT,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", timeout=60,
        )
        with (self.folder / f"{script}.log").open("a", encoding="utf-8") as file:
            file.write(result.stdout)
        self.tell(result.stdout.rstrip())
        check(result.returncode == 0, f"{script}.py exited with code {result.returncode}")
        return result.stdout

    def start(self, service, *args, label=None):
        label = label or service
        self.tell(f"Starting {' '.join((service, *args))} [{label}]")
        with (self.folder / f"{label}.log").open("wb") as file:
            self.running[label] = subprocess.Popen(
                [sys.executable, "-u", f"{service}_service.py", *args], cwd=ROOT,
                stdout=file, stderr=subprocess.STDOUT,
            )

    def stop(self, label):
        process = self.running[label]
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)
        del self.running[label]
        self.tell(f"Stopped {label}")

    def lines(self, label):
        path = self.folder / f"{label}.log"
        return path.read_text(encoding="utf-8").splitlines()

    def show_logs(self):
        for label in self.offsets | self.running:
            lines = self.lines(label)
            new_lines = lines[self.offsets.get(label, 0):]
            if new_lines:
                self.tell(f"--- {label} ---\n" + "\n".join(new_lines))
                self.offsets[label] = len(lines)

    def wait(self, expectation, read, matches, timeout=25):
        deadline = time.monotonic() + timeout
        while True:
            for label, process in self.running.items():
                check(process.poll() is None, f"{label} exited with code {process.returncode}")
            actual = read()
            if matches(actual):
                return actual
            check(time.monotonic() < deadline, f"Timed out waiting for {expectation}. Last value: {actual}")
            time.sleep(0.25)

    def queue(self, name, *, consumers, ready=None):
        def matches(info):
            return (info is not None and info.get("consumers") == consumers
                    and (ready is None or (info.get("messages_ready") == ready
                                           and info.get("messages_unacknowledged") == 0)))

        info = self.wait(f"{name} consumers={consumers}, ready={ready}",
                         lambda: queue_info(name), matches)
        self.record(f"{name}-c{consumers}-r{ready}", info)
        self.tell(f"Broker {name}: consumers={info.get('consumers')} "
                  f"ready={info.get('messages_ready')} unacked={info.get('messages_unacknowledged')}")
        return info

    def record(self, label, value):
        self.snapshot_number += 1
        path = self.folder / f"{self.snapshot_number:02d}-{label}.json"
        path.write_text(json.dumps(value, indent=2), encoding="utf-8")

    def checkpoint(self, text):
        self.show_logs()
        self.tell(f"SCREENSHOT | {text}")
        if self.pause:
            input("Press Enter to continue... ")

    def publish(self, *args):
        output = self.command("registration", *args)
        return [EVENT_ID.search(line)[1] for line in output.splitlines() if "[PUBLISHED]" in line]

    def deliveries(self, label):
        return [line for line in self.lines(label) if line.endswith("ACK=sent")]

    def expect_deliveries(self, label, ids):
        deliveries = self.wait(f"{label} to ACK {len(ids)} deliveries", lambda: self.deliveries(label),
                               lambda lines: len(lines) >= len(ids))
        actual = Counter(EVENT_ID.search(line)[1] for line in deliveries)
        check(actual == Counter(ids), f"{label}: expected IDs {Counter(ids)}, got {actual}")
        return deliveries

    def original(self):
        self.command("setup_topology")
        for service in ORIGINAL:
            self.start(service)
        for queue in ORIGINAL_QUEUES:
            self.queue(queue, consumers=1)

    def prepare(self):
        overview = request("overview")
        self.tell(f"RabbitMQ {overview['rabbitmq_version']} | virtual host {VHOST}")
        self.command("reset_demo", "--yes")


def q1(demo):
    demo.tell("Expected: one event ID at all three subscribers; tuition 1,500,000 VND; course INT3105.")
    demo.original()
    ids = demo.publish("SV001", "INT3105", "3")
    event_id, = ids
    email, tuition, timetable = [demo.expect_deliveries(service, ids)[0] for service in ORIGINAL]
    check("Confirmation email sent to SV001 for INT3105" in email, email)
    check("Added=1,500,000 VND Total=1,500,000 VND" in tuition, tuition)
    check("Courses=[INT3105]" in timetable, timetable)
    demo.tell(f"Actual: {event_id} ACKed by Email, Tuition and Timetable.")
    demo.checkpoint("Capture the three subscriber logs and the matching event ID.")


def q2(demo):
    demo.tell("Expected: three consumers on shared.queue and one ACK per each of six distinct events.")
    demo.command("setup_topology", "--shared")
    for service in ORIGINAL:
        demo.start(service, "--shared")
    demo.queue(SHARED_QUEUE, consumers=3)
    args = ["--shared"]
    for index in range(1, 7):
        args.extend(["--batch", f"SV{index:03d}", "INT3105", "3"])
    ids = demo.publish(*args)
    check(len(ids) == len(set(ids)) == 6, f"Expected six distinct published IDs, got {ids}")
    demo.wait("six shared deliveries",
              lambda: sum(len(demo.deliveries(service)) for service in ORIGINAL),
              lambda total: total >= 6)
    demo.queue(SHARED_QUEUE, consumers=3, ready=0)
    deliveries = {service: demo.deliveries(service) for service in ORIGINAL}
    actual = Counter(EVENT_ID.search(line)[1] for lines in deliveries.values() for line in lines)
    check(actual == Counter(ids), f"Expected one delivery per published event, got {actual}")
    counts = {service: len(lines) for service, lines in deliveries.items()}
    demo.tell("Actual distribution: " + ", ".join(f"{service}={n}" for service, n in counts.items()))
    demo.checkpoint(f"Capture the distribution and Consumers (3) at {UI_URL}/#/queues/{VHOST}/{SHARED_QUEUE}")


def q3(demo):
    demo.tell("Expected: five ready while Tuition is offline; then five ACKs, zero ready, total 7,000,000 VND.")
    demo.original()
    demo.show_logs()
    demo.stop("tuition")
    demo.queue("tuition.queue", consumers=0)
    courses = (("COURSE01", "3"), ("COURSE02", "2"), ("COURSE03", "3"),
               ("COURSE04", "4"), ("COURSE05", "2"))
    args = [arg for course, credits in courses for arg in ("--batch", "SV001", course, credits)]
    ids = demo.publish(*args)
    check(len(ids) == len(set(ids)) == 5, f"Expected five distinct published IDs, got {ids}")
    demo.expect_deliveries("email", ids)
    demo.expect_deliveries("timetable", ids)
    offline = demo.queue("tuition.queue", consumers=0, ready=5)
    demo.tell(f"Actual while offline: {offline['messages_ready']} ready, {offline['consumers']} consumers.")
    url = f"{UI_URL}/#/queues/{VHOST}/tuition.queue"
    demo.checkpoint(f"Capture Ready=5 and Consumers=0 at {url} before restarting Tuition.")
    demo.start("tuition", label="tuition-restarted")
    lines = demo.expect_deliveries("tuition-restarted", ids)
    check("Total=7,000,000 VND" in lines[-1], lines[-1])
    demo.queue("tuition.queue", consumers=1, ready=0)
    demo.tell("Actual after restart: five ACKs, zero ready and total 7,000,000 VND.")
    demo.checkpoint(f"Capture the restarted Tuition log and the empty queue at {url}.")


def q4(demo):
    demo.tell("Expected: a fourth binding, enrollment 3, three original subscribers, identical publisher hashes.")
    demo.original()
    bindings_path = f"exchanges/{VHOST}/{NORMAL_EXCHANGE}/bindings/source"
    initial = request(bindings_path)
    check({row["destination"] for row in initial} == set(ORIGINAL_QUEUES)
          and queue_info(STATISTICS_QUEUE) is None, f"Unexpected initial topology: {initial}")
    demo.record("bindings-before", initial)
    source = ROOT / "registration.py"
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    demo.tell(f"SHA-256 before: {before}")
    demo.start("statistics")
    demo.queue(STATISTICS_QUEUE, consumers=1)
    args = [arg for student in ("SV001", "SV002", "SV003")
            for arg in ("--batch", student, "INT3105", "3")]
    ids = demo.publish(*args)
    check(len(ids) == len(set(ids)) == 3, f"Expected three distinct published IDs, got {ids}")
    for service in ORIGINAL:
        demo.expect_deliveries(service, ids)
    lines = demo.expect_deliveries("statistics", ids)
    check("Enrollment=3 ACK=sent" in lines[-1], lines[-1])
    after = hashlib.sha256(source.read_bytes()).hexdigest()
    demo.tell(f"SHA-256 after:  {after}")
    bindings = request(bindings_path)
    demo.record("bindings-after", bindings)
    check(before == after, "registration.py changed during Q4")
    check({row["destination"] for row in bindings} == {*ORIGINAL_QUEUES, STATISTICS_QUEUE},
          f"Unexpected bindings: {bindings}")
    demo.tell("Actual: four bindings, enrollment 3, all three original subscribers ACKed, SHA-256 unchanged.")
    demo.checkpoint(f"Capture the Statistics log, hashes and {UI_URL}/#/exchanges/{VHOST}/{NORMAL_EXCHANGE}")


def q5(demo):
    def experiment(label, *flags, duplicate, total):
        demo.start("tuition", *flags, label=label)
        demo.queue("tuition.queue", consumers=1)
        event_id, = demo.publish("SV001", "INT3105", "3")
        check(demo.publish("--resend", event_id) == [event_id], "Resend used a different ID")
        first, second = demo.expect_deliveries(label, [event_id, event_id])
        check("[PROCESSED]" in first and "Total=1,500,000 VND" in first, first)
        status = "DUPLICATE" if duplicate else "PROCESSED"
        check(f"[{status}]" in second and f"Total={total} VND" in second, second)
        demo.queue("tuition.queue", consumers=1, ready=0)
        demo.tell(f"Actual [{label}]: second delivery of {event_id} was {status}, total {total} VND.")
        demo.checkpoint(f"Capture both deliveries in the {label} log.")
        demo.stop(label)
        demo.queue("tuition.queue", consumers=0, ready=0)
        return event_id

    demo.tell("Expected A: duplicate increases total to 3,000,000 VND with idempotency disabled.")
    experiment("tuition-no-idempotency", "--no-idempotency", duplicate=False, total="3,000,000")
    demo.command("reset_demo", "--yes")
    demo.tell("Expected B: total stays at 1,500,000 VND on duplicate delivery, including after restart.")
    event_id = experiment("tuition-idempotent", duplicate=True, total="1,500,000")
    demo.start("tuition", label="tuition-restarted")
    demo.queue("tuition.queue", consumers=1)
    check(demo.publish("--resend", event_id) == [event_id], "Resend after restart used a different ID")
    line, = demo.expect_deliveries("tuition-restarted", [event_id])
    check("[DUPLICATE]" in line and "Total=1,500,000 VND" in line, line)
    demo.queue("tuition.queue", consumers=1, ready=0)
    demo.tell(f"Actual after restart: {event_id} was DUPLICATE, total stayed at 1,500,000 VND.")
    demo.checkpoint("Capture the restarted Tuition log and the matching duplicate ID.")


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    scenarios = {1: q1, 2: q2, 3: q3, 4: q4, 5: q5}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", type=int, choices=scenarios)
    parser.add_argument("--no-pause", action="store_true")
    args = parser.parse_args()
    demo = Demo(args.question, pause=not args.no_pause)
    result = "PASS"
    demo.tell(f"Q{args.question} | {datetime.now().astimezone().isoformat(timespec='seconds')}")
    demo.tell(f"Evidence: {demo.folder}")
    try:
        demo.prepare()
        scenarios[args.question](demo)
    except (Exception, KeyboardInterrupt) as error:
        result = "FAIL"
        demo.tell(f"{type(error).__name__}: {error}")
    finally:
        try:
            demo.show_logs()
        finally:
            for label in list(demo.running):
                demo.stop(label)
    demo.tell(f"Q{args.question} {result}")
    return int(result == "FAIL")


if __name__ == "__main__":
    raise SystemExit(main())
