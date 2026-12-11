"""Validation shared by public application entry points."""

from .errors import ValidationError
from .models import Message

MAX_SUBJECT_LENGTH = 120
MAX_BODY_LENGTH = 10_000


def validate_identifier(value: str, name: str = "recipient_id") -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{name} must be a non-empty string")


def validate_address(address: str) -> None:
    if not isinstance(address, str):
        raise ValidationError("address must be a string")
    if address != address.strip() or " " in address:
        raise ValidationError("address cannot contain spaces")
    if address.count("@") != 1:
        raise ValidationError("address must contain one @")
    local, domain = address.split("@")
    if not local or not domain or "." not in domain:
        raise ValidationError("address must have a local part and domain")


def validate_message(message: Message) -> None:
    if not isinstance(message, Message):
        raise ValidationError("message must be a Message")
    for name, value, maximum in (
        ("subject", message.subject, MAX_SUBJECT_LENGTH),
        ("body", message.body, MAX_BODY_LENGTH),
    ):
        if not isinstance(value, str) or not value.strip():
            raise ValidationError(f"{name} must be a non-empty string")
        if len(value) > maximum:
            raise ValidationError(f"{name} exceeds {maximum} characters")


def validate_limit(limit: int) -> None:
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValidationError("limit must be a positive integer")
