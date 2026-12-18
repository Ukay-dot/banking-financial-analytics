"""Shared fixtures.

Database tests need the SQL Server container from docker-compose.yml. Without it
they are skipped locally; in CI (REQUIRE_DATABASE=1) they fail instead, so a
broken database can never be reported as a green build.
"""

from __future__ import annotations

import os
import shutil

import pytest

from bankfin.db import REPO_ROOT, SERVER_DATA_ROOT, connect
from bankfin.deploy import deploy

FIXTURES = REPO_ROOT / "tests" / "fixtures"
TEST_RUNS = REPO_ROOT / "data" / "test_runs"


def _database_available() -> bool:
    try:
        connect("master").close()
        return True
    except Exception:
        return False


@pytest.fixture(scope="session")
def database_required():
    if not _database_available():
        if os.environ.get("REQUIRE_DATABASE") == "1":
            pytest.fail("SQL Server is not reachable and REQUIRE_DATABASE=1")
        pytest.skip("SQL Server is not reachable; start it with `docker compose up -d`")


@pytest.fixture(scope="module")
def full_database(database_required):
    """The database loaded with the full synthetic dataset in data/."""
    deploy(recreate=True)
    conn = connect()
    yield conn
    conn.close()


@pytest.fixture(scope="module")
def mini_database(database_required):
    """The database loaded with the small hand-made dataset in tests/fixtures/mini."""
    target = TEST_RUNS / "mini"
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(FIXTURES / "mini", target)
    deploy(recreate=True, data_path=f"{SERVER_DATA_ROOT}/test_runs/mini")
    conn = connect()
    yield conn
    conn.close()
    shutil.rmtree(TEST_RUNS, ignore_errors=True)
