"""Files that can be interrupted at any moment without being left half written."""
import os
from pathlib import Path


def write(path, put):
    """Write beside the file, then swap it in, so stopping midway can't leave half a file."""
    path = Path(path)
    part = path.with_name(f".{path.name}.part{path.suffix}")
    put(part)
    os.replace(part, path)


def finished(folder):
    return (Path(folder) / "b.png").exists()


def from_disk_first(load):
    """Load a model without the internet if it is already on this Mac, and download it only if it isn't."""
    try:
        return load(local_files_only=True)
    except (OSError, ValueError):
        return load(local_files_only=False)
