# Triage 记录：20261228-numpy-222-1264-default-ldexp-promotion

## 基本信息

- 记录 ID：20261228-numpy-222-1264-default-ldexp-promotion
- 记录日期：2026-12-28
- 状态：已确认
- 分类：设计差异（NumPy 2.0 类型提升行为变更，非缺陷）
- 框架对：NumPy 2.2.2 vs NumPy 1.26.4
- API：`np.ldexp`（经下游 `np.sin` 表现为 `array_data` 候选差异）
- 来源：本次差分测试，`results/default_api_b1800_repeat4/ga_zz2MSh11/17/ch_fqEwHQuB`；最小测试 `reports/bugs/ch_fqEwHQuB_minimal/`

## 版本与环境

- Docker 镜像（名称:tag / 镜像 ID）：`arraydiff-numpy-222-1264:latest` / `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`
- 框架 A：NumPy 2.2.2（容器环境 `/opt/conda/envs/py_310_numpy_222`，Python 3.10.16）
- 框架 B：NumPy 1.26.4（容器环境 `/opt/conda/envs/py_310_numpy_1264`，Python 3.10.18）
- 宿主复核：NumPy 2.5.1（Python 3.12）
- Python / 其他依赖版本：Docker 内 Python 3.10；无其他非标准依赖
- 运行参数（预算、轮次、种子等）：默认 216 API 池、`ARRAYDIFF_COMPARE_FIX=1`、无 FFT 扩展、`-b 1800 -i 6 -m 16 -r /target`；无固定随机种子

## 输入

- 原始生成测试或复现片段：

```python
a45 = np.zeros((1, 4, 1), dtype="int64")  # (1,4,1)
a381 = np.full((), -1, dtype="int64", order="C")  # ()
a383 = np.require(a381)
a386 = np.logaddexp2(a381, a45)
a531 = np.conjugate(a386)
a808 = np.argsort(a531, axis=-1, kind="stable")
a814 = np.ldexp(a383, a808)
a1927 = np.sin(a814)
```

- 输入说明（形状、dtype、参数合法性等）：`a383` 是 0 维 `int64` 数组（值 `-1`）；`a386`/`a531` 为 `(1,4,1)` `float64`，四个元素均为 `log2(1.5)=0.5849625`；`a808` 为 `(1,4,1)` `int64`，值全为 `0`。调用等价于 `np.ldexp(0-D int64 -1, 1-D int64 zeros)`，两侧均不报错，`a814` 的数值结果均为 `-1`，差异在于输出 dtype。

## 两框架输出

### 框架 A

```text
numpy 2.2.2
a383 () int64 [-1]
a531 (1, 4, 1) float64 [0.5849625 0.5849625 0.5849625 0.5849625]
a808 (1, 4, 1) int64 [0 0 0 0]
a814 (1, 4, 1) float64 [-1. -1. -1. -1.]
a1927 (1, 4, 1) float64 [-0.84147098 -0.84147098 -0.84147098 -0.84147098]
direct 0d+1d float64
direct 0d+0d float64
```

### 框架 B

```text
numpy 1.26.4
a383 () int64 [-1]
a531 (1, 4, 1) float64 [0.5849625 0.5849625 0.5849625 0.5849625]
a808 (1, 4, 1) int64 [0 0 0 0]
a814 (1, 4, 1) float16 [-1. -1. -1. -1.]
a1927 (1, 4, 1) float16 [-0.8413 -0.8413 -0.8413 -0.8413]
direct 0d+1d float16
direct 0d+0d float64
```

- 差异摘要：`np.ldexp` 对“0 维 `int64` 数组 + 1 维 `int64` 数组”在 1.26.4 返回 `float16`，在 2.2.2 和宿主 2.5.1 返回 `float64`；两侧数值均为 `-1`，但 dtype 不同，下游 `np.sin` 因而得到 `float64`（`-0.84147098`）vs `float16`（`-0.8413`）。直接探针显示两侧在“0 维 + 0 维”时均返回 `float64`，在“1 维 + 1 维”时也均返回 `float64`，差异仅在 0 维 `int64` 与 1 维 `int64` 的组合。
- 是否已有文档/行为约定说明：NumPy 2.0 迁移指南说明 NEP 50 类型提升规则变更（0 维数组不再按值的弱标量规则处理）；该行为差异与 2.0 起的类型提升规则变化一致。参考：<https://numpy.org/doc/stable/numpy_2_0_migration_guide.html>。

## 最小复现

```bash
MSYS_NO_PATHCONV=1 docker run --rm --network none --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python \
  arraydiff-numpy-222-1264 -c \
  "import numpy as np; a45=np.zeros((1,4,1),dtype='int64'); a383=np.require(np.full((),-1,dtype='int64')); a808=np.argsort(np.conjugate(np.logaddexp2(a383,a45)),axis=-1,kind='stable'); a814=np.ldexp(a383,a808); a1927=np.sin(a814); print(np.__version__, a808.dtype, a808.shape, a814.dtype, a814.shape, a1927.dtype, a1927.ravel()[:1])"

MSYS_NO_PATHCONV=1 docker run --rm --network none --entrypoint /opt/conda/envs/py_310_numpy_1264/bin/python \
  arraydiff-numpy-222-1264 -c \
  "import numpy as np; a45=np.zeros((1,4,1),dtype='int64'); a383=np.require(np.full((),-1,dtype='int64')); a808=np.argsort(np.conjugate(np.logaddexp2(a383,a45)),axis=-1,kind='stable'); a814=np.ldexp(a383,a808); a1927=np.sin(a814); print(np.__version__, a808.dtype, a808.shape, a814.dtype, a814.shape, a1927.dtype, a1927.ravel()[:1])"
```

- 最小化步骤：保留 `a383 = np.require(np.full((), -1, dtype="int64"))`（或等价的 0 维 `int64` 数组）与 `a808 = np.zeros((1,4,1), dtype="int64")` 后直接调用 `np.ldexp(a383, a808)` 即可复现 dtype 差异；1 维 `a808` 来自 `np.argsort` 稳定排序，其值为全 0。宿主 NumPy 2.5.1 上 `np.ldexp(np.array(-1,dtype=np.int64), np.zeros((4,),dtype=np.int64))` 返回 `float64`，与 2.2.2 一致。
- 复现稳定性（重复次数/是否稳定）：稳定。原始 repeat4 运行的最小测试在 Docker 两环境中可复现；直接探针在 2.2.2、1.26.4 与宿主 2.5.1 上均重现上述 dtype 结果。

## 核实与提交

- 最新版本是否仍可复现：否（1.26.4 的 `float16` 结果未在 2.2.2 或宿主 2.5.1 复现；2.x 返回 `float64`，符合 NumPy 2.0 NEP 50 类型提升规则；1.26.4 选择 `float16` 循环的底层实现原因未逐行源码核对，待确认是否需要更细归因）。
- 已检索的相关 issue/PR：检索到 [numpy/numpy#29182](https://github.com/numpy/numpy/issues/29182) “BUG: incorrect promotion for Python integer inputs in `ldexp`”及 PR [#29597](https://github.com/numpy/numpy/pull/29597)（检索摘要显示 issue 仍 open、PR 未合并；未直接访问 GitHub API，状态以链接页面为准）。该 issue 讨论 Python 整数输入的 `ldexp` 类型提升，与本候选的 0 维 `int64` 数组 + 1 维 `int64` 数组输入形态不完全相同；本候选归因为 NumPy 2.0 类型提升规则变更，不重复提交 issue。
- 是否已提交 issue：否。
- 提交日期与编号：不适用。
- 备注（待确认点、限制、后续动作）：候选在 `bugs.csv` 中记为 `array_data`，定位 `np.sin(a814)`，根因在 `np.ldexp` 输出 dtype；不构成新确认 bug。若后续按论文 RQ3 口径分类，归入“API 变更/设计差异（类型提升）”而非真实 bug。未向上游提交新 issue。
- 后续证据（2026-12-28，默认 216 API 池 b1800 再追加 repeat5、repeat6）：两次运行均未出现 `np.ldexp` 相关候选；连同原始与 repeat2–4，6 次 b1800 合计仍只有 repeat4 `ch_fqEwHQuB` 1 条 `np.ldexp` 设计差异候选，不改变本条“已确认（设计差异，非缺陷）”状态与总计口径。
