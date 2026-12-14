# 第三方声明 / Third-party notices

[MIT](LICENSE) 适用于 ElectroLab 有权许可的原创代码与文档。各依赖和第三方素材保留原许可。源码包不包含 Python、Node.js、依赖 wheel、第三方运行库、浏览器、系统字体或开发工具。下表取自本次安装包的元数据和随包许可，未将这些包重新授权为 MIT。

The project license covers original ElectroLab material. Dependencies are installed separately and retain their own terms. This inventory describes the reviewed environment, not a redistributable binary bundle or a transitive lockfile.

| 直接依赖 | 用途 | 上游许可 |
| --- | --- | --- |
| [NumPy 2.5.5](https://pypi.org/project/numpy/2.5.5/) | 实数与复数线性代数 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| [Streamlit 1.68.0](https://pypi.org/project/streamlit/1.68.0/) | 本机 Web 服务与组件 | Apache-2.0 |
| [Plotly 6.9.0](https://pypi.org/project/plotly/6.9.0/) | 电压和频率响应图 | MIT |
| [pytest 9.2.0](https://pypi.org/project/pytest/9.2.0/) | 测试 | MIT |

## 间接依赖 / Transitive dependencies

2026-12-14 · CPython 3.12 · macOS arm64。Windows x64 额外解析到 colorama 和 watchdog。其他平台或日期的解析结果可能不同。

| License | Packages |
| --- | --- |
| Apache-2.0 | pyarrow 26.0.1, pydeck 0.9.4, python-multipart 0.0.34, requests 2.34.2, tzdata 2026.6, watchdog 7.1.1 (Windows) |
| Apache-2.0 OR BSD-2-Clause | packaging 26.4 |
| BSD-2-Clause | Pygments 2.21.0 |
| BSD-3-Clause | altair 6.4.0, click 8.5.1, colorama 0.4.6 (Windows), idna 3.22, itsdangerous 2.2.0, Jinja2 3.1.6, MarkupSafe 3.0.4, pandas 3.1.2, protobuf 7.37.0, python-dateutil 4.0.0, starlette 1.10.0, uvicorn 0.56.0, websockets 17.4 |
| MIT | anyio 4.16.0, attrs 26.1.0, charset-normalizer 3.5.3, h11 0.16.0, iniconfig 2.3.1, jsonschema 4.26.0, jsonschema-specifications 2025.9.1, narwhals 2.31.0, pluggy 1.7.0, referencing 0.37.0, rpds-py 2026.9.1, urllib3 2.8.0 |
| MIT-CMU | Pillow 13.0.0 |
| MPL-2.0 | certifi 2026.11.20 |
| PSF-2.0 | typing_extensions 4.16.0 |

运行 `python -m pip inspect` 可在本地检查解析结果。输出可能含本机路径，公开前请脱敏。二进制再分发需另行审查。例如本次 NumPy wheel 还列有 OpenBLAS、LAPACK 和带 GCC 运行库例外的 libgfortran，不能只复制项目 LICENSE。

## 界面与素材 / UI and assets

- [40 个界面图标](electrolab/ui/icons.py) 按操作含义在 32 单位网格上重新绘制。图标由圆、矩形、折线和曲线构成，浏览器标签图标复用波形标志。旧版标签中的图标也已替换。自绘代码按本项目 MIT 许可提供。
- [电路图](electrolab/ui/studio/render.mjs)、[旧版直流示意图](electrolab/diagram.py)、[变压器等效图与曲线](electrolab/ui/studio/transformer.mjs) 使用项目内的接线坐标、通用电气符号和数值结果生成。[示波器](electrolab/ui/studio/scope.mjs) 用 Canvas 重建波形。字体由操作系统提供，无外部图标库、字体文件、照片或远程脚本随源码分发。
- [三张截图](docs/screenshots/) 实拍自重绘图标后的本地版本，只显示教学案例，不含浏览器工具栏、账号或个人电路。依赖软件及其界面元素的权利仍归各自权利人。
- The 40 UI icons and favicon are project drawings under MIT. Schematics and waveforms are rendered from circuit geometry and computed data. Screenshots show the local app running the sample circuits. System fonts are referenced only.
- Node.js 仅用于开发与测试。CI 使用官方 [checkout](https://github.com/actions/checkout)、[setup-python](https://github.com/actions/setup-python) 和 [setup-node](https://github.com/actions/setup-node)。这些工具不随源码分发。
