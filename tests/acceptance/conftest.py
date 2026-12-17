from tests.conftest import (
    MSK,
    assert_error_shape,
    idem,
    next_working_day,
    slot,
)

__all__ = [
    "MSK",
    "assert_error_shape",
    "idem",
    "next_working_day",
    "slot",
]


import os
import subprocess
import sys

import pytest


@pytest.fixture(scope="session")
def acceptance_environment():
    if os.environ.get("ACCEPTANCE_ISOLATED") != "1":
        yield None
        return

    from scripts.run_acceptance import IsolatedEnvironment, env
    from tests import conftest as shared

    shared.BASE_URL = env["BASE_URL"]
    shared.CALENDAR_STUB_URL = env["CALENDAR_STUB_URL"]

    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        env=env,
        check=True,
    )

    subprocess.run(
        [sys.executable, "-m", "src.db.seed"],
        env=env,
        check=True,
    )

    environment = IsolatedEnvironment()

    try:
        yield environment
    finally:
        environment.stop()


@pytest.fixture(autouse=True)
def isolated_acceptance_case(acceptance_environment, request):
    if acceptance_environment is not None:
        acceptance_environment.pytest_runtest_setup(request.node)

    yield
