# Related papers

The picture generator started from the Twisting Squares example in [Diffusion Illusions](https://arxiv.org/abs/2312.03817).
The references below cover ways to construct images for two views. The app's diagonal V-ridges give the two views
different faces. The adjusted jigsaw's hinged pieces must fit in both closed poses and clear each other throughout the
twist. See the [assembly and clearance documentation](twist-puzzle/README.md#inspect-the-adjusted-twist).

| Paper | Venue / year | Main contribution |
| --- | --- | --- |
| [Visual Anagrams: Generating Multi-View Optical Illusions with Diffusion Models](https://arxiv.org/abs/2311.17919) | CVPR 2024 | Inspired by Diffusion Illusions. Combines diffusion noise predictions across flips, rotations and pixel rearrangements during sampling. |
| [Factorized Diffusion: Perceptual Illusions by Noise Decomposition](https://arxiv.org/abs/2404.11615) | ECCV 2024 | Extends the Visual Anagrams approach to image components such as low and high spatial frequencies, for illusions that change with distance, colour information or motion blur. |
| [LookingGlass: Generative Anamorphoses via Laplacian Pyramid Warping](https://arxiv.org/abs/2504.08902) | CVPR 2025, oral | Uses frequency-aware warping to produce different interpretations when viewed directly or through mirrors and lenses. |
| [Illusion3D: 3D Multiview Illusion with 2D Diffusion Priors](https://arxiv.org/abs/2412.09625) | Preprint 2024, revised 2025 | Optimizes 3D geometry and textures with diffusion priors and differentiable rendering for different interpretations from different viewpoints. |
| [JanusMesh: Fast and Zero-Shot 3D Visual Illusion Generation via Cross-Space Denoising](https://arxiv.org/abs/2606.20563) | ECCV 2026 | Uses geometric fusion and view-conditioned texturing to generate dual-semantic meshes. The authors report about 3–5 minutes per asset. |
| [PTDiffusion: Free Lunch for Generating Optical Illusion Hidden Pictures with Phase-Transferred Diffusion Model](https://arxiv.org/abs/2503.06186) | CVPR 2025 | Transfers phase information to hide a reference picture within a generated scene with adjustable visibility and no model training. |
| [The Art of Deception: Color Visual Illusions and Diffusion Models](https://arxiv.org/abs/2412.10122) | CVPR 2025 | Studies brightness and colour illusions in diffusion models and validates generated examples with human experiments. |

The journal records experiments inspired by these papers, including [the pixel-based generator](JOURNAL.md#17-december-both-pictures-invented-with-a-pixel-image-model-simulated)
and [the two-ink and seam trials](JOURNAL.md#16-december-ideas-from-the-papers-simulated).
