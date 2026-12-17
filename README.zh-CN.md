# PictLark · 本地 AI 生图工作台

[English](README.md) · [安装与排错](docs/guide.zh-CN.md) · [参与项目](CONTRIBUTING.md)

输入一句话，用电脑上已有的 SD 1.5 模型生成图片。桌面版和本地网页版共用同一个作品库和绘图任务。界面可在简体中文与英文之间切换。

![PictLark 中文界面，展示日出云海示例和右侧生成参数](docs/studio-zh.png)

## 生成第一张图

**需要提前准备**一套可以正常生图的 [ComfyUI](https://github.com/Comfy-Org/ComfyUI)、它使用的 Python 解释器（Windows 需要 3.12 或更高版本），以及完整的 SD 1.5 文生图模型（`.safetensors` 文件）。当前实测环境为 Windows x64 与 NVIDIA 显卡。可以先关掉 ComfyUI 窗口，工作台会单独调用它的内置节点。

1. 将 `PictLark-0.1.0-Windows-x64.zip` **完整解压**到有写入权限的文件夹。双击 **PictLark.exe** 打开桌面版，或双击 **PictLark Web.cmd** 打开网页版。下载源码的用户可在源码目录用 Python 3.12 或更高版本运行 `python -B main.py`。
2. 点击左下角的**本机设置**，核对 ComfyUI 目录、Python 解释器和模型目录，保留默认原图保存位置。先点**测试环境**查看 Python、PyTorch、CUDA 和模型扫描结果，再点**保存设置**。[查看路径示例](docs/guide.zh-CN.md#paths)。
3. 点击**雨窗橘猫**，或输入“一只橘猫坐在窗边看雨，温暖的灯光”。第一次建议选择正方形、1 张，开启**低显存模式**。点击**生成图片**或按 **Ctrl+Enter**。
4. 在**作品库**查看图片，或点击**打开作品目录**找到 PNG 原图。移除作品库记录会保留磁盘原图。

便携包内含工作台、源码和运行界面所需的 Python。ComfyUI、绘图依赖和模型由用户自行准备。无需 API 密钥。点右上方的 **EN** 可切换为英文。

## 能做什么

- 根据显存和可用内存推荐低显存模式，开启后由 CPU 解码图像。绘图进程空闲 90 秒后自动退出。本机服务留出 10 分钟空闲时间，方便切换浏览器标签页。
- 提供六种风格、七种比例。展开高级设置可调整种子、步数、提示词引导强度和反向提示词。每次最多生成四张，逐张执行。
- 支持收藏、复用参数、取消任务和继续描述。**继续描述**会把新要求补进上一条描述后重新生成，无法精确保留原图像素或人物长相。
- 英文提示词可直接使用。公开包自带中文示例与简易词典。需要自由输入中文长句时，可[启用可选的离线翻译](docs/guide.zh-CN.md#translation)。

## 支持范围与隐私

0.1.0 版支持完整的 SD 1.5 类模型，已实测 DreamShaper 8 和 Anything V5。暂不支持 SDXL、FLUX、单独的 LoRA、视频和原图编辑。[查看测试配置、耗时和局限](docs/guide.zh-CN.md#tested)。

绘图使用本地文件，服务只监听 `127.0.0.1`。工作台没有用户追踪、云端生图接口或自动模型下载。请使用可信的电脑和 ComfyUI 环境。本机其他程序可能访问这项服务，请勿转发端口。请妥善保管含有路径、提示词、历史和原图的个人数据目录。

## 许可证

PictLark 采用 [GPL-3.0-only](LICENSE)。Windows 启动器静态链接微软 WebView2 加载器。已标注的桌面源码按 GPL 第 3 版第 7 条附加 [Microsoft WebView2 SDK Linking Exception 链接例外](EXCEPTION)。Windows 压缩包内含对应的 PictLark 源码、构建文件及第三方声明。

[源码构建](docs/build.md) · [更新记录](CHANGELOG.md) · [安全反馈](SECURITY.md) · [行为准则](CODE_OF_CONDUCT.md) · [第三方说明](THIRD_PARTY_NOTICES.md)
