"""Tests for src.validation — valid, invalid and boundary inputs."""

from __future__ import annotations

import unittest
from datetime import date

from src.exceptions import ValidationError
from src.validation import (
    parse_choice_number,
    parse_yes_no,
    validate_actual_hours,
    validate_category,
    validate_description,
    validate_due_date,
    validate_estimated_hours,
    validate_hours,
    validate_priority,
    validate_status,
    validate_tags,
    validate_task_id,
    validate_title,
)


class TitleValidationTests(unittest.TestCase):
    def test_strips_surrounding_spaces(self) -> None:
        self.assertEqual(validate_title("  Read notes  "), "Read notes")

    def test_accepts_minimum_length(self) -> None:
        self.assertEqual(validate_title("abc"), "abc")

    def test_rejects_shorter_than_minimum(self) -> None:
        with self.assertRaises(ValidationError):
            validate_title("ab")

    def test_accepts_maximum_length(self) -> None:
        self.assertEqual(len(validate_title("x" * 100)), 100)

    def test_rejects_over_maximum(self) -> None:
        with self.assertRaises(ValidationError):
            validate_title("x" * 101)

    def test_rejects_empty(self) -> None:
        with self.assertRaises(ValidationError):
            validate_title("   ")

    def test_rejects_control_characters(self) -> None:
        with self.assertRaises(ValidationError):
            validate_title("bad\ttitle")


class DescriptionValidationTests(unittest.TestCase):
    def test_accepts_empty(self) -> None:
        self.assertEqual(validate_description(""), "")

    def test_accepts_boundary_length(self) -> None:
        self.assertEqual(len(validate_description("d" * 500)), 500)

    def test_rejects_over_boundary(self) -> None:
        with self.assertRaises(ValidationError):
            validate_description("d" * 501)


class ChoiceValidationTests(unittest.TestCase):
    def test_category_is_case_insensitive(self) -> None:
        self.assertEqual(validate_category("study"), "Study")

    def test_invalid_category(self) -> None:
        with self.assertRaises(ValidationError):
            validate_category("Hobbies")

    def test_invalid_priority(self) -> None:
        with self.assertRaises(ValidationError):
            validate_priority("Urgent")

    def test_invalid_status(self) -> None:
        with self.assertRaises(ValidationError):
            validate_status("Done")

    def test_choice_number_maps_to_value(self) -> None:
        self.assertEqual(parse_choice_number("2", ("A", "B", "C")), "B")

    def test_choice_number_out_of_range(self) -> None:
        with self.assertRaises(ValidationError):
            parse_choice_number("4", ("A", "B", "C"))

    def test_choice_blank_allowed(self) -> None:
        self.assertIsNone(parse_choice_number("", ("A", "B"), allow_blank=True))

    def test_choice_blank_not_allowed(self) -> None:
        with self.assertRaises(ValidationError):
            parse_choice_number("", ("A", "B"))


class DateValidationTests(unittest.TestCase):
    def test_valid_iso_date(self) -> None:
        self.assertEqual(validate_due_date("2026-06-15"), "2026-06-15")

    def test_leap_day_is_valid(self) -> None:
        self.assertEqual(validate_due_date("2024-02-29"), "2024-02-29")

    def test_impossible_calendar_date(self) -> None:
        with self.assertRaises(ValidationError):
            validate_due_date("2026-02-30")

    def test_wrong_format(self) -> None:
        with self.assertRaises(ValidationError):
            validate_due_date("15/06/2026")

    def test_year_out_of_supported_range(self) -> None:
        with self.assertRaises(ValidationError):
            validate_due_date("1999-12-31")

    def test_past_date_rejected_when_disallowed(self) -> None:
        with self.assertRaises(ValidationError):
            validate_due_date("2001-01-01", allow_past=False)

    def test_future_date_allowed_when_past_disallowed(self) -> None:
        self.assertEqual(
            validate_due_date("2099-01-01", allow_past=False), "2099-01-01"
        )


class HoursValidationTests(unittest.TestCase):
    def test_float_string(self) -> None:
        self.assertEqual(validate_estimated_hours("2.5"), 2.5)

    def test_minimum_boundary(self) -> None:
        self.assertEqual(validate_estimated_hours("0.25"), 0.25)

    def test_below_minimum(self) -> None:
        with self.assertRaises(ValidationError):
            validate_estimated_hours("0.24")

    def test_maximum_boundary(self) -> None:
        self.assertEqual(validate_estimated_hours("24"), 24.0)

    def test_above_maximum(self) -> None:
        with self.assertRaises(ValidationError):
            validate_estimated_hours("24.5")

    def test_zero_actual_hours_allowed(self) -> None:
        self.assertEqual(validate_actual_hours("0"), 0.0)

    def test_negative_hours_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            validate_hours("-1")

    def test_text_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            validate_estimated_hours("two")

    def test_nan_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            validate_estimated_hours("nan")

    def test_infinity_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            validate_hours("inf")


class TagValidationTests(unittest.TestCase):
    def test_normalises_and_deduplicates(self) -> None:
        self.assertEqual(validate_tags("Math, math, EXAM"), ["math", "exam"])

    def test_empty_returns_empty_list(self) -> None:
        self.assertEqual(validate_tags(""), [])

    def test_list_input(self) -> None:
        self.assertEqual(validate_tags(["a", "b"]), ["a", "b"])

    def test_tag_too_long(self) -> None:
        with self.assertRaises(ValidationError):
            validate_tags("x" * 21)

    def test_too_many_tags(self) -> None:
        with self.assertRaises(ValidationError):
            validate_tags("a,b,c,d,e,f")


class OtherValidationTests(unittest.TestCase):
    def test_yes_no_values(self) -> None:
        self.assertTrue(parse_yes_no("Y"))
        self.assertTrue(parse_yes_no("yes"))
        self.assertFalse(parse_yes_no("n"))
        self.assertFalse(parse_yes_no("", default=False))

    def test_yes_no_invalid(self) -> None:
        with self.assertRaises(ValidationError):
            parse_yes_no("maybe")

    def test_task_id_is_uppercased(self) -> None:
        self.assertEqual(validate_task_id("tsk-0042"), "TSK-0042")

    def test_task_id_rejects_bad_pattern(self) -> None:
        with self.assertRaises(ValidationError):
            validate_task_id("TASK-1")

    def test_task_id_rejects_wrong_digit_count(self) -> None:
        with self.assertRaises(ValidationError):
            validate_task_id("TSK-123")

    def test_due_date_round_trip(self) -> None:
        parsed = validate_due_date("2026-01-31")
        self.assertEqual(date.fromisoformat(parsed), date(2026, 1, 31))


if __name__ == "__main__":
    unittest.main()
