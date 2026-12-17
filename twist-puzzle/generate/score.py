"""Score finished candidates with CLIP, a model that measures how well a picture matches words or
another picture. Each view is scored on how much better it matches its own character than the other
one, and a candidate is ranked by its weaker view, so one strong picture can't hide a bad one.

    uv run --group generate python -m generate.score              # score any candidate without a score
    uv run --group generate python -m generate.score --again      # score them all again
"""
import argparse
import json
import os
from pathlib import Path

import torch
from PIL import Image

from core.config import load
from generate.files import finished, from_disk_first, write

JUDGE = "openai/clip-vit-base-patch32"  # not the one inside the image model, so it is a second opinion


class Judge:
    def __init__(self, name=JUDGE, device="mps"):
        os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")  # or it asks the internet about the model every time
        import transformers
        from transformers.utils import logging

        logging.set_verbosity_error()
        logging.disable_progress_bar()
        self.model = from_disk_first(lambda **where: transformers.CLIPModel.from_pretrained(name, dtype=torch.float32, **where)).to(device).eval()
        self.processor = from_disk_first(lambda **where: transformers.CLIPProcessor.from_pretrained(name, **where))
        self.device = device

    @torch.no_grad()
    def words(self, text):
        found = self.processor(text=[text], return_tensors="pt", padding=True, truncation=True).to(self.device)
        out = self.model.text_model(**found).pooler_output
        return torch.nn.functional.normalize(self.model.text_projection(out), dim=-1)[0].cpu()

    @torch.no_grad()
    def picture(self, image):
        found = self.processor(images=[image.convert("RGB")], return_tensors="pt").to(self.device)
        out = self.model.vision_model(**found).pooler_output
        return torch.nn.functional.normalize(self.model.visual_projection(out), dim=-1)[0].cpu()


def margins(judge, views, characters):
    """For each view, how much closer it is to its own character than to the other, in points."""
    seen = {v: judge.picture(views[v]) for v in "ab"}
    return {v: round(100 * float(seen[v] @ characters[v] - seen[v] @ characters[o]), 2) for v, o in (("a", "b"), ("b", "a"))}


def score(folder, judge):
    """Score one finished candidate and write its score.json. If it was meant to keep the owner's two pictures,
    each view is compared with those instead of the words."""
    folder, picture = Path(folder), load(Path(folder) / "config.json").picture
    views = {}
    for v in "ab":
        with Image.open(folder / f"{v}.png") as file:
            views[v] = file.convert("RGB")
        if picture.lidded:  # as it looks with that part of the lid on
            with Image.open(folder / f"lid-{v}.png") as file:
                views[v].paste(file, mask=file.getchannel("A"))
    if picture.keeps:
        characters = {}
        for v in "ab":
            with Image.open(folder / f"given-{v}.png") as file:
                given = file.convert("RGB")
                where = file.getchannel("A").getbbox() if file.mode == "RGBA" else None
            if where:  # a small picture counts only where it is; the rest of its view belongs to the large one
                given, views[v] = given.crop(where), views[v].crop(where)
            characters[v] = judge.picture(given)
    else:
        characters = {"a": judge.words(picture.prompt_a), "b": judge.words(picture.prompt_b)}
    found = margins(judge, views, characters)
    found |= {"worst": min(found.values()), "judge": JUDGE, "against": "pictures" if picture.keeps else "words"}
    write(folder / "score.json", lambda f: f.write_text(json.dumps(found) + "\n"))
    return found


def main(argv=None):
    ask = argparse.ArgumentParser(description="Score finished candidates.")
    ask.add_argument("--project", default="projects/default", help="folder that holds config.json")
    ask.add_argument("--again", action="store_true", help="also score candidates that have a score already")
    args = ask.parse_args(argv)
    folders = [f for f in sorted((Path(args.project) / "candidates").glob("*")) if finished(f)]
    todo = [f for f in folders if args.again or not (f / "score.json").exists()]
    judge = Judge(device="cpu") if todo else None
    for folder in todo:
        score(folder, judge)
    ranked = sorted(((json.loads((f / "score.json").read_text()), f.name) for f in folders), key=lambda x: -x[0]["worst"])
    for found, name in ranked:
        print(f"No. {name:>8}   weaker view {found['worst']:6.2f}   A {found['a']:6.2f}   B {found['b']:6.2f}")


if __name__ == "__main__":
    main()
