import pytest
from tests.demo import make_demo_service


@pytest.fixture
def service(tmp_path):
    return make_demo_service(tmp_path)
