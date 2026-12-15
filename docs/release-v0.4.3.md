# ElectroLab v0.4.3 · 数值精度与计算可靠性

[安装与启动](../README.md) · [Windows 实机验收](windows-v0.4.3.md) · [变更日志](../CHANGELOG.md) · [验证记录](validation.md)

本版面向直流、交流、扫频和单相变压器教学。更新重点是让小信号读数可复算，并在计算精度不足时说明原因。工作台、依赖版本及电路存档格式保持不变。

## 读数有哪些变化

- **直流与交流。** 逐个核对电压源约束，必要时切换参考点。重新计算后复核其他支路和各节点电流。教学公式直接给出支路压降，便于代入欧姆定律。
- **交流端口。** 区分开路、零激励与电流抵消。近谐振时，内部电感和电容的电流可能各自很大，端口电流却小到无法确定方向。此时保留可用的支路读数，隐藏不可靠的阻抗、相角和相关信号。修正纯电感误报和整周等价相角引起的虚假电流。
- **扫频。** 每点检查参考源和测量信号，报错时指出频率、参考源和原因。相位主值在 ±180° 处断线，可按连续有效区间展开相位。零幅值没有相位。
- **输入和变压器。** 过小的非零数在解析或单位换算时若变成零，会得到明确提示。效率实验按当前参数估算非零负载率范围，保留 0% 空载。
- **存档。** 在同一会话内，重复送达的保存请求会复用原结果。再次主动保存会新建快照。

## 已知限制与处理方法

| 遇到的情况 | 如何理解或处理 |
| --- | --- |
| 两个节点电压看起来相等 | 对地电压经过舍入。请用支路表给出的压降复算。双精度无法同时分辨多组共模电位上的微小压差时，软件可能拒绝整个解。 |
| 阻抗显示「开路」「未定义」或「精度不足」 | 分别表示没有返回路径、激励无法定义该比值、数值抵消或端口复核失败。缺失的读数不能当作零。检查接线、单位和参考源，必要时对照谐振点两侧的读数。 |
| 极小输入仍为非零 | 这不保证所有有效数字都保留。外部工具若已把数值舍入为 0，软件无法恢复原文。 |
| 相位展开或峰值随采样改变 | 展开假设相邻真实相位变化小于 180°。相差恰好半周时断线。缩小频段或增加频点可减少漏掉窄峰和整周的风险。 |
| 变压器曲线提前停止 | 提示区间为近似值。给定负载下仍需存在可计算的正端电压解。按提示向区间内部调整，或选择空载。 |

## 升级与兼容性

先备份旧项目的 `circuits/`，再将源码完整解压到新目录并重建虚拟环境。用「JSON」导入直流第 2 版或交流第 3 版电路。撤销记录、示波器设置和变压器参数不会随快照保存。保存结果未知时先查看「打开」列表再决定是否重试。会话内保留最近 64 次保存结果，过期请求被拒绝，跨进程不保证恢复。

直接调用 Python 的用户请注意，`Solution` 新增 `drops`，`ACResult` 新增 `open_branches`、`uncertain_source` 和 `uncertain_signals`。旧的结果对象构造调用可能需要调整。优先通过求解函数获取结果，使用局部压降，读取诊断原值前检查可信度标记。

本软件用于小规模线性稳态教学。仅提供源码包，需要 Python 和浏览器。Windows 桌面验收单独记录。

## English release notes

Version 0.4.3 checks source constraints, local voltage drops and current balance at each node. It distinguishes open circuits from unresolved cancellation inside an AC network, preserves ordinary inductive readings and treats whole turns as equivalent phases. Frequency sweeps identify the failing frequency and reference source. The phase plot breaks at wrap boundaries and offers segmented unwrapping. The update also improves underflow messages, transformer load limits and duplicate save handling.

Use branch drops for calculations. Floating-point precision can be insufficient for several tiny differences at distinct common-mode voltages. Unavailable readings do not imply zero. Phase unwrapping assumes less than 180° of change between adjacent samples. Dense sampling may be necessary near resonance.

Back up `circuits/`, extract into a fresh directory and follow the [English installation guide](../README.en.md). DC v2 and AC v3 JSON remain supported. Python callers should check the new result fields above. See [validation](validation.md) for local results and the hosted test matrix.
