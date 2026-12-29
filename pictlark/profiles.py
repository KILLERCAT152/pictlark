"""Public image presets. Keep this module importable without ComfyUI or torch."""

# The UI presents the same seven ratios for every architecture, in this order.
_SD15 = [[512, 512], [640, 480], [480, 640], [768, 512], [512, 768],
         [768, 432], [432, 768]]
_MODERN = [[1024, 1024], [1152, 864], [864, 1152], [1248, 832], [832, 1248],
           [1280, 720], [720, 1280]]


def _profile(label, steps, cfg, roles=(), *, sizes=_MODERN, guidance=None, native=False,
             fixed_cfg=False, sampler="euler", scheduler="simple"):
    return dict(label=label, sizes=sizes, steps=steps, cfg=cfg, guidance=guidance,
                native=native, auto_negative=not roles, sampler=sampler, scheduler=scheduler,
                roles=list(roles), fixed_cfg=fixed_cfg, img2img=True)


PROFILES = {
    "sd15": _profile("SD 1.5", 20, 7.0, sizes=_SD15, sampler="dpmpp_2m", scheduler="karras"),
    "sdxl": _profile("SDXL", 25, 6.0, sampler="dpmpp_2m", scheduler="karras"),
    "flux1_dev": _profile("FLUX.1 Dev", 20, 1.0, ("CLIP-L", "T5-XXL"),
                          guidance=3.5, fixed_cfg=True),
    "flux1_schnell": _profile("FLUX.1 Schnell", 4, 1.0, ("CLIP-L", "T5-XXL"),
                              fixed_cfg=True),
    "flux2_dev": _profile("FLUX.2 Dev", 20, 1.0, ("Mistral 3 Small",),
                          guidance=4.0, fixed_cfg=True, scheduler="flux2"),
    # Distilled defaults. Base weights can use more steps and conventional CFG.
    "flux2_klein_4b": _profile("FLUX.2 Klein 4B", 4, 1.0, ("Qwen3 4B",), scheduler="flux2"),
    "flux2_klein_9b": _profile("FLUX.2 Klein 9B", 4, 1.0, ("Qwen3 8B",), scheduler="flux2"),
    "qwen_image": _profile("Qwen-Image", 50, 4.0, ("Qwen2.5-VL 7B",), native=True),
    "qwen_image_21_turbo": _profile("Qwen-Image 2.1 Turbo", 8, 1.0, ("Qwen3-VL 8B",),
                                    native=True, fixed_cfg=True),
    "z_image_turbo": _profile("Z-Image-Turbo", 8, 1.0, ("Qwen3 4B",),
                              native=True, fixed_cfg=True, sampler="res_multistep"),
}
