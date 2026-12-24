# Triage 记录：20261224-numpy-222-1264-fft-inf-nan-pattern

## 基本信息

- 记录 ID：20261224-numpy-222-1264-fft-inf-nan-pattern
- 记录日期：2026-12-24
- 状态：待确认
- 分类：环境差异（跨版本非有限值 FFT 实现差异；不排除属于设计差异，但未宣称是真实 bug）
- 框架对：NumPy 2.2.2（`py_310_numpy_222`） vs NumPy 1.26.4（`py_310_numpy_1264`）
- API：`np.fft.fft`
- 来源：本次第 3 次 b600 FFT 重复实验；运行 `results/main_fft_subset_b600_repeat3/ga_u7dVPgSK`；测试 `7/ch_kX5u4nQU`；报告 `reports/bugs/ch_kX5u4nQU` 与 `reports/bugs/ch_kX5u4nQU_minimal`

## 版本与环境

- Docker 镜像（名称:tag / 镜像 ID）：`arraydiff-numpy-222-1264:latest` / `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`
- 框架 A：NumPy 2.2.2（Python 3.10.16）
- 框架 B：NumPy 1.26.4（Python 3.10.18）
- Python / 其他依赖版本：两个评测环境均为 Python 3.10，无额外依赖；artifact 比较器主进程为 `/opt/conda/bin/python3`（NumPy 2.2.6）；补充复核使用本机 Python 3.12 与隔离目录中的 NumPy 2.5.5（`C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255`）
- 运行参数（预算、轮次、种子等）：`arraydiff -b 600 -i 6 -m 16 -r /target`；无随机种子参数；同时启用 `ARRAYDIFF_ENABLE_FFT=1`、`ARRAYDIFF_API_SUBSET=Fft`、`ARRAYDIFF_COMPARE_FIX=1`；该差异在 round 7 生成，`bugs.csv` 记录时间 `459.75` 秒；本次总计 `round=11, time=641.06, test_count=203, invalid_test_count=0`

## 输入

- 原始生成测试或复现片段：

```python
import numpy as np

a157 = np.atleast_1d([
    [0.0, np.e, 0.0, -1.0, 32.33, np.pi, np.inf, 73.74],
    [np.e, 1.0, 0.0, -57.65, np.inf, np.inf, 1.0, -1.0],
    [np.e, np.pi, -21.12, np.e, np.inf, 8.91, np.e, np.inf],
])
a377 = np.fft.fft(a157, norm="forward")
```

- 输入说明（形状、dtype、参数合法性等）：`a157` 为形状 `(3, 8)` 的 `float64` 数组，其中包含 5 个 `np.inf`；`np.fft.fft(a157, norm="forward")` 的参数合法。最小化测试只保留 `np.fft.fft(a157, norm="forward")`，位于 `reports/bugs/ch_kX5u4nQU_minimal/`。进一步可缩减为长度 8、单个 `np.inf` 的一维 `float64` 向量（见下方最小复现）。

## 两框架输出

### 框架 A

```text
result.txt: 1
a377.shape=(3, 8), dtype=complex128, nan=6, inf=22
a377[0,1] = 2.5274793588603677+infj
a377[0,3] = -10.609979358860368-infj
a377[0,5] = -10.609979358860368+infj
a377[0,7] = 2.5274793588603677-infj
np.allclose(a377_a, a377_b, rtol=1e-7, equal_nan=True) -> False
non_finite_allclose(a377_a, a377_b, rtol=1e-7, equal_nan=True) -> False
real 分量 np.allclose(..., equal_nan=True) -> False；imag 分量 -> True
```

### 框架 B

```text
result.txt: 1
a377.shape=(3, 8), dtype=complex128, nan=10, inf=22
a377[0,1] = nan+infj
a377[0,3] = nan-infj
a377[0,5] = nan+infj
a377[0,7] = nan-infj
```

- 差异摘要：两个版本返回的 `a377` 形状和 dtype 一致，`inf` 总数均为 22，虚部分量比较一致；但 `nan` 总数不同（2.2.2 为 6，1.26.4 为 10）。已核实第 0 行索引 `1/3/5/7` 四个位置在 2.2.2 中为“有限/零实部 + ±inf 虚部”，在 1.26.4 中实部为 `nan`、虚部仍为 ±inf。该差异在开启 `ARRAYDIFF_COMPARE_FIX=1` 后仍被判为不一致，因此不是上一轮比较器对 `inf + finite*j` 的 false positive，而是含 `np.inf` 输入时两个 NumPy 版本的 FFT 输出模式确实不同。
- 是否已有文档/行为约定说明：未在 `np.fft.fft` 文档中找到对 `inf` 输入下 NaN/Inf 传播位置或具体 NaN 模式的保证，初步判断属于 pocketfft 实现细节而非文档约定行为。NumPy 2.0 通过 PR `numpy/numpy#25536`（“MAINT, ENH: Implement calling pocketfft via gufunc and allow out argument”，2024-01-19 合并）重构了 pocketfft 调用路径；`2.0–2.5.5` 使用相同的 pocketfft submodule commit `33ae5dc94c9cdc7f1c78346504a85de87cadaa12`，而 1.26.4 使用旧的 `numpy/fft/_pocketfft.c` 实现。该重构可能是差异来源，但尚未用源码级逐调用验证，标记为待确认。

## 最小复现

```bash
cd "D:/paper reproduction/arraydiff-l3"
for py in /opt/conda/envs/py_310_numpy_222/bin/python /opt/conda/envs/py_310_numpy_1264/bin/python; do
  MSYS_NO_PATHCONV=1 docker run --rm --entrypoint "$py" \
    arraydiff-numpy-222-1264:latest -c "import numpy as np; x=np.array([0,0,0,0,0,0,np.inf,0], dtype=float); print(np.__version__, np.fft.fft(x).tolist())"
done
```

```text
2.2.2 ['(inf+0j)', 'infj', '(-inf+0j)', '-infj', '(inf+0j)', 'infj', '(-inf+0j)', '-infj']
1.26.4 ['(inf+0j)', '(nan+infj)', '(-inf+0j)', '(nan-infj)', '(inf+0j)', '(nan+infj)', '(-inf+0j)', '(nan-infj)']
2.5.5 ['(inf+0j)', 'infj', '(-inf+0j)', '-infj', '(inf+0j)', 'infj', '(-inf+0j)', '-infj']
```

补充：2.5.5 使用隔离目录安装并实跑；用同一 `a157` 计算 `np.fft.fft(a157, norm="forward")`，结果与保存的 2.2.2 侧 `a377` 在 `np.array_equal(..., equal_nan=True)` 下逐元素完全一致，与 1.26.4 侧 `a377` 仍有 4 个实部位置不同（NaN 数 6 vs 10，Inf 数 22 vs 22，`real_close=False`、`imag_close=True`）。

- 完整用例复现：

```bash
cd "D:/paper reproduction/arraydiff-l3"
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/bin/python3 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/main_fft_subset_b600_repeat3/ga_u7dVPgSK/7/ch_kX5u4nQU,target=/case,type=bind,readonly' \
  arraydiff-numpy-222-1264:latest -W ignore -c "import numpy as np; A=np.load('/case/a/result_arrays.npz'); B=np.load('/case/b/result_arrays.npz'); x=A['a157']; a=A['a377']; b=B['a377']; print('x', x.shape, x.dtype, int(np.isinf(x).sum())); print('allclose', bool(np.allclose(a,b,rtol=1e-7,equal_nan=True))); print('nan', int(np.isnan(a).sum()), int(np.isnan(b).sum()), 'inf', int(np.isinf(a).sum()), int(np.isinf(b).sum())); print('real_close', bool(np.allclose(a.real,b.real,rtol=1e-7,equal_nan=True)), 'imag_close', bool(np.allclose(a.imag,b.imag,rtol=1e-7,equal_nan=True))); [print(i, a[0,i], b[0,i]) for i in (1,3,5,7)]"
```

```text
numpy 2.2.6
x (3, 8) float64 inf 5
a (3, 8) complex128
allclose False
nan 6 10 inf 22 22
real_close False imag_close True
1 (2.5274793588603677+infj) (nan+infj)
3 (-10.609979358860368-infj) (nan-infj)
5 (-10.609979358860368+infj) (nan+infj)
7 (2.5274793588603677-infj) (nan-infj)
```

- 最小化步骤：从 `a157` 的 `(3, 8)` 多行输入缩减为单个长度 8 的 `float64` 向量，只在索引 6 放一个 `np.inf`，调用默认 `np.fft.fft`（不加 `norm='forward'`）；2.x 与 1.26.4 的差异模式仍出现。对 `a157` 的 `norm=None/forward/backward/ortho` 均观察到同类差异，仅数值缩放不同，故最小复现使用默认参数。
- 复现稳定性（重复次数/是否稳定）：确定性差异；已用保存的 a/b 输出数组核对，并在 NumPy 2.2.2、2.2.6、1.26.4（Docker 内）及本机 NumPy 2.5.1 运行最小脚本验证，2.x 版本行为一致，1.26.4 行为稳定。未做多次随机重复（该函数对固定输入确定为同一结果）。

## 核实与提交

- 最新版本是否仍可复现：是（已在隔离目录实跑 PyPI 最新稳定版 NumPy 2.5.5：最小复现输出与 2.2.2/2.2.6/2.5.1 一致；对保存的 `a157` 重新计算与 2.2.2 侧 `a377` 逐元素完全一致，与 1.26.4 侧 `a377` 仍存在 4 个实部位置的差异。2.5.1 与 2.2.x 此前也已实跑一致；源码核对显示 2.0–2.5.5 使用相同 pocketfft submodule）
- 已检索的相关 issue/PR：NumPy PR `numpy/numpy#25536`（2.0 pocketfft gufunc 重构，相关背景但并非直接报告本行为）；未找到 NumPy 上游直接对应此非有限输入 NaN/Inf 模式差异的 issue。另检索到 Sagebrush issues `#3270`、`#3658` 讨论 NumPy 2.5.1 非有限 FFT 输出的实现顺序依赖（旁证，非 NumPy 上游，未作为已确认依据）。
- 是否已提交 issue：否
- 提交日期与编号：
- 备注（待确认点、限制、后续动作）：当前仅能确认“含 `np.inf` 时 NumPy 2.2.x（含 2.2.2/2.2.6）、2.5.1、2.5.5 与 NumPy 1.26.4 的 `np.fft.fft` 输出 NaN 模式不同”，且最新稳定版 2.5.5 仍复现。尚未确认文档是否有意保证该模式的稳定性，也未确认该差异是否属于 NumPy 上游接受的 bug。因此状态保守写为“待确认”、分类暂记“环境差异”，不宣称新 bug，不提交 issue。已评估上游提交价值：不建议直接作为 bug issue 提交，因为输入含 `np.inf` 时 FFT 结果在数学上未定义，文档也未承诺 NaN/Inf 传播模式，维护者很可能视为实现细节；若后续确需反馈，只适合考虑低优先级的文档/兼容性询问，且需先说明 2.2.x–2.5.5 一致而 1.26.4 不同。当前建议保留为已分析的有效数组差异记录。

## 补充：干净环境小预算 FFT 检查中的 `fft2` 同类差异

- 来源：2026-12-24 干净环境检查，新目录 `results/clean_env_check_20261224/fft_b10/ga_5AdkG5CK`（`-b 10 -i 5 -m 10`，未开启 `ARRAYDIFF_COMPARE_FIX`）；`0/ch_33qOnnOD` 与 `0/ch_X9qn2tYF` 两条测试均命中 `np.fft.fft2(a47, norm='forward')`，其中 `a47` 为形状 `(8, 5)`、含 `np.inf` 的 `float64` 数组。
- 两版本输出 `a49` 形状均为 `(8, 5)`、dtype 为 `complex128`；NumPy 2.2.2 侧 NaN 37 个、Inf 11 个，NumPy 1.26.4 侧 NaN 39 个、Inf 11 个。位置 `[3,0]` 为 `inf-infj`（2.2.2）vs `nan-infj`（1.26.4），位置 `[5,0]` 为 `inf+infj` vs `nan+infj`。
- 该差异与主记录属于同一类跨版本非有限值输出模式差异，不是比较器对 `inf+finite*j` 的误报；状态仍为“待确认”，分类“环境差异”，不提交上游 issue。
