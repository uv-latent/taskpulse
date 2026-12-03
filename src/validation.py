"""Pure validation helpers.

Every function accepts raw user input (usually a string) and returns a cleaned
value, or raises :class:`ValidationError` with a message that is safe to show in
the console.  Keeping these functions pure makes them trivial to unit test and
reusable from both the CLI and the task manager.
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime

from . import config
from .exceptions import ValidationError

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


def _clean(value: object) -> str:
    return str(value).strip()


def validate_title(value: object) -> str:
    """Titles must be 3-100 visible characters and unique among active tasks."""
    title = _clean(value)
    if not title:
        raise ValidationError("Title is required.")
    if _CONTROL_CHARS.search(title):
        raise ValidationError("Title must not contain control characters.")
    if len(title) < config.TITLE_MIN_LEN:
        raise ValidationError(
            f"Title must be at least {config.TITLE_MIN_LEN} characters."
        )
    if len(title) > config.TITLE_MAX_LEN:
        raise ValidationError(
            f"Title must be at most {config.TITLE_MAX_LEN} characters "
            f"(received {len(title)})."
        )
    return title


def validate_description(value: object) -> str:
    description = _clean(value)
    if len(description) > config.DESCRIPTION_MAX_LEN:
        raise ValidationError(
            f"Description must be at most {config.DESCRIPTION_MAX_LEN} characters."
        )
    return description


def _validate_choice(value: object, choices: tuple[str, ...], label: str) -> str:
    text = _clean(value)
    for choice in choices:
        if text.casefold() == choice.casefold():
            return choice
    raise ValidationError(
        f"{label} must be one of: {', '.join(choices)} (received '{text}')."
    )


def validate_category(value: object) -> str:
    return _validate_choice(value, config.CATEGORIES, "Category")


def validate_priority(value: object) -> str:
    return _validate_choice(value, config.PRIORITIES, "Priority")


def validate_status(value: object) -> str:
    return _validate_choice(value, config.STATUSES, "Status")


def validate_due_date(value: object, *, allow_past: bool = True) -> str:
    """Parse an ISO ``YYYY-MM-DD`` date and reject impossible calendar dates."""
    text = _clean(value)
    if not text:
        raise ValidationError(f"Due date is required ({config.DATE_INPUT_HINT}).")
    try:
        parsed = datetime.strptime(text, config.DATE_FORMAT).date()
    except ValueError as exc:
        raise ValidationError(
            f"Invalid date '{text}'. Use {config.DATE_INPUT_HINT} "
            "(for example 2026-06-15)."
        ) from exc
    if not allow_past and parsed < date.today():
        raise ValidationError("Due date cannot be in the past.")
    # Extremely old/remote dates are almost always typos.
    if parsed.year < 2000 or parsed.year > 2100:
        raise ValidationError("Due date year must be between 2000 and 2100.")
    return parsed.isoformat()


def validate_hours(
    value: object,
    *,
    label: str = "Hours",
    minimum: float = config.ACTUAL_HOURS_MIN,
    maximum: float = config.ACTUAL_HOURS_MAX,
) -> float:
    """Convert to a finite float inside ``[minimum, maximum]``."""
    text = _clean(value)
    if not text:
        raise ValidationError(f"{label} is required.")
    try:
        number = float(text)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{label} must be a number (received '{text}').") from exc
    if not math.isfinite(number):
        raise ValidationError(f"{label} must be a finite number.")
    if number < minimum or number > maximum:
        raise ValidationError(
            f"{label} must be between {minimum:g} and {maximum:g} (received {number:g})."
        )
    return round(number, 2)


def validate_estimated_hours(value: object) -> float:
    return validate_hours(
        value,
        label="Estimated hours",
        minimum=config.ESTIMATED_HOURS_MIN,
        maximum=config.ESTIMATED_HOURS_MAX,
    )


def validate_actual_hours(value: object) -> float:
    return validate_hours(
        value,
        label="Actual hours",
        minimum=config.ACTUAL_HOURS_MIN,
        maximum=config.ACTUAL_HOURS_MAX,
    )


def validate_tags(value: object) -> list[str]:
    """Split a comma separated tag string, normalise and cap the list."""
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        raw_tags = [str(item) for item in value]
    else:
        raw_tags = _clean(value).split(",")

    tags: list[str] = []
    seen: set[str] = set()
    for raw in raw_tags:
        tag = raw.strip().lower()
        if not tag:
            continue
        if len(tag) > config.TAG_MAX_LEN:
            raise ValidationError(
                f"Each tag must be at most {config.TAG_MAX_LEN} characters "
                f"(received '{tag}')."
            )
        if tag not in seen:
            seen.add(tag)
            tags.append(tag)
    if len(tags) > config.MAX_TAGS:
        raise ValidationError(f"A task can have at most {config.MAX_TAGS} tags.")
    return tags


def validate_task_id(value: object) -> str:
    """Task ids follow the ``TSK-0001`` pattern."""
    text = _clean(value).upper()
    if not re.fullmatch(r"TSK-\d{4}", text):
        raise ValidationError("Task id must look like TSK-0001.")
    return text


def parse_yes_no(value: object, *, default: bool | None = None) -> bool:
    text = _clean(value).lower()
    if not text and default is not None:
        return default
    if text in {"y", "yes", "1", "true"}:
        return True
    if text in {"n", "no", "0", "false"}:
        return False
    raise ValidationError("Please answer 'y' or 'n'.")


def parse_choice_number(
    value: object, choices: tuple[str, ...], *, allow_blank: bool = False
) -> str | None:
    """Map a menu number (1..n) or a literal choice name to a canonical value."""
    text = _clean(value)
    if not text:
        if allow_blank:
            return None
        raise ValidationError("A choice is required.")
    if text.isdigit():
        index = int(text)
        if 1 <= index <= len(choices):
            return choices[index - 1]
        raise ValidationError(f"Choose a number between 1 and {len(choices)}.")
    return _validate_choice(text, choices, "Choice")


def iso_now() -> str:
    """Timestamp used for created_at / completed_at fields."""
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")
