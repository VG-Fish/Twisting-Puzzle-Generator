"""Stage one, rough in: score distillation (DreamFusion, and the Diffusion Illusions paper)."""
import torch


def distill_loss(model, pixels, wanted, avoid, t, noise, guidance, keep_noise):
    """A number whose gradient nudges the picture towards its prompt. Its value means nothing."""
    latents = model.encode(pixels)
    with torch.no_grad():
        alpha = model.alphas[t]
        noisy = alpha.sqrt() * latents + (1 - alpha).sqrt() * noise
        plain, prompted = model.predict(noisy, t, wanted, avoid)
        guess = plain + guidance * (prompted - plain)
        push = (1 - alpha) * (guess - keep_noise * noise)
    return (push * latents).sum()
