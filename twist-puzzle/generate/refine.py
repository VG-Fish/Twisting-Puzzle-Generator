"""Stage two, clean up.

"together" (the default) repaints both views at once and makes them agree on one shared picture at
every step. "paper" is the Diffusion Illusions method: repaint each view alone, then pull the shared
picture towards both copies. The copies disagree, so on our pictures the paper's result came out blurred.
"""
import torch
import torch.nn.functional as F

from generate.image import twist


def strength(picture, n):
    """Image-to-image strength for round n, falling evenly from the first to the last."""
    along = n / (picture.rounds - 1) if picture.rounds > 1 else 0.0
    first = picture.strength_own if picture.image_a or picture.image_b else picture.strength_start
    return first + along * (picture.strength_end - first)


@torch.no_grad()
def repaint_together(model, shared, rows, cols, prompts, avoid, balance, strength, guidance, steps, seed):
    """One round of image-to-image on both views, returning the new shared picture."""
    rng = torch.Generator().manual_seed(seed)
    view = {"a": lambda x: x, "b": lambda x: twist(x, rows, cols)}
    times = torch.linspace(980, 1, steps + 1).round().long().tolist()
    times = times[min(steps, round((1 - strength) * steps)):]

    def noise():
        return torch.randn(1, 4, *(n // 8 for n in shared.shape[2:]), generator=rng).to(shared.device)

    now = model.alphas[times[0]]
    noisy = {v: now.sqrt() * model.encode(view[v](shared)) + (1 - now).sqrt() * noise() for v in "ab"}
    for t, after in zip(times, times[1:] + [None], strict=True):
        now, clean, seen = model.alphas[t], {}, {}
        for v in "ab":
            plain, prompted = model.predict(noisy[v], t, prompts[v], avoid)
            guess = plain + guidance * (prompted - plain)
            clean[v] = (noisy[v] - (1 - now).sqrt() * guess) / now.sqrt()
            seen[v] = model.decode(clean[v])
        # Agree in pixels, never in latents: rotating latents causes artifacts.
        shared = balance * seen["a"] + (1 - balance) * twist(seen["b"], rows, cols, back=True)
        if after is None:
            break
        then = model.alphas[after]
        fresh = ((1 - then) / (1 - now) * (1 - now / then)).clamp(min=0).sqrt()
        for v in "ab":
            # Only the change is encoded, so the encoder's own small losses don't build up.
            agreed = clean[v] + model.encode(view[v](shared)) - model.encode(seen[v])
            left = (noisy[v] - now.sqrt() * agreed) / (1 - now).sqrt()
            noisy[v] = then.sqrt() * agreed + (1 - then - fresh**2).clamp(min=0).sqrt() * left + fresh * noise()
    return shared


def _blur(img, width=11, sigma=1.5):
    x = torch.arange(width, device=img.device, dtype=img.dtype) - width // 2
    g = torch.exp(-x**2 / (2 * sigma**2))
    g = (g / g.sum()).repeat(img.shape[1], 1, 1, 1)
    img = F.conv2d(img, g, groups=img.shape[1])
    return F.conv2d(img, g.transpose(2, 3), groups=img.shape[1])


def ssim(a, b):
    """Structural similarity of two pictures from 0 to 1. Equal pictures score 1."""
    mean_a, mean_b = _blur(a), _blur(b)
    var_a, var_b = _blur(a * a) - mean_a**2, _blur(b * b) - mean_b**2
    both = _blur(a * b) - mean_a * mean_b
    c1, c2 = 0.01**2, 0.03**2
    return (((2 * mean_a * mean_b + c1) * (2 * both + c2)) /
            ((mean_a**2 + mean_b**2 + c1) * (var_a + var_b + c2))).mean()


def match_loss(img, target):
    return (1 - ssim(img, target)) + F.mse_loss(img, target)
