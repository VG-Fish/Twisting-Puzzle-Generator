"""Local and hosted entry point for the Twisting Squares release."""
import argparse
import asyncio
import base64
import logging
import os
import re
import secrets
import shutil
import socket
import sys
import time
import webbrowser
from contextlib import asynccontextmanager, suppress
from dataclasses import asdict, replace
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated
from zipfile import ZIP_DEFLATED, ZipFile

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from core import filament, project
from core.config import Filament, load
from core.printer import PROFILES, SAMPLE, PrintSettings
from export.glb import puzzle_glb
from export.jigsaw import matching_bases_glb, model_glb
from export.jigsaw_clearance import clearance_model
from export.release_print import palette, plates
from generate import inputs

PAGE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])) / "web" / "dist"
COOKIE = "twisting_workspace"
TTL = 24 * 60 * 60
MAX_WORKSPACES = 128
Coordinate = Annotated[float, Field(ge=0, le=1)]
Zoom = Annotated[float, Field(ge=1, le=3)]
UPLOAD_LIMIT = 12 * 2**20
LOG = logging.getLogger(__name__)


class Crop(BaseModel):
    source: str = Field(max_length=40)
    x: Coordinate = .5
    y: Coordinate = .5
    zoom: Zoom = 1


class Create(BaseModel):
    a: Crop
    b: Crop


def app_data() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Twisting Squares"
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "Twisting Squares"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "twisting-squares"


def create_app(root: Path, *, hosted: bool = False, page: Path = PAGE, quit_app=None, ttl: float = TTL) -> FastAPI:
    sessions: dict[str, tuple[float, int, TemporaryDirectory]] = {}
    work = asyncio.Semaphore(1)
    root.mkdir(parents=True, exist_ok=True)

    def expire() -> None:
        cutoff = time.monotonic() - ttl
        for token, (last, active, folder) in list(sessions.items()):
            if not active and last < cutoff:
                del sessions[token]
                folder.cleanup()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async def sweep():
            while True:
                await asyncio.sleep(min(60, ttl))
                expire()

        task = asyncio.create_task(sweep()) if hosted else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
            for _, _, folder in sessions.values():
                folder.cleanup()
            sessions.clear()

    app = FastAPI(title="Twisting Squares", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    if not hosted:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        issue = error.errors()[0]
        field = str(issue["loc"][-1]).replace("_", " ").capitalize() if issue["loc"] else "Request"
        return JSONResponse({"detail": f"{field}: {issue['msg']}"}, status_code=422)

    @app.middleware("http")
    async def workspace(request: Request, call_next):
        if not request.url.path.startswith("/api/"):
            return await call_next(request)
        if request.method not in ("GET", "HEAD") and (
            request.headers.get("sec-fetch-site") == "cross-site"
            or request.headers.get("content-type", "").split(";")[0] not in ("application/json", "application/octet-stream")
        ):
            return JSONResponse({"detail": "Open the application directly to make changes."}, status_code=403)
        if not hosted:
            request.state.project = root / "project"
            response = await call_next(request)
        else:
            expire()
            token = request.cookies.get(COOKIE, "")
            new = token not in sessions
            if new:
                if request.url.path != "/api/release":
                    return JSONResponse({"detail": "This session has expired. Reload to start again or reopen a project."}, status_code=404)
                if len(sessions) >= MAX_WORKSPACES:
                    return JSONResponse({"detail": "The Space is full. Try again later."}, status_code=503)
                token = secrets.token_urlsafe(32)
                sessions[token] = time.monotonic(), 0, TemporaryDirectory(prefix="session-", dir=root)
            _, active, folder = sessions[token]
            sessions[token] = time.monotonic(), active + 1, folder
            request.state.project = Path(folder.name)
            try:
                response = await call_next(request)
            finally:
                _, active, folder = sessions[token]
                sessions[token] = time.monotonic(), active - 1, folder
            response.headers.append("Set-Cookie", f"{COOKIE}={token}; Path=/; Max-Age={TTL}; Secure; HttpOnly; SameSite=None; Partitioned")
        response.headers["Cache-Control"] = "no-store, private"
        return response

    async def compute(operation, *args):
        # Bound geometry and upload decoding, and return a usable error when the worker is occupied.
        try:
            await asyncio.wait_for(work.acquire(), timeout=15)
        except TimeoutError:
            raise HTTPException(503, "The puzzle worker is busy. Wait a moment and try again.") from None
        try:
            return await run_in_threadpool(operation, *args)
        except (ValueError, OSError) as error:
            LOG.info("Puzzle operation failed: %s", type(error).__name__)
            raise HTTPException(422, str(error) if isinstance(error, ValueError) else "A project file could not be read or saved.") from None
        finally:
            work.release()

    async def body_bytes(request: Request, limit: int) -> bytes:
        data = bytearray()
        async for block in request.stream():
            if len(data) + len(block) > limit:
                raise HTTPException(413, f"Choose a file under {limit // 2**20} MB.")
            data.extend(block)
        return bytes(data)

    def revision(request: Request) -> Path:
        name = request.query_params.get("r")
        folder = request.state.project
        if name is not None:
            if re.fullmatch(r"[a-f0-9]{32}", name) and (folder / name).is_dir():
                return folder / name
            raise HTTPException(404, "This puzzle revision is unavailable. Reload or reopen a project.")
        path = project.current(folder)
        if path is None:
            raise HTTPException(404, "Create or reopen a puzzle first.")
        return path

    def info(path: Path):
        config = load(path / "config.json")
        seed = int((path / "seed").read_text(encoding="ascii"))
        return config, seed

    def pictures(path: Path) -> tuple[bytes, bytes]:
        return (path / "a.png").read_bytes(), (path / "b.png").read_bytes()

    def details(path: Path | None):
        if path is None:
            return None
        snapshot = project.print_snapshot(path)
        return {"revision": path.name, "seed": info(path)[1],
                "print": snapshot["settings"] if snapshot is not None else None}

    def image_response(data: bytes, media_type="model/gltf-binary"):
        return Response(data, media_type=media_type)

    def archive_response(data: bytes, filename: str):
        return Response(data, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{filename}"'})

    def publish_details(folder: Path, operation, *args):
        result = operation(folder, *args)
        if hosted:
            old = sorted((entry for entry in folder.iterdir() if entry.is_dir() and entry != result
                          and len(entry.name) == 32), key=lambda entry: entry.stat().st_mtime, reverse=True)
            for entry in old[3:]:
                shutil.rmtree(entry)
        return details(result)

    @app.get("/api/release")
    def status(request: Request):
        return {"hosted": hosted, "project": details(project.current(request.state.project)), "quit": quit_app is not None}

    @app.get("/api/catalog")
    def catalog():
        return {"printers": PROFILES, "swatches": [{"name": name, "color": color} for name, color in filament.COMMON],
                "sample": SAMPLE}

    @app.get("/api/example/{view}")
    def example(view: str):
        if view not in "ab" or len(view) != 1:
            raise HTTPException(404)
        return FileResponse(project.EXAMPLES / project.ART["ab".index(view)], media_type="image/jpeg")

    @app.put("/api/release/input")
    async def upload(request: Request):
        data = await body_bytes(request, UPLOAD_LIMIT)

        def add():
            folder = request.state.project
            if hosted and len(list((folder / "uploads" / "inputs").glob("*.png"))) >= 32:
                raise ValueError("This workspace has reached its upload limit. Reopen the app in a new browser session.")
            return {"name": inputs.add(folder / "uploads", data)}

        return await compute(add)

    @app.get("/api/release/input/{name}")
    def uploaded(request: Request, name: str):
        filename = request.state.project / "uploads" / "inputs" / name
        if not inputs.NAME.fullmatch(name) or not filename.is_file():
            raise HTTPException(404, "This picture is missing. Choose it again.")
        return image_response(filename.read_bytes(), "image/png")

    @app.post("/api/release/create")
    async def create(request: Request, body: Create):
        folder = request.state.project

        def make():
            data = []
            for name in (body.a.source, body.b.source):
                if name in ("example-a", "example-b"):
                    data.append((project.EXAMPLES / project.ART["ab".index(name[-1])]).read_bytes())
                elif inputs.NAME.fullmatch(name):
                    source = folder / "uploads" / "inputs" / name
                    if not source.is_file():
                        raise ValueError("A picture is missing. Choose it again.")
                    data.append(source.read_bytes())
                else:
                    raise ValueError("Choose a picture for both A and B.")
            crops = tuple((crop.x, crop.y, crop.zoom) for crop in (body.a, body.b))
            return publish_details(folder, project.create, tuple(data), crops)

        return await compute(make)

    @app.post("/api/release/open")
    async def open_project(request: Request):
        data = await body_bytes(request, project.LIMIT)
        return await compute(publish_details, request.state.project, project.reopen, data)

    @app.get("/api/release/project.zip")
    def download(request: Request):
        return archive_response(project.export_project(revision(request)), "twisting-squares.zip")

    @app.get("/api/project")
    def play_project(request: Request):
        path = revision(request)
        config, seed = info(path)
        return {"release": True, "revision": path.name, "chosen": seed, "candidates": [{"seed": seed, "finished": True, "ridges": "v", "run": seed}],
                "runs": [{"first": seed, "config": asdict(config)}]}

    @app.get("/api/candidates/{seed}/{view}.png")
    def picture(request: Request, seed: int, view: str):
        path = revision(request)
        if seed != info(path)[1] or view not in ("a", "b"):
            raise HTTPException(404)
        return image_response((path / f"{view}.png").read_bytes(), "image/png")

    @app.post("/api/model")
    async def preview(request: Request):
        path = revision(request)

        def make():
            config, _ = info(path)
            a, b = (Image.open(BytesIO(data)).convert("RGB") for data in pictures(path))
            return puzzle_glb(config.puzzle, a, walls=b, ridges="v")

        return image_response(await compute(make))

    @app.get("/api/jigsaw/{seed}.glb")
    async def jigsaw(request: Request, seed: int, bases: bool = False, clearance: bool = False):
        path = revision(request)

        def make():
            config, valid = info(path)
            if seed != valid:
                raise HTTPException(404)
            if bases:
                return matching_bases_glb(config, seed)
            a, b = pictures(path)
            config = replace(config, filament=Filament())
            if clearance:
                build = clearance_model.__wrapped__ if hosted else clearance_model
                return build(config, seed, a, b)[0]
            assemble = model_glb.__wrapped__ if hosted else model_glb
            return assemble(config, seed, a, b, full_color=True)

        return image_response(await compute(make))

    @app.post("/api/release/print/{action}")
    async def printing(request: Request, action: str, setup: PrintSettings):
        path = revision(request)

        def make():
            config, seed = info(path)
            a, b = (Image.open(BytesIO(data)).convert("RGB") for data in pictures(path))
            slots: list[str] | None = None
            if action == "preview":
                colors = palette(config, a, b, setup) if setup.inventory else None
                views, slots = [], []
                if colors:
                    slots = list(colors.slots)
                    for image in filament.as_seen(colors.reduced, config.puzzle, (480, 480)):
                        views.append("data:image/png;base64," + base64.b64encode(project.png(Image.fromarray(image))).decode("ascii"))
                response = JSONResponse({"views": views, "slots": slots, "errors": colors.reduced.view_errors if colors else []})
            elif action in ("fit", "multicolor"):
                if setup.sample and action == "multicolor":
                    raise ValueError("Add your real spools before exporting multiple filaments.")
                colors = palette(config, a, b, setup) if action == "multicolor" else None
                if colors:
                    slots = list(colors.slots)
                out = BytesIO()
                with ZipFile(out, "w", ZIP_DEFLATED) as archive:
                    for name, data in plates(config, seed, setup, colors).items():
                        archive.writestr(name, data)
                response = archive_response(out.getvalue(), f"twisting-squares-{action}.zip")
            else:
                raise HTTPException(404)
            project.save_print(path, setup, slots)
            return response

        return await compute(make)

    @app.post("/api/release/quit")
    def quit_release():
        if quit_app is None:
            raise HTTPException(404)
        quit_app()
        return {"stopping": True}

    @app.get("/")
    def home():
        filename = page / "create" / "index.html"
        return FileResponse(filename) if filename.is_file() else HTMLResponse("<p>Build the web assets before starting.</p>", status_code=503)

    if page.is_dir():
        app.mount("/", StaticFiles(directory=page, html=True))
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hosted", action="store_true")
    parser.add_argument("--port", type=int)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--data", type=Path)
    parser.add_argument("--open-prototype", type=Path)
    args = parser.parse_args()
    root = args.data or (Path("/tmp/twisting-squares") if args.hosted else app_data())
    if args.open_prototype:
        if args.hosted:
            parser.error("Prototype folders can be copied in the local application.")
        try:
            project.copy_prototype(root / "project", args.open_prototype)
        except (OSError, ValueError, KeyError) as error:
            parser.error(str(error))

    listener = socket.socket()
    if os.name != "nt":
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    host = "0.0.0.0" if args.hosted else "127.0.0.1"
    port = args.port if args.port is not None else 7860 if args.hosted else 0
    try:
        listener.bind((host, port))
        listener.listen()
    except OSError:
        listener.close()
        parser.error(f"Port {port} is unavailable. Use another --port.")
    address = f"http://127.0.0.1:{listener.getsockname()[1]}"
    log_config = uvicorn.config.LOGGING_CONFIG if sys.stdout is not None and sys.stderr is not None else None
    server = uvicorn.Server(uvicorn.Config(create_app(root, hosted=args.hosted,
                            quit_app=None if args.hosted else lambda: setattr(server, "should_exit", True)),
                            log_config=log_config, log_level="warning", access_log=False))
    if not args.hosted:
        async def run():
            task = asyncio.create_task(server.serve(sockets=[listener]))
            while not server.started and not task.done():
                await asyncio.sleep(.05)
            if server.started:
                print(address, flush=True)
                if not args.no_browser:
                    try:
                        await asyncio.to_thread(webbrowser.open, address)
                    except webbrowser.Error:
                        LOG.warning("Open %s in your browser.", address)
            await task

        asyncio.run(run())
    else:
        server.run(sockets=[listener])


if __name__ == "__main__":
    main()
