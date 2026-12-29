"""ComfyUI built-ins for text and image inputs, loaded only for the chosen workflow."""

from importlib import import_module

from .profiles import PROFILES


class MissingNodes(RuntimeError):
    """The selected workflow needs a newer ComfyUI installation."""


class ReferenceEncodingError(RuntimeError):
    """A reference could not be encoded into the selected model's latent format."""


def _builtin(module, name):
    """Resolve only hard-coded built-ins, before opening any weights."""
    try:
        return getattr(import_module(module), name)
    except (ImportError, AttributeError, OSError, TypeError) as exc:
        raise MissingNodes(name) from exc


def _extra(module, name):
    cls = _builtin("comfy_extras.nodes_" + module, name)
    try:
        if hasattr(cls, "execute"):
            return cls.execute  # V3 class method
        return getattr(cls(), cls.FUNCTION)  # legacy instance method
    except (AttributeError, TypeError) as exc:
        raise MissingNodes(name) from exc


def _outputs(result):
    return getattr(result, "result", result)  # V3 NodeOutput or a legacy tuple


def model_key(job):
    """A changed encoder, VAE or workflow must also invalidate the worker cache."""
    return (job["architecture"], job["checkpoint"], tuple(job["encoders"]), job["vae"])


_CLIP_TYPES = {
    "flux1_dev": "FLUX", "flux1_schnell": "FLUX",
    "flux2_dev": "FLUX2", "flux2_klein_4b": "FLUX2", "flux2_klein_9b": "FLUX2",
    "qwen_image": "QWEN_IMAGE", "qwen_image_21_turbo": "QWEN_IMAGE",
    "z_image_turbo": "LUMINA2",
}


class Workflow:
    """One worker-local set of model weights, reusable across prompts and sizes."""

    def __init__(self, job, nodes, sd, utils):
        self.nodes = nodes
        self.arch = arch = job["architecture"]
        self.profile = PROFILES[arch]
        self.key = model_key(job)
        self.sdxl = None
        if arch == "sdxl":
            try:
                self.sdxl = _extra("clip_sdxl", "CLIPTextEncodeSDXL")
            except MissingNodes:
                # Older core CLIPTextEncode still encodes both SDXL text encoders.
                pass
        if not self.profile["roles"]:
            self.model, self.clip, self.vae = sd.load_checkpoint_guess_config(
                job["checkpoint"], output_vae=True, output_clip=True, embedding_directory=[]
            )[:3]
            return

        clip_type = getattr(getattr(sd, "CLIPType", None), _CLIP_TYPES[arch], None)
        if (clip_type is None or not hasattr(sd, "load_diffusion_model")
                or not hasattr(sd, "load_clip") or not hasattr(sd, "VAE")
                or not hasattr(sd.VAE, "throw_exception_if_invalid")):
            raise MissingNodes(arch)
        # Lumina2 and FLUX.2 loaders predate Z-Image and Klein support.
        if arch == "z_image_turbo":
            _builtin("comfy.supported_models", "ZImage")
            if self.profile["sampler"] not in getattr(_builtin("comfy.samplers", "KSampler"), "SAMPLERS", ()):
                raise MissingNodes(arch)
        if arch.startswith("flux2_klein_"):
            _builtin("comfy.text_encoders.flux", "KleinTokenizer8B" if arch.endswith("9b") else "KleinTokenizer")
        if self.profile["guidance"] is not None:
            self.guidance = _extra("flux", "FluxGuidance")
        if arch.startswith("flux2_"):
            self.empty = _extra("flux", "EmptyFlux2LatentImage")
            self.schedule = _extra("flux", "Flux2Scheduler")
            self.guider = _extra("custom_sampler", "BasicGuider" if arch == "flux2_dev" else "CFGGuider")
            self.noise = _extra("custom_sampler", "RandomNoise")
            self.sampler = _extra("custom_sampler", "KSamplerSelect")
            self.advanced = _extra("custom_sampler", "SamplerCustomAdvanced")
        elif arch == "qwen_image_21_turbo":
            self.qwen21 = _extra("qwen", "TextEncodeQwenImage21")
        else:
            self.empty = _extra("sd3", "EmptySD3LatentImage")
        if arch in ("qwen_image", "z_image_turbo"):
            self.patch_aura = _extra("model_advanced", "ModelSamplingAuraFlow")

        # Same underlying loaders as UNETLoader, (Dual)CLIPLoader and VAELoader.
        # Use validated absolute files so a duplicate basename in another root
        # can never take precedence. No edits to folder_paths or extra model YAML.
        self.model = sd.load_diffusion_model(job["checkpoint"], model_options={})
        self.clip = sd.load_clip(ckpt_paths=job["encoders"], embedding_directory=[],
                                 clip_type=clip_type, model_options={})
        weights, metadata = utils.load_torch_file(job["vae"], safe_load=True, return_metadata=True)
        self.vae = sd.VAE(sd=weights, metadata=metadata)
        self.vae.throw_exception_if_invalid()
        if arch in ("qwen_image", "z_image_turbo"):
            shift = 3.1 if arch == "qwen_image" else 3.0
            self.model = _outputs(self.patch_aura(self.model, shift))[0]

    def _encode(self, text, width, height):
        if self.sdxl:
            return _outputs(self.sdxl(self.clip, width, height, 0, 0, width, height, text, text))[0]
        return self.nodes.CLIPTextEncode().encode(self.clip, text)[0]

    def encode_reference(self, job, pixels):
        """Encode the input as the sampler's starting latent, not as a vision prompt."""
        width, height = job["width"], job["height"]
        if self.arch.startswith("flux2_"):
            shape = (1, 128, height // 16, width // 16)
        elif self.arch == "qwen_image_21_turbo":
            shape = (1, 64, height // 16, width // 16)
        elif self.arch == "qwen_image":
            # Qwen-Image uses a Wan 2.1 VAE with a single temporal frame.
            shape = (1, 16, 1, height // 8, width // 8)
        else:
            channels = 16 if self.profile["roles"] else 4
            shape = (1, channels, height // 8, width // 8)
        try:
            latent = self.nodes.VAEEncode().encode(self.vae, pixels)[0]
            if tuple(latent["samples"].shape) != shape:
                raise ValueError("Unexpected encoded latent shape")
            return latent
        except Exception as exc:
            if isinstance(exc, MemoryError) or "out of memory" in str(exc).lower():
                raise
            raise ReferenceEncodingError("VAEEncode") from exc

    def _inputs(self, job, latent=None):
        width, height = job["width"], job["height"]
        if self.arch == "qwen_image_21_turbo":
            # Without a reference image the built-in always returns a square.
            # Keep its dtype and device for native 64-channel, 16x rectangles.
            pos, neg, empty = _outputs(self.qwen21(
                self.clip, job["prompt"], job["negative"], vae=self.vae, resolution=1024
            ))
            if latent is not None:
                return pos, neg, latent
            latent = empty
            if width != 1024 or height != 1024:
                shape = (1, 64, height // 16, width // 16)
                latent = dict(latent, samples=latent["samples"].new_zeros(shape))
            return pos, neg, latent

        if latent is None:
            if self.profile["roles"]:
                latent = _outputs(self.empty(width, height, 1))[0]
            else:
                latent = self.nodes.EmptyLatentImage().generate(width, height)[0]
        pos = self._encode(job["prompt"], width, height)
        if self.profile["guidance"] is not None:
            pos = _outputs(self.guidance(pos, job["guidance"]))[0]
        if self.arch == "flux2_dev":
            neg = None  # BasicGuider is positive-only.
        elif self.profile["fixed_cfg"]:
            neg = self.nodes.ConditioningZeroOut().zero_out(pos)[0]
        else:
            neg = self._encode(job["negative"], width, height)
        return pos, neg, latent

    def sample(self, job, latent=None):
        denoise = job.get("denoise")
        if (latent is None) != (denoise is None):
            raise ReferenceEncodingError("Reference and denoise must be supplied together")
        pos, neg, latent = self._inputs(job, latent)
        if self.arch.startswith("flux2_"):
            # Match KSampler.set_steps: trim a longer schedule rather than
            # reducing the number of actual sampling steps for low strengths.
            steps = job["steps"]
            total = int(steps / denoise) if denoise is not None else steps
            sigmas = _outputs(self.schedule(total, job["width"], job["height"]))[0]
            if total > steps:
                sigmas = sigmas[-(steps + 1):]
            sampler = _outputs(self.sampler(self.profile["sampler"]))[0]
            noise = _outputs(self.noise(job["seed"]))[0]
            if self.arch == "flux2_dev":
                guider = _outputs(self.guider(self.model, pos))[0]
            else:
                guider = _outputs(self.guider(self.model, pos, neg, job["cfg"]))[0]
            return _outputs(self.advanced(noise, guider, sampler, sigmas, latent))[0]
        options = {"denoise": denoise} if denoise is not None else {}
        return self.nodes.common_ksampler(
            self.model, job["seed"], job["steps"], job["cfg"],
            self.profile["sampler"], self.profile["scheduler"], pos, neg, latent, **options
        )[0]
