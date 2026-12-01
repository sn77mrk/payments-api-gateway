import os
os.environ["PAYMENTS_AUTOSTART"] = "0"
import pytest
from fastapi.testclient import TestClient
from app.main import create_app

GOOD_A = "PL61109010140000071219812874"
GOOD_B = "DE89370400440532013000"


@pytest.fixture()
def client():
    return TestClient(create_app("sqlite:///:memory:"))
