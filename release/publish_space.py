"""Make the Space match the staged source from the same tag as the signed installers."""
import os
import sys
from pathlib import Path

from huggingface_hub import HfApi


def main() -> None:
    directory, tag = sys.argv[1:]
    if (Path(directory) / "RELEASE-TAG").read_text(encoding="utf-8").strip() != tag:
        raise SystemExit("The staged source does not match the release tag.")
    HfApi().upload_folder(repo_id=os.environ["HF_SPACE"], repo_type="space", folder_path=directory,
                         delete_patterns="*",  # clear files that earlier releases had and this one does not
                         commit_message=f"Release {tag}", token=os.environ["HF_TOKEN"])


if __name__ == "__main__":
    main()
