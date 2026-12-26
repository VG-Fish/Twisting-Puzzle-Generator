"""Run the release checks from the pinned development environment."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> None:
    node = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if node is None:
        raise SystemExit("Install Node.js to run the web checks.")
    chrome = Path(os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"))
    if os.environ.get("CI") and not chrome.is_file():
        raise SystemExit("Set CHROME to an installed browser executable on CI.")
    tools = Path(sys.executable).parent
    subprocess.run([str(tools / "ruff"), "check", "twist-puzzle", "release"], cwd=ROOT.parent, check=True)
    subprocess.run([str(tools / "ty"), "check"], cwd=ROOT.parent, check=True)
    for args in (["ci"], ["run", "types"], ["test"], ["run", "build"]):
        subprocess.run([node, *args], cwd=ROOT / "web", check=True)
    subprocess.run([sys.executable, "-m", "pytest", *sys.argv[1:]], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
