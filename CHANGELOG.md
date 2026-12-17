# Changes · 更新记录

## 0.1.0

- Preserve Chinese prompt context and split long follow-ups only at top-level commas. Warn about substantial dictionary gaps. / 保留中文语境，续写仅在外层逗号处分段，词典漏掉较多内容时显示提示。
- Added read-only setup checks, skip reasons, Aki distribution detection and a 10-minute web idle timeout. / 增加只读环境测试、模型跳过原因、秋叶整合包识别和网页 10 分钟空闲超时。
- Documented the WebView2 SDK linking exception and added Windows and Ubuntu CI. / 说明 WebView2 SDK 链接例外，新增 Windows 和 Ubuntu 自动测试。

- Windows desktop and loopback browser clients share a bilingual interface and local library. / Windows 桌面版与本地网页版共用中英双语界面和作品库。
- Local text-to-image rendering through a separate ComfyUI worker with SD 1.5 checkpoint detection and low VRAM mode. / 独立调用本机 ComfyUI 生图，识别 SD 1.5 模型并支持低显存模式。
- Prompt continuation, local examples, optional Chinese translation, favorites, batch generation, cancellation and PNG export. / 支持续写提示词、本地示例、可选中文翻译、收藏、批量生成、取消与原图导出。
- Missing historical checkpoints require an explicit replacement. Removing library entries preserves original files. / 历史模型丢失时要求手动选择替代模型，移除记录保留磁盘原图。
