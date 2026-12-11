"""Errors exposed by the service boundary."""


class SearchError(Exception):
    """Base class for failures clients can handle."""

    code = "search_error"


class InvalidRequest(SearchError):
    code = "invalid_request"


class InvalidCursor(SearchError):
    code = "invalid_cursor"


class ExpiredCursor(SearchError):
    code = "expired_cursor"


class UnknownUser(SearchError):
    code = "unknown_user"


class MissingDocument(SearchError):
    code = "missing_document"
