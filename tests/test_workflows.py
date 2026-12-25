"""Exercise the adapter with recording stand-ins for ComfyUI's built-ins."""

from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, call, patch

from pictlark import workflows
from pictlark.profiles import PROFILES


def request(arch, **changes):
    profile = PROFILES[arch]
    job = dict(architecture=arch, checkpoint="image.safetensors", prompt="山水", negative="模糊",
               width=1248, height=832, seed=37, steps=profile["steps"], cfg=profile["cfg"],
               guidance=profile["guidance"], encoders=[f"{x}.safetensors" for x in profile["roles"]],
               vae="vae.safetensors" if profile["roles"] else None)
    return job | changes


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.nodes, self.sd, self.utils = Mock(), Mock(), Mock()
        self.nodes.EmptyLatentImage.return_value.generate.return_value = ("empty",)
        self.encode = self.nodes.CLIPTextEncode.return_value.encode
        self.encode.side_effect = lambda clip, text: ("encoded " + text,)
        self.nodes.ConditioningZeroOut.return_value.zero_out.return_value = ("zero",)
        self.nodes.common_ksampler.return_value = ("result",)
        self.sd.load_checkpoint_guess_config.return_value = ("model", "clip", "vae", None)
        self.sd.load_diffusion_model.return_value = "model"
        self.sd.load_clip.return_value = "clip"
        self.utils.load_torch_file.return_value = ({"weights": 1}, {"version": 2})
        self.sd.CLIPType = NS(FLUX="flux", FLUX2="flux2", QWEN_IMAGE="qwen_image", LUMINA2="lumina2")
        self.samples = Mock()
        self.samples.new_zeros.return_value = "rectangle"
        self.patch_aura = Mock(return_value=("shifted",))

        # Deliberately expose only .result on V3 nodes and only FUNCTION on V1.
        def v3(*args):
            return NS(execute=Mock(return_value=NS(result=args)))

        self.extra = {
            "comfy.supported_models": NS(ZImage=object),
            "comfy.samplers": NS(KSampler=NS(SAMPLERS=["res_multistep"])),
            "comfy.text_encoders.flux": NS(KleinTokenizer=object, KleinTokenizer8B=object),
            "clip_sdxl": NS(CLIPTextEncodeSDXL=v3("dual")),
            "flux": NS(EmptyFlux2LatentImage=v3("128ch"), Flux2Scheduler=v3("sigmas"),
                       FluxGuidance=v3("guided")),
            "custom_sampler": NS(BasicGuider=v3("basic"), CFGGuider=v3("cfg"),
                                 RandomNoise=v3("noise"), KSamplerSelect=v3("sampler"),
                                 SamplerCustomAdvanced=v3("result", "denoised")),
            "model_advanced": NS(ModelSamplingAuraFlow=Mock(
                spec=["FUNCTION"], FUNCTION="patch_aura", return_value=NS(patch_aura=self.patch_aura))),
            "sd3": NS(EmptySD3LatentImage=v3("16ch")),
            "qwen": NS(TextEncodeQwenImage21=v3("positive", "negative", {"samples": self.samples})),
        }
        self.imports = self.enterContext(patch.object(workflows, "import_module"))
        self.imports.side_effect = lambda name: self.extra[name.removeprefix("comfy_extras.nodes_")]

    def build(self, job):
        return workflows.Workflow(job, self.nodes, self.sd, self.utils)

    def render(self, arch, **changes):
        job = request(arch, **changes)
        self.assertEqual(self.build(job).sample(job), "result")

    def test_no_modern_nodes_needed_for_sd(self):
        self.imports.side_effect = ImportError
        self.render("sd15", width=512, height=512)
        self.imports.assert_not_called()
        self.nodes.common_ksampler.assert_called_once_with(
            "model", 37, 20, 7, "dpmpp_2m", "karras", "encoded 山水", "encoded 模糊", "empty")
        self.render("sdxl")
        self.imports.assert_called_once_with("comfy_extras.nodes_clip_sdxl")
        self.assertEqual(self.encode.call_count, 4)
        self.sd.load_diffusion_model.assert_not_called()

    def test_sdxl_dual_text_and_target_dimensions(self):
        self.render("sdxl")
        self.extra["clip_sdxl"].CLIPTextEncodeSDXL.execute.assert_has_calls([
            call("clip", 1248, 832, 0, 0, 1248, 832, text, text) for text in ("山水", "模糊")
        ])
        self.nodes.common_ksampler.assert_called_once_with(
            "model", 37, 25, 6, "dpmpp_2m", "karras", "dual", "dual", "empty")

    def test_flux1_dev_and_schnell(self):
        self.render("flux1_dev", guidance=2.25)
        self.sd.load_clip.assert_called_once_with(
            ckpt_paths=["CLIP-L.safetensors", "T5-XXL.safetensors"], embedding_directory=[],
            clip_type="flux", model_options={})
        self.extra["flux"].FluxGuidance.execute.assert_called_once_with("encoded 山水", 2.25)
        self.extra["sd3"].EmptySD3LatentImage.execute.assert_called_once_with(1248, 832, 1)
        self.nodes.common_ksampler.assert_called_once_with(
            "model", 37, 20, 1, "euler", "simple", "guided", "zero", "16ch")
        self.render("flux1_schnell")
        self.assertEqual(self.extra["flux"].FluxGuidance.execute.call_count, 1)
        self.nodes.common_ksampler.assert_called_with(
            "model", 37, 4, 1, "euler", "simple", "encoded 山水", "zero", "16ch")

    def test_flux2_dev_schedule_noise_and_guidance(self):
        self.render("flux2_dev")
        flux, custom = self.extra["flux"], self.extra["custom_sampler"]
        self.assertEqual(self.sd.load_clip.call_args.kwargs["clip_type"], "flux2")
        flux.FluxGuidance.execute.assert_called_once_with("encoded 山水", 4)
        flux.EmptyFlux2LatentImage.execute.assert_called_once_with(1248, 832, 1)
        flux.Flux2Scheduler.execute.assert_called_once_with(20, 1248, 832)
        custom.BasicGuider.execute.assert_called_once_with("model", "guided")
        custom.RandomNoise.execute.assert_called_once_with(37)
        custom.KSamplerSelect.execute.assert_called_once_with("euler")
        custom.SamplerCustomAdvanced.execute.assert_called_once_with(
            "noise", "basic", "sampler", "sigmas", "128ch")
        self.nodes.common_ksampler.assert_not_called()

    def test_flux2_klein_cfg_instead_of_flux_guidance(self):
        for arch in ("flux2_klein_4b", "flux2_klein_9b"):
            with self.subTest(arch=arch):
                self.render(arch, cfg=5, steps=20)
                self.extra["custom_sampler"].CFGGuider.execute.assert_called_with(
                    "model", "encoded 山水", "encoded 模糊", 5)
                self.extra["flux"].FluxGuidance.execute.assert_not_called()
                self.extra["flux"].Flux2Scheduler.execute.assert_called_with(20, 1248, 832)

    def test_qwen_and_z_image_have_different_shifts_and_encoders(self):
        self.render("qwen_image")
        self.assertEqual(self.sd.load_clip.call_args.kwargs["clip_type"], "qwen_image")
        self.patch_aura.assert_called_once_with("model", 3.1)
        self.nodes.common_ksampler.assert_called_with(
            "shifted", 37, 50, 4, "euler", "simple", "encoded 山水", "encoded 模糊", "16ch")
        self.render("z_image_turbo")
        self.assertEqual(self.sd.load_clip.call_args.kwargs["clip_type"], "lumina2")
        self.patch_aura.assert_called_with("model", 3)
        self.nodes.common_ksampler.assert_called_with(
            "shifted", 37, 8, 1, "res_multistep", "simple", "encoded 山水", "zero", "16ch")

    def test_qwen21_native_square_and_rectangular_latents(self):
        self.render("qwen_image_21_turbo", width=1024, height=1024)
        self.extra["qwen"].TextEncodeQwenImage21.execute.assert_called_once_with(
            "clip", "山水", "模糊", vae=self.sd.VAE.return_value, resolution=1024)
        self.sd.VAE.assert_called_once_with(sd={"weights": 1}, metadata={"version": 2})
        self.utils.load_torch_file.assert_called_once_with(
            "vae.safetensors", safe_load=True, return_metadata=True)
        self.sd.VAE.return_value.throw_exception_if_invalid.assert_called_once_with()
        self.samples.new_zeros.assert_not_called()
        self.render("qwen_image_21_turbo", width=720, height=1280)
        self.samples.new_zeros.assert_called_once_with((1, 64, 80, 45))
        self.nodes.common_ksampler.assert_called_with(
            "model", 37, 8, 1, "euler", "simple", "positive", "negative", {"samples": "rectangle"})
        self.patch_aura.assert_not_called()
        self.encode.assert_not_called()

    def test_missing_builtin_or_clip_type_rejected_before_loading(self):
        del self.extra["flux"].Flux2Scheduler
        del self.extra["qwen"].TextEncodeQwenImage21
        del self.sd.CLIPType.LUMINA2
        for arch in ("flux2_dev", "qwen_image_21_turbo", "z_image_turbo"):
            with self.subTest(arch=arch), self.assertRaises(workflows.MissingNodes):
                self.build(request(arch))
        self.sd.load_diffusion_model.assert_not_called()
        self.sd.load_clip.assert_not_called()
        self.utils.load_torch_file.assert_not_called()

    def test_old_loaders_do_not_imply_z_image_or_klein_support(self):
        self.extra["comfy.samplers"].KSampler.SAMPLERS.clear()
        del self.extra["comfy.text_encoders.flux"].KleinTokenizer8B
        for arch in ("z_image_turbo", "flux2_klein_9b"):
            with self.subTest(arch=arch), self.assertRaises(workflows.MissingNodes):
                self.build(request(arch))
        self.sd.load_diffusion_model.assert_not_called()

    def test_cache_identity_includes_every_component(self):
        job = request("flux1_dev")
        key = workflows.model_key(job)
        self.assertEqual(key, workflows.model_key(job | dict(prompt="another", seed=9)))
        for change in (dict(architecture="flux1_schnell"), dict(vae="alternate.safetensors"),
                       dict(encoders=job["encoders"][::-1]), dict(checkpoint="new.safetensors")):
            with self.subTest(change=change):
                self.assertNotEqual(key, workflows.model_key(job | change))
