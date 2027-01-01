from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from axersa.api import create_app
from axersa.config import Settings


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        host="127.0.0.1",
        port=8765,
        ledger_path=tmp_path / "ledger.sqlite3",
        demo_enabled=True,
        webhook_secret=None,
    )


@pytest.fixture
def app(settings: Settings):
    return create_app(settings)


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client
