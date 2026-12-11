import pytest
from catalog_service.bootstrap import demo_application
from catalog_service.clock import ManualClock


@pytest.fixture
def app():
    return demo_application()


@pytest.fixture
def clock():
    return ManualClock(100)
