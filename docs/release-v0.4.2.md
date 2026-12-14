# ElectroLab v0.4.2 · 首次开源版 / First public release

ElectroLab 是一款 AI 辅助开发的电气工程教学仿真软件。它在本机浏览器运行，界面为简体中文。建议首次使用时打开直流混联案例，再用 RC 低通实验测量相位。

## 本版内容

- 10 个直流案例、6 个正弦稳态交流案例、三通道示波器、扫频分析和 5 项单相变压器实验。
- 包含 v0.4.1 之后的 macOS 启动修复。支持实例复用、端口回退、状态检查、停止与快速重启。
- 修复极小交流结果被误报为零、非 UTF-8 环境读取界面资源、Windows 文本换行影响存档大小的问题。
- 电路文件格式保持直流 v2、交流 v3。升级前请单独备份 `circuits/`，在新目录解压并重新安装依赖。

## 验证与限制

macOS arm64 本地通过 178 项 Python 与 21 项前端测试。Windows x64 已核对 Python 3.12 安装包依赖，尚未在 Windows 实机验收。源码包不附带解释器、依赖、个人存档或安装程序。仅供学习，不应用于真实设备操作。电动机模块预留给 v0.4.3。

## English

ElectroLab is an AI-assisted educational simulator with a Simplified Chinese interface. Explore 10 DC examples, 6 sinusoidal steady-state AC examples, a three-channel oscilloscope, frequency sweeps and 5 single-phase transformer experiments.

This release incorporates the post-v0.4.1 macOS launcher fixes, guards against AC underflow and makes UI loading and snapshot sizes consistent across operating systems. DC v2 and AC v3 files remain compatible. Back up `circuits/` before upgrading.

Local macOS arm64 checks passed 178 Python tests and 21 JavaScript tests. Windows wheel metadata was checked, with manual Windows desktop testing still pending. Download the source, extract it and follow the README with Python 3.12. No installer or dependencies are bundled. For study only.

[中文安装](https://github.com/yyybww/ElectroLab/blob/v0.4.2/README.md) · [English installation](https://github.com/yyybww/ElectroLab/blob/v0.4.2/README.en.md)
