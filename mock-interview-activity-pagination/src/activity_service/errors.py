"""Exceptions handled by API adapters."""


class ActivityError(Exception):
    code = "activity_error"


class InvalidRequest(ActivityError):
    code = "invalid_request"


class InvalidToken(ActivityError):
    code = "invalid_token"


class SessionExpired(ActivityError):
    code = "session_expired"


class UnknownAccount(ActivityError):
    code = "unknown_account"
