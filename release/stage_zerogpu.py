"""Stage the Gradio Space: the hosted application, its built web page and the certified pieces.

Run it from twist-puzzle with the project's Python: uv run python ../release/stage_zerogpu.py TARGET
"""
import argparse
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

from stage_space import stage as stage_source

SERVER = {"fastapi", "pydantic", "uvicorn"}  # Gradio chooses these versions.


def requirements(project: Path) -> str:
    """Pin the project's direct dependencies to the versions in uv.lock."""
    direct = {line.split("=")[0].split(">")[0] for line in
              tomllib.loads((project / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]}
    locked = {package["name"]: package.get("version") for package in
              tomllib.loads((project / "uv.lock").read_text(encoding="utf-8"))["package"]}
    return "".join(f"{name}=={locked[name]}\n" for name in sorted(direct - SERVER))


def stage(repo: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as folder:
        # The container's allowlist keeps private files out of the Space as well.
        source = Path(folder) / "source"
        stage_source(repo, source)
        project = source / "twist-puzzle"
        web = project / "web"
        subprocess.run(["npm", "ci", "--silent"], cwd=web, check=True)
        subprocess.run(["npm", "run", "build", "--silent", "--", "--mode", "release"], cwd=web, check=True)
        for name in ("core", "export", "generate", "server", "examples"):
            shutil.copytree(project / name, target / name)
        shutil.copytree(web / "dist", target / "web" / "dist")
        shutil.copyfile(web / "node_modules" / "three" / "LICENSE", target / "web" / "dist" / "three-license.txt")
        shutil.copyfile(source / "LICENSE", target / "LICENSE")
        (target / "requirements.txt").write_text(requirements(project), encoding="utf-8")
    for name in ("app.py", "README.md"):
        shutil.copyfile(repo / "release" / "zerogpu" / name, target / name)
    shutil.copyfile(repo / "docs" / "images" / "social.jpg", target / "thumbnail.jpg")  # shown when the link is shared
    certified = subprocess.run([sys.executable, "-B", str(repo / "release" / "zerogpu" / "certify.py")],
                               cwd=target, check=True, stdout=subprocess.PIPE)
    (target / "clearance.json").write_bytes(certified.stdout)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    stage(Path(__file__).resolve().parents[1], args.target)
