# Changes · 更新记录

## 0.3.0

- Redraw local PNG, JPEG and WebP images from a file, the clipboard, examples or the library. / 新增图生图，可选择、拖入、粘贴本地图片，或使用示例与作品。
- Preview the exact crop, set strength from 10% to 100% and compare the result with the source in the same window. / 预览实际裁切范围，重绘强度可调 10% 至 100%，同一窗口支持滑动对比。
- Use the selected model's VAE and sampler in all ten profiles. Validate bounded RGB data locally and exclude inputs from history and PNG metadata. / 10 种配置沿用各自的 VAE 与采样流程。本机校验像素大小，作品记录及 PNG 参数不写入参考图。
- Reuse local connections for image previews and status checks. / 浏览预览图和检查状态时可复用本机连接。
- [Image-to-image guide](docs/guide.md#reference) · [图生图指南](docs/guide.zh-CN.md#reference)

## 0.2.0

- Detect complete SDXL and SD 1.5 checkpoints by tensor headers. Pair separate FLUX.1, FLUX.2, Qwen-Image, Qwen-Image 2.1 Turbo and Z-Image-Turbo components automatically or by hand. / 通过文件头识别完整 SDXL 与 SD 1.5 模型。新增 FLUX.1、FLUX.2、Qwen-Image、Qwen-Image 2.1 Turbo、Z-Image-Turbo 的自动与手动组合。
- Switch size, steps, CFG and FluxGuidance with the model. Warn about memory pressure and missing nodes. Newer built-ins load on demand. / 切换模型时匹配尺寸、步数、CFG 与 FluxGuidance，提示内存风险和缺少的内置节点，按需加载新节点。
- Send Chinese directly to Qwen-Image and Z-Image. Set up optional translation in a private environment with a verified local archive or a confirmed download. / Qwen-Image 与 Z-Image 直接接收中文。通过本地翻译包或主动确认下载，在独立环境完成翻译配置。
- Add optional quality negatives for SD and opt-in UTF-8 PNG iTXt parameters. / 新增 SD 画质优化负面词，支持自愿开启 UTF-8 PNG iTXt 参数记录。
- SD 1.5 was rendered locally. New model families have offline tests, with real header checks for Qwen-Image 2.1 Turbo. [Verification scope](docs/guide.md#tested). / 已实测 SD 1.5 出图，新增家族已做离线测试，另核验 Qwen-Image 2.1 Turbo 真实文件头。[验证范围](docs/guide.zh-CN.md#tested)。

## 0.1.0

- Preserve Chinese prompt context and split long follow-ups only at top-level commas. Warn about substantial dictionary gaps. / 保留中文语境，续写仅在外层逗号处分段，词典漏掉较多内容时显示提示。
- Added read-only setup checks, skip reasons, Aki distribution detection and a 10-minute web idle timeout. / 增加只读环境测试、模型跳过原因、秋叶整合包识别和网页 10 分钟空闲超时。
- Documented the WebView2 SDK linking exception and added Windows and Ubuntu CI. / 说明 WebView2 SDK 链接例外，新增 Windows 和 Ubuntu 自动测试。

- Windows desktop and loopback browser clients share a bilingual interface and local library. / Windows 桌面版与本地网页版共用中英双语界面和作品库。
- Local text-to-image rendering through a separate ComfyUI worker with SD 1.5 checkpoint detection and low VRAM mode. / 独立调用本机 ComfyUI 生图，识别 SD 1.5 模型并支持低显存模式。
- Prompt continuation, local examples, optional Chinese translation, favorites, batch generation, cancellation and PNG export. / 支持续写提示词、本地示例、可选中文翻译、收藏、批量生成、取消与原图导出。
- Missing historical checkpoints require an explicit replacement. Removing library entries preserves original files. / 历史模型丢失时要求手动选择替代模型，移除记录保留磁盘原图。
