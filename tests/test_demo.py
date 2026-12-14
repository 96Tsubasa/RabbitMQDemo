import json
import os
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import mkstemp

import statistics_service
import timetable_service
import tuition_service
from demo_common import ROOT
from event import MAX_CREDITS, RegistrationEvent


def registration(event_id="event-1", student="SV001", course="INT3105", credits=3):
    return RegistrationEvent(event_id, student, course, credits)


class EventTests(unittest.TestCase):
    def test_serialization_round_trip(self):
        event = registration(student="SVé01")
        self.assertEqual(json.loads(event.to_bytes()), {
            "event_id": "event-1", "student_id": "SVé01", "course_id": "INT3105", "credits": 3,
        })
        self.assertEqual(RegistrationEvent.from_bytes(event.to_bytes()), event)

    def test_invalid_json_or_encoding(self):
        for body in (b"not json", b"null", b"[]", b"\xff", b'{"credits": 3}'):
            with self.subTest(body=body), self.assertRaises(ValueError):
                RegistrationEvent.from_bytes(body)

    def test_invalid_fields(self):
        valid = json.loads(registration().to_bytes())
        for field, invalid in [
            ("event_id", ""), ("student_id", "SV 001"), ("course_id", None),
            ("credits", True), ("credits", "3"), ("credits", 2.5),
            ("credits", 0), ("credits", -1), ("credits", MAX_CREDITS + 1),
            ("extra", "field"),
        ]:
            with self.subTest(field=field, invalid=invalid), self.assertRaises(ValueError):
                RegistrationEvent.from_bytes(json.dumps(valid | {field: invalid}).encode())


class TuitionTests(unittest.TestCase):
    def test_calculates_totals_per_student(self):
        with closing(sqlite3.connect(":memory:")) as db:
            tuition_service.init_db(db)
            for event in (registration(), registration("event-2", credits=2),
                          registration("event-3", student="SV002", credits=4)):
                tuition_service.process_registration(db, event)
            self.assertEqual(db.execute("SELECT * FROM tuition ORDER BY student_id").fetchall(),
                             [("SV001", 2_500_000), ("SV002", 2_000_000)])

    def test_duplicate_processing_modes(self):
        for idempotent, expected in ((True, 1_500_000), (False, 3_000_000)):
            with self.subTest(idempotent=idempotent), closing(sqlite3.connect(":memory:")) as db:
                tuition_service.init_db(db)
                event = registration()
                tuition_service.process_registration(db, event, idempotent=idempotent)
                status, _ = tuition_service.process_registration(db, event, idempotent=idempotent)
                self.assertEqual(status, "DUPLICATE" if idempotent else "PROCESSED")
                self.assertEqual(db.execute("SELECT total FROM tuition").fetchone(), (expected,))

    def test_idempotency_survives_reconnection(self):
        fd, filename = mkstemp(suffix=".sqlite3", dir=ROOT)
        os.close(fd)
        path = Path(filename)
        self.addCleanup(path.unlink, missing_ok=True)
        event = registration()
        with closing(sqlite3.connect(path)) as db:
            tuition_service.init_db(db)
            tuition_service.process_registration(db, event)
        with closing(sqlite3.connect(path)) as db:
            tuition_service.init_db(db)
            self.assertEqual(tuition_service.process_registration(db, event)[0], "DUPLICATE")
            self.assertEqual(db.execute("SELECT total FROM tuition").fetchone(), (1_500_000,))

    def test_failed_charge_does_not_mark_event_processed(self):
        with closing(sqlite3.connect(":memory:")) as db:
            tuition_service.init_db(db)
            tuition_service.process_registration(db, registration(credits=MAX_CREDITS))
            with self.assertRaises(sqlite3.IntegrityError):
                tuition_service.process_registration(db, registration("overflow"))
            self.assertIsNone(db.execute(
                "SELECT event_id FROM processed_events WHERE event_id = 'overflow'"
            ).fetchone())
            self.assertEqual(db.execute("SELECT total FROM tuition").fetchone(),
                             (MAX_CREDITS * 500_000,))


class CourseTests(unittest.TestCase):
    def test_timetable_keeps_one_row_per_student_course(self):
        with closing(sqlite3.connect(":memory:")) as db:
            timetable_service.init_db(db)
            for event in (registration(), registration("event-2"),
                          registration("event-3", student="SV002")):
                self.assertEqual(timetable_service.process_registration(db, event)[1], "Courses=[INT3105]")
            _, courses = timetable_service.process_registration(db, registration("event-4", course="INT3106"))
            self.assertEqual(courses, "Courses=[INT3105, INT3106]")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM timetable").fetchone(), (3,))

    def test_statistics_counts_distinct_students_per_course(self):
        with closing(sqlite3.connect(":memory:")) as db:
            statistics_service.init_db(db)
            events = (registration(), registration("event-2"),
                      registration("event-3", student="SV002"),
                      registration("event-4", student="SV003"),
                      registration("event-5", course="INT3106"))
            results = [statistics_service.process_registration(db, event)[1] for event in events]
            self.assertEqual(results, ["Enrollment=1", "Enrollment=1", "Enrollment=2",
                                       "Enrollment=3", "Enrollment=1"])
