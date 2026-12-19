"""The generator, with a tiny stand-in for the image model so the tests need no download."""
import io
from dataclasses import replace

import numpy as np
import pytest

from core.config import Config, Picture
from core.params import Puzzle
from core.twist import twist as reference

torch = pytest.importorskip("torch")  # the generator needs it, so it is only imported once torch is known to be there

from generate import image, inputs, run  # noqa: E402
from generate.distill import distill_loss  # noqa: E402
from generate.refine import match_loss, repaint_together, ssim, strength  # noqa: E402


class FakeModel:
    """Wants view A red and view B blue. 'Latents' are the picture shrunk 8 times, plus the
    empty fourth channel the real model has."""
    device = "cpu"

    def __init__(self):
        self.alphas = torch.linspace(0.999, 0.005, 1000)
        self.repaints = []

    def embed(self, text):
        return torch.tensor([1.0, 0, 0, 0] if text.startswith("red") else [0.0, 0, 1.0, 0])

    def encode(self, pixels):
        return torch.nn.functional.pad(torch.nn.functional.avg_pool2d(pixels, 8), (0, 0, 0, 0, 0, 1))

    def decode(self, latents):
        return torch.nn.functional.interpolate(latents[:, :3], scale_factor=8).clamp(0, 1)

    def predict(self, noisy, t, wanted, avoid):
        a = self.alphas[t]
        eps = (noisy - a.sqrt() * wanted.view(1, 4, 1, 1)) / (1 - a).sqrt()
        return torch.zeros_like(noisy), eps

    def repaint(self, pixels, wanted, avoid, strength, guidance, steps, seed):
        self.repaints.append((round(strength, 3), seed))
        return torch.lerp(pixels, wanted[:3].view(1, 3, 1, 1).expand_as(pixels), strength)


def small(**changes):
    picture = Picture(prompt_a="red", prompt_b="blue", rough_steps=12, rounds=2, round_steps=10, size=64,
                      clean_guidance=1.0, clean_steps=10, strength_start=0.7)
    return Config(Puzzle(rows=2, cols=2), replace(picture, **changes))


@pytest.mark.parametrize("rows, cols", [(2, 2), (4, 4), (3, 5), (6, 6)])
@pytest.mark.parametrize("back", [False, True])
def test_the_torch_twist_matches_the_reference(rows, cols, back):
    img = np.random.default_rng(0).random((rows * 8, cols * 8, 3), dtype=np.float32)
    ours = image.twist(torch.from_numpy(img).permute(2, 0, 1)[None], rows, cols, back)
    assert np.array_equal(ours[0].permute(1, 2, 0).numpy(), reference(img, rows, cols, back))


def test_gradients_through_the_twist_land_on_the_right_pixels():
    img = torch.rand(1, 3, 32, 32, requires_grad=True)
    weight = torch.rand(1, 3, 32, 32)
    (image.twist(img, 4, 4) * weight).sum().backward()
    assert torch.equal(img.grad, image.twist(weight, 4, 4, back=True))


def test_the_canvas_has_the_right_shape_and_repeats_for_a_seed():
    a, b, c = (image.Canvas(24, 40, seed)() for seed in (1, 1, 2))
    assert a.shape == (1, 3, 24, 40) and a.min() >= 0 and a.max() <= 1
    assert torch.equal(a, b) and not torch.equal(a, c)


@pytest.mark.parametrize("seed", range(5))
def test_the_canvas_starts_with_enough_contrast_to_build_on(seed):
    """A nearly flat start (0.01 in an early version) left the rough-in grey after 100 steps."""
    assert 0.05 < image.Canvas(128, 128, seed)().std().item() < 0.25


def test_distilling_pushes_the_picture_towards_its_prompt():
    model, pixels = FakeModel(), torch.full((1, 3, 64, 64), 0.5, requires_grad=True)
    noise = torch.zeros(1, 4, 8, 8)
    distill_loss(model, pixels, model.embed("red"), None, 500, noise, guidance=1.0, keep_noise=0.1).backward()
    step = -pixels.grad.mean(dim=(0, 2, 3))
    assert step[0] > 0 and step[1] < 0 and step[2] < 0


def test_ssim_is_one_for_equal_pictures_and_lower_otherwise():
    a = torch.rand(1, 3, 32, 32)
    assert ssim(a, a).item() == pytest.approx(1, abs=1e-5)
    assert ssim(a, torch.rand(1, 3, 32, 32)).item() < 0.3
    assert match_loss(a, a).item() == pytest.approx(0, abs=1e-5)


def test_strength_falls_evenly_over_the_rounds():
    picture = Picture(rounds=8, strength_start=0.7, strength_end=0.3)
    assert strength(picture, 0) == pytest.approx(0.7) and strength(picture, 7) == pytest.approx(0.3)
    assert strength(Picture(rounds=1, strength_start=0.7), 0) == pytest.approx(0.7)


def colour_of(balance, b="blue"):
    model, start = FakeModel(), torch.full((1, 3, 32, 32), 0.5)
    prompts = {"a": model.embed("red"), "b": model.embed(b)}
    return repaint_together(model, start, 2, 2, prompts, None, balance, strength=1.0, guidance=1.0, steps=10, seed=1)


def test_repainting_together_follows_the_prompts():
    assert colour_of(0.5, b="red").mean(dim=(0, 2, 3)).tolist() == pytest.approx([1, 0, 0], abs=0.02)


def test_repainting_together_shares_the_picture_by_balance():
    red, green, blue = colour_of(0.8).mean(dim=(0, 2, 3)).tolist()
    assert (red, blue) == pytest.approx((0.8, 0.2), abs=0.05) and green < 0.02


def test_a_gentle_repaint_keeps_the_layout():
    model = FakeModel()
    start = torch.zeros(1, 3, 32, 32)
    start[:, 0] = 1  # already what both prompts want
    prompts = {v: model.embed("red") for v in "ab"}
    out = repaint_together(model, start, 2, 2, prompts, None, 0.5, strength=0.2, guidance=1.0, steps=10, seed=1)
    assert (out - start).abs().max() < 0.05


def test_a_full_run_writes_matching_views(tmp_path):
    folder = run.start(small(), seed=3, root=tmp_path)
    run.work(folder, FakeModel(), log=lambda *_: None)
    a, b = (np.asarray(run.Image.open(folder / f"{v}.png")) for v in "ab")
    assert a.shape == (64, 64, 3) and np.array_equal(reference(a, 2, 2), b)
    assert {"rough.png", "round-1.png", "round-2.png"} <= {f.name for f in folder.iterdir()}
    assert run.load(folder / "config.json") == small()
    assert run.finished(folder)


def test_the_papers_clean_up_is_still_available(tmp_path):
    model = FakeModel()
    folder = run.start(small(clean_up="paper"), seed=3, root=tmp_path)
    run.work(folder, model, log=lambda *_: None)
    a, b = (np.asarray(run.Image.open(folder / f"{v}.png")) for v in "ab")
    assert a.shape == (64, 64, 3) and np.array_equal(reference(a, 2, 2), b)
    assert [s for s, _ in model.repaints] == [0.7, 0.7, 0.3, 0.3]
    assert len({seed for _, seed in model.repaints}) == 4
    assert run.finished(folder)


@pytest.mark.parametrize("clean_up, stop_at", [("together", n) for n in (1, 7, 12, 13)]
                         + [("paper", n) for n in (7, 12, 15, 22, 31)])
def test_a_stopped_run_resumes_to_the_same_picture(tmp_path, clean_up, stop_at):
    whole = run.start(small(clean_up=clean_up), seed=5, root=tmp_path / "whole")
    run.work(whole, FakeModel(), log=lambda *_: None)
    broken = run.start(small(clean_up=clean_up), seed=5, root=tmp_path / "broken")
    with pytest.raises(KeyboardInterrupt):
        run.work(broken, FakeModel(), save_every=3, log=lambda *_: None, stop_at=stop_at)
    assert not run.finished(broken)
    run.work(broken, FakeModel(), save_every=3, log=lambda *_: None)
    assert (whole / "a.png").read_bytes() == (broken / "a.png").read_bytes()


@pytest.mark.parametrize("clean_up", ["together", "paper"])
def test_the_estimate_covers_both_stages(clean_up):
    parts = run.estimate(small(clean_up=clean_up), FakeModel(), steps=2)
    assert set(parts) == {"rough-in", "clean-up"} and all(s > 0 for s in parts.values())


def test_a_seed_cannot_overwrite_an_earlier_candidate(tmp_path):
    run.start(small(), seed=5, root=tmp_path)
    with pytest.raises(FileExistsError, match="--resume 5"):
        run.start(small(), seed=5, root=tmp_path)


def test_balance_decides_how_often_each_view_is_worked_on():
    rng = torch.Generator().manual_seed(0)
    picks = [run.pick_view(0.8, rng) for _ in range(2000)]
    assert 0.77 < picks.count("a") / 2000 < 0.83


# ---- Starting from the owner's own pictures

def with_pictures(project, own="redraw", **changes):
    """A project with a red square as A, a blue one as B, and light backgrounds."""
    names = []
    for colour in ("red", "blue"):
        picture = run.Image.new("RGB", (120, 120), "white")
        picture.paste(colour, (30, 30, 90, 90))
        data = io.BytesIO()
        picture.save(data, "PNG")
        names.append(inputs.add(project, data.getvalue()))
    return small(image_a=names[0], image_b=names[1], own=own, **changes)


@pytest.mark.parametrize("changes", [dict(), dict(rough_steps=0), dict(image_b=""), dict(image_a=""), dict(clean_up="paper")])
def test_a_candidate_can_start_from_given_pictures(tmp_path, changes):
    config = with_pictures(tmp_path)
    config = replace(config, picture=replace(config.picture, **changes))
    folder = run.start(config, seed=3, root=tmp_path / "candidates")
    wanted = {f"given-{v}.png" for v in "ab" if getattr(config.picture, f"image_{v}")}
    assert {f.name for f in folder.glob("given-*")} == wanted
    run.work(folder, FakeModel(), log=lambda *_: None)
    a, b = (np.asarray(run.Image.open(folder / f"{v}.png")) for v in "ab")
    assert a.shape == (64, 64, 3) and np.array_equal(reference(a, 2, 2), b)


def test_the_rough_in_starts_out_looking_like_the_given_pictures(tmp_path):
    config = with_pictures(tmp_path)
    folder = run.start(config, seed=0, root=tmp_path / "candidates")
    c = run.Candidate(config, 0, FakeModel(), run.given_pictures(folder))
    before = torch.nn.functional.mse_loss(c.canvas(), c.mixed()).item()
    c.start_from_given()
    after = torch.nn.functional.mse_loss(c.canvas(), c.mixed()).item()
    assert after < 0.003 < 0.02 < before


@pytest.mark.parametrize("stop_at", [1, 7, 12, 13])
def test_a_stopped_run_with_given_pictures_resumes_to_the_same_picture(tmp_path, stop_at):
    config, quiet = with_pictures(tmp_path), dict(log=lambda *_: None)
    whole = run.start(config, seed=5, root=tmp_path / "candidates")
    run.work(whole, FakeModel(), **quiet)
    (tmp_path / "again").mkdir()
    (tmp_path / "again" / "inputs").symlink_to(tmp_path / "inputs")
    broken = run.start(config, seed=5, root=tmp_path / "again" / "candidates")
    with pytest.raises(KeyboardInterrupt):
        run.work(broken, FakeModel(), save_every=3, stop_at=stop_at, **quiet)
    for name in (tmp_path / "inputs").iterdir():
        name.unlink()  # the candidate has its own copies, so it no longer needs these
    run.work(broken, FakeModel(), save_every=3, **quiet)
    assert (whole / "a.png").read_bytes() == (broken / "a.png").read_bytes()


def kept(project, seed=3, **changes):
    """A finished candidate that keeps the given pictures, and the model that made it."""
    config, model = with_pictures(project, own="keep", **changes), FakeModel()
    folder = run.start(config, seed=seed, root=project / "candidates")
    run.work(folder, model, log=lambda *_: None)
    a, b = (np.asarray(run.Image.open(folder / f"{v}.png")) for v in "ab")
    assert a.shape == (64, 64, 3) and np.array_equal(reference(a, 2, 2), b) and run.finished(folder)
    return folder, model, a


def test_keeping_the_pictures_without_a_touch_up_is_only_a_join(tmp_path):
    """No generator, no change of contrast: the same sheet the app shows before anything is made."""
    folder, model, a = kept(tmp_path, seed=4)  # 4 is a multiple of 4, so it uses the best fit
    assert model.repaints == []
    sheet, _ = inputs.mixed(run.load(folder / "config.json"), tmp_path)
    assert np.abs(a.astype(int) - np.asarray(sheet)).max() <= 1


def test_a_touch_up_repaints_each_view_once_and_lightly(tmp_path):
    folder, model, a = kept(tmp_path, touch_up=0.25)
    assert [s for s, _ in model.repaints] == [0.25, 0.25] and len({seed for _, seed in model.repaints}) == 2
    assert not np.array_equal(a, kept(tmp_path / "plain", touch_up=0.0)[2])
    assert (folder / "round-1.png").exists() and not (folder / "rough.png").exists()


@pytest.mark.parametrize("touch_up", [0.05, 0.07, 0.1, 0.49, 1.0])
@pytest.mark.parametrize("clean_steps", [1, 10])
def test_even_the_lightest_touch_up_has_a_step_to_do(tmp_path, touch_up, clean_steps):
    asked = []
    class Counting(FakeModel):
        def repaint(self, pixels, wanted, avoid, strength, guidance, steps, seed):
            asked.append(int(steps * strength))
            return super().repaint(pixels, wanted, avoid, strength, guidance, steps, seed)
    config = with_pictures(tmp_path, own="keep", touch_up=touch_up, clean_steps=clean_steps)
    run.work(run.start(config, seed=3, root=tmp_path / "candidates"), Counting(), log=lambda *_: None)
    assert len(asked) == 2 and min(asked) >= 1


@pytest.mark.parametrize("own", ["inset", "keep"])
def test_the_image_model_is_only_loaded_when_there_is_something_to_paint(tmp_path, monkeypatch, own):
    from generate import model
    monkeypatch.setattr(model, "Model", lambda name: f"loaded {name}")
    config = with_pictures(tmp_path, own=own)
    stand_in = model.painter(config.picture)
    assert isinstance(stand_in, model.NoModel)
    folder = run.start(config, seed=3, root=tmp_path / "candidates")
    run.work(folder, stand_in, log=lambda *_: None)
    assert run.finished(folder) and sum(run.estimate(config, stand_in).values()) == 0
    for picture in (replace(config.picture, touch_up=0.1), replace(config.picture, own="redraw"), Picture()):
        assert model.painter(picture).startswith("loaded")


@pytest.mark.parametrize("own", ["inset", "keep"])
def test_the_estimate_for_kept_pictures_is_only_the_touch_up(tmp_path, own):
    model = FakeModel()
    parts = run.estimate(with_pictures(tmp_path, own=own, touch_up=0.25), model, steps=2)
    assert parts["rough-in"] == 0 < parts["clean-up"] and model.repaints
    assert sum(run.estimate(with_pictures(tmp_path, own=own, touch_up=0.0), FakeModel()).values()) == 0


# ---- One large, one small

@pytest.fixture
def modest(monkeypatch):
    """Fewer pixels than the app uses, so these are quick."""
    monkeypatch.setattr("core.config.SHARP", 192)


def inset(project, grid=(4, 4), **changes):
    return replace(with_pictures(project, own="inset", **changes), puzzle=Puzzle(rows=grid[0], cols=grid[1]))


def views_of(folder):
    return {v: np.asarray(run.Image.open(folder / f"{v}.png")) for v in "ab"}


@pytest.mark.parametrize("smaller", ["a", "b"])
@pytest.mark.parametrize("grid", [(4, 4), (3, 5), (6, 6)])
def test_a_finished_inset_is_what_the_app_showed_first(tmp_path, modest, grid, smaller):
    config, model = inset(tmp_path, grid, smaller=smaller), FakeModel()
    folder = run.start(config, seed=4, root=tmp_path / "candidates")  # a multiple of 4, so it uses the best place
    run.work(folder, model, log=lambda *_: None)
    seen, (sheet, _) = views_of(folder), inputs.mixed(config, tmp_path)
    assert model.repaints == [] and run.finished(folder) and not (folder / "state.pt").exists()
    assert np.array_equal(reference(seen["a"], *grid), seen["b"])
    assert np.abs(seen["a"].astype(int) - np.asarray(sheet)).max() <= 1
    with run.Image.open(folder / f"given-{smaller}.png") as small_one:
        assert small_one.mode == "RGBA" and 0 < np.asarray(small_one.getchannel("A")).mean() < 128


def test_seeds_in_a_row_put_the_small_picture_in_different_places(tmp_path, modest):
    boxes = set()
    for seed in range(4):
        folder = run.start(inset(tmp_path, (6, 6)), seed=seed, root=tmp_path / "candidates")
        with run.Image.open(folder / "given-b.png") as file:
            boxes.add(file.getchannel("A").getbbox())
    assert len(boxes) == 4


@pytest.mark.parametrize("when", ["before", "during the last save"])
def test_an_interrupted_inset_still_finishes(tmp_path, modest, when):
    config, quiet = inset(tmp_path), dict(log=lambda *_: None)
    whole, broken = (run.start(config, seed=seed, root=tmp_path / "candidates") for seed in (4, 8))
    run.work(whole, FakeModel(), **quiet)
    def stop(*_):
        raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        run.work(broken, FakeModel(), **(dict(quiet, stop_at=0) if when == "before" else dict(log=stop)))
    assert not run.finished(broken) and not (broken / "state.pt").exists()
    run.work(broken, FakeModel(), **quiet)
    assert (whole / "a.png").read_bytes() == (broken / "a.png").read_bytes()


@pytest.mark.parametrize("smaller", ["a", "b"])
def test_an_inset_can_be_touched_up_too(tmp_path, modest, smaller):
    """Both views are repainted, and each pixel is still taken from its owner's repaint."""
    config, model = inset(tmp_path, smaller=smaller, touch_up=0.25), FakeModel()
    folder = run.start(config, seed=4, root=tmp_path / "candidates")
    run.work(folder, model, log=lambda *_: None)
    seen, before = views_of(folder), np.asarray(inputs.mixed(config, tmp_path)[0])
    assert [s for s, _ in model.repaints] == [0.25, 0.25] and (folder / "state.pt").exists()
    assert seen["a"].shape == (64, 64, 3) and np.array_equal(reference(seen["a"], 4, 4), seen["b"])
    with run.Image.open(folder / f"given-{smaller}.png") as file:
        solid = np.asarray(file.getchannel("A"))[..., None]
    share_a = (solid if smaller == "a" else 255 - reference(solid, 4, 4, back=True))[..., 0]
    for mine, colour in ((share_a == 255, (255, 0, 0)), (share_a == 0, (0, 0, 255))):
        assert mine.mean() > 0.02
        assert np.abs(seen["a"][mine] - (0.75 * before[mine] + 0.25 * np.array(colour))).max() <= 2


def test_a_missing_picture_is_explained_before_anything_is_made(tmp_path):
    with pytest.raises(ValueError, match="inputs folder"):
        run.start(small(image_a="0123456789abcdef.png"), seed=5, root=tmp_path / "candidates")
    assert not (tmp_path / "candidates" / "5").exists()
