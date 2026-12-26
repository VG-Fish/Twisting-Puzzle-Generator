"""Collect installed dependency license texts and the bundled painting credits."""
import argparse
import sys
import sysconfig
from importlib.metadata import distributions
from pathlib import Path


def collect(root: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    texts = ["Third-party software bundled with Twisting Squares\n"]
    for dist in sorted(distributions(), key=lambda item: item.metadata["Name"].lower()):
        name = dist.metadata["Name"]
        texts.append(f"\n{name} {dist.version}\n{dist.metadata.get('License-Expression') or dist.metadata.get('License', '')}\n")
        for path in dist.files or ():
            if ".dist-info" in str(path) and any(word in path.name.lower() for word in ("license", "licence", "notice", "copying")):
                texts.append(f"\n{path.name}\n{Path(str(dist.locate_file(path))).read_text(encoding='utf-8', errors='replace')}\n")
    three = root / "web" / "node_modules" / "three" / "LICENSE"
    if three.is_file():
        texts.append("\nThree.js\n" + three.read_text(encoding="utf-8"))
    else:
        texts.append("\nThree.js license\n" + (root / "web" / "dist" / "three-license.txt").read_text(encoding="utf-8"))
    candidates = [Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"]
    candidates.extend(Path(sys.base_prefix) / filename for filename in ("LICENSE.txt", "LICENSE", "share/doc/python/LICENSE.txt"))
    for candidate in candidates:
        if candidate.is_file():
            texts.append("\nPython runtime\n" + candidate.read_text(encoding="utf-8"))
            break
    (out / "THIRD-PARTY-NOTICES.txt").write_text("".join(texts), encoding="utf-8")
    (out / "SAMPLE-ART.md").write_bytes((root / "examples" / "README.md").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    collect(args.root, args.out)
