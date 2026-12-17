import os
import subprocess
import sys
import time

import httpx
import pytest
from sqlalchemy.engine import make_url

from src.core.config import get_settings

settings = get_settings()

url = make_url(
    settings.database_url.get_secret_value()
).set(database="meeting_booking_test")

env = {
    **os.environ,
    "DATABASE_URL": url.render_as_string(hide_password=False),
    "CALENDAR_BASE_URL": "http://127.0.0.1:9000/",
    "BASE_URL": "http://127.0.0.1:8001/api/v1",
    "CALENDAR_STUB_URL": "http://127.0.0.1:9000",
}

os.environ.update({
    "BASE_URL": env["BASE_URL"],
    "CALENDAR_STUB_URL": env["CALENDAR_STUB_URL"],
})


class IsolatedEnvironment:
    def __init__(self):
        self.process = None

    def stop(self):
        if self.process is not None:
            self.process.terminate()

            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()

            self.process = None

    def pytest_runtest_setup(self, item):
        self.stop()

        subprocess.run(
            [
                "docker", "compose", "exec", "-T", "db",
                "psql", "-v", "ON_ERROR_STOP=1",
                "-U", "booking_user",
                "-d", "meeting_booking_test",
                "-c",
                "TRUNCATE utilization_reports, idempotency_keys, bookings, resources RESTART IDENTITY CASCADE;",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )

        httpx.post(
            "http://127.0.0.1:9000/control/mode",
            json={"mode": "ok"},
            timeout=5,
        ).raise_for_status()

        self.process = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn",
                "src.main:app",
                "--host", "127.0.0.1",
                "--port", "8001",
            ],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        for _ in range(100):
            if self.process.poll() is not None:
                raise RuntimeError("Test API exited")

            try:
                response = httpx.get(
                    env["BASE_URL"] + "/health",
                    timeout=0.5,
                )

                if response.status_code == 200:
                    return
            except httpx.HTTPError:
                pass

            time.sleep(0.1)

        raise RuntimeError("Test API did not start")


def main():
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

    plugin = IsolatedEnvironment()

    try:
        return pytest.main(
            [
                "tests/acceptance",
                "-q",
                "--tb=short",
                *sys.argv[1:],
            ],
            plugins=[plugin],
        )
    finally:
        plugin.stop()


if __name__ == "__main__":
    sys.exit(main())
