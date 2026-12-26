"""The local server behind the viewer. It only answers this Mac.

    uv run python -m server.app                            # opens the viewer in your browser
    uv run python -m server.app --project projects/other --port 8001 --no-browser
"""
import argparse
import hashlib
import json
import re
import socket
import threading
import webbrowser
from dataclasses import asdict, astuple, replace
from functools import lru_cache
from pathlib import Path
from typing import NotRequired, TypedDict

import uvicorn
from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from core import filament
from core.config import Config, Picture, changed, load, read, save
from core.lid import Lid, middle
from core.params import Puzzle
from export.filament import write_filament
from export.glb import numbered_picture, puzzle_glb
from export.jigsaw import matching_bases_glb, model_glb
from export.jigsaw_clearance import clearance_model, saved_model
from export.jigsaw_cura import DEFAULT_BED, cura_zip
from export.proof import NO_RIDGES, write_proof
from generate import batch, inputs
from server.experiments import experiment_routes

MOST_TILES = 400  # more than this and the picture has under 26 pixels a tile, and the viewer crawls
PAGE = Path(__file__).parent.parent / "web" / "dist"
PRESET_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,39}")
PROOF_NAME = re.compile(r"paper-proof-(test|mine|\d{1,18})\.pdf")
PRINT_NAME = re.compile(r"filament-(test|mine|\d{1,18})-\d")
PRINT_FILE = re.compile(r"(tiles-\d{1,3}|pins)\.3mf|print-notes\.txt|preview\.png|colour-\d-[0-9a-f]{6}\.png")
MINE = "mine"  # in place of a candidate's number: the owner's two pictures, combined without the generator


class Candidate(TypedDict):
    seed: int
    finished: bool
    score: dict[str, float] | None
    lid: bool
    ridged: bool
    ridges: str | None
    inked: bool
    changed: list[str]
    fits: bool
    run: int
    error: NotRequired[str]


class Run(TypedDict):
    first: int
    made: float
    config: dict[str, object] | None
    kind: str


def kind(picture: Picture | None) -> str:
    """The way a run's two pictures were made to share the tiles, to sort runs into kinds for looking through."""
    if picture is None:
        return "damaged"
    for name, used in (("vridges", picture.ridges == "v"), ("ridges", picture.ridged), ("inks", picture.inked), ("lid", picture.lidded),
                       ("inset", picture.insets), ("keep", picture.keeps)):
        if used:
            return name
    if picture.image_a or picture.image_b:
        return "redraw"
    return "deepfloyd" if "deepfloyd" in picture.model.lower() else "invented"


class History(TypedDict):
    candidates: list[Candidate]
    runs: list[Run]


def create_app(project, page=PAGE):
    project = Path(project)
    settings_file, candidates, presets = project / "config.json", project / "candidates", project / "presets"
    chosen_file = project / "chosen.json"
    app = FastAPI(title="Twist puzzle", docs_url=None, redoc_url=None, openapi_url=None)
    # Stops a website that points its own name at this Mac. Other sites are already stopped by the
    # browser, because every change here needs JSON or PUT and the server never grants cross-site access.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    package = Path(__file__).resolve().parents[1]
    workspace = package.parent
    research = (project / "research").resolve()
    try:
        relative = research.relative_to(package)
        documents = workspace / "private-markdown" / "twist-puzzle" / relative
    except ValueError:
        documents = research
    if not documents.is_dir():
        documents = research
    app.include_router(experiment_routes(research, documents))
    building, saving, starting = threading.Lock(), threading.Lock(), threading.Lock()

    def current():
        """The saved settings, and a fingerprint of the file that changes when anyone edits it."""
        try:
            return load(settings_file), hashlib.sha256(settings_file.read_bytes()).hexdigest()
        except FileNotFoundError:
            return Config(), "new"
        except ValueError as e:
            raise HTTPException(409, f"The settings file can't be read, so it has been left alone. "
                                     f"Fix {settings_file}, then reload. {e}") from None

    def wanted(body):
        try:
            return read(body.get("config"))
        except ValueError as e:
            raise HTTPException(422, str(e)) from None

    def problems(config):
        found = [{"message": message, "settings": names} for message, names in config.checks()]
        if config.puzzle.rows * config.puzzle.cols > MOST_TILES:
            found.insert(0, {"message": f"The app works with up to {MOST_TILES} tiles.", "settings": ["puzzle.rows", "puzzle.cols"]})
        return found

    def refuse(found):
        if found:
            raise HTTPException(422, " ".join(p["message"] for p in found))

    def history(config: Config) -> History:
        """Every candidate, whether these settings have made it outdated, and the runs they came from, newest first.

        Nothing writes runs down. The pictures of one have numbers in a row and the very same settings, which also
        holds for pictures made before the app showed runs."""
        out: list[Candidate] = []
        runs: list[Run] = []
        before = None
        folders = [f for f in candidates.iterdir() if re.fullmatch(r"\d{1,18}", f.name) and f.is_dir()] if candidates.is_dir() else []
        for folder in sorted(folders, key=lambda f: int(f.name)):
            seed = int(folder.name)
            files = [folder / name for name in ("a.png", "b.png", "config.json")]
            finished = all(f.exists() for f in files[:2])
            score = None
            try:
                found = json.loads((folder / "score.json").read_text(encoding="utf-8"))
                score = {name: float(found[name]) for name in ("a", "b", "worst")}
            except (OSError, ValueError, KeyError, TypeError):
                pass
            try:
                then = load(folder / "config.json")
                names = changed(then, config)
            except (ValueError, OSError):
                then, names = None, []
            made = min((f.stat().st_mtime for f in files if f.exists()), default=folder.stat().st_mtime)
            if then is None or before != (seed - 1, then):
                runs.append({"first": seed, "made": made, "config": asdict(then) if then is not None else None, "kind": kind(then.picture if then is not None else None)})
            runs[-1]["made"] = min(made, runs[-1]["made"])
            entry: Candidate = {
                "seed": seed, "finished": finished, "score": score,
                "lid": then is not None and then.picture.lidded,
                "ridged": then is not None and then.picture.ridged,
                "ridges": then.picture.ridges if then is not None else None,
                "inked": then is not None and then.picture.inked,
                "changed": names, "fits": then is not None and not {"puzzle.rows", "puzzle.cols"} & set(names),
                "run": runs[-1]["first"],
            }
            if then is None:
                entry["error"] = "Its settings can't be read."
            out.append(entry)
            before = seed, then
        return {"candidates": out, "runs": sorted(runs, key=lambda run: (run["made"], run["first"]), reverse=True)}

    def look(config):
        return history(config)["candidates"]

    @lru_cache(maxsize=2)
    def ready(config):  # the slow part, which the sheet and the lid share
        return inputs.fitted(config, project)

    @lru_cache(maxsize=8)
    def mix(config):
        return inputs.mixed(config, project, ready(config))

    @lru_cache(maxsize=8)
    def cover(config):
        return inputs.lid(config, ready(config)[0])

    def walls(config):
        return inputs.walls(config, ready(config)[0])

    def mine(config, make=mix):
        """The owner's two pictures combined, and how well they go together. Takes about a second the first time."""
        p = config.picture
        refuse([x for x in problems(config) if {"puzzle.rows", "puzzle.cols", "picture.size", "picture.image_a", "picture.image_b",
                                                "picture.evenness", "picture.contrast", "picture.balance", "picture.own",
                                                "picture.smaller", "picture.inset_size", "picture.centred", "picture.yellow", "picture.lid", "picture.apart"} & set(x["settings"])])
        try:  # only what matters to the result, so changing anything else uses the remembered one
            return make(Config(Puzzle(rows=config.puzzle.rows, cols=config.puzzle.cols), Picture(
                image_a=p.image_a, image_b=p.image_b, size=p.size, balance=p.balance, evenness=p.evenness, contrast=p.contrast,
                own=p.own, smaller=p.smaller, inset_size=p.inset_size, centred=p.centred, yellow=p.yellow, lid=p.lid, apart=p.apart)))
        except ValueError as e:
            raise HTTPException(409, str(e)) from None

    def sheet(seed, config):
        """The picture to put on the tiles."""
        return numbered_picture(config.puzzle) if seed is None else mine(config)[0] if seed == MINE else picture(seed, config)

    def lid_for(seed, config):
        """The lid that goes with a picture, or None. A candidate keeps the one it was made with."""
        if seed == MINE:
            return mine(config, cover) if config.picture.lidded else None
        if seed is None or not next(c for c in look(config) if c["seed"] == seed)["lid"]:
            return None
        folder, art = candidates / str(seed), {}
        try:
            then = load(folder / "config.json")
            for view in "ab":
                with Image.open(folder / f"lid-{view}.png") as file:
                    art[view] = file.convert("RGBA")
        except (OSError, SyntaxError, ValueError):
            raise HTTPException(409, f"The pictures for candidate {seed}'s lid are damaged or missing.") from None
        return Lid(middle(then.puzzle.rows, then.puzzle.cols, then.picture.inset_size), "a" if then.picture.smaller == "b" else "b", art)

    def ridges_for(seed, config):
        """The shape of the ridges a picture is for, "saw" or "v", or None if it is for flat tiles. A candidate keeps the
        shape it was made for."""
        if seed is None or seed == MINE:
            return config.picture.ridges if seed == MINE else None
        return next(c for c in look(config) if c["seed"] == seed)["ridges"]

    def walls_for(seed, config):
        """The picture on the faces of ridged tiles that view B shows, or None if a picture is for flat ones."""
        if not ridges_for(seed, config):
            return None
        return mine(config, walls) if seed == MINE else picture(seed, config, "b")

    def two_inks(seed, config):
        """Whether a picture is in two inks, for the blue lamp."""
        if seed is None or seed == MINE:
            return seed == MINE and config.picture.inked
        return next(c for c in look(config) if c["seed"] == seed)["inked"]

    reduced, reducing = {}, threading.Lock()  # the last few sheets in filament colours: each takes a second or two

    def need_flat(seed, config, lid, ridges):
        """Filament colours are only for flat tiles and V-ridges without a lid, so refuse any other picture with the reason."""
        tiles = "ridges" if ridges == "saw" else "lid" if lid else "inks" if two_inks(seed, config) else None
        if tiles:
            said = {"ridges": "is on saw-blade tiles", "lid": "has a lid", "inks": "is in two inks"}[tiles]
            raise HTTPException(422, (f"No. {seed} {said}. " if isinstance(seed, int) else "") + filament.FLAT_ONLY[tiles])

    def in_filament(seed, config, image, lid, ridges, walls=None):
        """A picture in filament colours (core/filament.py), or None while they are off. Only for flat tiles and V-ridges
        without a lid. On V-ridges it is both pictures, `image` and `walls`, as they would be printed (core.filament.OnRidges)."""
        f, p = config.filament, config.puzzle
        if not f.on:
            return None
        refuse([x for x in problems(config) if any(name.startswith("filament.") for name in x["settings"])])
        need_flat(seed, config, lid, ridges)
        pictures = [image] if ridges != "v" or walls is None else [image, walls]
        key = (*((hashlib.sha256(one.tobytes()).hexdigest(), one.size) for one in pictures), astuple(p),
               f.colours, f.filaments, f.narrowest, f.dot)
        done = reduced.get(key)  # kept in hand: another request may push it out of the cache
        if done is None:
            given = filament.read_colours(f.filaments)
            done = (filament.reduce_ridged(image, pictures[1], p, f.colours, given, f.narrowest, f.dot) if len(pictures) == 2
                    else filament.reduce(image, p, f.colours, given, f.narrowest, f.dot))
            with reducing:
                reduced[key] = done
                while len(reduced) > 4:
                    reduced.pop(next(iter(reduced)))
        return done

    def picture(seed, config, view="a"):
        entry = next((c for c in look(config) if c["seed"] == seed), None)
        if entry is None:
            raise HTTPException(404, f"There is no candidate {seed}.")
        if "error" in entry:
            raise HTTPException(409, f"Candidate {seed} can't be shown. {entry['error']}")
        if not entry["finished"]:
            raise HTTPException(409, f"Candidate {seed} isn't finished yet.")
        p = config.puzzle
        if not entry["fits"]:
            raise HTTPException(409, f"Candidate {seed} was made for a different grid than {p.rows} x {p.cols}.")
        try:
            with Image.open(candidates / str(seed) / f"{view}.png") as file:
                image = file.convert("RGB")
        except (OSError, SyntaxError, ValueError):
            raise HTTPException(409, f"Candidate {seed}'s picture is damaged.") from None
        if image.width * p.rows != image.height * p.cols:
            raise HTTPException(409, f"Candidate {seed}'s picture doesn't match its {p.rows} x {p.cols} grid.")
        return image

    def chosen(found):
        """The candidate picked with the Use button, or None."""
        try:
            kept = json.loads(chosen_file.read_text(encoding="utf-8"))["candidate"]
            return kept if any(c["seed"] == kept for c in found) else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def best(found):
        """The candidate to open with: the chosen one, or else the best that suits these settings."""
        ready = [c for c in found if c["finished"] and c["fits"]]
        ready.sort(key=lambda c: (not c["changed"], c["score"]["worst"] if c["score"] else float("-inf"), c["seed"]))
        kept = chosen(found)
        return ready[-1]["seed"] if kept is None and ready else kept

    def seed_from(body, mine_too=False):
        seed = body.get("candidate")
        if mine_too and seed == MINE:
            return seed
        if seed is not None and (not isinstance(seed, int) or isinstance(seed, bool)):
            raise HTTPException(422, "The candidate needs to be a whole number.")
        return seed

    def making():
        """How the latest batch is doing, or None, with a flag if it is using up the battery."""
        found = batch.progress(project)
        return found and found | {"battery": found["state"] in ("starting", "running") and batch.on_battery()}

    def describe():
        config, version = current()
        past = history(config)
        found = past["candidates"]
        names = sorted(f.stem for f in presets.glob("*.json") if PRESET_NAME.fullmatch(f.stem)) if presets.is_dir() else []
        return {"name": project.name, "config": asdict(config), "version": version, "defaults": asdict(Config()),
                "problems": problems(config), **past, "chosen": chosen(found), "show": best(found), "presets": names, "batch": making()}

    def preset_file(name):
        if not PRESET_NAME.fullmatch(name) or name != name.strip():
            raise HTTPException(422, "Use 1 to 40 letters, numbers, spaces, dashes or underscores for the name.")
        return presets / f"{name}.json"

    @app.get("/api/project")
    def get_project():
        return describe()

    @app.post("/api/check")
    def check(body: dict = Body()):
        config = wanted(body)
        return {"problems": problems(config), **history(config)}

    @app.post("/api/model")
    def model(body: dict = Body()):
        config, seed = wanted(body), seed_from(body, mine_too=True)
        refuse([p for p in problems(config) if any(name.startswith("puzzle.") for name in p["settings"])])
        image, lid, steep, ridges = sheet(seed, config), lid_for(seed, config), walls_for(seed, config), ridges_for(seed, config)
        colours = in_filament(seed, config, image, lid, ridges, steep)
        on_ridges = isinstance(colours, filament.OnRidges)
        with building:  # the solids are remembered and shared, so build one model at a time
            data = puzzle_glb(config.puzzle, colours.picture() if colours and not on_ridges else image, layers=body.get("layers") is True,
                              lid=lid, walls=steep, ridges=ridges or "saw", lamp=two_inks(seed, config),
                              filament=colours and colours.report(), printed=colours.picture() if on_ridges else None)
        return Response(data, media_type="model/gltf-binary")

    @app.get("/api/jigsaw/{seed}.glb")
    def jigsaw_model(seed: int, bases: bool = False, clearance: bool = False):
        if bases and clearance:
            raise HTTPException(422, "Choose either the original bases or the adjusted assembly.")
        folder = candidates / str(seed)
        try:
            config = load(folder / "config.json")
            pictures = () if bases else tuple((folder / f"{view}.png").read_bytes() for view in ("a", "b"))
        except FileNotFoundError:
            raise HTTPException(404, "This candidate needs two finished pictures.") from None
        except (OSError, ValueError) as error:
            raise HTTPException(409, f"Could not read candidate {seed}. {error}") from None
        try:
            with building:
                if clearance:
                    data = saved_model(project / "exports" / f"jigsaw-{seed}", config, seed, *pictures)
                    if data is None:
                        data, _ = clearance_model(config, seed, *pictures)
                else:
                    data = matching_bases_glb(config, seed) if bases else model_glb(config, seed, *pictures)
        except (OSError, ValueError) as error:
            raise HTTPException(422, str(error)) from None
        return Response(data, media_type="model/gltf-binary")

    @app.get("/api/jigsaw/{seed}/cura.zip")
    def jigsaw_print_plates(seed: int):
        try:
            config = load(candidates / str(seed) / "config.json")
            with building:
                data = cura_zip(config, seed, DEFAULT_BED)
        except FileNotFoundError:
            raise HTTPException(404, "The puzzle candidate could not be found.") from None
        except (OSError, ValueError) as error:
            raise HTTPException(422, str(error)) from None
        return Response(data, media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="jigsaw-{seed}-cura.zip"'})

    @app.put("/api/inputs")
    async def put_input(request: Request):
        """Keep a picture sent as the plain bytes of its file."""
        data = bytearray()
        async for part in request.stream():
            data += part
            if len(data) > inputs.BIGGEST:
                raise HTTPException(413, f"That file is too big. Use one under {inputs.BIGGEST // 2**20} MB.")
        try:
            project.mkdir(parents=True, exist_ok=True)
            return {"name": await run_in_threadpool(inputs.add, project, bytes(data))}
        except ValueError as e:
            raise HTTPException(422, str(e)) from None

    @app.get("/api/inputs/{name}")
    def get_input(name: str):
        if not inputs.NAME.fullmatch(name) or not (project / "inputs" / name).is_file():
            raise HTTPException(404, "There is no such picture.")
        return FileResponse(project / "inputs" / name, media_type="image/png")

    @app.post("/api/fit")
    def fit(body: dict = Body()):
        return {name: value and round(value, 3) for name, value in mine(wanted(body))[1].items()}

    @app.get("/api/batch")
    def get_batch():
        return {"batch": making()}

    @app.post("/api/batch")
    def post_batch(body: dict = Body()):
        """Start a batch with the saved settings, or carry on with the stopped one."""
        go_on = body.get("carry_on") is True
        config = current()[0]
        refuse([] if go_on else problems(config))
        with starting:
            try:
                if not go_on and not settings_file.exists():
                    project.mkdir(parents=True, exist_ok=True)
                    save(config, settings_file)
                batch.launch(project, None if go_on else config.making.batch)
            except (RuntimeError, OSError) as e:
                raise HTTPException(409, str(e)) from None
        return get_batch()

    @app.post("/api/batch/stop")
    def stop_batch(body: dict = Body()):
        return {"stopping": batch.stop(project)}

    @app.post("/api/proof")
    def proof(body: dict = Body()):
        config, seed = wanted(body), seed_from(body, mine_too=True)
        refuse([p for p in problems(config) if any(re.match(r"puzzle\.|making\.paper", name) for name in p["settings"])])
        name = f"paper-proof-{'test' if seed is None else seed}.pdf"
        image = sheet(seed, config)
        if ridges_for(seed, config):
            raise HTTPException(422, NO_RIDGES)
        colours = in_filament(seed, config, image, lid_for(seed, config), None)
        try:
            write_proof(config.puzzle, colours.picture() if colours else image, project / "exports" / name, config.making.paper)
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        return {"name": name, "folder": str((project / "exports").resolve())}

    @app.get("/api/proof/{name}")
    def get_proof(name: str):
        if not PROOF_NAME.fullmatch(name) or not (project / "exports" / name).is_file():
            raise HTTPException(404, "There is no such paper proof.")
        return FileResponse(project / "exports" / name, media_type="application/pdf",
                            headers={"cache-control": "no-cache", "content-disposition": f'inline; filename="{name}"'})

    @app.post("/api/print")
    def print_files(body: dict = Body()):
        """Print files in filament colours for the picture on show, in a folder of their own under exports: flat tiles,
        or V-ridges with both pictures."""
        config, seed = wanted(body), seed_from(body, mine_too=True)
        refuse([p for p in problems(config) if any(re.match(r"puzzle\.|filament\.", name) for name in p["settings"])])
        f = config.filament
        if not f.on:
            raise HTTPException(422, "Choose 2 to 8 filament colours first.")
        image, ridges = sheet(seed, config), ridges_for(seed, config)
        colours = in_filament(seed, config, image, lid_for(seed, config), ridges, walls_for(seed, config))
        name = f"filament-{'test' if seed is None else seed}-{f.colours}"
        title = "Twist puzzle, " + ("test picture" if seed is None else "your pictures" if seed == MINE else f"no. {seed}")
        try:
            files = write_filament(config.puzzle, colours, project / "exports" / name, f.depth, f.bed, f.narrowest, title)
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        return {"name": name, "folder": str((project / "exports" / name).resolve()), "files": [path.name for path in files]}

    @app.get("/api/filaments")
    def common_filaments():
        """Filament colours that most makers sell, for the page's list, and the two of the black and white setting."""
        return {"common": [{"name": name, "code": code} for name, code in filament.COMMON],
                "black_and_white": list(filament.BLACK_AND_WHITE)}

    @app.post("/api/filaments/best")
    def best_filaments(body: dict = Body()):
        """The `count` common filaments that show the picture on show best, or on V-ridges both pictures. Your own list is
        left out: these replace it."""
        count = body.get("count")
        if not isinstance(count, int) or isinstance(count, bool) or not filament.FEWEST <= count <= filament.MOST:
            raise HTTPException(422, f"Choose {filament.FEWEST} to {filament.MOST} filament colours.")
        config, seed = wanted(body), seed_from(body, mine_too=True)
        config = replace(config, filament=replace(config.filament, colours=count, filaments=""))
        refuse([p for p in problems(config) if any(re.match(r"puzzle\.|filament\.", name) for name in p["settings"])])
        image, ridges = sheet(seed, config), ridges_for(seed, config)
        need_flat(seed, config, lid_for(seed, config), ridges)
        try:
            found = filament.best_common(image, config.puzzle, count, config.filament.dot,
                                         walls=walls_for(seed, config) if ridges == "v" else None)
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        return {"filaments": [{"name": name, "code": code} for name, code in found]}

    @app.get("/api/print/{name}/{file}")
    def get_print(name: str, file: str):
        path = project / "exports" / name / file
        if not PRINT_NAME.fullmatch(name) or not PRINT_FILE.fullmatch(file) or not path.is_file():
            raise HTTPException(404, "There is no such print file.")
        kind = {".3mf": "model/3mf", ".txt": "text/plain; charset=utf-8", ".png": "image/png"}[path.suffix]
        how = "attachment" if path.suffix == ".3mf" else "inline"
        return FileResponse(path, media_type=kind, headers={"cache-control": "no-cache", "content-disposition": f'{how}; filename="{file}"'})

    @app.put("/api/config")
    def put_config(body: dict = Body()):
        config = wanted(body)
        refuse(problems(config))
        with saving:
            if current()[1] != body.get("version"):
                raise HTTPException(409, "config.json was changed outside the app, so nothing was saved. Reload to see the new settings.")
            project.mkdir(parents=True, exist_ok=True)
            save(config, settings_file)
            return describe()

    @app.put("/api/chosen")
    def put_chosen(body: dict = Body()):
        seed = seed_from(body)
        if seed is not None and not any(c["seed"] == seed for c in look(current()[0])):
            raise HTTPException(404, f"There is no candidate {seed}.")
        with saving:
            project.mkdir(parents=True, exist_ok=True)
            chosen_file.write_text(json.dumps({"candidate": seed}) + "\n", encoding="utf-8")
        return {"chosen": seed}

    @app.get("/api/presets/{name}")
    def get_preset(name: str):
        try:
            return {"config": asdict(load(preset_file(name)))}
        except FileNotFoundError:
            raise HTTPException(404, f"There is no preset called {name!r}.") from None
        except ValueError as e:
            raise HTTPException(409, f"That preset can't be read. {e}") from None

    @app.put("/api/presets/{name}")
    def put_preset(name: str, body: dict = Body()):
        path, config = preset_file(name), wanted(body)
        refuse(problems(config))
        with saving:
            if path.exists():
                raise HTTPException(409, f"There is already a preset called {name!r}. Pick another name.")
            presets.mkdir(parents=True, exist_ok=True)
            save(config, path)
        return {"presets": describe()["presets"]}

    @app.get("/api/candidates/{seed}/{view}.png")
    def candidate_picture(seed: int, view: str):
        path = candidates / str(seed) / f"{view}.png"
        if seed < 0 or view not in ("a", "b", "lid-a", "lid-b") or not path.is_file():
            raise HTTPException(404, "There is no such picture.")
        return FileResponse(path, media_type="image/png", headers={"cache-control": "no-cache"})

    if (Path(page) / "index.html").exists():
        app.mount("/", StaticFiles(directory=page, html=True))
    else:
        @app.get("/", response_class=HTMLResponse)
        def not_built():
            return "<p>The viewer hasn't been built yet. Run <code>npm install && npm run build</code> in the web folder, then start the server again.</p>"
    return app


def main(argv=None):
    ask = argparse.ArgumentParser(description="Open the twist puzzle viewer.")
    ask.add_argument("--project", default="projects/default", help="folder that holds config.json")
    ask.add_argument("--port", type=int, default=8000)
    ask.add_argument("--no-browser", action="store_true", help="don't open a browser window")
    args = ask.parse_args(argv)
    with socket.socket() as test:
        if test.connect_ex(("127.0.0.1", args.port)) == 0:
            raise SystemExit(f"Something is already using port {args.port}. Try --port {args.port + 1}.")
    address = f"http://127.0.0.1:{args.port}"
    print(f"Twist puzzle viewer: {address}  (Ctrl-C stops it)", flush=True)
    if not args.no_browser:
        threading.Timer(1, webbrowser.open, [address]).start()
    uvicorn.run(create_app(args.project), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
