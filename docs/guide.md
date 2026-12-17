# Getting started on Windows

[简体中文](guide.zh-CN.md) · [Home](../README.md)

## Before you start

Use a writable folder. Extract the whole ZIP before opening the launcher. The desktop window uses the [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/). If the window cannot initialize, the launcher tries the default browser. The browser mode also works directly with `PictLark Web.cmd`.

The app loads a local ComfyUI checkout and Python environment. First verify that this environment can generate a normal SD 1.5 image on its own. If you have no working setup, follow [ComfyUI's Windows guide](https://docs.comfy.org/installation/comfyui_portable_windows). Use a trusted model source, such as the [DreamShaper 8 model card](https://huggingface.co/Lykon/dreamshaper-8), check the license and choose a **single complete SD 1.5 checkpoint**. Diffusers component files are incompatible.

## Paths

PictLark checks `COMFYUI_HOME` and a few common locations near the app and in your home directory. **Local settings** lets you override them. For a typical portable install, replace `C:\AI` with your actual folder.

| Setting | Example | Check |
| --- | --- | --- |
| ComfyUI folder | `C:\AI\ComfyUI_windows_portable\ComfyUI` | Contains `main.py`, `nodes.py` and `comfy` |
| Python interpreter | `C:\AI\ComfyUI_windows_portable\python_embeded\python.exe` | Must have ComfyUI's PyTorch dependencies. Windows requires Python 3.12+ |
| Model folders | `C:\AI\ComfyUI_windows_portable\ComfyUI\models\checkpoints` | Enter one existing checkpoint folder per line, up to 12. Avoid selecting an entire drive |
| Output folder | Leave the suggested `03-Output` | Choose a writable folder separate from the app code, ComfyUI, models and Python |

If you installed ComfyUI with a virtual environment, select that environment's `Scripts\python.exe`. Avoid the smaller interpreter bundled with PictLark for this field. When changing model folders, choose **Automatic**, save and reopen settings to pick a specific default. Model IDs use the full local path. Hover over a model option for its path. Duplicate names get a number.

## Check your setup

In **Local settings**, select your folders and click **Test environment** before saving. PictLark checks for the ComfyUI core files, reports the interpreter version, imports PyTorch and checks CUDA availability. Only choose an interpreter you trust. The probe runs without loading a checkpoint or saving settings. If Python is older than 3.12, the PyTorch and CUDA checks are skipped.

The scanner reads checkpoint headers and counts each distinct file once. If a file is skipped, the report explains whether it is incompatible with SD 1.5, lacks a built-in VAE, has an invalid header or cannot be read. If none pass, the last working configuration is preserved. Some portable packages named `ComfyUI-aki-*` are detected automatically, including one extra nested package folder.

## Translation

The UI language is independent of prompt processing. Click **中文** or **EN** in the top bar. A fresh profile follows the browser language and saves an explicit choice for subsequent launches.

The included dictionary recognizes common Chinese subjects and styles. When substantial Chinese details are missing, a warning appears near the prompt and in the saved image details. Check the English prompt and add keywords if needed. The optional translator receives complete sentences, though individual words may still be mistranslated. For longer descriptions, install a local translation model once with the following **optional** commands. Run PowerShell in the source folder (`01-Source` inside the Windows ZIP). Use a separate regular Python 3.12 installation with `venv` and `pip`. These commands download dependencies and an approximately 74.5 MB translation package. No ComfyUI packages are changed.

~~~powershell
py -3.12 -m venv .venv-zh
.\.venv-zh\Scripts\python.exe -m pip install ctranslate2==4.6.2 sentencepiece==0.2.1
.\.venv-zh\Scripts\python.exe -B tools\setup_chinese.py --download
~~~

Already have [the Argos zh→en 1.9 archive](https://argos-net.com/v1/translate-zh_en-1_9.argosmodel)? Replace `--download` with `--archive "C:\path\translate-zh_en-1_9.argosmodel"`. The helper verifies SHA-256 and tests a translation before recording the interpreter path. Restart the service. With the normal launchers, close all clients and allow up to 10 minutes for the old service to stop. **Local settings** should show **Local translation**. Keep this environment in place, or rerun setup after moving it. English-only users can skip this section.

## Troubleshooting

| Symptom | Next step |
| --- | --- |
| Setup required | Check all paths. If a model was moved, select a new default and save |
| No checkpoints | Check for a complete SD 1.5 model with CLIP, UNet and VAE in one `.safetensors` file. Header checks cannot guarantee a valid model |
| Renderer exits | Check the Python version, PyTorch and GPU driver in the chosen ComfyUI installation. Read `02-Runtime/engine/engine.log` locally |
| GPU memory error | Close other renderers, select one 512 × 512 image and enable low VRAM mode |
| Poor Chinese results | Use a preset or English keywords, or enable the optional translator. Translations may lose details |
| Missing image | Check its original location. Moving an output file breaks the library link |
| Can't save | Check space and folder permissions. Use a folder outside the source tree and runtime |

`02-Runtime` holds private settings, logs, the WebView profile, and the SQLite library. `03-Output` holds dated PNG folders by default. In a normal source checkout, both live under `local`. A source folder named `01-Source` uses its parent as the data root. `--data-dir` overrides it. The server normally exits after 10 minutes without a client heartbeat, once no work or desktop window remains. `--serve` keeps it running until Ctrl+C.

## Tested

On a Windows x64 laptop with RTX 4060 Laptop (8 GB), 16 GB RAM, ComfyUI 0.46.0 and worker Python 3.13.11, the following run used DreamShaper 8, low VRAM mode, 512 × 512, 20 steps, CFG 7, DPM++ 2M and Karras. These are observations from one system.

| Prompt subject | Seed | Service time |
| --- | ---: | ---: |
| Cat by a rainy window, Chinese with local translation, cold worker | 93081 | 28.47 s |
| Island lighthouse, English | 93082 | 10.55 s |
| Snowy cabin, English | 93083 | 10.81 s |

All three PNGs reopened and passed pixel checks. Initially 6,043 MiB of system RAM was free. Starting with only 3 GB free has not been tested. The browser test blocked external page requests, and the worker restricts outbound Python socket calls. The host network stayed enabled. This is a local application for a trusted computer, without an OS-level sandbox. Other hardware, driver and model combinations may behave differently.
