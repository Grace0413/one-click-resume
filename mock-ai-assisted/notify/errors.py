"""Errors exposed by the notification application."""


class NotificationError(Exception):
    """Base class for expected application errors."""


class ValidationError(NotificationError):
    """An input does not meet the service contract."""


class NotFoundError(NotificationError):
    """A requested record does not exist."""


class DeliveryError(NotificationError):
    """A transport could not deliver a notification."""
