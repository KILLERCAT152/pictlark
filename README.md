# PictLark · Local Image Studio

[![Windows + Ubuntu CI](https://github.com/KILLERCAT152/pictlark/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/KILLERCAT152/pictlark/actions/workflows/ci.yml)
[Releases](https://github.com/KILLERCAT152/pictlark/releases) · [Issues](https://github.com/KILLERCAT152/pictlark/issues) · [简体中文](README.zh-CN.md) · [Setup & troubleshooting](docs/guide.md)

Turn a sentence into an image using a local ComfyUI installation. Pick a model, describe the picture and choose a shape. PictLark sets the resolution, steps and guidance for the selected architecture. The Windows app and local browser share one library, one render queue and a bilingual interface.

![PictLark in English with the mountain sunrise example and model controls](docs/studio-en.png)

## First image

1. Bring a working [ComfyUI](https://github.com/Comfy-Org/ComfyUI) installation with its own Python 3.12+ and trusted `.safetensors` weights. You can close the ComfyUI window. PictLark uses an isolated worker with built-in nodes.
2. Extract **PictLark-0.2.0-Windows-x64.zip** to a writable folder. Open **PictLark.exe** or **PictLark Web.cmd**. From a source checkout, use `python -B main.py` with Python 3.12+.
3. Open **Local settings → Environment**. Choose ComfyUI and its Python. In **Image models**, add checkpoint folders or a root containing the separate components. **Rescan** pairs unique matches. Use **Add combination** if several files fit. Return to **Environment** to test the setup, then save.
4. Select a model and try *a ginger cat by a window, raindrops, warm light*. On a small GPU, start with SD 1.5, one square image and **Low VRAM mode**. Press **Ctrl+Enter**. Find the PNG in **Library** or **Open output folder**.

The ZIP includes the interface runtime and source. ComfyUI, AI dependencies, generation weights and the optional translator are separate. No API key is required.

## Image models in v0.2.0

| Family | What to supply | Verification |
| --- | --- | --- |
| SD 1.5 | Complete checkpoint with text encoder and VAE | Local GPU render |
| SDXL, including compatible Illustrious, NoobAI and Pony checkpoints | Complete SDXL base checkpoint with both text encoders and VAE | Offline tests |
| FLUX.1 Dev / Schnell, FLUX.2 Dev / Klein 4B / 9B | Diffusion model, matching encoder(s) and VAE | Offline tests |
| Qwen-Image / Qwen-Image 2.1 Turbo | Matching diffusion model, VL encoder and VAE for each generation | Offline tests and real 2.1 Turbo file headers |
| Z-Image-Turbo | Diffusion model, Qwen3 4B and a compatible 16-channel VAE | Offline tests |

New workflows follow the built-in interfaces in ComfyUI 0.46.0. An offline test checks selection, parameters and node calls. It cannot establish hardware requirements or image quality. See [file layouts and presets](docs/guide.md#models) and [test scope](docs/guide.md#tested). Please [report results](https://github.com/KILLERCAT152/pictlark/issues) with private paths removed.

## Prompts, images and privacy

- Chinese goes directly to Qwen-Image and Z-Image. SD and FLUX can use the built-in dictionary or [optional offline translation](docs/guide.md#translation). Online setup requires confirmation and uses a separate virtual environment.
- **Quality negative prompt** is on by default for SD 1.5 and SDXL. Your own negative prompt takes priority. **Embed settings in PNG** is off by default. Enabling it shares the model name, prompt and settings in a UTF-8 iTXt chunk.
- Choose from seven ratios and six styles. Generate up to four images sequentially. Save favorites, reuse parameters or continue a description. Continuation generates a fresh picture. Removing a library entry leaves the original PNG on disk.
- Generation runs locally. The service listens on `127.0.0.1`. Keep your computer and ComfyUI installation trusted, avoid forwarding the port, and keep your runtime and output folders private. There is no telemetry or automatic generation-model download.

## License

PictLark uses [GPL-3.0-only](LICENSE). The Windows launcher statically links Microsoft's WebView2 loader under the [Microsoft WebView2 SDK Linking Exception](EXCEPTION), an additional permission under GPLv3 section 7 for the marked desktop sources. The Windows ZIP includes the corresponding PictLark source, build files and third-party notices.

[Build from source](docs/build.md) · [Changes](CHANGELOG.md) · [Contribute](CONTRIBUTING.md) · [Security](SECURITY.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)
