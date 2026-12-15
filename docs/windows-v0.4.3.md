# ElectroLab v0.4.3 · Windows 实机验收单

适用于 Windows 10 / 11 x64、64 位 Python 3.12 和 Edge 或 Chrome。首次安装需联网。无需安装 Git 或 Node.js，无需修改 PowerShell 执行策略。

## 1　校验与解压

1. 把收到的源码 ZIP 和 `SHA256SUMS` 放在同一文件夹。候选包文件名为 `ElectroLab-v0.4.3-rc.1.zip`。在此文件夹的资源管理器地址栏输入 `powershell` 并回车，运行下面两行。核对相同文件名的两串 SHA-256，忽略字母大小写。不一致时停止安装。

```powershell
Get-FileHash .\ElectroLab-v0.4.3-rc.1.zip -Algorithm SHA256
Get-Content .\SHA256SUMS
```

2. 校验通过后，右键 ZIP 选择「全部解压」，放入可写的新目录。不要覆盖旧项目。安装 [Python 3.12 x64](https://www.python.org/downloads/windows/) 时保留 Python Launcher。
3. 打开解压后能看到 `app.py` 和 `requirements.txt` 的文件夹，在地址栏再次输入 `powershell` 并回车。

## 2　首次安装与运行

在项目文件夹内逐行执行。若找不到 `py`，用 `python --version` 确认版本为 3.12 后，将前两行的 `py -3.12` 换成 `python`。若命令报错，请先记录错误并停止后续步骤。

```powershell
py -3.12 --version
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8503
```

看到 `No broken requirements found.` 后再运行最后一行。保留终端，手动打开 [本机工作台](http://127.0.0.1:8503/)。端口占用时将命令和网址中的 8503 同时改为 8504。以后启动只需最后一行。不要双击 `app.py` 或运行 macOS 的 `启动.command`。

## 3　逐项勾选

全程使用软件内置案例。在每项后记录实际读数或异常。

- [ ] **启动。** 页面左上角显示 V0.4.3，中文和元件图标正常，控制台无异常堆栈。
- [ ] **直流。** 选择「串并联混合电路」，B 点 6 V，干路 6 mA。将 R1 从 1000 改为 2000 Ω，运行后两项变成 4 V、4 mA。
- [ ] **保存与导入。** 连续主动保存两次，取不同中文名称。「打开」中应新增两份。导出 JSON，再从文件导入，R1 仍为 2000 Ω。
- [ ] **输入提示。** 在元件表将直流源改为 `1e-400` 后运行，出现非零输入过小提示。恢复为 12 V 后能重新计算。
- [ ] **交流与示波器。** 选「RC 低通滤波」，频率改为 `1591.54943` Hz，回车。B 点约 7.0711 V、−45°。示波器可显示 A、B 的波形。
- [ ] **扫频。** 选「RLC 串联谐振」，参考 AC1，测量「支路电流 · AC1」，10 至 100000 Hz、121 点。主值跨界断线，勾选展开相位后连续。
- [ ] **变压器。** 选「变比实验」并恢复默认，二次 23 V、1 A。切到「效率与负载率」，实际模型默认 100% 时效率约 91.44%，填 0% 时二次电流为零。
- [ ] **停止与重启。** 在终端按 Ctrl+C，重新运行最后一行，刷新页面。打开前面保存的电路，确认可读取、编辑及另存，原快照保持不变。

## 4　记录结果

| 项目 | 填写内容 |
| --- | --- |
| 日期、系统与浏览器 | Windows 版本、系统架构、浏览器及版本 |
| 包与环境 | ZIP 文件名、SHA-256、Python 版本、pip check 结果 |
| 各项结果 | 通过 __ / 8，失败或未执行的项目编号及原因 |
| 异常证据 | 操作、预期、实际值和已脱敏的提示或截图 |

只有全部项目实测通过后才记录为 Windows 桌面通过。反馈时去除用户名、本机路径和个人电路。托管 Windows 测试另行报告。
