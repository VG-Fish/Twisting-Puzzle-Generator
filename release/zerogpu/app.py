"""Serve the hosted application from a Gradio Space on ZeroGPU hardware.

Free Hugging Face accounts can only run Python on ZeroGPU, and ZeroGPU only runs Gradio.
The puzzle uses the CPU alone, so Gradio starts the server and the puzzle answers every request.
"""
import json
from pathlib import Path

import spaces  # Hugging Face requires this import before the numerical libraries.
from gradio import Server
from manifold3d import CrossSection

from core import jigsaw
from core.params import Puzzle
from export import jigsaw_clearance
from server.release import create_app


@spaces.GPU(duration=1)
def unused():
    """ZeroGPU requires one GPU function. Nothing calls it, so visitors spend no quota."""


def use_certified(path: Path) -> None:
    """Reuse the outlines certified by certify.py. Any other puzzle still gets the full check."""
    saved = json.loads(path.read_text(encoding="utf-8"))
    key = Puzzle(**saved["puzzle"]), saved["seed"]
    cuts = [CrossSection(contours) for contours in saved["outlines"]]
    check = jigsaw.clearance_design

    def clearance_design(p, seed):
        return (cuts, saved["report"]) if (p, seed) == key else check(p, seed)

    jigsaw.clearance_design = jigsaw_clearance.clearance_design = clearance_design


class PuzzleRoutes:
    """Leave Gradio its own prefix and pass everything else to the puzzle."""

    def __init__(self, app, puzzle):
        self.app, self.puzzle = app, puzzle

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"].startswith("/gradio_api/"):
            return await self.app(scope, receive, send)
        if scope["method"] == "HEAD":
            scope = {**scope, "method": "GET"}  # Gradio checks the home page with HEAD before it finishes launching.
        await self.puzzle(scope, receive, send)


use_certified(Path(__file__).with_name("clearance.json"))
puzzle = create_app(Path("/tmp/twisting-squares"), hosted=True, warm=True)  # the check above makes warming quick
demo = Server(title="Twisting Squares", docs_url=None, redoc_url=None, openapi_url=None)
demo.add_middleware(PuzzleRoutes, puzzle=puzzle)

if __name__ == "__main__":
    # launch() replaces the server's lifespan, so pass the one that expires idle workspaces here.
    demo.launch(app_kwargs={"lifespan": lambda _: puzzle.router.lifespan_context(puzzle)}, ssr_mode=False)
