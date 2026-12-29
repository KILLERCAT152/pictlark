# PictLark · 本地 AI 生图工作台

[![Windows + Ubuntu CI](https://github.com/KILLERCAT152/pictlark/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/KILLERCAT152/pictlark/actions/workflows/ci.yml)
[下载发行版](https://github.com/KILLERCAT152/pictlark/releases) · [反馈问题](https://github.com/KILLERCAT152/pictlark/issues) · [English](README.md) · [安装与排错](docs/guide.zh-CN.md)

**写一句话生成图片，也能拖入一张图重新创作。** 可切换 **SDXL、FLUX.1 / FLUX.2、Qwen-Image、Z-Image-Turbo 和 SD 1.5**。直接使用本机已有的 ComfyUI 模型，自动匹配尺寸、步数和引导强度，无需搭节点或填写 API 密钥。

[下载 Windows 版](https://github.com/KILLERCAT152/pictlark/releases/latest) · [试试图生图](docs/guide.zh-CN.md#reference) · [查看模型搭配](docs/guide.zh-CN.md#models)

![PictLark 中文界面，展示参考图、裁切预览与重绘强度](docs/studio-zh.png)

*图中用自带山景演示参考图预览，右侧根据测试电脑的可用资源提示 SDXL 的内存风险。*

## 生成第一张图

1. 准备一套能正常出图的 [ComfyUI](https://github.com/Comfy-Org/ComfyUI)、它使用的 Python 3.12 或更高版本，以及可信的 `.safetensors` 权重。可以关掉 ComfyUI 窗口，工作台会单独调用内置节点。
2. 将 **PictLark-0.3.0-Windows-x64.zip** 完整解压到可写目录。双击 **PictLark.exe** 或 **PictLark Web.cmd**。源码用户可在仓库目录用 Python 3.12 或更高版本运行 `python -B main.py`。
3. 在**本机设置 → 运行环境**选择 ComfyUI 目录和它的 Python。在**图片模型**添加单文件目录，或选择存放分离组件的根目录。点击**重新扫描**。只有一套匹配组件会自动组合，有多套时请用**添加组合**手动选。回到**运行环境**测试后保存。
4. 选好模型，尝试输入“一只橘猫坐在窗边看雨，温暖的灯光”。显存有限时，建议先选 SD 1.5、正方形、1 张，开启**低显存模式**。按 **Ctrl+Enter** 生成，到**作品库**或**打开作品目录**查看 PNG。

便携包内含界面运行环境和源码。ComfyUI、绘图依赖、图片模型与可选翻译组件需单独准备。无需 API 密钥。

## 用现有图片重新创作

拖入或粘贴一张 PNG、JPEG 或 WebP，也可以在示例或作品中选择**用作参考图**。描述你想要的成图，确认裁切范围，点击**重绘图片**。想保留原构图，先试 **35%**。想变化明显，试试 **70%**。生成后打开**对比**，拖动分界线看变化。

Windows 桌面版和本地网页版共用作品库与任务队列，可随时切换中英文。参考图只用于当前窗口和本机绘图任务，作品库只记录成图和生成信息。[查看限制与隐私说明](docs/guide.zh-CN.md#reference)

## v0.3.0 图片模型

| 模型家族 | 需要准备 | 验证范围 |
| --- | --- | --- |
| SDXL，含兼容的 Illustrious、NoobAI、Pony | 内含双文本编码器和 VAE 的完整 SDXL 基础模型 | 离线测试 |
| FLUX.1 Dev / Schnell、FLUX.2 Dev / Klein 4B / 9B | 主模型、对应的一个或两个文本编码器和 VAE | 离线测试 |
| Qwen-Image、Qwen-Image 2.1 Turbo | 每代各自匹配的主模型、视觉语言编码器和 VAE | 离线测试，另核验了 2.1 Turbo 真实文件头 |
| Z-Image-Turbo | 主模型、Qwen3 4B 和兼容的 16 通道 VAE | 离线测试 |
| SD 1.5 | 内含文本编码器和 VAE 的完整模型 | 文生图已在本机显卡出图，图生图做了离线测试 |

工作流依据 ComfyUI 0.46.0 内置接口适配。离线测试覆盖组件匹配、参数和节点调用，尚不能证明真实出图质量或硬件需求。详见[文件搭配与参数](docs/guide.zh-CN.md#models)和[验证范围](docs/guide.zh-CN.md#tested)。欢迎[反馈实测结果](https://github.com/KILLERCAT152/pictlark/issues)，提交前请隐藏个人路径。

## 提示词、作品与隐私

- Qwen-Image 和 Z-Image 直接接收中文。SD 和 FLUX 可使用内置词典或[可选离线翻译](docs/guide.zh-CN.md#translation)。联网配置需要主动确认，依赖安装在独立环境。
- **画质优化负面词**默认开启，仅在使用 SD 1.5 或 SDXL 且未填写反向提示词时生效。**写入 PNG 参数元数据**默认关闭。开启后，图片会通过 UTF-8 iTXt 保存模型名、提示词和参数，分享图片的人也能读取。
- 选择七种比例和六种风格，每批最多逐张生成四张。支持收藏、复用参数和继续描述。继续描述会重新生成图片。移除作品库记录会保留磁盘原图。
- 生图只使用本地文件，服务监听 `127.0.0.1`。请使用可信的电脑和 ComfyUI 环境，避免转发端口，妥善保管运行数据与作品目录。应用不收集遥测数据，不会自动下载生图模型。

## 许可证

PictLark 采用 [GPL-3.0-only](LICENSE)。Windows 启动器静态链接微软 WebView2 加载器。已标注的桌面源码按 GPL 第 3 版第 7 条附加 [Microsoft WebView2 SDK Linking Exception 链接例外](EXCEPTION)。Windows 压缩包内含对应的 PictLark 源码、构建文件及第三方声明。

[源码构建](docs/build.md) · [更新记录](CHANGELOG.md) · [参与项目](CONTRIBUTING.md) · [安全反馈](SECURITY.md) · [行为准则](CODE_OF_CONDUCT.md) · [第三方说明](THIRD_PARTY_NOTICES.md)
