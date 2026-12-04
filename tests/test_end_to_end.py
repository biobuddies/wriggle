"""End-to-end test local worker serving."""

import json
from os import killpg
from pathlib import Path
from signal import SIGKILL, SIGTERM
from subprocess import STDOUT, Popen, TimeoutExpired
from tempfile import TemporaryFile
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import urlopen

from pytest import fail


def test_run_server_returns_select_one() -> None:
    port = 8791
    # Unlike an unread pipe, a file never fills and blocks the server
    with TemporaryFile('w+') as log:
        process = Popen(
            ['mise', 'run', 'run-server', '--port', str(port)],
            cwd=Path(__file__).resolve().parents[1],
            stderr=STDOUT,
            start_new_session=True,
            stdout=log,
        )
        try:
            deadline = monotonic() + 30
            url = f'http://127.0.0.1:{port}'
            while True:
                if process.poll() is not None:
                    log.seek(0)
                    fail(log.read() or 'run-server exited early')
                try:
                    with urlopen(url, timeout=1) as response:  # noqa: S310
                        assert response.headers['Content-Type'] == 'application/json'
                        assert json.load(response) == [[1]]
                        return
                except (TimeoutError, URLError):
                    if monotonic() >= deadline:
                        log.seek(0)
                        fail(log.read() or 'run-server did not start')
                    sleep(0.1)
        finally:
            # mise leaves wrangler and workerd behind unless their whole group is signaled
            killpg(process.pid, SIGTERM)
            try:
                process.wait(timeout=5)
            except TimeoutExpired:
                killpg(process.pid, SIGKILL)
                process.wait(timeout=5)
