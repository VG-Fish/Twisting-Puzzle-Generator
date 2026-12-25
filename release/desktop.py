"""Build a local application bundle from a locked native environment."""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from notices import collect


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    project = repo / "twist-puzzle"
    out = args.out.resolve()
    notices = out / "notices"
    collect(project, notices)
    shutil.copy(repo / "LICENSE", notices / "LICENSE")
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--noupx",
        "--windowed", "--name", "Twisting Squares", "--distpath", str(out / "dist"),
        "--workpath", str(out / "work"), "--specpath", str(out),
        "--paths", str(project), "--collect-submodules", "trimesh.exchange",
        "--collect-submodules", "scipy._external",

        "--exclude-module", "torch", "--exclude-module", "transformers", "--exclude-module", "diffusers",
        "--add-data", f"{project / 'web/dist/create'}:web/dist/create",
        "--add-data", f"{project / 'web/dist/play'}:web/dist/play",
        "--add-data", f"{project / 'web/dist/assets'}:web/dist/assets",
        "--add-data", f"{project / 'examples/summer.jpg'}:examples",
        "--add-data", f"{project / 'examples/winter.jpg'}:examples",
        "--add-data", f"{notices}:notices",
    ]
    if sys.platform == "darwin":
        command += ["--target-architecture", "arm64", "--osx-bundle-identifier", "com.vgfish.twistingsquares"]
        identity = os.environ.get("APPLE_APPLICATION_ID")
        if identity:
            command += ["--codesign-identity", identity]
    subprocess.run([*command, str(project / "server/release.py")], check=True)


if __name__ == "__main__":
    main()
