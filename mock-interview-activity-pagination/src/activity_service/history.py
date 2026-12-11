"""Merge, filter, and read account history."""

from dataclasses import dataclass

from .models import Activity, HistoryQuery
from .sources import ActivitySource


def display_order(activity: Activity) -> tuple[int, str]:
    return (-activity.occurred_at, activity.id)


class HistoryBuilder:
    def __init__(self, sources: tuple[ActivitySource, ...]):
        self._sources = sources

    def build(self, query: HistoryQuery) -> tuple[Activity, ...]:
        selected: dict[str, Activity] = {}
        for source in self._sources:
            for activity in source.load(query.account_id):
                if activity.account_id != query.account_id:
                    continue
                if query.kinds and activity.kind not in query.kinds:
                    continue
                if activity.internal and not query.include_internal:
                    continue
                if query.since is not None and activity.occurred_at < query.since:
                    continue
                selected[activity.id] = activity
        return tuple(sorted(selected.values(), key=display_order))


@dataclass(frozen=True)
class HistoryPage:
    items: tuple[Activity, ...]
    has_more: bool


class HistoryReader:
    def read(self, entries: tuple[Activity, ...], before_time: int | None,
             limit: int, activity_id) -> HistoryPage:
        available = (entry for entry in entries
                     if before_time is None or (entry.occurred_at < before_time) or (entry.occurred_at == before_time and entry.id > activity_id))
        window: list[Activity] = []
        for entry in available:
            if len(window) == limit:
                return HistoryPage(tuple(window), True)
            window.append(entry)
        return HistoryPage(tuple(window), False)
