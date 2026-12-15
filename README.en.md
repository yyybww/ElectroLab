# ElectroLab

[简体中文](README.md) · English · [Lab manual (Chinese)](docs/guide.zh-CN.md) · [Changelog](CHANGELOG.md)

ElectroLab is a local electrical engineering simulator for teaching and self-study. Build a circuit in the browser, predict a voltage by hand, then compare it with the schematic, waveforms and power table. The interface is in Simplified Chinese. Running the app requires Python and a browser.

![ElectroLab v0.4.2 showing a 12 V DC circuit, 6 mA supply current and 6 V at node B](docs/screenshots/dc.png)

**v0.4.3 · Numerical reliability**　DC analysis checks local voltage drops and node currents. AC analysis distinguishes open circuits from uncertain readings. Phase plots break at the wrap boundary. See the [release notes and limits](docs/release-v0.4.3.md) and [Windows checklist in Chinese](docs/windows-v0.4.3.md).

## What you can investigate

| Workspace | Tools | Check your prediction |
| --- | --- | --- |
| DC (直流) | Drag-and-drop wiring and a synchronized component table. Ten examples including bridges, two sources and three fault cases | Watch a 6 mA current split into 4 mA and 2 mA |
| AC (交流) | Six examples, single-frequency sinusoidal sources, RLC networks, complex power, a three-channel scope and logarithmic frequency sweeps | Verify −3.0103 dB and −45° at the RC cutoff |
| Transformer (变压器) | Ideal and equivalent-circuit models at 50 Hz. Turns ratio, open circuit, limited low-voltage short circuit, load characteristics and efficiency | With an ideal 10∶1 ratio and a 23 Ω load, 230 V in gives 23 V and 1 A out |

ElectroLab models small linear networks in steady state. The scope reconstructs sinusoids from RMS phasors. Sampled sweeps can miss narrow peaks. Switching transients, saturation and heating are outside the model. **Use these simulations for learning only. Do not use the results for equipment selection, physical wiring or safety decisions.**

## Installation

Extract the v0.4.3 source ZIP into a new writable folder. Back up the previous `circuits/` folder before upgrading. Import saved circuits using JSON. Open a terminal in the directory containing `app.py` and `requirements.txt`. Install [64-bit Python 3.12](https://www.python.org/downloads/) and connect to the internet for the first installation. Node.js is only needed for testing.

### macOS

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
chmod +x ./启动.command
./启动.command
```

For later sessions, double-click `启动.command` or run `zsh ./启动.command`. The launcher opens the transformer lab, prefers port 8503 and selects another port if necessary. It reuses a healthy instance in the same directory. Keep the first terminal open. For a direct start on the DC canvas, use `.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8503` instead.

### Windows 10 / 11 (PowerShell)

Install Python 3.12 with the Python Launcher. These commands call the virtual environment directly and require no changes to the PowerShell execution policy.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8503
```

Repeat only the last line on subsequent starts. If `py` is unavailable, check that `python --version` reports 3.12 and use `python -m venv .venv`. The service controller and `.command` launcher are specific to macOS.

### Opening and stopping the app

- After a manual start, open the [DC canvas](http://127.0.0.1:8503/) or the [transformer lab](http://127.0.0.1:8503/?lab=transformer). If the port is busy, change `8503` to `8504` in the command and URL. Follow the address printed by the terminal.
- Save before refreshing or stopping. Closing the browser leaves the service running. Press Ctrl+C in the original terminal to stop it. Keep this single-user app on the loopback interface.
- For launcher-managed sessions on macOS, use `./启动.command status` and `./启动.command stop`. If the connection fails, check the port and `.runtime/service.log`. Remove local paths before sharing logs.

## Three measurements to try

1. **Current division.** Select 直流 and the default series-parallel example. The 1.5 kΩ and 3 kΩ branches in parallel give 1 kΩ. In series with R1, the total is 2 kΩ. Double-click R1, change `1000` to `2000`, apply with 应用修改 and run with 运行仿真. Node B falls from 6 V to 4 V and the supply current falls from 6 mA to 4 mA.
2. **Phase lag.** Select 交流. With the default 10 V RMS source, 1 kΩ resistor and 0.1 μF capacitor, node B reads 8.4673 V ∠ −32.14° at 1 kHz. Open 虚拟示波器 and select nodes A and B and the current through R1. Enter `1591.54943` Hz and press Enter. Look for 7.0711 V ∠ −45° at B. Under 频率响应 choose AC1 and B, then press 开始扫频.

![Three scope channels at 1 kHz showing input, output and resistor current with a 500 microsecond cursor interval](docs/screenshots/scope.png)

3. **Efficiency.** Choose 变压器 → 变比实验 → 恢复默认. Confirm 23 W on both sides of the ideal transformer. Switch to 效率与负载率 and compare copper and core losses as the load changes. At 100% rated secondary current, the default equivalent circuit delivers about 21.95 W at 91.44% efficiency.

![Single-phase equivalent circuit, terminal readings and power losses at rated current](docs/screenshots/transformer.png)

**Saving work.** 保存 writes a snapshot under `circuits/`. Use JSON to import or export a DC v2 or AC v3 circuit up to 1 MiB. Undo history, instrument settings and transformer parameters are session-only.

## Architecture and verification

| Layer | Implementation |
| --- | --- |
| Editor | [Native ES modules and SVG](electrolab/ui/studio/) maintain parts, wires and nodes. Only explicit connections and common ground join terminals. Canvas renders the scope |
| Session and storage | [Streamlit](app.py) and the [request bridge](electrolab/bridge.py) connect the editor to Python. [Storage](electrolab/storage.py) validates documents and snapshot IDs |
| Computation | NumPy solves real [DC](electrolab/solver.py) and complex [AC](electrolab/ac.py) modified nodal equations with current and power balance checks. The [transformer model](electrolab/transformer.py) refers secondary impedance to the primary |
| Analysis | [Frequency sweeps](electrolab/sweep.py) solve at each frequency. Plotly displays the response. The [transformer lab](electrolab/transformer_lab.py) computes operating points and sampled curves |

On Apple Silicon macOS with Python 3.12.14 and Node.js 24.24.0, **256 Python tests and 22 JavaScript tests passed** for v0.4.3. Check all six [CI jobs](https://github.com/yyybww/ElectroLab/actions/workflows/tests.yml) for the exact commit. Windows desktop acceptance is tracked separately.

To reproduce, install Node.js 24. Use the virtual environment's Python for `python -m pytest -q` and `python tests/smoke_server.py`. Run `node --test "tests/*.test.mjs"` from the project root. Without Node.js, pytest skips cross-language checks. See [validation notes](docs/validation.md).

## Development and license

AI tools assisted with implementation, testing and documentation. The local numerical solvers perform all calculations without an AI service or API key. For bug reports, include a minimal circuit, expected values and observations with private information removed.

**Reading small differences.** Two rounded node voltages may look identical. Use the branch voltage drop to check Ohm’s law. If a reading shows 精度不足 (insufficient precision), check the units, scale and reference source. A missing reading does not imply zero. See [numerical limits](docs/release-v0.4.3.md) and the [roadmap](ROADMAP.md).

Original project material is available under the [MIT License](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for dependency and asset details.

[Maintainer and release checklist](docs/releasing.md)
