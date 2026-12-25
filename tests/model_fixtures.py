"""Tiny synthetic header-only fixtures. One placeholder byte per tensor, never real weights."""
import json
import struct


def write(path, shapes, metadata=None):
    header = {k: dict(shape=s, data_offsets=[i, i + 1], dtype="I8") for i, (k, s) in enumerate(shapes.items())}
    if metadata is not None:
        header["__metadata__"] = metadata
    data = json.dumps(header).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<Q", len(data)) + data + b"x" * len(shapes))
    return path


def checkpoint(file, channels=768, vae=True, *, xl=False):
    shapes = {
        "model.diffusion_model.input_blocks.0.0.weight": [320, 4, 3, 3],
        "model.diffusion_model.block.attn2.to_k.weight": [1, channels],
    }
    if xl:
        shapes["model.diffusion_model.label_emb.0.0.weight"] = [1280, 2816]
        shapes["conditioner.embedders.0.transformer.text_model.embeddings.token_embedding.weight"] = [1, 768]
        shapes["conditioner.embedders.1.model.token_embedding.weight"] = [1, 1280]
    else:
        shapes["cond_stage_model.transformer.text_model.embeddings.token_embedding.weight"] = [1, 768]
    if vae:
        shapes["first_stage_model.encoder.conv_in.weight"] = [128, 3, 3, 3]
        shapes["first_stage_model.decoder.conv_in.weight"] = [512, 4, 3, 3]
    return write(file, shapes)


def flux(dev=True, width=None):
    shapes = {"double_blocks.0.img_attn.norm.key_norm.scale": [128],
              "img_in.weight": [3072, 128 if width else 64], "txt_in.weight": [3072, width or 4096]}
    if width:
        shapes["double_stream_modulation_img.lin.weight"] = [1]
    else:
        shapes["vector_in.in_layer.weight"] = [1]
    if dev:
        shapes["guidance_in.in_layer.weight"] = [1]
    return shapes


QWEN = {"txt_norm.weight": [3584], "img_in.weight": [3072, 64], "proj_out.weight": [64, 3072]}
QWEN21 = {"txt_in.text_norm.weight": [4096], "modulation.1.weight": [1], "img_in.weight": [4096, 64],
          "transformer_blocks.0.attn.norm_q.weight": [128], "proj_out.weight": [64, 4096],
          "transformer_blocks.0.img_mlp.gate_up.weight": [24576, 4096]}
ZIMAGE = {"cap_embedder.1.weight": [3840, 2560], "noise_refiner.0.attention.k_norm.weight": [128],
          "cap_pad_token": [1, 3840]}
NORM = "model.layers.0.post_attention_layernorm.weight"
QNORM = "model.layers.0.self_attn.q_norm.weight"
ENCODERS = {
    "CLIP-L": {"text_model.embeddings.token_embedding.weight": [49408, 768]},
    "T5-XXL": {"encoder.block.23.layer.1.DenseReluDense.wi_1.weight": [10240, 4096]},
    "Mistral 3 Small": {NORM: [5120], "tekken_model": [3000]},
    "Qwen3 4B": {NORM: [2560], QNORM: [128]},
    "Qwen3 8B": {NORM: [4096], QNORM: [128]},
    "Qwen2.5-VL 7B": {NORM: [3584], "model.layers.0.self_attn.k_proj.bias": [512]},
    "Qwen3-VL 8B": {NORM: [4096], QNORM: [128], "model.visual.deepstack_merger_list.0.norm.weight": [1],
                      "model.visual.merger.linear_fc2.weight": [4096, 2048]},
}
AE = {"decoder.conv_in.weight": [512, 16, 3, 3], "encoder.conv_in.weight": [128, 3, 3, 3]}
AE2 = {**AE, "decoder.conv_in.weight": [512, 32, 3, 3], "bn.running_mean": [128]}
WAN = {"decoder.middle.0.residual.0.gamma": [1], "decoder.conv1.weight": [1, 16, 3, 3, 3],
       "decoder.head.2.weight": [3, 96, 3, 3, 3]}
RGBA = {**WAN, "decoder.conv1.weight": [1152, 64, 1, 3, 3], "decoder.head.2.weight": [4, 144, 1, 3, 3],
        "decoder.upsamples.0.upsamples.0.residual.2.weight": [1]}
SPLIT = {"flux1_dev": (flux(), AE), "flux1_schnell": (flux(False), AE),
         "flux2_dev": (flux(width=15360), AE2), "flux2_klein_4b": (flux(False, 7680), AE2),
         "flux2_klein_9b": (flux(False, 12288), AE2), "qwen_image": (QWEN, WAN),
         "qwen_image_21_turbo": (QWEN21, RGBA), "z_image_turbo": (ZIMAGE, AE)}


def split(base, architecture, alias=False):
    from pictlark.profiles import PROFILES
    main, vae = SPLIT[architecture]
    write(base / ("unet" if alias else "diffusion_models") / (architecture + ".safetensors"), main)
    for role in PROFILES[architecture]["roles"]:
        write(base / ("clip" if alias else "text_encoders") / (role + ".safetensors"), ENCODERS[role])
    write(base / "vae/test.safetensors", vae)
