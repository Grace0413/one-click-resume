import pytest
from activity_service.bootstrap import demo_application
from activity_service.sessions import ManualClock


@pytest.fixture
def app():
    return demo_application()


@pytest.fixture
def clock():
    return ManualClock(100)
