"""Tests for local discovery, explicit pairing, and fail-closed selection."""
from pathlib import Path
import tempfile
import unittest

from pictlark import catalog, model_headers
from pictlark.profiles import PROFILES
from model_fixtures import AE, AE2, ENCODERS, QWEN, QWEN21, SPLIT, ZIMAGE, checkpoint, split, write


class CombinationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.base = self.root / "models"
        self.data = {"model_dirs": [str(self.base)]}

    def test_sdxl_detection_uses_tensors_not_the_filename(self):
        root = self.base / "checkpoints"
        for stem in ("Illustrious", "NoobAI", "Pony", "other"):
            checkpoint(root / (stem + ".safetensors"), 2048, xl=True)
        checkpoint(root / "SDXL.safetensors")
        checkpoint(root / "refiner.safetensors", 1280, xl=True)
        checkpoint(root / "missing-clip.safetensors", 2048)
        checkpoint(root / "missing-vae.safetensors", 2048, False, xl=True)
        found = catalog.inventory(self.data)
        self.assertEqual([m["architecture"] for m in found["models"]], ["sd15"] + ["sdxl"]*4)
        self.assertEqual(found["skipped"], {"total": 3, "reasons": {
            "unsupported": 1, "missing_encoder": 1, "missing_vae": 1}})

    def test_auto_pairs_each_family_in_both_directory_layouts(self):
        for arch in SPLIT:
            for alias in (False, True):
                with self.subTest(arch=arch, alias=alias):
                    root = self.root / arch / str(alias)
                    split(root, arch, alias)
                    data = dict(model_dirs=[str(root), str(root)])
                    result = catalog.inventory(data)
                    self.assertFalse(result["missing"] or result["invalid"])
                    self.assertEqual(result["skipped"]["total"], 0)
                    model, = result["models"]
                    self.assertEqual(model["architecture"], arch)
                    self.assertEqual([Path(f).stem for f in model["encoders"]], PROFILES[arch]["roles"])
                    self.assertTrue(catalog.verify(model, catalog.roots_for(data)))

    def test_automatic_shared_store_and_adjacent_checkpoint_roots(self):
        shared = self.root / "comfy-models"
        split(shared, "qwen_image_21_turbo")
        comfy = self.root / "ComfyUI"
        (comfy / "comfy").mkdir(parents=True)
        for file in ("main.py", "nodes.py", "comfy/model_detection.py"):
            (comfy / file).touch()
        python = self.root / "bin/python.exe"
        python.parent.mkdir()
        python.touch()
        data = dict(comfy_dir=str(comfy), python_exe=str(python), output_dir=str(self.root / "out"))
        settings, models, issue, _ = catalog.configure(data)
        self.assertFalse(issue)
        self.assertEqual(models[0]["architecture"], "qwen_image_21_turbo")
        self.assertEqual(settings["default_model"], models[0]["id"])
        for path in (shared / "vae/pictures", shared, shared / "another/folder"):
            data["output_dir"] = str(path)
            with self.assertRaises(catalog.SettingsError):
                catalog.configure(data)
        self.assertTrue(catalog.inventory(dict(checkpoint_dirs=[str(shared / "checkpoints")]))["models"])

    def test_ambiguous_choice_and_revalidation_even_if_files_are_renamed(self):
        split(self.base, "flux1_dev")
        first = catalog.inventory(self.data)["models"][0]
        other = write(self.base / "clip/duplicate.safetensors", ENCODERS["CLIP-L"])
        result = catalog.inventory(self.data)
        self.assertEqual(result["models"], [])
        self.assertEqual(result["missing"][0]["parts"], ["CLIP-L"])
        groups = result["components"]
        selected = {e["name"]: e["id"] for e in groups["encoders"]}
        combo = dict(name="Studio", architecture="flux1_dev", main=groups["main"][0]["id"],
                     encoders=[selected["CLIP-L"], selected["T5-XXL"]], vae=groups["vae"][0]["id"])
        explicit = dict(self.data, combinations=[combo])
        paired = catalog.inventory(explicit)["models"][0]
        self.assertEqual(paired["name"], "Studio")
        self.assertEqual(paired["id"], first["id"])
        self.assertEqual(catalog.inventory(dict(self.data, combinations=[combo, combo]))["invalid"], [1])
        for bad in (dict(combo, encoders=list(reversed(combo["encoders"]))),
                    dict(combo, vae=selected["CLIP-L"]), dict(combo, architecture="flux1_schnell")):
            self.assertEqual(catalog.inventory(dict(self.data, combinations=[bad]))["invalid"], [0])
        other.unlink()
        write(Path(first["encoders"][0]), ENCODERS["Qwen3 4B"])
        self.assertFalse(catalog.verify(first, catalog.roots_for(self.data)))
        self.assertEqual(catalog.inventory(explicit)["invalid"], [0])

    def test_cross_family_vae_and_missing_encoder_are_not_guessed(self):
        split(self.base, "z_image_turbo")
        (self.base / "text_encoders/Qwen3 4B.safetensors").unlink()
        write(self.base / "text_encoders/q.safetensors", ENCODERS["Qwen3-VL 8B"])
        write(self.base / "vae/test.safetensors", AE2)
        inv = catalog.inventory(self.data)
        self.assertFalse(inv["models"])
        self.assertEqual(inv["missing"][0]["parts"], ["Qwen3 4B", "VAE"])
        self.assertEqual(inv["components"]["encoders"][0]["roles"], ["Qwen3-VL 8B"])

    def test_same_name_has_private_relative_hint_without_a_path_in_the_name(self):
        for sub in ("illustration", "landscape"):
            write(self.base / "clip" / sub / "encoder.safetensors", ENCODERS["CLIP-L"])
            checkpoint(self.base / "checkpoints" / sub / "model.safetensors")
        result = catalog.inventory(self.data)
        for items in (result["models"], result["components"]["encoders"]):
            self.assertEqual(len({x["source"] for x in items}), 2)
            for item in items:
                self.assertTrue(item["source"].endswith(Path(item["path"]).parent.name))
                self.assertNotIn(str(self.root), item["source"])
                self.assertNotIn("/", item["name"])

    def test_turbo_requires_an_explicit_decision_when_name_is_ambiguous(self):
        split(self.base, "z_image_turbo")
        file = self.base / "diffusion_models/z_image_turbo.safetensors"
        file.rename(file.with_name("unmarked.safetensors"))
        result = catalog.inventory(self.data)
        self.assertEqual(result["missing"][0]["parts"], ["Turbo"])
        self.assertFalse(result["models"])
        groups = result["components"]
        combo = dict(architecture="z_image_turbo", main=groups["main"][0]["id"],
                     encoders=[groups["encoders"][0]["id"]], vae=groups["vae"][0]["id"])
        self.assertTrue(catalog.inventory(dict(self.data, combinations=[combo]))["models"])

    def test_bad_paths_and_arbitrary_component_ids(self):
        for item in (None, {}, dict(name="x", architecture="sdxl"),
                     dict(architecture="z_image_turbo", main=str(self.base), encoders=["c"*20], vae="f"*20),
                     dict(architecture="z_image_turbo", main="0"*20, encoders=["c"*20], vae="f"*20,
                          name="../unsafe")):
            with self.assertRaises(ValueError):
                catalog.inventory(dict(combinations=[item]))
        for value in ([str(self.root.anchor)], ["relative"], [r"\\remote\share"], "foo", ["x"] * 13):
            with self.assertRaises(ValueError):
                catalog.inventory(dict(model_dirs=value))

    def test_symlink_escape_and_component_replacement(self):
        split(self.base, "flux1_dev")
        roots = catalog.roots_for(self.data)
        model = catalog.inventory(self.data)["models"][0]
        vae = Path(model["vae"])
        vae.unlink()
        self.assertFalse(catalog.verify(model, roots))
        external = write(self.root / "outside.safetensors", AE)
        try:
            vae.symlink_to(external)
        except OSError:
            # Symlinks often require Developer Mode on Windows.
            self.assertFalse(catalog.verify(dict(model, vae=str(external)), roots))
        else:
            self.assertFalse(catalog.verify(model, roots))
            self.assertFalse(catalog.inventory(self.data)["models"])

    def test_distinguishes_newer_model_variants(self):
        for shapes in ({**QWEN, "__index_timestep_zero__": [1]}, {**QWEN21, "img_in.weight": [4096, 80]},
                       {**ZIMAGE, "cap_embedder.1.weight": [2304, 2560]}, {**ZIMAGE, "__ming_image__": [1]},
                       {**ZIMAGE, "dec_net.cond_embed.weight": [1]},
                       {k: v for k, v in ZIMAGE.items() if k != "cap_pad_token"}):
            self.assertIsNone(model_headers.diffusion({k: tuple(v) for k, v in shapes.items()}))
        marked = write(self.root / "z.safetensors", ZIMAGE,
                       {"config": '{"transformer":{"image_model":"ming_image"}}'})
        self.assertEqual(model_headers.inspect(marked, "main")[1], "unsupported")
        for missing in ({}, {"tekken_model": (0,)}):
            self.assertIsNone(model_headers.encoder({"model.layers.0.post_attention_layernorm.weight": (5120,),
                                                     **missing}))
        self.assertEqual(model_headers.diffusion({"model.diffusion_model." + k: tuple(v)
                                                  for k, v in QWEN21.items()}), "qwen_image_21_turbo")
        self.assertEqual(model_headers.encoder({"model.visual.deepstack_merger_list.0.norm.weight": (1,),
                                                "model.visual.merger.linear_fc2.weight": (2560, 1024)}), None)


if __name__ == "__main__":
    unittest.main()
