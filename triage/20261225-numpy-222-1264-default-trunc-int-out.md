# Triage 记录：20261225-numpy-222-1264-default-trunc-int-out

## 基本信息

- 记录 ID：20261225-numpy-222-1264-default-trunc-int-out
- 记录日期：2026-12-25
- 状态：已确认（有意 API 变更，非缺陷）
- 分类：设计差异（NumPy 2.1 起整数输入不再转浮点，属于 API 变更）
- 框架对：NumPy 2.2.2 vs NumPy 1.26.4
- API：`np.trunc`
- 来源：默认 216 API 池 b600 重复实验第 2 次 `results/default_api_b600_repeat2/ga_FHJ6wJMe`；候选测试 `8/ch_B7nOYbS9`（`np.trunc(a695, out=a697)`）；最小测试位于 `reports/bugs/ch_B7nOYbS9_minimal/`

## 版本与环境

- Docker 镜像（名称:tag / 镜像 ID）：`arraydiff-numpy-222-1264:latest` / `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`
- 框架 A：NumPy 2.2.2（`py_310_numpy_222`，Python 3.10.16）
- 框架 B：NumPy 1.26.4（`py_310_numpy_1264`，Python 3.10.18）
- Python / 其他依赖版本：宿主复核 NumPy 2.5.1（与 2.2.2 一致）
- 运行参数（预算、轮次、种子等）：`-b 600 -i 6 -m 16`，开启 `ARRAYDIFF_COMPARE_FIX=1`，默认官方 API 池（未设置 `ARRAYDIFF_API_SUBSET`，未启用 FFT 扩展）；无固定随机种子

## 输入

- 原始生成测试或复现片段：

```python
import numpy as np

a695 = np.linspace(-12, -44, 12, dtype="int64")
a697 = np.empty((12), dtype="int64", order="F")
np.trunc(a695, out=a697)
print(a697)
```

- 输入说明（形状、dtype、参数合法性等）：
  - `a695` 为形状 `(12,)` 的 `int64` 数组，元素为 `-12, -15, ..., -44`；`a697` 为同形状、Fortran 顺序的 `int64` 空数组，用作 `out=`。
  - 触发差异的关键是“整数输入 + 整数输出 `out`”。NumPy 1.26.4 的 `np.trunc` 没有整数输入循环，会把 `int64` 输入提升为 `float64` 计算，随后因 `out` 为 `int64` 且 casting rule 为 `same_kind` 拒绝写回；NumPy 2.2.2 对整数输入直接使用整数循环，`out` 与输入 dtype 一致。
  - 原始运行中 a-side `result.txt=1`、b-side `result.txt=0`，b-side 异常为 `Cannot cast ufunc 'trunc' output from dtype('float64') to dtype('int64') with casting rule 'same_kind'`；输入本身合法，不涉及 NaN/Inf。

## 两框架输出

### 框架 A（NumPy 2.2.2）

```text
numpy 2.2.2
result.txt = 1
out = [-12 -15 -18 -21 -24 -27 -30 -33 -36 -39 -42 -44]
np.trunc(int64 array).dtype = int64
```

### 框架 B（NumPy 1.26.4）

```text
numpy 1.26.4
result.txt = 0
numpy.core._exceptions._UFuncOutputCastingError: Cannot cast ufunc 'trunc' output from dtype('float64') to dtype('int64') with casting rule 'same_kind'
np.trunc(int64 array).dtype = float64
```

- 差异摘要：同一合法调用在 NumPy 2.2.2 成功写入 `int64` 输出并返回原 `out` 数组，在 NumPy 1.26.4 抛出 `_UFuncOutputCastingError`。
- 是否已有文档/行为约定说明：是。NumPy 2.1.0 发布说明明确写明 `numpy.floor`、`numpy.ceil` 和 `numpy.trunc` 对整数和布尔输入不再转换为浮点 dtype（`gh-26766`），与 Array API 标准对齐。

## 最小复现

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python \
  arraydiff-numpy-222-1264 -c \
  "import numpy as np; a=np.linspace(-12,-44,12,dtype='int64'); o=np.empty(12,dtype='int64',order='F'); np.trunc(a,out=o); print(np.__version__, o)"

MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_1264/bin/python \
  arraydiff-numpy-222-1264 -c \
  "import numpy as np; a=np.linspace(-12,-44,12,dtype='int64'); o=np.empty(12,dtype='int64',order='F'); np.trunc(a,out=o); print(np.__version__, o)"
```

- 最小化步骤：直接保留 `np.linspace(..., dtype="int64")` 与 `np.empty(..., dtype="int64")` 的 `out=` 调用即可复现；对照实验显示，`float64` 输入配 `int64` 输出在两侧都报同类 casting 错误，`int64` 输出本身不是问题，差异只来自整数输入的 dtype 解析。
- 复现稳定性（重复次数/是否稳定）：稳定。原始 b600 运行中同时保存了 a-side 成功结果（`result.txt=1`）与 b-side 错误（`result.txt=0`）；在 Docker 内分别单独运行两版本均复现。宿主 NumPy 2.5.1 上同样成功并返回 `int64` 结果。

## 核实与提交

- 最新版本是否仍可复现：是（差异在 2.x 保持：2.2.2 与宿主 2.5.1 均成功；1.26.4 仍报错）。这是 2.1 起的预期行为，不是旧版本 bug。
- 已检索的相关 issue/PR：
  - [numpy/numpy#19464](https://github.com/numpy/numpy/issues/19464)：`np.trunc` 与 Array API 不一致（2021）。
  - [numpy/numpy#26766](https://github.com/numpy/numpy/pull/26766)：`ENH: Support integer dtype inputs in rounding functions`，2024-07-23 合并，进入 NumPy 2.1.0；为 `floor`/`ceil`/`trunc` 增加整数和布尔输入循环。
  - [numpy/numpy#27969](https://github.com/numpy/numpy/issues/27969)：文档未及时反映 2.0/2.1 的 `ceil`/`floor` 等 dtype 行为变化，后续在 2.2 文档修正。
- 是否已提交 issue：否。上游已通过发布说明和 PR 明确这是有意的 API 变更，不是缺陷，不重复提交。
- 提交日期与编号：不适用。
- 备注（待确认点、限制、后续动作）：该候选应计入“真实行为差异/API 变更”，但不计为新 bug；与 FFT 的 `np.inf` 环境差异、1.26.4 的 `np.delete`/`np.diagflat` 已知 bug 性质不同。若后续按论文 RQ3 口径分类，本条对应“API 变更”类别。
- 后续证据（2026-12-28，默认 216 API 池 36000 秒运行）：同一根因（NumPy 2.1 PR `#26766` 整数/布尔输入保持整数 dtype）共出现 14 条候选：`np.trunc` 12 条（9 条直接 `out=int64` casting error，含 1 条 `float16` 输入；3 条下游 `np.left_shift`/`np.packbits`/`np.gcd`）与 `np.ceil` 2 条（`ch_IF5jSiG7` 的 `np.remainder` `array_data` 差异、`ch_foTIlfZ2` 的 `np.ediff1d` 单侧错误）。均不改变本条“已确认（有意 API 变更，非缺陷）”状态，详见 `notes/command-log.md` 的 2026-12-28 运行汇总。
- 后续证据（2026-12-28，默认 216 API 池 b1800 追加 3 次重复）：原始 b1800 与本条相关的 4 条候选（`np.trunc` 3 条 + 经 `np.ceil` 的 `np.reciprocal` 1 条）之外，repeat4 新增 `ch_7QlZw4Jq` 1 条：`a632 = np.trunc(a45)` 在 2.2.2 保持 `int64`、在 1.26.4 变成 `float64`，随后 `np.lcm(a632, a652)` 在 1.26.4 报错；repeat2 与 repeat3 无该类候选。4 次 b1800 合计 5 条同根因候选（`np.trunc` 4 + `np.ceil` 1），仍归入 PR `#26766` 有意 API 变更，不改变状态。
- 后续证据（2026-12-28，默认 216 API 池 b1800 再追加 repeat5、repeat6）：repeat5 无该类候选；repeat6 新增 `ch_mXkN46MT` 1 条：`a1647=np.diagonal(...)` 为 `int64` 形状 `(2,1)`，`a3635=np.trunc(a1647)` 在 2.2.2 返回 `int64`、在 1.26.4 返回 `float64`，下游 `a4579=np.invert(a3635)` 在 2.2.2 返回 `int64`、在 1.26.4 报 `TypeError: ufunc 'invert' not supported`。Docker 探针确认 `np.trunc(int64 数组)` 在 2.2.2 为 `int64`、1.26.4 为 `float64`，`np.invert` 随之出现 `int64` vs TypeError。连同原始与 repeat2–4，6 次 b1800 合计 6 条同根因候选（`np.trunc` 5 + `np.ceil` 1），仍归入 PR `#26766` 有意 API 变更，不改变“已确认（有意 API 变更，非缺陷）”状态。
