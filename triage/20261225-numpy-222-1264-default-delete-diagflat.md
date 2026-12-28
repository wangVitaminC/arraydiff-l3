# Triage 记录：20261225-numpy-222-1264-default-delete-diagflat

## 基本信息

- 记录 ID：20261225-numpy-222-1264-default-delete-diagflat
- 记录日期：2026-12-25
- 状态：已确认（已知上游问题：1.26.4 存在，2.x 已修复）
- 分类：真实 bug（已知上游问题，非新发现）
- 框架对：NumPy 2.2.2 vs NumPy 1.26.4
- API：`np.delete`、`np.diagflat`
- 来源：本次默认 216 API 池 b600 差分运行 `results/default_api_b600/ga_DIFm0qg0`；候选测试 `10/ch_Lr5P6N5Z`（`np.diagflat(a1113, k=2)`）与 `13/ch_c0twQOfH`（`np.delete(a1437, 0)`）；最小测试位于 `reports/bugs/ch_Lr5P6N5Z_minimal/` 与 `reports/bugs/ch_c0twQOfH_minimal/`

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

# 候选 1：np.diagflat 的 NumPy 标量输入
print(np.__version__)
r = np.diagflat(np.float64(1.0), k=2)
print(r.shape, r.dtype)
print(r)

# 候选 2：np.delete 的 NumPy 标量输入
r = np.delete(np.float64(0.0), 0)
print(r.shape, r.dtype, repr(r))

# 上游 issue #28824 中的同类例子
r = np.delete(np.sum(np.array([1])), 0)
print(r.shape, r.dtype, repr(r))
```

- 输入说明（形状、dtype、参数合法性等）：
  - 候选 1 的原始链条为 `np.take(np.atleast_1d([[-1.0]]), 0)` 得到 `np.float64` 标量，再经 `np.absolute` 后传入 `np.diagflat(..., k=2)`；最小化后只需 `np.diagflat(np.float64(1.0), k=2)`。Python 内置 `float` 和 0 维 `ndarray` 在两侧均正常返回 `(3, 3)`，只有 `np.float64` 标量触发差异。
  - 候选 2 的原始链条为 `np.ptp(np.sort(np.rad2deg(np.max(np.ones((4, 1)), axis=1)), axis=0), axis=0)` 得到 `np.float64` 标量，再传入 `np.delete(..., 0)`；最小化后只需 `np.delete(np.float64(0.0), 0)`。0 维 `ndarray`（如 `np.array(0.0)`）在两侧均返回空数组，只有 NumPy 标量触发差异。
  - 两例输入均为合法标量，没有 NaN/Inf，也不依赖未定义行为；原始运行中两侧 `result.txt` 均为 `1`（无异常）。

## 两框架输出

### 框架 A（NumPy 2.2.2）

```text
numpy 2.2.2
delete float64(0.0): (0,) float64 array([], dtype=float64)
diagflat float64(1.0), k=2: (3, 3) float64
[[0. 0. 1.]
 [0. 0. 0.]
 [0. 0. 0.]]
delete sum([1]): (0,) int64 array([], dtype=int64)
```

### 框架 B（NumPy 1.26.4）

```text
numpy 1.26.4
delete float64(0.0): () float64 6.45057e-319
diagflat float64(1.0), k=2: () float64
0.0
delete sum([1]): () int64 130561
```

- `np.delete(np.float64(0.0), 0)` 在 1.26.4 返回 0 维数组，值来自未初始化内存，每次运行不同（多次观察为 `3.0356e-319`、`8.8284e-319`、`6.27e-310`、`6.45057e-319` 等）；在 2.2.2 返回形状 `(0,)` 的空数组。
- `np.diagflat(np.float64(1.0), k=2)` 在 1.26.4 返回 0 维 `array(0.0)`；在 2.2.2 返回 `(3, 3)`，`[0, 2]` 为 `1.0`。
- 宿主 NumPy 2.5.1 上两例均与 2.2.2 一致（`(0,)` 空数组与 `(3, 3)` 矩阵）。

## 上游核实

- `np.delete` 标量未初始化结果：上游已有 [numpy/numpy#28824](https://github.com/numpy/numpy/issues/28824)（“BUG: `delete` returns a wrong result (1.26.4)”，2025-04-25，报告者确认 2.2.2 返回正确的空数组）；维护者以 1.x 不再计划发布、`main` 不复现为由关闭（not planned）。
- `np.diagflat` 标量输入：上游已有 [numpy/numpy#16477](https://github.com/numpy/numpy/issues/16477)（“diagflat() has inconsistent behavior for scalar inputs”，2020-06）及 [numpy/numpy#27783](https://github.com/numpy/numpy/issues/27783)；根因为 `np.generic.__array_wrap__` 将结果折叠为标量，修复 PR [numpy/numpy#27807](https://github.com/numpy/numpy/pull/27807) 进入 2.x（2.1.0 起行为正确），未回溯到 1.26.x。
- 结论：两条差异均为 **1.26.4 已存在、2.x 已修复的已知上游问题**，不是新 bug，不重复提交 issue。它们与 FFT 类的 `np.inf` 模式差异不同，属于真实的行为/数值差异，且在默认 216 API 池的 600 秒运行中可稳定检出。

## 是否已提交 issue

- 否。两条均已检索到上游 issue 且已在 2.x 修复；记录为“已确认（已知上游问题）”。

- 后续证据（2026-12-28，默认 216 API 池 b1800 追加 3 次重复）：3 次追加运行（repeat2–4）继续出现同类根因候选，分别为 repeat2 4 条 `np.delete` + 1 条 `np.diagflat`、repeat3 2 条 `np.delete`（含 1 条下游 `np.stack` 报错 `ch_33swfrO3`）+ 2 条 `np.diagflat`、repeat4 2 条 `np.delete` + 1 条 `np.diagflat`。连同原始 b1800（`np.delete` 5 + `np.diagflat` 7），4 次 b1800 合计 32 条 raw candidates 中 `np.delete` 13 条、`np.diagflat` 11 条；均与既有根因一致、不改变本条“已确认（已知上游问题）”状态，不重复提交 issue。
- 后续证据（2026-12-28，默认 216 API 池 b1800 再追加 repeat5、repeat6）：repeat5 有 6 条 `np.delete`（直接 shape `ch_0j43TeLi`、`ch_FtbISCjY`、`ch_93DayEQu`、`ch_KtwffhL6`、`ch_wh10XM3Z`，以及下游 `ch_6hSpwO6P`：`a595=np.log(np.dot(...))` 产生 `np.float64(-inf)` 标量，`a1147=np.delete(a595,0)` 在 2.2.2 返回 `(0,)`、在 1.26.4 返回 0 维标量，随后 `np.dstack` 在 1.26.4 报维度错误）和 4 条 `np.diagflat`（`ch_P4spEQ1U` k=1、`ch_46BZxY9Z` k=-3、`ch_c5Pa339W` k=-1、`ch_CCy63r2y` k=1）；repeat6 有 5 条 `np.delete`（`ch_QYcixDp5`、`ch_JT22LZoH`、`ch_ZPqQM0Ew`、`ch_Qf7TAMQf`、`ch_a38qH2NP`）和 1 条 `np.diagflat`（`ch_O6x3f8kJ` k=-2）。Docker 探针确认 `np.delete(np.float64(-inf),0)` 在 2.2.2 返回 `(0,)`、在 1.26.4 返回 0 维标量，下游 `np.dstack` 在 2.2.2 成功、1.26.4 失败。连同原始与 repeat2–4，6 次 b1800 合计 51 条 raw candidates 中 `np.delete` 24 条、`np.diagflat` 16 条；仍与既有 #28824、#16477/#27783 根因一致，状态保持“已确认（已知上游问题）”，不重复提交 issue。
