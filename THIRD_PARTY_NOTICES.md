# Third-party notices · 第三方说明

PictLark application code is provided under [GPL-3.0-only](LICENSE). Third-party components and model weights retain their own terms. PictLark is an independent project.

PictLark 应用代码采用 [GPL-3.0-only](LICENSE)。第三方组件和模型各自遵循原有许可。本项目独立开发。

| Component / 组件 | Use / 用途 | Distribution / 分发情况 |
| --- | --- | --- |
| [CPython](https://www.python.org/) | Local UI service / 界面服务 | Windows ZIP includes a reduced CPython distribution, omitting development tools, pip and site packages. Its license is at `02-Runtime/python/LICENSE.txt`. Tk terms are in `02-Runtime/python/tcl/tk8.6/license.terms`. / 便携包内含精简版 Python，许可文件位于上述路径 |
| [WebView2 SDK](https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.2903.40) | Native Windows window / Windows 桌面窗口 | Statically linked loader, [Microsoft notice](docs/licenses/WebView2.txt). WebView2 Runtime is installed separately. / 静态链接加载器，系统运行时单独安装 |
| [ComfyUI](https://github.com/Comfy-Org/ComfyUI) | Built-in generation nodes / 内置绘图节点 | External installation with its own dependencies. / 使用用户已有安装和依赖 |
| [Argos zh→en 1.9](https://github.com/argosopentech/argospm-index), [CTranslate2](https://github.com/OpenNMT/CTranslate2), [SentencePiece](https://github.com/google/sentencepiece) | Optional CPU translation / 可选 CPU 翻译 | Installed separately. The Argos package credits the original OPUS-MT model under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), Jörg Tiedemann and Santhosh Thottingal, *OPUS-MT — Building open translation services for the World* (2020). The setup helper preserves its README. / 按需安装并保留模型作者说明 |

## WebView2 linking · WebView2 链接说明

The marked desktop sources carry the [Microsoft WebView2 SDK Linking Exception](EXCEPTION) under GPLv3 section 7. The Windows build links `WebView2LoaderStatic.lib`. The additional permission covers those sources only. It preserves the duty to supply PictLark's corresponding source under section 6. The Microsoft [license](docs/licenses/WebView2.txt) and [notices](docs/licenses/WebView2-NOTICE.txt) remain in force.

标有例外声明的桌面源码按 GPL 第 3 版第 7 条附加 [Microsoft WebView2 SDK Linking Exception](EXCEPTION)。Windows 构建静态链接 `WebView2LoaderStatic.lib`。例外仅覆盖相应源码，仍须按第 6 条提供 PictLark 的对应源码。微软的[许可](docs/licenses/WebView2.txt)与[第三方声明](docs/licenses/WebView2-NOTICE.txt)继续适用。

## Example images · 示例图

The three example PNGs were generated locally. The mountain landscape and rainy-window cat used DreamShaper 8. The fox used Anything V5 (PrtRE). [Example prompts, seeds and sampling settings](web/examples/catalog.json) are included to help reproduce them. The app and downloadable archives include no generation checkpoints. Check the license of the specific model you use, including [DreamShaper 8](https://huggingface.co/Lykon/dreamshaper-8), before distributing weights or using outputs.

三张示例图均在本机生成。日出云海和雨窗橘猫使用 DreamShaper 8，枫林赤狐使用 Anything V5 (PrtRE)。仓库保留[提示词、种子与采样参数](web/examples/catalog.json)，方便复现。程序和压缩包均未附带绘图模型，使用生成内容或分发模型前请核对实际模型的许可。
