"""Count distinct students registered for each course."""

from common import consume

students_by_course = {}


def count_enrollment(event):
    course = event["course_id"]
    students = students_by_course.setdefault(course, set())
    students.add(event["student_id"])
    print(f"Statistics: {course} | Enrollment={len(students)}")


if __name__ == "__main__":
    consume("statistics.queue", count_enrollment)
