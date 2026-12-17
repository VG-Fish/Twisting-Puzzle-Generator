"""The image model, and the Mac rules for running it."""
import gc
from typing import cast

import torch
from diffusers import StableDiffusionImg2ImgPipeline
from diffusers.schedulers.scheduling_ddim import DDIMScheduler
from diffusers.utils import logging as diffusers_logging
from transformers.utils import logging as transformers_logging

from generate.files import from_disk_first

for logging in (diffusers_logging, transformers_logging):  # loading chatter that would bury the progress lines
    logging.set_verbosity_error()
    logging.disable_progress_bar()


class Model:
    def __init__(self, name, device="mps", sliced=True):
        # The safety checker is left out: it is a 1.2 GB download, and it blanks pictures
        # rather than reporting them. The prompts here are the owner's own.
        self.pipe = from_disk_first(lambda **where: StableDiffusionImg2ImgPipeline.from_pretrained(
            name, dtype=torch.float32, use_safetensors=True,
            safety_checker=None, feature_extractor=None, requires_safety_checker=False, **where))
        scheduler = cast(DDIMScheduler, DDIMScheduler.from_config(self.pipe.scheduler.config, return_unused_kwargs=False))
        self.pipe.scheduler = scheduler
        self.pipe.set_progress_bar_config(disable=True)
        self.pipe.to(device)
        if sliced:
            self.pipe.enable_attention_slicing()
        for part in (self.pipe.unet, self.pipe.vae, self.pipe.text_encoder):
            part.requires_grad_(False)
        self.device = device
        self.alphas = scheduler.alphas_cumprod.to(device)

    @torch.no_grad()
    def embed(self, text):
        tokens = self.pipe.tokenizer(text, padding="max_length", truncation=True,
                                     max_length=self.pipe.tokenizer.model_max_length, return_tensors="pt")
        return self.pipe.text_encoder(tokens.input_ids.to(self.device))[0]

    def encode(self, pixels):
        """Pictures from 0 to 1 -> latents. Gradients flow back to the pixels."""
        vae = self.pipe.vae
        return vae.encode(pixels * 2 - 1).latent_dist.mode() * vae.config.scaling_factor

    @torch.no_grad()
    def decode(self, latents):
        """Latents -> a picture from 0 to 1."""
        vae = self.pipe.vae
        return (vae.decode(latents / vae.config.scaling_factor).sample / 2 + 0.5).clamp(0, 1)

    @torch.no_grad()
    def predict(self, noisy, t, wanted, avoid):
        """The noise the model sees without the prompt, and with it. One at a time, for mps."""
        t = torch.tensor([t], device=self.device)
        return tuple(self.pipe.unet(noisy, t, encoder_hidden_states=e).sample for e in (avoid, wanted))

    @torch.no_grad()
    def repaint(self, pixels, wanted, avoid, strength, guidance, steps, seed):
        """Image-to-image: a cleaner picture that keeps the layout of this one."""
        return self.pipe(
            image=pixels, prompt_embeds=wanted, negative_prompt_embeds=avoid, strength=strength,
            guidance_scale=guidance, num_inference_steps=steps,
            generator=torch.Generator().manual_seed(seed), output_type="pt").images.to(self.device)

    def tidy(self):
        gc.collect()
        if self.device == "mps":
            torch.mps.empty_cache()


class NoModel:
    """Stands in when there is nothing to paint, so the image model is neither downloaded nor loaded."""
    device = "cpu"

    def embed(self, text):
        return None

    def tidy(self):
        pass


def painter(picture):
    """The image model these settings need."""
    return Model(picture.model) if picture.paints else NoModel()
