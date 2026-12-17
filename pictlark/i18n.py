"""Translations for messages emitted by the local renderer and HTTP layer."""

EN = {
    "路径不正确。": "Invalid path.",
    "请选择本机的绝对路径。": "Choose an absolute path on this computer.",
    "最多支持 12 个模型目录。": "Choose up to 12 model folders.",
    "请选择存放作品的文件夹。": "Choose a folder for your images.",
    "请选择具体的模型目录，不能选择整个磁盘。": "Select a specific model folder, not an entire drive.",
    "请选择 ComfyUI 的 Python 解释器。": "Select the Python executable used by your ComfyUI installation.",
    "请选择含 main.py 和 nodes.py 的 ComfyUI 文件夹。": "Select the ComfyUI folder containing main.py and nodes.py.",
    "请检查模型目录，确保文件夹存在。": "Check that all checkpoint folders exist.",
    "作品目录不能放在模型、ComfyUI 或 Python 目录内。": "Choose an output folder outside your models, ComfyUI and Python directories.",
    "模型标识无效。": "Invalid model ID.",
    "未找到完整的 SD 1.5 文生图模型。": "No complete SD 1.5 text-to-image checkpoints found.",
    "默认模型已找不到，请检查并重新选择。": "The previous model was not found. Check your folders and choose a new default.",
    "原模型已找不到，请指定新模型，或选择「自动选择」后保存。": "The selected checkpoint is missing. Pick a different default or choose Automatic before saving.",
    "请将作品保存在项目源码和运行环境以外的目录。": "Choose an output folder outside the source code and runtime folders.",
    "未识别中文描述，请补充英文关键词。": "Add English keywords or configure the optional offline Chinese translator.",
    "无效操作。": "Invalid action.",
    "生成参数超出可用范围。": "Check the range of your generation parameters.",
    "文本长度或格式有误。": "Check the text length and format.",
    "作品不存在或已移除。": "This image is missing or has been removed from the gallery.",
    "请检查本机设置。": "Please review your local configuration.",
    "生成中，请稍后再试。": "A render is already in progress. Please try again later.",
    "未找到所选模型，请在设置中检查路径。": "Model unavailable. Check the path in Settings.",
    "请输入画面描述。": "Enter a prompt.",
    "续写内容过长，请缩短首段或用逗号分隔。": "The prompt is too long. Shorten the first clause or add commas.",
    "正在检查环境，请稍后再试。": "Environment check in progress. Try again shortly.",
    "无效会话。": "Invalid session.",
    "不支持该分辨率。": "This resolution is not supported.",
    "写入作品失败，请检查目录权限和剩余空间。": "Could not save the image. Check folder access and available disk space.",
    "找不到绘图环境的 Python，请检查设置中的 Python 路径。": "Python not found. Check the Python path in Settings.",
    "找不到 ComfyUI 内置节点，请选择包含 nodes.py 的目录。": "Select the ComfyUI folder containing nodes.py.",
    "缺少 engine_worker.py，请检查应用文件是否完整。": "The installation is missing engine_worker.py.",
    "本地绘图引擎正在工作，请等待当前任务完成。": "Please wait for the current render to finish.",
    "已取消生成。": "Generation cancelled.",
    "请在已配置的模型目录中选择有效的 .safetensors 文件。": "Select a valid .safetensors file from a configured checkpoint folder.",
    "图片宽高需为 8 的倍数，且至少为 16。": "Width and height must be multiples of 8 and at least 16 pixels.",
    "请检查采样步数、提示词引导强度和种子。": "Check steps, CFG scale and seed.",
    "本地绘图引擎长时间无响应，请查看 engine.log。": "The renderer stopped responding. Check engine.log.",
    "本地绘图引擎已退出，请检查 Python 环境和 engine.log。": "Renderer exited. Check your Python environment and engine.log.",
    "显存不足，请开启低显存模式或降低分辨率。": "Out of GPU memory. Enable low VRAM mode or choose a smaller size.",
    "引擎未返回指定尺寸的 PNG 图像。": "The renderer did not return a PNG of the requested size.",
    "正在准备绘图": "Preparing render",
    "正在启动本地绘图引擎": "Starting local renderer",
    "正在加载本地模型": "Loading checkpoint",
    "正在理解提示词": "Processing prompt",
    "正在解码图像": "Decoding image",
    "生成完成": "Generation complete",
    "请求格式不正确。": "Malformed request.",
    "无法打开文件选择器，请手动填写路径。": "File picker unavailable. Enter the path manually.",
    "选择窗口已打开。": "A file picker is already open.",
    "无法打开，请检查默认浏览器或文件夹路径。": "Check your default browser or folder path.",
    "操作未完成，请检查目录权限和本机设置。": "Operation failed. Please check directory access and local settings.",
    "禁止访问。": "Access denied.",
    "未找到。": "Not found.",
}


def tr(text, en):
    if not text or not en:
        return text
    for prefix, translation in (("正在绘制 ", "Sampling "), ("本地绘图引擎出错：","Renderer error: "),
                                ("本地模型加载或生成失败：", "Rendering failed: ")):
        if text.startswith(prefix):
            return translation + text[len(prefix):]
    return EN.get(text, "Operation failed. Please check your local settings.")
