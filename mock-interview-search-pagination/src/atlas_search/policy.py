"""Read-time access decisions for workspace articles."""

from typing import Protocol

from .models import Document, User, Visibility


class AccessPolicy(Protocol):
    def can_read(self, user: User, document: Document) -> bool: ...


class WorkspaceAccessPolicy:
    def can_read(self, user: User, document: Document) -> bool:
        if user.disabled or not document.published:
            return False
        if document.visibility == Visibility.PUBLIC:
            return True
        if document.workspace not in user.workspaces:
            return False
        if document.visibility == Visibility.MEMBERS:
            return True
        return bool(user.groups.intersection(document.groups))
