"""Conservative detection from bounded safetensors headers. No model imports or tensor reads."""
import json
import struct


def shapes(path):
    size = path.stat().st_size
    with path.open("rb") as source:
        length, = struct.unpack("<Q", source.read(8))
        if not 8 <= length <= min(size - 8, 16 * 1024**2):
            raise ValueError
        header = json.loads(source.read(length))
    tensors, spans = {}, []
    for name, item in header.items():
        if name == "__metadata__":
            continue
        start, end = item["data_offsets"]
        shape = item["shape"]
        if (type(start) is not int or type(end) is not int or not 0 <= start <= end or
                not isinstance(shape, list) or any(type(d) is not int or d < 0 for d in shape)):
            raise ValueError
        spans.append((start, end))
        tensors[name] = tuple(shape)
    cursor = 0
    for start, end in sorted(spans):
        if start != cursor:
            raise ValueError
        cursor = end
    if not cursor or cursor != size - length - 8:
        raise ValueError
    if any(k.endswith("cap_embedder.1.weight") for k in tensors):
        config = header.get("__metadata__", {}).get("config", "{}")
        if json.loads(config).get("transformer", {}).get("image_model") == "ming_image":
            tensors["__ming_image__"] = ()
    return tensors


def checkpoint(h):
    first = h.get("model.diffusion_model.input_blocks.0.0.weight", ())
    if len(first) != 4 or first[1] != 4:
        return None, "unsupported"
    dims = {v[-1] for k, v in h.items()
            if k.startswith("model.diffusion_model.") and k.endswith("attn2.to_k.weight") and len(v) == 2}
    if dims == {768}:
        family = "sd15"
        needed = {"cond_stage_model.transformer.text_model.embeddings.token_embedding.weight": 768}
    elif dims == {2048}:
        family = "sdxl"
        label = h.get("model.diffusion_model.label_emb.0.0.weight")
        if label and label[-1] != 2816:
            return None, "unsupported"
        needed = {"conditioner.embedders.0.transformer.text_model.embeddings.token_embedding.weight": 768,
                  "conditioner.embedders.1.model.token_embedding.weight": 1280}
    else:
        return None, "unsupported"
    if any(len(h.get(k, ())) != 2 or h[k][-1] != dim for k, dim in needed.items()):
        return None, "missing_encoder"
    decoder = h.get("first_stage_model.decoder.conv_in.weight", ())
    if (len(h.get("first_stage_model.encoder.conv_in.weight", ())) != 4 or
            len(decoder) != 4 or decoder[1] != 4):
        return None, "missing_vae"
    return family, None


def diffusion(h):
    h = {k.removeprefix("model.diffusion_model."): v for k, v in h.items()}
    img, text = h.get("img_in.weight", ()), h.get("txt_in.weight", ())
    if (h.get("txt_in.text_norm.weight") == (4096,) and "modulation.1.weight" in h
            and "transformer_blocks.0.attn.norm_q.weight" in h
            and img == (4096, 64) and h.get("proj_out.weight") == (64, 4096)
            and any(f"transformer_blocks.0.img_mlp.{k}.weight" in h for k in ("gate_up", "proj"))):
        return "qwen_image_21_turbo"
    if (h.get("txt_norm.weight") == (3584,) and len(img) == 2 and img[1] == 64
            and h.get("proj_out.weight", ())[:1] == (64,)
            and "time_text_embed.addition_t_embedding.weight" not in h
            and "__index_timestep_zero__" not in h):
        return "qwen_image"
    if (h.get("cap_embedder.1.weight") == (3840, 2560) and "cap_pad_token" in h
            and "__ming_image__" not in h and "dec_net.cond_embed.weight" not in h
            and ("noise_refiner.0.attention.k_norm.weight" in h
                 or {"noise_refiner.0.attention.norm_k.weight", "noise_refiner.0.attention.to_k.weight"} <= h.keys())):
        return "z_image_turbo"
    if (len(img) == len(text) == 2 and img[0] == text[0] and
            any("double_blocks.0.img_attn.norm.key_norm." + k in h for k in ("weight", "scale"))):
        if "double_stream_modulation_img.lin.weight" in h and img[1] == 128:
            return {15360: "flux2_dev", 7680: "flux2_klein_4b", 12288: "flux2_klein_9b"}.get(text[1])
        if img == (3072, 64) and text[1] == 4096 and "vector_in.in_layer.weight" in h:
            return "flux1_dev" if "guidance_in.in_layer.weight" in h else "flux1_schnell"
    # Also accept FLUX.1 in the single-file Diffusers layout converted by ComfyUI.
    if (h.get("x_embedder.weight") == (3072, 64) and "x_embedder.bias" in h
            and "single_transformer_blocks.0.attn.to_q.weight" in h
            and h.get("context_embedder.weight") == (3072, 4096)):
        return "flux1_dev" if "time_text_embed.guidance_embedder.linear_1.weight" in h else "flux1_schnell"
    return None


def encoder(h):
    # Norm widths survive packed weights. Detect Qwen3-VL before plain Qwen3.
    if "model.visual.deepstack_merger_list.0.norm.weight" in h:
        if h.get("model.visual.merger.linear_fc2.weight", ())[:1] == (4096,):
            return "Qwen3-VL 8B"
        return None
    width = h.get("model.layers.0.post_attention_layernorm.weight", ())
    if h.get("model.layers.0.self_attn.k_proj.bias") == (512,) and width == (3584,):
        return "Qwen2.5-VL 7B"
    if "model.layers.0.self_attn.q_norm.weight" in h:
        return {(2560,): "Qwen3 4B", (4096,): "Qwen3 8B"}.get(width)
    if width == (5120,) and h.get("tekken_model") and h["tekken_model"][0] > 0:
        return "Mistral 3 Small"
    if (h.get("encoder.block.23.layer.1.DenseReluDense.wi_1.weight", ())[:1] == (10240,)
            or h.get("encoder.block.23.layer.1.DenseReluDense.wi.weight", ())[-1:] == (4096,)):
        return "T5-XXL"
    if (h.get("text_model.embeddings.token_embedding.weight", ())[-1:] == (768,) or
            h.get("token_embedding.weight", ())[-1:] == (768,)):
        return "CLIP-L"
    return None


def vae(h):
    conv = h.get("decoder.conv_in.weight", ())
    if len(conv) == 4 and "encoder.conv_in.weight" in h:
        if conv[1] == 16 and "bn.running_mean" not in h:
            return ["flux1_dev", "flux1_schnell", "z_image_turbo"]
        if conv[1] == 32 and "bn.running_mean" in h:
            return ["flux2_dev", "flux2_klein_4b", "flux2_klein_9b"]
    conv, head = h.get("decoder.conv1.weight", ()), h.get("decoder.head.2.weight", ())
    if len(conv) == 5 and len(head) == 5 and "decoder.middle.0.residual.0.gamma" in h:
        nested = "decoder.upsamples.0.upsamples.0.residual.2.weight" in h
        if nested and conv[1] == 64 and head[0] == 4 and head[2] == 1:
            return ["qwen_image_21_turbo"]
        if not nested and conv[1] == 16 and head[0] == 3:
            return ["qwen_image"]
    return []


def inspect(path, category="checkpoints"):
    """Return the compatible architecture IDs (or encoder roles) and a public reason."""
    try:
        h = shapes(path)
        if category == "checkpoints":
            arch, reason = checkpoint(h)
            return [arch] if arch else [], reason
        if category == "vae":
            labels = vae(h)
        else:
            label = {"main": diffusion, "encoders": encoder}[category](h)
            labels = [label] if label else []
        return labels, None if labels else "unsupported"
    except OSError:
        return [], "unreadable"
    except (KeyError, ValueError, IndexError, TypeError, AttributeError, struct.error, RecursionError):
        return [], "invalid_file"
