"""Stage only the Docker build inputs from a tagged checkout."""
import argparse
import shutil
from pathlib import Path


def stage(repo: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=False)
    # The allowlist also controls the files sent as Docker build context.
    for line in (repo / ".dockerignore").read_text(encoding="utf-8").splitlines():
        if not line.startswith("!") or line.endswith("/"):
            continue
        for source in repo.glob(line[1:]):
            if source.is_file() and not source.is_symlink():
                output = target / source.relative_to(repo)
                output.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, output)
    shutil.copyfile(repo / ".dockerignore", target / ".dockerignore")
    shutil.copyfile(repo / "release" / "space.README.md", target / "README.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    stage(Path(__file__).resolve().parents[1], args.target)
