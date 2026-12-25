# Windows 使用指南

[English](guide.md) · [返回首页](../README.zh-CN.md) · [反馈问题](https://github.com/KILLERCAT152/pictlark/issues)

将整个 Windows 压缩包解压到可写目录。双击 **PictLark.exe** 打开桌面窗口，或双击 **PictLark Web.cmd** 打开本地网页。桌面窗口需要 [WebView2 运行时](https://developer.microsoft.com/microsoft-edge/webview2/)。两个入口共用设置和作品库。使用源码时，在仓库目录用 Python 3.12 或更高版本执行 `python -B main.py`。

<a id="paths"></a>
## 第一次配置

请先准备能正常生图的 [ComfyUI](https://docs.comfy.org/installation/comfyui_portable_windows)，选择可信的 Python 和模型，分享作品前查看模型许可。可先关闭其他绘图软件释放资源。PictLark 会单独启动绘图进程，无需额外开启 ComfyUI 服务。

在**本机设置 → 运行环境**检查以下三项。工作台会尝试从 `COMFYUI_HOME` 和常见的便携包目录自动查找，也支持部分 `ComfyUI-aki-*` 目录结构。

| 设置项 | 选择方法 |
| --- | --- |
| ComfyUI | 选择包含 `main.py`、`nodes.py` 和 `comfy` 的文件夹 |
| Python | 选择 ComfyUI 使用的 `python_embeded/python.exe` 或 `venv/Scripts/python.exe`，需要已装好 PyTorch 的 Python 3.12 或更新版本 |
| 作品目录 | 建议保留默认的 `03-Output`。请选择可写目录，并避开 ComfyUI、模型、源码与运行环境 |

**测试环境**会检查核心文件、Python 版本、PyTorch、CUDA 和模型扫描结果，不加载模型权重，也不会保存配置。便携包自带的 Python 只负责界面，不能用于绘图。显存有限时，先试 SD 1.5、一张 512 × 512，打开**低显存模式**，由 CPU 解码图片。资源提示根据可用内存、显存和文件大小估算。减少步数能节省时间，但难以降低加载大模型时的内存峰值。

<a id="models"></a>
## 图片模型

打开**本机设置 → 图片模型**，或点击“本地模型”旁的**管理模型**。只使用可信的 `.safetensors` 文件。扫描仅读取文件头，会统计跳过的文件并给出原因。文件头不能证明权重来源、训练方式、许可或整个文件的完整性。

- **单文件模型目录**直接选择存放完整 SD 1.5 或 SDXL 基础模型的文件夹。SDXL 需包含 2048 维交叉注意力特征、双文本编码器和 VAE。符合条件的 Illustrious、NoobAI、Pony 会标为 SDXL。当前流程不适用精修、局部重绘或单独的 LoRA 权重。
- **分离式模型根目录**选择下列组件目录的上一级。两种目录各可填最多 12 行，每行一个文件夹。工作台也会扫描 `ComfyUI/models`、有效 ComfyUI 目录旁的 `comfy-models`，以及已配置的 `checkpoints` 的同级组件目录。不会移动模型或更改 ComfyUI 的 YAML 文件。

~~~text
models/
  checkpoints/       SD 1.5、SDXL 完整模型
  diffusion_models/  主模型，也可用 unet/
  text_encoders/     文本编码器，也可用 clip/
  vae/               图像解码器
~~~

1. 点击**重新扫描**。组件匹配且唯一时会自动组合。若组件缺失或有多个候选，展开提示查看详情。
2. 点击**添加组合**。选择架构、主模型、界面要求的一个或两个文本编码器和 VAE。同名文件会显示目录编号和相对位置。文件名未注明 Turbo 时，请先核对模型说明，再确认版本。
3. 可选填组合名称。点击**加入列表**，选择默认模型，再点**保存设置**。移除自定义组合会保留本地文件。若只剩唯一一套匹配的组件，自动扫描可能再次列出它。
4. 在创作页切换**本地模型**。工作台会保留比例，更新实际尺寸和采样参数。移动文件后要重新选择。默认模型失效或组合不完整时，先修正设置再生成。

| 架构 | 文本编码器 | VAE | 步数 / CFG | FluxGuidance |
| --- | --- | --- | --- | --- |
| SD 1.5 | 内置 | 内置 | 20 / 7 | — |
| SDXL | 内置双编码器 | 内置 | 25 / 6 | — |
| FLUX.1 Dev | CLIP-L + T5-XXL | FLUX.1 AE | 20 / 1 | 3.5 |
| FLUX.1 Schnell | CLIP-L + T5-XXL | FLUX.1 AE | 4 / 1 | — |
| FLUX.2 Dev | 内含 Tekken 分词器的 Mistral 3 Small | FLUX.2 VAE | 20 / 1 | 4 |
| FLUX.2 Klein 4B / 9B | 分别使用 Qwen3 4B / 8B | FLUX.2 VAE | 4 / 1 | — |
| Qwen-Image | Qwen2.5-VL 7B | Qwen-Image 16 通道 | 50 / 4 | — |
| Qwen-Image 2.1 Turbo | Qwen3-VL 8B | Qwen 2.1 RGBA 64 通道 | 8 / 1 | — |
| Z-Image-Turbo | Qwen3 4B | 兼容 FLUX.1 的 AE | 8 / 1 | — |

SD 1.5 的方图为 512 × 512，横竖图长边最高 768。其他架构的方图为 1024 × 1024，另有六种相近像素量的横竖尺寸。表内为建议起点。Klein 默认值适用于蒸馏版，Base 权重请按模型说明调整。Turbo 与其他微调版本可能共享相同的文件头结构，请核对实际版本。

## 提示词与导出

Qwen-Image 和 Z-Image 原样接收中文。使用 SD 和 FLUX 时可输入英文、使用内置词典或启用[离线翻译](#translation)。词典未识别较多细节时，界面会提示。**继续描述**是在原描述基础上重新生成图片，无法精确保留原图像素或人物长相。

在**高级设置**中，**画质优化负面词**默认开启，仅在 SD 1.5 和 SDXL 的反向提示词为空时生效。固定 CFG 的模型会禁用手填反向提示词。**写入 PNG 参数元数据**默认关闭，开启后会在未压缩的 UTF-8 iTXt 块 `PictLark` 中保存模型名、架构、原始和实际提示词、种子、尺寸、步数、CFG、适用的引导强度、风格、采样器及调度器。收到图片的人也能读取。复用历史作品时不会自动开启。

<a id="translation"></a>
## 离线翻译

在**本机设置 → 离线翻译**查看状态。配置验证成功后立即生效，正常绘图不会自动下载翻译组件。

1. 选择带有 `venv` 与 `ensurepip` 的普通 Python 3.12 或更新版本。留空时会查找当前解释器、Windows 注册的 Python 和 PATH 中的解释器，排除便携包精简版与已配置的 ComfyUI 环境。找不到时可点击**浏览**选择常规安装的 Python。
2. **仅用本地文件**需要官方 [Argos 中译英 1.9 文件](https://argos-net.com/v1/translate-zh_en-1_9.argosmodel)。另需已配置的独立环境，或在 `02-Runtime/translation/wheels` 放入匹配的 CTranslate2、SentencePiece 及其依赖的 wheel 包。复用已有独立环境时，Python 输入框留空。
3. **一键配置…**会先要求确认，再从 PyPI 下载依赖。如果未选本地文件，还会下载约 74.5 MB 的翻译模型。取消确认不会联网。
4. 安装器会核对翻译包的 SHA-256，在 `02-Runtime/translation` 内安装二进制依赖，并执行一次 CPU 翻译自检。通过后才会切换配置，失败时保留原有配置。0.1 版已配置的翻译仍可使用。只用英文或原生中文模型时可以跳过。

## 常见问题

| 现象 | 建议 |
| --- | --- |
| 模型没有出现 | 核对选择的是单文件目录还是组件根目录，查看跳过原因和组件对照表。暂不支持 GGUF 和独立 LoRA |
| 缺少内置节点 | 选用支持该模型的 ComfyUI 版本，或切换到 SD 1.5、SDXL。新节点只在选用对应模型时加载 |
| 加载失败 | 核对权重版本、量化支持及 VAE，在本机查看 `02-Runtime/engine/engine.log` |
| 内存风险提示 | 关闭其他占用显存的程序，先用小模型生成一张。系统资源紧张时暂停 |
| 翻译不可用 | 检查 Python、翻译模型版本和依赖，暂时可用英文关键词 |
| 找不到作品 | 移动原图会使记录失效。从作品库移除记录会保留磁盘上的 PNG |
| 无法保存 | 检查目录权限与剩余空间，使用独立的作品目录 |

请妥善保管 `02-Runtime` 与 `03-Output`。这些目录含有路径、日志、WebView 数据、SQLite 作品库和原图。普通源码仓库会将数据放在 `local`，名为 `01-Source` 的源码目录默认使用其上一级，也可以传入 `--data-dir`。绘图进程空闲 90 秒后退出。没有进行中的工作、桌面窗口或浏览器心跳时，服务在 10 分钟后退出。`--serve` 可保持运行。本机服务只适合可信电脑，请勿转发端口。

<a id="tested"></a>
## 验证范围

在 Windows x64、RTX 4060 Laptop（8 GB）、16 GB 内存、ComfyUI 0.46.0 环境中，v0.2.0 已用低显存模式分两次实际生成 SD 1.5 图片。两次均为 512 × 512、8 步、CFG 7。DreamShaper 8 使用中文和已有离线翻译，开启 UTF-8 参数记录。Anything V5 使用英文，关闭参数记录。短测验证了出图和 PNG 写入流程，不能用于评价画质。

SDXL、FLUX、Qwen-Image、Z-Image 已做离线文件头与工作流测试。另已读取真实 Qwen-Image 2.1 Turbo INT8、Qwen3-VL 8B W4A8 和 BF16 VAE 的文件头。三份文件合计约 13.27 GiB，因本机资源紧张未运行 Qwen 推理。其他架构、量化格式和 ComfyUI 版本仍需要社区实测反馈。
