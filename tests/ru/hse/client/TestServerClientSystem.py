import os
import time
import pytest
from subprocess import PIPE, STDOUT, Popen, TimeoutExpired
from pathlib import Path
from uuid import uuid4

from ru.hse.client.Client import Client

LOCAL_SERVER_URL = "http://127.0.0.1:7000"
READY_MESSAGE = "Server is running on http://localhost:7000"


def _wait_for_server(process: Popen, log_path: Path, timeout_s: float) -> None:
    deadline = time.monotonic() + timeout_s
    with log_path.open(encoding="utf-8", errors="replace") as log:
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Java server exited with code {process.returncode}")
            if any(READY_MESSAGE in line for line in log):
                return
            time.sleep(0.1)
    raise RuntimeError(f"Java server was not ready within {timeout_s}s")


class TestServerClientSystem:
    @pytest.fixture(scope="module", autouse=True)
    def server_for_tests(self, tmp_path_factory):
        if os.getenv("SERVER_URL"):
            yield
            return

        project_root = Path(__file__).resolve().parents[4]
        server_dir = tmp_path_factory.mktemp("java-server")
        for jar in (project_root / "server").glob("*.jar"):
            (server_dir / jar.name).symlink_to(jar)

        log_path = server_dir / "server.log"
        with log_path.open("w", encoding="utf-8") as log:
            process = Popen(
                ["java", "-jar", "HomeTask04Java.jar"],
                cwd=server_dir,
                stdin=PIPE,
                stdout=log,
                stderr=STDOUT,
                text=True,
            )
            try:
                _wait_for_server(process, log_path, timeout_s=12)
                yield
            except RuntimeError as error:
                raise RuntimeError(
                    f"{error}\n{log_path.read_text(encoding='utf-8', errors='replace')}"
                ) from error
            finally:
                self._stop_server(process)

    @staticmethod
    def _stop_server(process):
        try:
            process.communicate("stop\n", timeout=5)
        except TimeoutExpired:
            process.terminate()
            try:
                process.communicate(timeout=3)
            except TimeoutExpired:
                process.kill()
                process.communicate()

    def setup_method(self):
        self.client = Client(os.getenv("SERVER_URL", LOCAL_SERVER_URL), None)

    def test_client_register_success(self):
        # arrange
        rand_value = uuid4().hex
        login = f"register_{rand_value}"

        # act
        account = self.client.register(login, "somePassword")

        # assert
        assert account is not None
        assert account.active_session is not None

        self.client.logout(account)

    def test_client_login_success(self):
        # arrange
        rand_value = uuid4().hex
        login = f"relogin_{rand_value}"
        account = self.client.register(login, "somePassword")
        self.client.logout(account)

        # act
        account = self.client.login(login, "somePassword")

        # assert
        assert account is not None
        assert account.active_session is not None

        self.client.logout(account)
