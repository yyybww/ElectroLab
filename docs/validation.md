# v0.4.2 验证记录 / Validation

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

## 物理与数值校验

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
