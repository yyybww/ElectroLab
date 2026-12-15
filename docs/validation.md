# ElectroLab 验证记录 / Validation

## v0.4.3 · 数值可靠性

功能冻结点 `9e68414970e8ddb87a085c3c6e6b709ae814f916`。本地平台为 Apple Silicon macOS、Python 3.12.14、Node.js 24.24.0。原有 271 项及新增 7 项全部通过，共 256 项 Python 和 22 项 JavaScript。浏览器复验使用 macOS 无头 Edge 159。[定点修复证据](numerical-v0.4.3.md) · [Windows 实机验收表](windows-v0.4.3.md)

### GitHub Actions 验证方案

[Tests 工作流](../.github/workflows/tests.yml) 对候选分支 `fix/v0.4.3-numerical-reliability`、main 和版本标签启用推送触发，也可在选定引用手动运行。候选提交与最终提交分别核对，记录运行链接、事件、提交 SHA、每项结果和跳过原因。

| 托管环境 | Python | Node.js | 预期测试结果（每个作业） |
| --- | --- | --- | --- |
| ubuntu-latest | 3.12、3.13 | 24 | Python 251 项通过，跳过 macOS 专用模块，前端 22 项通过 |
| macos-15 | 3.12、3.13 | 24 | Python 256 项通过，前端 22 项通过，启动脚本语法检查通过 |
| windows-latest | 3.12、3.13 | 24 | Python 251 项通过，跳过 macOS 专用模块，前端 22 项通过 |

- 每项使用完整历史检查、安装固定直接依赖、`pip check`、pytest、Node 测试和 Streamlit HTTP 健康检查。[启动服务测试模块](../tests/test_service.py) 中的 5 项仅在 macOS 收集。其他平台 pytest 通常报告跳过 1 个模块。
- 六项都须成功。任何失败、取消、缺项、意外跳过或 SHA 不一致都应查明后重验。遇到结果差异，保留失败步骤与脱敏日志。不要沿用上一版结果。
- 以上是预期值。实际记录以 [Actions 对应提交](https://github.com/yyybww/ElectroLab/actions/workflows/tests.yml) 为准。桌面安装、浏览器交互和文件读写另用 Windows 实机验收表记录。

## v0.4.2 · 历史验证记录

2026-12-14 · macOS 26.7.3 arm64 · Python 3.12.14 · Node.js 24.22.3

| 检查 / Check | 结果 / Result |
| --- | --- |
| Python | 178 passed，含 5 项 macOS 服务测试。其他平台跳过该测试文件 |
| JavaScript | 21 passed，含拓扑、接线、导入、历史、波形和过期请求 |
| 安装 | 全新虚拟环境安装，`pip check` 通过。直接依赖固定版本，间接依赖由 pip 解析 |
| 本地启动 | zsh 语法、HTTP 健康检查、端口回退、重复启动、停止与连续两次重启通过 |
| 浏览器 | Edge 独立会话中运行直流混联、RC 低通、三通道示波器、扫频、五项变压器实验和直接入口，未观察到页面脚本异常 |
| Windows | Python 3.12 x64 的 40 个 wheel 已下载并按 Windows 条件检查版本依赖。本地未做 Windows 桌面实机验收 |
| CI | Ubuntu、macOS 15、Windows × Python 3.12、3.13，Node.js 24。详见 [GitHub Actions 实际运行记录](https://github.com/yyybww/ElectroLab/actions/workflows/tests.yml)。Windows 托管测试与桌面实机验收分开记录 |

### v0.4.2 物理与数值校验

- [直流](../tests/test_physics.py) 使用独立分压分流公式与节点电流、回路电压和功率守恒校验，另测[微小电流和开路](../tests/test_precision.py)。默认混联 B 点 6 V，电源输出 72 mW。
- [交流](../tests/test_ac.py) 用 R、L、C 解析阻抗和多源相位核对 KCL、KVL、复功率及无损谐振的奇异性。非零压降下无法表示的电流或复功率会报错。[扫频](../tests/test_sweep.py) 核对 RC/RL 截止点和串并联谐振。浏览器实测 RC 截止点 7.0711 V ∠ −45.00°。
- [变压器](../tests/test_transformer.py) 固定种子 401，生成 1,000 组参数，用独立原副边回路计算 I₁、I₂、I₀、E₁，逐项相对误差要求不超过 10⁻⁹。[实验测试](../tests/test_transformer_lab.py) 另覆盖采样点、反算和异常输入。默认实际模型空载约 22.873 V，短路实验限压约 14.173 V。
- [存档](../tests/test_archive.py) 测试结构、非法文件编号、精确字节边界、重复请求和案例往返。首次测试曾有一次 Streamlit 冷启动失败，单独复跑通过。界面测试等待上限从 12 秒调至 45 秒，保留结果、错误与恢复断言。

## 复现 / Reproduce

先遵循 [中文安装](../README.md) 或 [English installation](../README.en.md)。测试前确认 Node.js 24 在 PATH 中。以下命令在仓库根目录执行。

```sh
# macOS
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q -rs
node --test "tests/*.test.mjs"
.venv/bin/python tests/smoke_server.py
zsh -n ./启动.command
```

```powershell
# Windows
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q -rs
node --test "tests/*.test.mjs"
.\.venv\Scripts\python.exe tests/smoke_server.py
```

HTTP 检查只证明服务就绪。Streamlit AppTest 验证页面渲染与错误恢复。浏览器手工复测可按 README 的三个实验执行。以上测试没有覆盖所有自定义电路、操作系统文件选择窗口、长期负载或所有数值范围。
