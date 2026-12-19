"""Make one candidate picture from a project's two prompts.

    uv run --group generate python -m generate.run                # a new candidate, random seed
    uv run --group generate python -m generate.run --seed 7       # a new candidate, chosen seed
    uv run --group generate python -m generate.run --resume 7     # carry on with a stopped one
    uv run --group generate python -m generate.run --estimate     # only time it
"""
import argparse
import math
import random
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import torch
from PIL import Image

from core import inks
from core.config import Config, load, save
from core.twist import twist as reference_twist
from generate import fit
from generate.distill import distill_loss
from generate.files import finished, write
from generate.image import Canvas, twist
from generate.inputs import fitted, lid
from generate.refine import match_loss, repaint_together, strength

LEARNING_RATE = 1e-3
PAINT_STEPS = 300  # to copy the given pictures onto the canvas before the rough-in


def pick_view(balance, rng):
    return "a" if torch.rand((), generator=rng).item() < balance else "b"


class Candidate:
    """The picture being made, and everything needed to stop and carry on exactly."""

    def __init__(self, config, seed, model, given=None):
        self.config, self.picture, self.puzzle = config, config.picture, config.puzzle
        if self.picture.keeps:  # one step does it all
            self.picture = replace(self.picture, rough_steps=0, rounds=1, clean_up="together")
        self.seed, self.model = seed, model
        px = self.picture.tile_px(self.puzzle)
        self.canvas = Canvas(self.puzzle.rows * px, self.puzzle.cols * px, seed).to(model.device)
        self.optimiser = torch.optim.Adam(self.canvas.parameters(), lr=LEARNING_RATE)
        self.rng = torch.Generator().manual_seed(seed)  # on the CPU, so it can be saved anywhere
        self.done = 0
        self.shared = None   # the picture itself, once it has been repainted together
        self.targets: dict[str, torch.Tensor] | None = None  # what each view is pulled towards, in the paper's clean-up
        self.prompts = {v: model.embed(self.picture.text(v)) for v in "ab"}
        self.avoid = model.embed(self.picture.avoid)
        self.given = {v: p.to(model.device) for v, p in (given or {}).items()}  # the owner's own pictures, fitted

    @property
    def round_steps(self):
        return 1 if self.picture.clean_up == "together" else self.picture.round_steps

    @property
    def total(self):
        return self.picture.rough_steps + self.picture.rounds * self.round_steps

    @property
    def round(self):
        """The clean-up round, counted from 0. Negative while roughing in."""
        return (self.done - self.picture.rough_steps) // self.round_steps

    @property
    def starts_round(self):
        return self.round >= 0 and (self.done - self.picture.rough_steps) % self.round_steps == 0

    def views(self):
        a = self.canvas() if self.shared is None else self.shared
        b = self.given["b"] if self.picture.ridged else twist(a, self.puzzle.rows, self.puzzle.cols)
        return {"a": a, "b": to_tensor(inks.under_lamp(to_array(b))).to(a.device) if self.picture.inked else b}

    def step(self):
        if self.picture.keeps:
            self.shared = self.join_given()
            self.done += 1
            return
        if self.done == 0 and self.given:
            self.start_from_given()
        if self.done < self.picture.rough_steps:
            self.learn(self.rough_loss())
        elif self.picture.clean_up == "together":
            self.shared = self.agree()
        else:
            if self.starts_round:
                self.repaint()
            self.learn(self.clean_loss())
        self.done += 1

    def join_given(self):
        """The two given pictures joined patch by patch, then each view lightly repainted on its own. Every
        patch is taken from its owner's repaint: averaging the two would smear the detail away. Saw-blade tiles and
        two inks have room for both, so there is nothing to join."""
        p, grid = self.picture, (self.puzzle.rows, self.puzzle.cols)
        if p.ridged:
            return self.given["a"]
        a, b = (to_array(self.given[v][:, :3]) for v in "ab")
        if p.inked:
            return to_tensor(inks.sheet(a, b, *grid, p.yellow)).to(self.model.device)
        if p.insets:
            owner, join = fit.owner_of(to_array(self.given[p.smaller][:, 3:]), *grid, p.smaller), fit.lay
        else:
            owner, join = fit.share_out(a, b, *grid, p.balance)[0], fit.join
        sheet = join(a, b, owner, *grid)
        if p.touch_up:
            views = {"a": sheet, "b": reference_twist(sheet, *grid)}
            steps = max(p.clean_steps, math.ceil(1.01 / p.touch_up))  # enough for at least one to be used
            a, b = (to_array(self.model.repaint(
                to_tensor(views[v]).to(self.model.device), self.prompts[v], self.avoid, p.touch_up, p.clean_guidance, steps,
                seed=self.seed * 1000 + (v == "b"))) for v in "ab")
            sheet = join(a, b, owner, *grid)
        return to_tensor(sheet).to(self.model.device)

    def mixed(self):
        """Both given pictures averaged into one sheet. With only one, the sheet is that one."""
        rows, cols, share = self.puzzle.rows, self.puzzle.cols, self.picture.balance
        sheets = {"a": self.given.get("a"), "b": twist(self.given["b"], rows, cols, back=True) if "b" in self.given else None}
        if sheets["a"] is None or sheets["b"] is None:
            return sheets["a"] if sheets["b"] is None else sheets["b"]
        return share * sheets["a"] + (1 - share) * sheets["b"]

    def start_from_given(self):
        sheet = self.mixed()
        assert sheet is not None  # only called when there is a given picture
        if not self.picture.rough_steps:
            self.shared = sheet
            return
        for _ in range(PAINT_STEPS):
            self.learn(torch.nn.functional.mse_loss(self.canvas(), sheet))
        self.optimiser = torch.optim.Adam(self.canvas.parameters(), lr=LEARNING_RATE)

    def learn(self, loss):
        self.optimiser.zero_grad(set_to_none=True)
        loss.backward()
        self.optimiser.step()

    def rough_loss(self):
        view = pick_view(self.picture.balance, self.rng)
        t = int(torch.randint(20, 980, (), generator=self.rng))
        pixels = self.views()[view]
        noise = torch.randn(1, 4, *(n // 8 for n in pixels.shape[2:]), generator=self.rng)
        return distill_loss(self.model, pixels, self.prompts[view], self.avoid, t, noise.to(self.model.device),
                            self.picture.guidance, self.picture.keep_noise)

    def agree(self):
        with torch.no_grad():
            now = self.views()["a"]
        p = self.picture
        return repaint_together(
            self.model, now, self.puzzle.rows, self.puzzle.cols, self.prompts, self.avoid, p.balance,
            strength(p, self.round), p.clean_guidance, p.clean_steps, seed=self.seed * 1000 + self.round)

    def repaint(self):
        with torch.no_grad():
            views = self.views()
        self.targets = {v: self.model.repaint(
            views[v], self.prompts[v], self.avoid, strength(self.picture, self.round), self.picture.clean_guidance,
            self.picture.clean_steps, seed=self.seed * 1000 + 2 * self.round + (v == "b")) for v in "ab"}

    def clean_loss(self):
        targets = self.targets
        assert targets is not None  # each clean-up round starts by repainting the targets
        views, share = self.views(), {"a": self.picture.balance, "b": 1 - self.picture.balance}
        return sum(2 * share[v] * match_loss(views[v], targets[v]) for v in "ab")

    def final(self):
        """Both finished views. Averaging two given pictures costs contrast, so that is brought back first.
        Joining them doesn't, so then the colours are left alone."""
        with torch.no_grad():
            views = self.views()
            a = np.asarray(to_image(views["a"]))
        if self.picture.ridged or self.picture.inked:
            return Image.fromarray(a), to_image(views["b"])
        if self.given and not self.picture.keeps:
            a = np.asarray(fit.to_image(fit.lift(a.astype(np.float32) / 255, self.picture.contrast)))
        return Image.fromarray(a), Image.fromarray(reference_twist(a, self.puzzle.rows, self.puzzle.cols))

    def state(self):
        return {"done": self.done, "canvas": self.canvas.state_dict(), "optimiser": self.optimiser.state_dict(),
                "rng": self.rng.get_state(), "shared": self.shared, "targets": self.targets}

    def restore(self, state):
        self.done = state["done"]
        self.canvas.load_state_dict(state["canvas"])
        self.optimiser.load_state_dict(state["optimiser"])
        self.rng.set_state(state["rng"])
        self.shared = None if state["shared"] is None else state["shared"].to(self.model.device)
        self.targets = state["targets"] and {v: t.to(self.model.device) for v, t in state["targets"].items()}


def to_tensor(array):
    return torch.from_numpy(np.ascontiguousarray(array, np.float32)).permute(2, 0, 1)[None]


def to_array(pixels):
    return pixels[0].detach().float().cpu().clamp(0, 1).permute(1, 2, 0).numpy()


def to_image(pixels):
    array = (pixels[0].detach().float().cpu().clamp(0, 1) * 255).round().byte().permute(1, 2, 0).numpy()
    return Image.fromarray(array)


def side_by_side(pictures):
    pictures = [to_image(p) for p in pictures]
    sheet = Image.new("RGB", (sum(p.width for p in pictures) + 16 * (len(pictures) - 1), pictures[0].height), "white")
    x = 0
    for p in pictures:
        sheet.paste(p, (x, 0))
        x += p.width + 16
    return sheet


def start(config, seed, root):
    """A new candidate folder holding the exact settings, and the owner's pictures as fitted for it, with the
    pictures for the lid if it has one.

    The seed also picks which of the four best ways to fit the pictures is used, so a batch tries them all."""
    root = Path(root)
    folder = root / str(seed)
    if folder.exists():
        raise FileExistsError(f"Candidate {seed} already exists. Carry on with --resume {seed}, or pick another seed.")
    given, _ = fitted(config, root.parent, choice=seed % 4)
    folder.mkdir(parents=True)
    for view, picture in given.items():
        picture.save(folder / f"given-{view}.png")
    cover = lid(config, given)
    for view, picture in (cover.art if cover else {}).items():
        picture.save(folder / f"lid-{view}.png")
    save(config, folder / "config.json")
    return folder


def given_pictures(folder):
    """The fitted pictures kept with a candidate, ready for the generator."""
    found = {}
    for view in "ab":
        if (Path(folder) / f"given-{view}.png").exists():
            with Image.open(Path(folder) / f"given-{view}.png") as file:
                parts = [fit.pixels(file)] + ([fit.solid(file)] if file.mode == "RGBA" else [])
                found[view] = to_tensor(np.concatenate(parts, 2))
    return found


def minutes(seconds):
    return f"{seconds / 60:.0f} min" if seconds >= 90 else f"{seconds:.0f} s"


def work(folder, model, save_every=50, log=print, stop_at=None, progress=lambda done, total: None):
    """Run a candidate to the end, carrying on from its last save. Returns its folder."""
    folder = Path(folder)
    c = Candidate(load(folder / "config.json"), int(folder.name), model, given_pictures(folder))
    if (folder / "state.pt").exists():
        c.restore(torch.load(folder / "state.pt", map_location="cpu", weights_only=True))
        log(f"Carrying on from step {c.done} of {c.total}.")
    last = time.perf_counter()
    while c.done < c.total:
        if c.done == stop_at:
            raise KeyboardInterrupt
        new_round = c.starts_round and c.round + 1
        c.step()
        if new_round:
            painted = c.targets or c.views()
            write(folder / f"round-{new_round}.png", lambda f, painted=painted: side_by_side(painted.values()).save(f))
        if c.done % save_every == 0 or c.done in (c.total, c.picture.rough_steps) or c.shared is not None:
            with torch.no_grad():
                views = c.views()
            write(folder / "preview.png", lambda f, views=views: side_by_side(views.values()).save(f))
            if c.done == c.picture.rough_steps:
                write(folder / "rough.png", lambda f, views=views: side_by_side(views.values()).save(f))
            if c.picture.paints:  # otherwise it is quicker to start again
                write(folder / "state.pt", lambda f: torch.save(c.state(), f))
            now = time.perf_counter()
            stage = "rough-in" if c.done <= c.picture.rough_steps else "clean-up"
            log(f"{stage} {c.done}/{c.total}  ({now - last:.0f} s since the last save)")
            progress(c.done, c.total)
            last = now
    a, b = c.final()
    write(folder / "a.png", lambda f: a.save(f))
    write(folder / "b.png", lambda f: b.save(f))
    return folder


def estimate(config, model, steps=20):
    """Seconds one candidate will take, from timing a few steps of each stage."""
    c, p = Candidate(config, 0, model), config.picture
    sync = torch.mps.synchronize if model.device == "mps" else lambda: None

    def timed(job, times):
        job()  # the first one is slow: the GPU code is still being built
        sync()
        start = time.perf_counter()
        for _ in range(times):
            job()
        sync()
        return (time.perf_counter() - start) / times

    if not p.paints:
        return {"rough-in": 0, "clean-up": 0}
    if p.keeps:
        c.given = {v: torch.cat([pixels.detach(), pixels.detach()[:, :1]], 1) for v, pixels in c.views().items()}
        return {"rough-in": 0, "clean-up": timed(c.join_given, 1)}
    rough = timed(lambda: c.learn(c.rough_loss()), steps) if p.rough_steps else 0
    if rough and (p.image_a or p.image_b):  # the given pictures are copied onto the canvas first
        rough += timed(lambda: c.learn(c.canvas().square().mean()), steps) * PAINT_STEPS / p.rough_steps
    if not p.rounds:
        return {"rough-in": rough * p.rough_steps, "clean-up": 0}
    c.done = p.rough_steps + (p.rounds // 2) * c.round_steps  # a middle round has about the average strength
    if p.clean_up == "together":
        c.picture = replace(p, rounds=1, strength_start=1.0, strength_own=1.0, clean_steps=2)
        c.done = p.rough_steps
        clean = timed(c.agree, 1) / 2 * sum(round(strength(p, n) * p.clean_steps) for n in range(p.rounds))
    else:
        clean = timed(c.repaint, 1) * p.rounds
        clean += timed(lambda: c.learn(c.clean_loss()), steps) * p.rounds * p.round_steps
    return {"rough-in": rough * p.rough_steps, "clean-up": clean}


def main(argv=None):
    ask = argparse.ArgumentParser(description="Make one candidate picture.")
    ask.add_argument("--project", default="projects/default", help="folder that holds config.json")
    which = ask.add_mutually_exclusive_group()
    which.add_argument("--seed", type=int, help="number that decides the picture; random if left out")
    which.add_argument("--resume", metavar="SEED", type=int, help="carry on with a stopped candidate")
    which.add_argument("--estimate", action="store_true", help="time a few steps, then stop")
    args = ask.parse_args(argv)

    project, config, folder = Path(args.project), None, None
    candidates = project / "candidates"
    if args.resume is not None:
        folder = candidates / str(args.resume)
        if not (folder / "config.json").exists():
            raise SystemExit(f"There is no candidate {args.resume} in {candidates}.")
        if finished(folder):
            raise SystemExit(f"Candidate {args.resume} is already finished: {folder}")
        config = load(folder / "config.json")
    else:
        if not (project / "config.json").exists():
            project.mkdir(parents=True, exist_ok=True)
            save(Config(), project / "config.json")
        try:
            config = load(project / "config.json")
        except ValueError as e:
            raise SystemExit(str(e)) from None
        if config.problems():
            raise SystemExit("These settings can't be used:\n- " + "\n- ".join(config.problems()))
        if not args.estimate:
            try:
                folder = start(config, random.randrange(10**6) if args.seed is None else args.seed, candidates)
            except (FileExistsError, ValueError) as e:
                raise SystemExit(str(e)) from None

    from generate.model import painter  # slow to import, so only once everything else is fine
    model = painter(config.picture)
    if args.resume is None:
        parts = estimate(config, model)
        print(f"One candidate takes about {minutes(sum(parts.values()))}: "
              + ", ".join(f"{name} {minutes(s)}" for name, s in parts.items()) + ".", flush=True)
        model.tidy()
    if folder is None:  # --estimate: only timing it
        return
    print(f"Candidate {folder.name}. Stop with Ctrl-C; carry on with --resume {folder.name}.", flush=True)
    try:
        work(folder, model, log=lambda line: print(line, flush=True))
    except KeyboardInterrupt:
        raise SystemExit(f"\nStopped. Carry on with --resume {folder.name}.") from None
    print(folder / "a.png", folder / "b.png", sep="\n")


if __name__ == "__main__":
    main()
