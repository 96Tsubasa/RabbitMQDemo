"""The JSON contract shared by the publisher and subscribers."""

import json
from dataclasses import asdict, dataclass

TUITION_PER_CREDIT = 500_000
MAX_CREDITS = (2**63 - 1) // TUITION_PER_CREDIT


@dataclass(frozen=True)
class RegistrationEvent:
    event_id: str
    student_id: str
    course_id: str
    credits: int

    def __post_init__(self):
        for name in ("event_id", "student_id", "course_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value or any(
                char.isspace() or not char.isprintable() for char in value
            ):
                raise ValueError(f"{name} must be a nonempty printable identifier without spaces")
        if type(self.credits) is not int or not 1 <= self.credits <= MAX_CREDITS:
            raise ValueError(f"credits must be an integer between 1 and {MAX_CREDITS}")

    def to_bytes(self):
        return json.dumps(asdict(self), ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    @classmethod
    def from_bytes(cls, body):
        data = json.loads(body.decode("utf-8"))
        if not isinstance(data, dict) or data.keys() != cls.__dataclass_fields__.keys():
            raise ValueError("Expected event_id, student_id, course_id and credits")
        return cls(**data)
