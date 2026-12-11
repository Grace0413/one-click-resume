import pytest

from atlas_search.bootstrap import demo_application
from atlas_search.clock import ManualClock


@pytest.fixture
def app():
    return demo_application()


@pytest.fixture
def clock():
    return ManualClock(100)
