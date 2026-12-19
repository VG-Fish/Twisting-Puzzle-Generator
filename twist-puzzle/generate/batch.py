"""Make several candidates one after another, scoring each, for example overnight.

    uv run --group generate python -m generate.batch --count 8    # a new batch
    uv run --group generate python -m generate.batch              # carry on with a stopped one

Stopping at any moment loses at most the last few minutes. Every candidate keeps the settings the
batch started with, even if the project's settings change while it runs.
"""
import argparse
import fcntl
import json
import os
import random
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from core.config import load
from generate.files import finished, write


@contextmanager
def only_one(project):
    """Holds the project's lock. It is let go however this process ends, even if it is killed."""
    with open(Path(project) / ".batch.lock", "a") as file:
        for wait in (0.02, 0.05, 0.1, 0.2, 0.4, None):
            try:
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if wait is None or running(project):
                    raise RuntimeError("A batch is already running in this project.") from None
                time.sleep(wait)  # it was only someone asking whether a batch is running
        file.truncate(0)
        file.write(str(os.getpid()))
        file.flush()
        try:
            yield
        finally:
            file.truncate(0)


def running(project):
    """The process number of the batch at work in this project, or None."""
    try:
        with open(Path(project) / ".batch.lock") as file:
            try:
                fcntl.flock(file, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                return int(file.read() or 0) or None
    except (FileNotFoundError, ValueError):
        pass
    return None


def stop(project):
    """Ask the batch to stop. It can be carried on later. False if there is none to stop."""
    pid = running(project)
    if pid:
        os.kill(pid, signal.SIGINT)
    return bool(pid)


EMPTY = {"seeds": [], "state": "starting", "now": None, "part": 0, "left": None, "failed": {}}


def latest(project):
    """What the latest batch wrote down, or None if there has never been one."""
    try:
        found = json.loads((Path(project) / "batch.json").read_text(encoding="utf-8"))
        return EMPTY | found | {"state": str(found["state"]), "seeds": [int(seed) for seed in found["seeds"]]}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def progress(project):
    """What the latest batch is doing now, or None if there has never been one."""
    busy, found = running(project), latest(project)
    if busy and (not found or found["state"] not in ("starting", "running")):
        found = dict(EMPTY)  # a new batch is picking its seeds, and the file is still about the last one
    if not found:
        return None
    if found["state"] in ("starting", "running") and not busy:
        found["state"] = "stopped"  # it was killed before it could say so
    return found | {"finished": len(done(project, found["seeds"]))}


def done(project, seeds):
    """The ones that are both painted and scored."""
    folders = {seed: Path(project) / "candidates" / str(seed) for seed in seeds}
    return [seed for seed, folder in folders.items() if finished(folder) and (folder / "score.json").exists()]


def on_battery():
    """Whether this Mac is running on its battery. A batch of eight can use more than a full one."""
    try:
        return "'Battery Power'" in subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=5, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return False


def tell(project, seeds, state, **more):
    """Write down how the batch is doing, for the app."""
    found = EMPTY | {"seeds": seeds, "state": state} | more
    write(Path(project) / "batch.json", lambda f: f.write_text(json.dumps(found) + "\n"))


def plan(project, count):
    """Pick the seeds and give every candidate its folder and settings. Returns the seeds."""
    from generate.run import start
    project = Path(project)
    config = load(project / "config.json")
    problems = replace(config, making=replace(config.making, batch=count)).problems()
    if problems:
        raise ValueError("These settings can't be used:\n- " + "\n- ".join(problems))
    candidates = project / "candidates"
    while True:  # in a row, starting from a multiple of 4: see generate.run.start
        first = 4 * random.randrange(10, 250_000)
        seeds = list(range(first, first + count))
        if not any((candidates / str(seed)).exists() for seed in seeds):
            break
    for seed in seeds:
        start(config, seed, candidates)
    return seeds


def run_batch(project, seeds, model, judge, log=print, estimate=None):
    """Finish every candidate that isn't finished. One that fails is noted, and the rest go on."""
    from generate import run
    from generate.score import score
    project, failed = Path(project), {}
    each, spent = estimate, []

    def say(state, seed=None, part=0.0):
        waiting = sum(not finished(project / "candidates" / str(s)) and str(s) not in failed for s in seeds)
        pace = sum(spent) / len(spent) if spent else each
        left = None if pace is None else max(0, waiting - part) * pace
        tell(project, seeds, state, now=seed, part=round(part, 3), left=left and round(left), failed=failed)

    say("running")
    try:
        for n, seed in enumerate(seeds):
            folder = project / "candidates" / str(seed)
            if not finished(folder):
                fresh, start = not (folder / "state.pt").exists(), time.perf_counter()
                say("running", seed)
                log(f"Picture {n + 1} of {len(seeds)}: no. {seed}")
                try:
                    run.work(folder, model, log=log, progress=lambda done, total, seed=seed: say("running", seed, done / total))
                except Exception as e:  # one bad picture shouldn't cost the rest of the night
                    failed[str(seed)] = f"{type(e).__name__}: {e}"[:300]
                    log(f"No. {seed} failed. {failed[str(seed)]}")
                    model.tidy()
                    continue
                model.tidy()
                if fresh:
                    spent.append(time.perf_counter() - start)
            if judge and not (folder / "score.json").exists():
                log(f"No. {seed} scores {score(folder, judge)}")
    except KeyboardInterrupt:
        say("stopped")
        raise
    say("done")
    return failed


def make(project, seeds, log):
    """Load the models, say how long it will take, and run the batch."""
    from generate import model, run, score
    config = load(project / "candidates" / str(seeds[0]) / "config.json")
    painter = model.painter(config.picture)
    each = sum(run.estimate(config, painter).values())
    painter.tidy()
    todo = len(seeds) - len(done(project, seeds))
    log(f"{todo} pictures at about {run.minutes(each)} each: {run.minutes(each * todo)} in all.")
    return run_batch(project, seeds, painter, score.Judge(device="cpu"), log, each)


def launch(project, count=None):
    """Start a batch as its own program, which goes on even if the app is closed. With no count, carry on
    with the stopped one. Returns once it is under way. Raises RuntimeError if it can't start."""
    project = Path(project)
    if running(project):
        raise RuntimeError("A batch is already running in this project.")
    command = [sys.executable, "-m", "generate.batch", "--project", str(project.resolve())]
    with open(project / "batch.log", "w") as log:
        made = subprocess.Popen(command + (["--count", str(count)] if count else []), stdout=log, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, cwd=Path(__file__).parent.parent, start_new_session=True)
    for _ in range(600):
        if made.poll() is not None:
            break
        if running(project) == made.pid and (progress(project) or EMPTY)["seeds"]:  # progress is None if it ended in the meantime
            return
        time.sleep(0.05)
    else:
        return  # slow to start, but alive
    said = (project / "batch.log").read_text(encoding="utf-8", errors="replace").strip()
    if made.returncode:
        raise RuntimeError(("No module named 'torch'" in said and "The image model's packages aren't installed. Run: uv sync --group generate")
                           or said[-400:] or "The batch stopped as soon as it started.")


def main(argv=None):
    ask = argparse.ArgumentParser(description="Make several candidates, one after another.")
    ask.add_argument("--project", default="projects/default", help="folder that holds config.json")
    ask.add_argument("--count", type=int, help="start a new batch with this many pictures")
    args = ask.parse_args(argv)
    project = Path(args.project)
    signal.signal(signal.SIGTERM, lambda *_: signal.raise_signal(signal.SIGINT))

    def say(line):
        print(line, flush=True)

    try:
        with only_one(project):
            if args.count is None:
                before = latest(project)
                if not before or len(done(project, before["seeds"])) == len(before["seeds"]):
                    raise ValueError("There is no stopped batch to carry on with. Add --count 8 to start one.")
                seeds = before["seeds"]
            else:
                seeds = plan(project, args.count)
            # Said before the slow loading starts, so the app can show it straight away.
            tell(project, seeds, "starting")
            if sys.platform == "darwin":  # keep the Mac awake until this process ends, unless the lid is closed
                subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
            try:
                failed = make(project, seeds, say)
            except Exception as e:
                tell(project, seeds, "stopped", error=f"{type(e).__name__}: {e}"[:300])
                raise
            say(f"Finished {len(seeds) - len(failed)} of {len(seeds)}.")
    except (ValueError, RuntimeError, OSError) as e:
        raise SystemExit(str(e)) from None
    except KeyboardInterrupt:
        raise SystemExit("\nStopped. Run the same command without --count to carry on.") from None


if __name__ == "__main__":
    main()
