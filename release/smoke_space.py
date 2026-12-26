"""Smoke-test a running hosted build, in the container or under Gradio, over loopback."""
import json
from concurrent.futures import ThreadPoolExecutor
from http.cookies import SimpleCookie
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ADDRESS = "http://127.0.0.1:7860"


def ask(path: str, cookie: str = "", body=None):
    headers = {"Cookie": cookie}
    if body is not None:
        if isinstance(body, bytes):
            headers["Content-Type"] = "application/octet-stream"
        else:
            headers["Content-Type"] = "application/json"
            body = json.dumps(body).encode()
    try:
        with urlopen(Request(ADDRESS + path, data=body, headers=headers), timeout=120) as response:
            return response.status, response.read(), response.headers
    except HTTPError as error:
        return error.code, error.read(), error.headers


def session() -> str:
    status, data, headers = ask("/api/release")
    assert status == 200 and json.loads(data) == {"hosted": True, "project": None, "quit": False}
    cookie = SimpleCookie(headers["Set-Cookie"].split("; Partitioned")[0])
    return "twisting_workspace=" + cookie["twisting_workspace"].value


def smoke() -> None:
    a, b = session(), session()
    assert a != b
    original = {"a": {"source": "example-a"}, "b": {"source": "example-b"}}
    swapped = {"a": original["b"], "b": original["a"]}
    with ThreadPoolExecutor(max_workers=2) as pool:
        one = pool.submit(ask, "/api/release/create", a, original)
        two = pool.submit(ask, "/api/release/create", b, swapped)
        ra, rb = one.result(), two.result()
    assert ra[0] == rb[0] == 200
    revision_a, revision_b = json.loads(ra[1])["revision"], json.loads(rb[1])["revision"]
    assert revision_a != revision_b
    assert ask(f"/api/candidates/1/a.png?r={revision_a}", a)[1] != ask(f"/api/candidates/1/a.png?r={revision_b}", b)[1]
    assert ask(f"/api/candidates/1/a.png?r={revision_a}", b)[0] == 404
    assert ask(f"/api/jigsaw/1.glb?r={revision_a}", b)[0] == 404
    assert ask(f"/api/release/project.zip?r={revision_a}", b)[0] == 404
    backup = ask(f"/api/release/project.zip?r={revision_a}", a)
    assert backup[0] == 200 and backup[1].startswith(b"PK")
    assert ask("/api/release/open", session(), backup[1])[0] == 200
    assert ask(f"/api/model?r={revision_a}", a, {})[1].startswith(b"glTF")
    print("Hosted creation, session isolation, project recovery and preview passed.")


if __name__ == "__main__":
    smoke()
