# ElectroLab 电气实验室

简体中文 · [English](README.en.md) · [实验手册](docs/guide.zh-CN.md) · [版本记录](CHANGELOG.md)

ElectroLab 是面向电气工程教学与自学的本地仿真软件。你可以在浏览器中搭建电路，先手算一个节点的电压，再用画布、示波器和功率表核对结果。界面为简体中文，日常运行只需 Python 和浏览器。

![v0.4.3 直流工作台，12 V 混联电路的干路电流为 6 mA，B 点为 6 V](docs/screenshots/dc.png)

**v0.4.3 · 数值精度与计算可靠性**　直流计算会复核局部压降和节点电流，交流可区分开路与精度不足，扫频相位跨界时自动断线。[版本说明与已知限制](docs/release-v0.4.3.md) · [Windows 安装及验收](docs/windows-v0.4.3.md)

## 可以做哪些实验

| 工作台 | 可以操作的内容 | 一个可核对的结果 |
| --- | --- | --- |
| 直流 | 10 个案例，含电桥、双电源及 3 个故障案例。拖动接线或编辑元件表 | 混联电路的两条支路分别为 4 mA 和 2 mA |
| 交流 | 6 个案例，同频正弦源、RLC、复功率、三通道示波器与对数扫频 | RC 低通在截止点的电压增益为 −3.0103 dB，相位为 −45° |
| 单相变压器 | 50 Hz 理想与实际模型。变比、空载、受限低压短路、负载特性和效率实验 | 理想变比 10∶1，输入 230 V，23 Ω 负载上得到 23 V 和 1 A |

本项目限于小规模线性稳态模型。示波器由有效值相量重建波形，离散扫频可能漏掉窄峰。模型不包含开关暂态、磁饱和或温升。**仅用于软件实验与学习，请勿用于实际设备选型、接线或安全判断。**

## 安装与启动

将 v0.4.3 源码 ZIP 完整解压到可写的新文件夹。升级前备份旧目录的 `circuits/`，可通过 JSON 导入旧电路。打开终端进入含 `app.py` 和 `requirements.txt` 的目录。建议使用 **64 位 Python 3.12**，首次安装需要联网。可从 [Python 官网](https://www.python.org/downloads/) 安装。无需安装 Node.js 即可运行应用。

### macOS

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
chmod +x ./启动.command
./启动.command
```

以后可双击 `启动.command`。脚本优先使用 8503，端口忙时自动换端口。它会打开变压器实验并复用当前项目的健康实例。保留首次启动的终端，按 Control+C 停止。若系统限制双击，可在终端执行 `zsh ./启动.command`。如需直接进入直流画布，改用 `.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8503`，然后打开下方地址。

### Windows 10 / 11（PowerShell）

安装带 Python Launcher 的 Python 3.12。以下命令直接调用虚拟环境中的解释器，无需激活脚本或更改执行策略。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8503
```

以后只需执行最后一行。找不到 `py` 时，可用 `python --version` 确认是 3.12，再用 `python -m venv .venv`。Windows 上直接运行 Streamlit，`service.py` 和 `启动.command` 仅供 macOS 使用。

### 打开和停止

- 手动启动后访问 [直流画布](http://127.0.0.1:8503/) 或 [变压器实验](http://127.0.0.1:8503/?lab=transformer)。若端口被占用，手动命令可将 `8503` 改为 `8504`。以终端输出为准。
- 关闭浏览器不会停止服务。先保存电路，再在服务终端按 Ctrl+C。请保持本机监听，不要将此单用户应用暴露到公网。
- macOS 脚本启动的服务可用 `./启动.command status` 检查、`./启动.command stop` 停止。连接被拒绝时先确认服务及端口，再查 `.runtime/service.log`。日志可能含本地路径，分享前请脱敏。

## 从三个读数开始

1. **分流。** 点「直流」，在「串并联混合电路」中，1.5 kΩ 和 3 kΩ 并联得到 1 kΩ。再与 R1 串联，总电阻为 2 kΩ。双击 R1，把 `1000` 改为 `2000`，应用后运行仿真。B 点应从 6 V 降至 4 V，干路从 6 mA 降至 4 mA。
2. **相位。** 点「交流」，保留 RC 低通的 10 V、1 kΩ、0.1 μF。1 kHz 时 B 点约为 8.4673 V ∠ −32.14°。点「虚拟示波器」，依次选择节点 A、节点 B 和 R1 电流。把频率改成 `1591.54943` Hz 后按回车，B 点应为 7.0711 V ∠ −45°。在「频率响应」选择 AC1 与节点 B 后开始扫频。

![1 kHz RC 低通实测，三个通道分别为输入、输出和电阻电流，光标相距 500 微秒](docs/screenshots/scope.png)

3. **效率。** 点「变压器」→「变比实验」→「恢复默认」，核对两侧各 23 W。切到「效率与负载率」，实际模型以额定二次电流为基准。默认 100% 负载率时，二次输出约 21.95 W，效率约 91.44%。比较铜损和铁损随负载的变化。

![单相变压器实际模型在 100% 负载率下的等效电路、读数和损耗](docs/screenshots/transformer.png)

**保存进度。** 「保存」在 `circuits/` 写入本地快照。使用「JSON」导出或导入直流第 2 版、交流第 3 版文件，单个文件限 1 MiB。刷新前先保存，撤销记录、仪器设置和变压器参数不会随电路保存。详见 [完整实验与排错手册](docs/guide.zh-CN.md)。

## 技术架构与验证

| 层次 | 实现 |
| --- | --- |
| 交互 | [原生 ES 模块与 SVG](electrolab/ui/studio/) 维护元件、接线和节点。仅显式连接和公共地导通。Canvas 绘制波形 |
| 会话与存档 | [Streamlit 入口](app.py) 和 [请求处理](electrolab/bridge.py) 连接前后端，[存档层](electrolab/storage.py) 校验文档与文件编号 |
| 计算 | NumPy 求解[直流](electrolab/solver.py)与[交流](electrolab/ac.py)改进节点方程（MNA），检查节点电流和功率守恒。[变压器模型](electrolab/transformer.py) 折算二次阻抗后复用交流求解器 |
| 分析 | [扫频](electrolab/sweep.py) 逐点求解，Plotly 显示响应。[变压器实验](electrolab/transformer_lab.py) 计算工作点和特性曲线 |

v0.4.3 在 Apple Silicon macOS、Python 3.12.14、Node.js 24.24.0 上通过 **256 项 Python 测试和 22 项前端测试**，合计 278 项。Windows 桌面验收单独记录。跨平台自动化结果请核对 [Actions](https://github.com/yyybww/ElectroLab/actions/workflows/tests.yml) 中对应提交的六个作业。

复测需安装 Node.js 24。在项目目录中用上述虚拟环境的解释器执行 `python -m pytest -q` 和 `python tests/smoke_server.py`，再运行 `node --test "tests/*.test.mjs"`。缺少 Node.js 会跳过跨语言检查。详见[验证记录](docs/validation.md)。

## 开发与路线

本项目在编码、测试和文档编写中使用了 AI 辅助。数值计算由本地求解器完成，无需 AI 服务或 API 密钥。欢迎附最小电路、预期值和实测值报告问题，请先去掉私人信息。

**如何理解读数。** 在大电压上测量微小压差时，请用支路表中的压降复算。两个舍入后的节点电压可能看起来相同。若显示「精度不足」，请先核对单位、量级和参考源，不要把缺失读数当成零。详见[数值限制](docs/release-v0.4.3.md)和[项目路线](ROADMAP.md)。

项目原创部分使用 [MIT 许可证](LICENSE)。第三方依赖和素材说明见 [第三方声明](THIRD_PARTY_NOTICES.md)。

[维护与安全发布流程](docs/releasing.md)
