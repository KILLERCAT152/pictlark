# Build and test · 构建与测试

## Browser · 网页版

From the source directory, use Windows x64 and a regular Python 3.12+ installation. No pip or Node packages are needed to serve the UI or run the unit tests. The renderer uses a separate, configured ComfyUI environment.

在源码目录中使用 Windows x64 和常规安装的 Python 3.12 或更新版本。界面和单元测试只依赖 Python 标准库。绘图使用单独配置的 ComfyUI 环境。

~~~powershell
python -B -m unittest discover -s tests -v
python -B main.py
~~~

Use `python -B main.py --serve` to print the loopback URL, then stop with Ctrl+C. Options include `--data-dir <folder>` and `--port <number>`. A fresh copy of the source can be tested without a GPU using the unit tests. Tests use temporary settings and simulated checkpoints. They do not measure real image quality.

使用 `python -B main.py --serve` 可仅启动本机服务并显示地址，按 Ctrl+C 停止。可传入 `--data-dir <目录>` 和 `--port <端口>`。单元测试使用临时配置和模拟模型，不要求显卡。实际出图需要另行验证。

## Desktop · 桌面版

Use a clean working folder. Name the source checkout `01-Source` and place the private runtime alongside it. Use an x64 Developer PowerShell with MSVC, the Windows SDK, and a full 64-bit Python 3.12 installation including Tk. Extract the [WebView2 1.0.2903.40 NuGet package](https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.2903.40) under `02-Runtime\webview2-sdk`. The SDK folder must contain `build\native\include` and `build\native\x64\WebView2LoaderStatic.lib`.

使用独立工作目录，将源码文件夹命名为 `01-Source`。在同级放置运行环境。需要带 MSVC 和 Windows SDK 的 x64 开发者 PowerShell，以及包含 Tk 的完整 64 位 Python 3.12。将上述版本的 WebView2 NuGet 包解压至 `02-Runtime\webview2-sdk`，确保包含上述头文件目录和静态库。

Run from the folder containing `01-Source`. 请在 `01-Source` 的上一级目录执行。

~~~powershell
py -3.12 -B .\01-Source\desktop\runtime.py .\02-Runtime\python
.\01-Source\desktop\build.ps1 -Sdk .\02-Runtime\webview2-sdk
py -3.12 -B .\01-Source\tools\package.py
~~~

The packaging script reads an explicit source list, the two launchers and the private, standard-library-only Python copy. It writes ZIPs and SHA-256 checksums to `04-Releases`. Always start with a clean Python copy. Inspect archive contents before sharing. Code changes require updating the allowlist if they introduce new files.

打包脚本仅收录清单中的源码、两个入口和单独复制的标准库 Python，压缩包与 SHA-256 校验值保存在 `04-Releases`。请从干净的 Python 副本构建，分享前复查文件清单。新增源码文件需同步更新打包清单。

## Manual release check · 发布前手测

- Extract to a new writable folder. Launch both clients and change the language twice. Confirm the empty library and the first-run paths. / 在新的可写目录解压，检查两个入口、语言切换、空白作品库和初始路径。
- Configure a trusted checkpoint. Generate three pictures with different seeds. Reopen their PNGs. Test cancel, reuse, favorites and removal. / 配置可信模型，连续生成三张不同种子的图片，重新打开 PNG，验证取消、复用、收藏与移除。
- In a temporary profile, make a previously used checkpoint unavailable. Reopen a past session. Check that generation waits for manual selection. / 在临时配置中让旧模型不可用，重开历史会话，确认手动选择新模型之前无法继续生成。
- Drop a photo, verify orientation, resize, redraw and drag the comparison divider. Clear it and generate from text again. Reuse a past record and check that no reference is restored. / 拖入照片，核对方向和比例，重绘后拖动对比分界线。移除后再文生图，复用历史记录时确认不会恢复原图。
- Check that the archive excludes settings, logs, local paths, model weights and the private library. / 确认发布包不包含个人设置、日志、个人路径、模型权重与私人作品库。
