# Getting started on Windows

[简体中文](guide.zh-CN.md) · [Home](../README.md) · [Report a problem](https://github.com/KILLERCAT152/pictlark/issues)

Extract the full Windows ZIP to a writable directory. Open **PictLark.exe** or **PictLark Web.cmd**. The desktop client uses [WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/). The browser client shares its settings and library. From a checkout, run `python -B main.py` using Python 3.12+.

## Paths

Start with a working [ComfyUI installation](https://docs.comfy.org/installation/comfyui_portable_windows). Use a trusted interpreter and models. Check the model licenses before sharing outputs. Close other renderers to free memory. PictLark can run without a separate ComfyUI server.

**Local settings → Environment** detects `COMFYUI_HOME` and several common portable layouts, including some `ComfyUI-aki-*` packages. For a portable install, the fields usually look like this.

| Field | Select |
| --- | --- |
| ComfyUI | The folder containing `main.py`, `nodes.py` and `comfy` |
| Python | ComfyUI's own `python_embeded/python.exe` or `venv/Scripts/python.exe` with PyTorch. Windows requires Python 3.12+ |
| Output | A writable folder outside ComfyUI, model, code and runtime folders. The default is `03-Output` |

**Test environment** checks the core files, Python, PyTorch, CUDA and scanned models without loading weights or saving changes. The bundled UI Python cannot run ComfyUI. On a small GPU, try a single 512 × 512 SD 1.5 image first. Low VRAM mode puts VAE decoding on the CPU. A warning estimates risk from available memory and file sizes. Fewer steps can save time but do little to reduce the memory needed to load a large model.

<a id="models"></a>
## Image models

Open **Local settings → Image models** or click **Manage models** beside the model selector. Use trusted `.safetensors` files. The scanner reads the header only. It skips unsupported or incomplete files and reports a reason. It cannot verify the origin, training recipe, license or integrity of all tensors.

- **Checkpoint folders** point directly at folders containing complete SD 1.5 or SDXL base checkpoints. SDXL needs 2048-wide cross-attention, two text encoders and a VAE. Compatible Illustrious, NoobAI and Pony derivatives appear as SDXL. Refiners, inpainting checkpoints and standalone LoRAs are outside this workflow.
- **Split model roots** point at the parent of the component folders below. Use up to 12 paths per field, one per line. PictLark also checks `ComfyUI/models`, the `comfy-models` folder next to a valid ComfyUI installation and siblings of configured `checkpoints` folders. It never moves weights or changes ComfyUI's YAML files.

~~~text
models/
  checkpoints/       SD 1.5 or SDXL
  diffusion_models/  diffusion model (alias: unet/)
  text_encoders/     one or two text encoders (alias: clip/)
  vae/               image decoder
~~~

1. Click **Rescan**. A unique combination is matched automatically. When several files fit or a component is missing, expand the list of unresolved models.
2. Use **Add combination** to choose the architecture, main model, encoder(s) in the indicated order and VAE. A folder number and relative location help distinguish duplicate names. For weights with no Turbo label, confirm the variant against the model card first.
3. Give the combination an optional name, click **Add to list**, select the default, then **Save settings**. Removing a custom combination keeps the files. If there is only one compatible set, automatic discovery may show it again.
4. Choose **Local model** in the studio. Switching models preserves the aspect ratio and resets the sampling defaults. Moved files need a new selection. A stale default or invalid combination must be corrected before generation.

| Profile | Encoder(s) | VAE | Steps / CFG | Guidance |
| --- | --- | --- | --- | --- |
| SD 1.5 | Built in | Built in | 20 / 7 | — |
| SDXL | Both built in | Built in | 25 / 6 | — |
| FLUX.1 Dev | CLIP-L + T5-XXL | FLUX.1 AE | 20 / 1 | 3.5 |
| FLUX.1 Schnell | CLIP-L + T5-XXL | FLUX.1 AE | 4 / 1 | — |
| FLUX.2 Dev | Mistral 3 Small with Tekken | FLUX.2 VAE | 20 / 1 | 4 |
| FLUX.2 Klein 4B / 9B | Qwen3 4B / 8B respectively | FLUX.2 VAE | 4 / 1 | — |
| Qwen-Image | Qwen2.5-VL 7B | Qwen-Image 16-channel | 50 / 4 | — |
| Qwen-Image 2.1 Turbo | Qwen3-VL 8B | Qwen 2.1 RGBA, 64-channel | 8 / 1 | — |
| Z-Image-Turbo | Qwen3 4B | Compatible FLUX.1-style AE | 8 / 1 | — |

SD 1.5 uses a 512 square or rectangles up to 768 on the long side. Other profiles start at 1024 square and have six comparable landscape and portrait sizes. These are starting points. Klein defaults target distilled variants. Check the model card for Base weights. Turbo and other fine-tunes can share tensor shapes. Verify variants and recommended settings yourself.

<a id="reference"></a>
## Redraw a reference image

1. Select **Reference**, drag a local picture into the studio or paste an image. You can also choose **Use as reference** from an example or library item. PNG, JPEG and WebP are supported up to 24 MiB, 24 million pixels and 8192 px per side. URLs and SVG are not accepted.
2. Check the preview. The app picks a nearby aspect ratio, respects photo orientation, fills transparency with white and crops to the center. Change the ratio to adjust the frame. The preview shows the exact pixels sent to the renderer.
3. Describe the whole result, for example *a watercolor fox in a snowy forest, soft morning light*. Start at **55% strength**. Lower it towards 35% to keep the layout or raise it towards 70% for a new interpretation. At 100% the reference may have little influence. Try a lower setting for Turbo models. This is ordinary image-to-image sampling and cannot guarantee the same face or exact changes from instructions.
4. Click **Redraw**. Open **Compare** on a matching result to slide between the crop and the finished image. Remove the reference to return to text-to-image. **Continue prompt** uses text only.

The browser sends only resized RGB pixels over loopback, without the filename, path or EXIF. The local worker encodes them with the selected VAE. The app saves results and history, never a separate copy of the input. The result may still resemble your original. Replacing or clearing the reference or reloading the window ends comparison. When reusing settings later, add the input again.

## Prompts and images

Qwen-Image and Z-Image accept Chinese directly. For SD and FLUX, use English, the built-in Chinese dictionary or the [optional translator](#translation). A warning flags substantial gaps in dictionary coverage. **Continue prompt** adds to a description and renders a new picture. It cannot preserve exact pixels or identities.

Under **Advanced**, the quality negative prompt applies only to SD 1.5 and SDXL when your negative field is blank. Fixed-CFG profiles disable that field. **Embed settings in PNG** starts off. When enabled, `PictLark` in an uncompressed UTF-8 iTXt chunk contains the model name, architecture, original and effective prompts, seed, dimensions, steps, CFG, guidance when applicable, style, sampler, scheduler, mode and redraw strength when applicable. Anyone receiving the PNG can read them. Reusing a history item does not turn this on.

<a id="translation"></a>
## Offline translation

**Local settings → Offline translation** shows the current state. Configuration takes effect after verification. Normal generation never downloads translation data.

1. Install or select a regular Python 3.12+ with `venv` and `ensurepip`. Automatic detection checks the running interpreter, registered Windows installs and PATH. The small UI runtime and ComfyUI environment are excluded. Use the picker if a normal Python is installed elsewhere.
2. **Use local files only** requires the official [Argos zh→en 1.9 archive](https://argos-net.com/v1/translate-zh_en-1_9.argosmodel) and either a previously configured private environment or compatible wheels for CTranslate2, SentencePiece and their dependencies in `02-Runtime/translation/wheels`. To reuse an existing private environment, leave the Python field empty.
3. **Set up…** asks permission before downloading dependencies from PyPI. If no archive is selected it also downloads the translation model (about 74.5 MB). Declining leaves the machine offline.
4. The installer checks the archive SHA-256, installs binary wheels inside `02-Runtime/translation`, then runs a CPU translation test before activating the profile. Your previous profile stays active if setup fails. A working 0.1 profile remains usable. English-only users can skip this step.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| The crop cuts off the subject | Try a different aspect ratio or pre-crop the original locally before adding it again |
| A model is missing | Rescan the correct folder type, read skip reasons and check the component table. GGUF and separate LoRA files are unsupported |
| A newer node is missing | Select an up-to-date compatible ComfyUI, or switch to SD 1.5 / SDXL. Newer nodes load only on demand |
| A model fails to load | Verify the exact weight variant, quantization support and matching VAE. Read `02-Runtime/engine/engine.log` locally |
| Memory warning | Close other GPU programs, choose a smaller model and try a single image. Stop if the system is under pressure |
| Translation unavailable | Check Python, the archive version and compatible wheels. Use English keywords until setup succeeds |
| Missing picture | Moving the original breaks the library link. Removing a library entry keeps its PNG |
| Cannot save | Check write access and free space. Choose a separate output folder |

Keep `02-Runtime` and `03-Output` private. They contain paths, logs, WebView data, the SQLite library and images. A normal source checkout stores these under `local`. A folder named `01-Source` uses its parent, unless `--data-dir` overrides it. The worker exits after 90 seconds idle. Without active work, a desktop window or browser heartbeat, the service exits after 10 minutes. `--serve` keeps it running. The loopback service is for a trusted local machine. Do not forward the port.

<a id="tested"></a>
## Verification scope

v0.3.0 adds offline image-to-image tests for all ten profiles and seven aspect ratios. They check pixel transport, VAE encoding, partial sampling and metadata with simulated inference. The interface is tested separately with example images.

On Windows x64 with an RTX 4060 Laptop (8 GB), 16 GB RAM and ComfyUI 0.46.0, v0.2.0 produced two SD 1.5 PNGs in separate low-VRAM runs at 512 × 512, 8 steps, CFG 7. DreamShaper 8 used Chinese with a previously installed offline translator and UTF-8 metadata enabled. Anything V5 used English with metadata off. These smoke tests verify the render and PNG paths. They are not quality benchmarks.

SDXL, FLUX, Qwen-Image and Z-Image have offline workflow and header tests. The local Qwen-Image 2.1 Turbo INT8, Qwen3-VL 8B W4A8 and BF16 VAE headers were also read successfully. These files total about 13.27 GiB. No Qwen inference was attempted on this machine due to memory pressure. Real renders on other architectures, quantizations and ComfyUI versions need community verification.
