"""Exercise the frozen application without relying on its source environment."""
import json
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import Request, urlopen


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def ask(port: int, path: str, body: dict | bytes | None = None) -> bytes:
    binary = isinstance(body, bytes)
    request = Request(
        f"http://127.0.0.1:{port}{path}",
        data=body if binary or body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/octet-stream" if binary else "application/json"},
    )
    with urlopen(request, timeout=180) as response:
        return response.read()


@contextmanager
def launch(executable: Path, data: str, port: int):
    command = [str(executable.resolve()), "--no-browser", "--port", str(port), "--data", data]
    process = subprocess.Popen(command, cwd=data)
    try:
        for _ in range(150):
            try:
                ask(port, "/api/release")
                break
            except URLError:
                if process.poll() is not None:
                    raise RuntimeError("The frozen application exited during startup.") from None
                time.sleep(.2)
        else:
            raise RuntimeError("The frozen application did not start.")
        yield command
        ask(port, "/api/release/quit", {})
        assert process.wait(timeout=15) == 0
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


def smoke(executable: Path) -> None:
    port = free_port()
    with TemporaryDirectory() as data:
        with launch(executable, data, port) as command:
            assert not json.loads(ask(port, "/api/release"))["project"]
            clash = subprocess.run(command, cwd=data, capture_output=True, timeout=30, check=False)
            assert clash.returncode != 0
            assert b"Try an example" in ask(port, "/")
            project = json.loads(ask(port, "/api/release/create", {"a": {"source": "example-a"}, "b": {"source": "example-b"}}))
            assert project["revision"]
            assert ask(port, "/api/model", {}).startswith(b"glTF")
            assert ask(port, "/api/jigsaw/1.glb").startswith(b"glTF")
            assert ask(port, "/api/release/print/fit", {"confirmed": True}).startswith(b"PK")
            picture = ask(port, "/api/candidates/1/a.png")
            backup = ask(port, "/api/release/project.zip")
            assert backup.startswith(b"PK")

        if sys.platform == "win32":
            port = free_port()
        with launch(executable, data, port):
            assert json.loads(ask(port, "/api/release"))["project"]["revision"] == project["revision"]
            restored = json.loads(ask(port, "/api/release/open", backup))
            assert restored["revision"] != project["revision"]
            assert ask(port, "/api/candidates/1/a.png") == picture
    print("Native startup, port conflict, preview, fit export, restart and archive recovery passed.")


if __name__ == "__main__":
    smoke(Path(sys.argv[1]))
