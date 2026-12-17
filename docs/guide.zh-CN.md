# Windows 使用指南

[English](guide.md) · [返回首页](../README.zh-CN.md)

## 开始前

将整个压缩包解压到可写入的文件夹。桌面窗口使用 [Microsoft Edge WebView2 运行时](https://developer.microsoft.com/microsoft-edge/webview2/)，初始化失败时会尝试默认浏览器。也可以直接双击 `PictLark Web.cmd`。

请先确认你的 ComfyUI 能单独生成一张 SD 1.5 图片。如果还没装，可参考 [ComfyUI 的 Windows 便携版说明](https://docs.comfy.org/installation/comfyui_portable_windows)。可以从可信的模型来源，例如 [DreamShaper 8 模型页](https://huggingface.co/Lykon/dreamshaper-8)，查看许可证并获取**单文件完整 SD 1.5 模型**。请避开拆分的 Diffusers 组件。

<a id="paths"></a>
## 第一次填写路径

工作台会查看 `COMFYUI_HOME` 和软件附近、用户主目录下的几个常见位置。如果没找到，点击**本机设置**手动选择。以下是示例，请将 `C:\AI` 换成自己电脑的实际位置。

| 设置项 | 路径示例 | 如何判断 |
| --- | --- | --- |
| ComfyUI 目录 | `C:\AI\ComfyUI_windows_portable\ComfyUI` | 打开后能看到 `main.py`、`nodes.py` 和 `comfy` |
| Python 解释器 | `C:\AI\ComfyUI_windows_portable\python_embeded\python.exe` | 用原来能运行 ComfyUI 的 Python。Windows 要求 3.12 或更高版本 |
| 模型目录 | `C:\AI\ComfyUI_windows_portable\ComfyUI\models\checkpoints` | 选择放模型的文件夹。每行一个，最多 12 个。请勿选择整个磁盘 |
| 原图保存目录 | 建议保留默认的 `03-Output` | 要有写入权限，且与源码、运行环境、模型、Python 和 ComfyUI 分开 |

如果 ComfyUI 使用虚拟环境，选择该环境的 `Scripts\python.exe`。工作台自带的 Python 仅用于运行界面。更换模型目录时，先将默认模型改为**自动选择**并保存，再到本机设置指定默认模型。模型用完整路径区分，同名模型带序号，鼠标悬停可查看路径。

## 保存前先测试

在**本机设置**填好路径后，点击**测试环境**。程序检查 ComfyUI 核心文件、Python 版本、能否导入 PyTorch 和 CUDA 是否可用。只选择可信的解释器。测试不加载模型权重，也不保存设置。Python 低于 3.12 时会跳过 PyTorch 和 CUDA 检查。

扫描只读取模型文件头，同一个文件只统计一次。被跳过的模型会按原因汇总，包括非完整 SD 1.5 模型、缺少内置 VAE、文件头损坏和无法读取。如果没有可用模型，保存失败时会保留之前的配置。自动发现兼容常见 `ComfyUI-aki-*` 秋叶整合包，也支持再嵌套一层同名文件夹。

<a id="translation"></a>
## 中文输入与语言切换

点击顶栏的 **EN** 或 **中文** 切换界面。新用户初次打开时跟随浏览器语言，手动选择会保留到下次启动。界面语言与提示词处理互相独立。

公开包的简易词典能识别部分中文主体和风格，如果漏掉较多细节，输入框附近和作品详情会显示提示。可以查看实际使用的英文描述，再补充关键词。本地翻译会接收完整句子，仍可能出现翻译偏差。经常用中文长句的用户，可以选装本地翻译。若**本机设置**已显示**本地翻译**，可直接跳过。

请使用带有 `venv` 和 `pip` 的独立 Python 3.12。在源码文件夹（便携包内的 `01-Source`）打开 PowerShell，依次运行下列命令。只在安装时下载依赖及约 74.5 MB 的翻译包，不改动 ComfyUI 依赖。

~~~powershell
py -3.12 -m venv .venv-zh
.\.venv-zh\Scripts\python.exe -m pip install ctranslate2==4.6.2 sentencepiece==0.2.1
.\.venv-zh\Scripts\python.exe -B tools\setup_chinese.py --download
~~~

已有 [Argos 中译英 1.9 翻译包](https://argos-net.com/v1/translate-zh_en-1_9.argosmodel)时，将最后一条命令的 `--download` 改为 `--archive "C:\实际路径\translate-zh_en-1_9.argosmodel"`。程序会核对 SHA-256 并完成翻译自检后才写入配置。关闭所有窗口，等待约 10 分钟后重开，在**本机设置**确认显示**本地翻译**。如果移动了翻译环境，需要重新运行配置命令。

## 常见问题

| 现象 | 处理方式 |
| --- | --- |
| 提示需要配置 | 检查每个路径。如果原模型移动了，重新选择默认模型并保存 |
| 找不到模型 | 核对单个 `.safetensors` 中是否包含 SD 1.5 的 CLIP、UNet 和 VAE。文件头通过检查仍可能在加载时出错 |
| 绘图引擎退出 | 检查所选 ComfyUI 的 Python 版本、PyTorch 和显卡驱动。在本机查看 `02-Runtime/engine/engine.log` |
| 显存不足 | 关闭其他绘图程序，选择 512 × 512、1 张，打开低显存模式 |
| 中文理解偏差 | 尝试示例或英文关键词，也可启用本地翻译。自动翻译可能遗漏细节 |
| 作品库找不到图片 | 检查原图是否被移动，作品库会按原路径找图 |
| 保存失败 | 确认可用空间和文件夹权限，选择源码和运行环境以外的文件夹 |

`02-Runtime` 存放个人设置、日志、桌面浏览器数据和作品库索引，`03-Output` 默认按日期保存 PNG。普通源码目录会把以上两个文件夹放入 `local`。当源码文件夹名为 `01-Source` 时，数据放在其上一级目录。可用 `--data-dir` 手动指定。没有活动桌面窗口和绘图任务，且连续 10 分钟没有收到界面状态请求时，服务自动退出。以 `--serve` 启动时需要按 Ctrl+C 退出。

<a id="tested"></a>
## 本机实测

测试电脑为 Windows x64、RTX 4060 笔记本显卡（8 GB）、16 GB 内存、ComfyUI 0.46.0、绘图环境 Python 3.13.11。使用 DreamShaper 8、低显存模式、512 × 512、20 步、CFG 7、DPM++ 2M 和 Karras。以下仅为一次连续生成的实测数据。

| 画面 | 种子 | 服务端耗时 |
| --- | ---: | ---: |
| 雨窗橘猫，中文本地翻译，首次加载 | 93081 | 28.47 秒 |
| 海岛灯塔，英文 | 93082 | 10.55 秒 |
| 雪林木屋，英文 | 93083 | 10.81 秒 |

三张图均可重新打开，通过像素检查。测试前可用内存 6,043 MiB，尚未验证只剩 3 GB 可用内存时的冷启动。测试浏览器拦截了页面外部请求，绘图进程限制了 Python 的外连。测试没有关闭整台电脑的网络。应用面向可信的本机环境，未做系统级沙箱隔离。不同硬件、驱动和模型的效果和速度可能不同。
