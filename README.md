# PictLark · Local Image Studio

[简体中文](README.zh-CN.md) · [Setup & troubleshooting](docs/guide.md) · [Contribute](CONTRIBUTING.md)

Create a picture from a sentence with the SD 1.5 models you already have. PictLark runs on your PC as a Windows app or in a local browser tab. Both share one gallery, one render queue and your choice of English or Simplified Chinese.

![PictLark in English, with a mountain sunrise example and generation settings](docs/studio-en.png)

## First image

**You need** a working [ComfyUI installation](https://github.com/Comfy-Org/ComfyUI), the Python interpreter it uses (3.12+ on Windows) and a complete SD 1.5 text-to-image checkpoint in `.safetensors` format. A Windows x64 PC with an NVIDIA GPU is the tested configuration. You can close the ComfyUI window. PictLark starts a separate worker using its built-in nodes.

1. Extract the entire `PictLark-0.1.0-Windows-x64.zip` into a writable folder. Open **PictLark.exe** for the desktop app or **PictLark Web.cmd** for the browser. From a source checkout, run `python -B main.py` with Python 3.12+.
2. Open **Local settings**. Check the paths to ComfyUI, its Python executable and your checkpoint folder. Keep the suggested output folder. Click **Test environment** to check Python, PyTorch, CUDA and skipped models. Then select **Save settings**. [See folder examples](docs/guide.md#paths).
3. Select **Rainy afternoon** or type *a ginger cat by a window, raindrops, warm light*. Start with one square image and **Low VRAM mode**. Click **Generate** or press **Ctrl+Enter**.
4. Find your PNG in **Library** or **Open output folder**. Removing a library entry keeps the original file.

The ZIP contains the app, source and a small Python runtime for the interface. Bring your own ComfyUI, AI dependencies and checkpoints. No API key is needed. Use the **中文** button to change languages.

## What you can do

- Check GPU memory and get a low-memory recommendation. Low VRAM mode runs VAE decoding on the CPU. The worker exits after 90 seconds of inactivity. The local service allows a 10-minute idle period for sleeping browser tabs.
- Choose from six style presets and seven aspect ratios. Set a seed, steps, guidance and a negative prompt. Each batch processes up to four images one at a time.
- Save favorites, reuse settings, cancel a render or continue a prompt. **Continue prompt** adds text to the previous description and generates a new image. It cannot preserve exact pixels or faces.
- Use English directly. Chinese examples and a small keyword dictionary work out of the box. For free-form Chinese, [enable the optional local translator](docs/guide.md#translation).

## Compatibility and privacy

Version 0.1.0 supports complete SD 1.5-style checkpoints. Tested with DreamShaper 8 and Anything V5. SDXL, FLUX, standalone LoRAs, video and image editing are outside this release. See [verified setup, performance and limitations](docs/guide.md#tested).

Generation uses local files. The service listens on `127.0.0.1`. PictLark includes no analytics, hosted image API or automatic model downloads. Use a trusted PC and a trusted ComfyUI environment. Local programs can access the service. Avoid forwarding its port. Paths, history, prompts and images belong in your private data folder.

## License

PictLark uses [GPL-3.0-only](LICENSE). The Windows launcher statically links Microsoft's WebView2 loader under the [Microsoft WebView2 SDK Linking Exception](EXCEPTION), an additional permission under GPLv3 section 7 for the marked desktop sources. The Windows ZIP includes the corresponding PictLark source, build files and third-party notices.

[Build from source](docs/build.md) · [Changes](CHANGELOG.md) · [Security](SECURITY.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)
