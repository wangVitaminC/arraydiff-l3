# Triage 记录：20261228-numpy-222-1264-default-solve-broadcast

## 基本信息

- 记录 ID：20261228-numpy-222-1264-default-solve-broadcast
- 记录日期：2026-12-28
- 状态：已确认（有意 API 变更，非缺陷）
- 分类：设计差异（NumPy 2.0 起 `np.linalg.solve` 的 b 维数与广播判定变更，属于 API 变更）
- 框架对：NumPy 2.2.2 vs NumPy 1.26.4
- API：`np.linalg.solve`
- 来源：默认 216 API 池 36000 秒运行 `results/default_api_b36000/ga_D20FRsiD`；对应轮次目录中的候选 `ch_yxF2yE0X`（shape：2.2.2 返回 `(1,1,1)`，1.26.4 返回 `(1,1)`）、`ch_88eQMfjk`（solve1：2.2.2 返回 `(1,1,4)`，1.26.4 报 `ValueError`）、`ch_n8n5AjuB`（solve：2.2.2 返回 `(2,1)`，1.26.4 报 `ValueError`）；最小测试位于 `reports/bugs/ch_*_minimal/`

## 版本与环境

- Docker 镜像（名称:tag / 镜像 ID）：`arraydiff-numpy-222-1264:latest` / `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`
- 框架 A：NumPy 2.2.2（`py_310_numpy_222`，Python 3.10.16）
- 框架 B：NumPy 1.26.4（`py_310_numpy_1264`，Python 3.10.18）
- Python / 其他依赖版本：宿主复核 NumPy 2.5.1（与 2.2.2 一致）
- 运行参数（预算、轮次、种子等）：`-b 36000 -i 6 -m 16`，开启 `ARRAYDIFF_COMPARE_FIX=1`，默认官方 API 池（未设置 `ARRAYDIFF_API_SUBSET`，未启用 FFT 扩展）；无固定随机种子

## 输入

- 原始生成测试或复现片段（形状代表性最小化）：

```python
import numpy as np

# 对应 ch_yxF2yE0X_minimal 的核心形状：
# a 形状 (1,1,1)，b 形状 (1,1)
a = np.atleast_3d(-45)                  # (1, 1, 1)
b = np.nanargmin(np.atleast_1d([[1, 1, -85]]), keepdims=True)  # (1, 1)
r = np.linalg.solve(a, b)
print(r.shape)
```

```python
import numpy as np

# 对应 ch_88eQMfjk_minimal：a 形状 (1,1,1)，b 形状 (1,4)（整数）
a = np.atleast_3d(-67)                  # (1, 1, 1)
b = np.invert(np.atleast_1d([[0, 1, 1, -1]]))  # (1, 4)
print(np.linalg.solve(a, b).shape)
```

```python
import numpy as np

# 对应 ch_n8n5AjuB_minimal：a 形状 (2,1,1)，b 形状 (1,)
a = np.atleast_3d([[1], [-52]])         # (2, 1, 1)
b = np.atleast_1d(-21)                  # (1,)
print(np.linalg.solve(a, b).shape)
```

- 输入说明（形状、dtype、参数合法性等）：
  - 30 条候选均直接调用 `np.linalg.solve`，未依赖 `np.diagflat`、`np.delete`、`np.trunc` 或 `np.ceil` 的差异；其中 4 条为 shape 类、22 条为 `solve1` 报错类、4 条为 `solve` 维数报错类。
  - 触发差异的关键是 `b` 为多维数组（或 `b.ndim == a.ndim - 1`）时对 `b` 的解释不同，而非数值求解精度问题；输入本身为合法的有限数值数组。

## 两框架输出

### 框架 A（NumPy 2.2.2）

```text
numpy 2.2.2
solve(ones((1,1,1)), ones((1,1)))  -> ok, shape (1, 1, 1)
solve(ones((1,1,1)), ones((1,4)))  -> ok, shape (1, 1, 4)
solve(ones((2,1,1)), ones((1,)))   -> ok, shape (2, 1)
```

### 框架 B（NumPy 1.26.4）

```text
numpy 1.26.4
solve(ones((1,1,1)), ones((1,1)))  -> ok, shape (1, 1)
solve(ones((1,1,1)), ones((1,4)))  -> ValueError: solve1: Input operand 1 has a mismatch in its core dimension 0, with gufunc signature (m,m),(m)->(m) (size 4 is different from 1)
solve(ones((2,1,1)), ones((1,)))   -> ValueError: solve: Input operand 1 does not have enough dimensions (has 1, gufunc core with signature (m,m),(m,n)->(m,n) requires 2)
```

- 差异摘要：NumPy 2.2.2 将非恰好 1 维的 `b` 按 `(..., M, K)` 矩阵栈处理并广播，返回带额外 batch 维度的结果；NumPy 1.26.4 在 `b.ndim == a.ndim - 1` 时把 `b` 按 `(M,)` 向量栈处理，导致相同的非 1 维 `b` 返回不同形状或直接报 `ValueError`。
- 是否已有文档/行为约定说明：是。NumPy 2.2.2 的 `np.linalg.solve` 文档有 `.. versionchanged:: 2.0`：`The b array is only treated as a shape (M,) column vector if it is exactly 1-dimensional. In all other instances it is treated as a stack of (M, K) matrices. Previously b would be treated as a stack of (M,) vectors if b.ndim was equal to a.ndim - 1.`；NumPy 2.0 发布说明对应条目为 “Removed ambiguity when broadcasting in np.solve”（`gh-25914` / PR `#25914`）。

## 最小复现

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python \
  arraydiff-numpy-222-1264 -c \
  "import numpy as np; print(np.__version__); print(np.linalg.solve(np.ones((1,1,1)), np.ones((1,4))).shape)"

MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_1264/bin/python \
  arraydiff-numpy-222-1264 -c \
  "import numpy as np; print(np.__version__); print(np.linalg.solve(np.ones((1,1,1)), np.ones((1,4))).shape)"
```

- 最小化步骤：直接构造 `a=np.ones((1,1,1))`、`b=np.ones((1,4))` 并调用 `np.linalg.solve(a,b)` 即可复现；`np.linalg.solve(np.ones((1,1,1)), np.ones((1,1)))` 可复现纯形状差异，`np.linalg.solve(np.ones((2,1,1)), np.ones((1,)))` 可复现 `solve` 维数报错差异。
- 复现稳定性（重复次数/是否稳定）：稳定。在 Docker 两个环境中逐条运行均得到上述输出；宿主 NumPy 2.5.1 亦返回 `(1,1,1)`、`(1,1,4)`、`(2,1)`，与 2.2.2 一致。

## 核实与提交

- 最新版本是否仍可复现：是（2.x 保持新语义：2.2.2 与宿主 2.5.1 均按新规则返回；1.26.4 保持旧规则并报错或返回旧形状）。这是 2.0 起的预期行为，不是旧版本 bug。
- 已检索的相关 issue/PR：
  - [numpy/numpy#25914](https://github.com/numpy/numpy/pull/25914)：NumPy 2.0 的 `np.linalg.solve` 广播与 `b` 维数判定变更（`gh-25914`，发布说明：“Removed ambiguity when broadcasting in np.solve”）。
  - 本地 NumPy 2.2.2 `np.linalg.solve` docstring 的 `.. versionchanged:: 2.0` 段明确记录该行为变化。
- 是否已提交 issue：否。上游发布说明与文档已明确这是有意的 API 变更，不是缺陷，不重复提交。
- 提交日期与编号：不适用。
- 备注（待确认点、限制、后续动作）：该候选应计入“真实行为差异/API 变更”，但不计为新 bug；它是本次 10 小时运行中相对既有 b600/b1800 候选新出现的一类根因表现，但性质仍是已文档化的 NumPy 2.0 行为变更。若后续按论文 RQ3 口径分类，本条对应“API 变更”类别。
- 后续证据（2026-12-28，默认 216 API 池 b1800 追加重复）：repeat4 新增 2 条同类候选 `ch_BeSntXR5`、`ch_M5dNjTj7`，均为 `np.linalg.solve` shape 差异（2.2.2 `(1,1,1)` vs 1.26.4 `(1,1)`）；同属 NumPy 2.0 PR `#25914` 的有意 API/广播变更，不改变本条状态。
- 后续证据（2026-12-28，默认 216 API 池 b1800 再追加 repeat5、repeat6）：repeat5 新增 2 条同类候选 `ch_CA8Oxk1h`、`ch_jgV1v6VR`，均为 `a51/a53=(1,1,1)`、`b=(1,)`（分别为 `np.nancumsum(a290)` 与 `np.linalg.matrix_rank(a53,tol=0.5)` 产生的 shape），2.2.2 返回 `(1,1)`、1.26.4 报 `ValueError: solve: Input operand 1 has a mismatch ... operand-1 not enough dimensions`；repeat6 无该类候选。Docker 探针确认 `np.linalg.solve(np.ones((1,1,1),int64), np.array([0],int64))` 在 2.2.2 返回 `(1,1)`、1.26.4 报 operand-1 not enough dimensions。连同 repeat4 2 条，6 次 b1800 合计 4 条同类候选，同属 NumPy 2.0 PR `#25914` 的有意 API/广播变更，不改变本条状态。
