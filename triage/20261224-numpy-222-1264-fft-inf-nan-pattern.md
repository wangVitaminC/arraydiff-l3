# Triage 记录：20261224-numpy-222-1264-fft-inf-nan-pattern

## 基本信息

- 记录 ID：20261224-numpy-222-1264-fft-inf-nan-pattern
- 记录日期：2026-12-24
- 状态：已确认（已知上游实现变更/环境差异，非 bug；2026-12-27 归因更新）
- 分类：已知上游实现变更/环境差异（NumPy 2.0 PR `#25536` 将 C pocketfft 替换为 C++ `pocketfft_hdronly.h` 并改用 gufunc；1.26.4 使用旧 C 实现，2.0.0+ 使用 C++ 实现；非有限值 NaN/Inf 传播未文档化；未做逐调用 NaN 传播追踪，不宣称是真实 bug）
- 框架对：NumPy 2.2.2（`py_310_numpy_222`） vs NumPy 1.26.4（`py_310_numpy_1264`）
- API：`np.fft.fft`（L3+ 补充覆盖 `ifft`、`rfft2`、`ifft2`、`irfftn`、`fftn`）
- 来源：本次第 3 次 b600 FFT 重复实验；运行 `results/main_fft_subset_b600_repeat3/ga_u7dVPgSK`；测试 `7/ch_kX5u4nQU`；报告 `reports/bugs/ch_kX5u4nQU` 与 `reports/bugs/ch_kX5u4nQU_minimal`；另有 L3+ 批次 7 条同类候选（见文末补充章节）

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
- 是否已有文档/行为约定说明：未在 `np.fft.fft` 文档中找到对 `inf` 输入下 NaN/Inf 传播位置或具体 NaN 模式的保证，判断属于 pocketfft 实现细节而非文档约定行为。NumPy 2.0 通过 PR `numpy/numpy#25536`（“MAINT, ENH: Implement calling pocketfft via gufunc and allow out argument”，2024-01-19 合并）重构了 pocketfft 调用路径；2.0.0 起的版本使用 C++ `pocketfft_hdronly.h` 与 gufunc，而 1.26.4 使用旧的 `numpy/fft/_pocketfft.c` 实现。2026-12-27 已核对该 PR 的源码/提交与版本边界，归因更新见文末“源码级归因与结论更新”章节。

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

- 最新版本是否仍可复现：是（已在隔离目录实跑 PyPI 最新稳定版 NumPy 2.5.5 与预发布 2.6.0rc1：最小复现输出与 2.2.2/2.2.6/2.5.1 一致；对保存的 `a157` 重新计算与 2.2.2 侧 `a377` 逐元素完全一致，与 1.26.4 侧 `a377` 仍存在 4 个实部位置的差异。2.5.1 与 2.2.x 此前也已实跑一致；2.0.0–2.5.5 使用相同 pocketfft submodule，2.6.0rc1 仍保持 2.x 模式）
- 已检索的相关 issue/PR：NumPy PR `numpy/numpy#25536`（2.0 将 pocketfft 替换为 C++ `pocketfft_hdronly.h` 并改用 gufunc，2024-01-19 合并；并非直接报告本行为的 issue）；未找到 NumPy 上游直接对应此非有限输入 NaN/Inf 模式差异的 issue。另检索到 Sagebrush issues `#3270`、`#3658` 与 PDLPorters/pdl issue `#577` 讨论非有限 FFT 输出对实现/运算顺序的依赖（旁证，非 NumPy 上游，未作为已确认依据）。
- 是否已提交 issue：否
- 提交日期与编号：
- 备注（待确认点、限制、后续动作）：2026-12-27 已归因为已知上游实现变更/环境差异（见文末新增章节），状态更新为“已确认（已知上游实现变更/环境差异，非 bug）”，不宣称新 bug，不提交 issue。输入含 `np.inf` 时 FFT 结果在数学上未定义，文档也未承诺 NaN/Inf 传播模式；未做逐调用 NaN 传播追踪，不排除实现细节。后续在默认 FFT 生成/筛选侧过滤或标记 `np.inf`/`np.nan` 输入；若要研究非有限值语义，则单列该维度并保留两侧输出对照。当前保留为已分析的有效数组差异记录。

## 补充：干净环境小预算 FFT 检查中的 `fft2` 同类差异

- 来源：2026-12-24 干净环境检查，新目录 `results/clean_env_check_20261224/fft_b10/ga_5AdkG5CK`（`-b 10 -i 5 -m 10`，未开启 `ARRAYDIFF_COMPARE_FIX`）；`0/ch_33qOnnOD` 与 `0/ch_X9qn2tYF` 两条测试均命中 `np.fft.fft2(a47, norm='forward')`，其中 `a47` 为形状 `(8, 5)`、含 `np.inf` 的 `float64` 数组。
- 两版本输出 `a49` 形状均为 `(8, 5)`、dtype 为 `complex128`；NumPy 2.2.2 侧 NaN 37 个、Inf 11 个，NumPy 1.26.4 侧 NaN 39 个、Inf 11 个。位置 `[3,0]` 为 `inf-infj`（2.2.2）vs `nan-infj`（1.26.4），位置 `[5,0]` 为 `inf+infj` vs `nan+infj`。
- 该差异与主记录属于同一类跨版本非有限值输出模式差异，不是比较器对 `inf+finite*j` 的误报；状态仍为“待确认”，分类“环境差异”，不提交上游 issue。

## 补充：L3+ 批次 7 条同类差异（2026-12-24）

- 来源：L3+ 增强实验批次（`scripts/run_l3plus_experiments.sh`），统一开启 `ARRAYDIFF_COMPARE_FIX=1`：
  - b600 第 2–5 次：`results/l3plus_b600_fix_r2/ga_16HhhKrg`、`results/l3plus_b600_fix_r3/ga_z2p7J1F1`、`results/l3plus_b600_fix_r4/ga_lYyWcn8j`、`results/l3plus_b600_fix_r5/ga_WtF1Wm0Y`
  - b1800：`results/l3plus_b1800_fix/ga_11rVp35e`
- 复核方式：将各候选目录的 `a`、`b` side 最小测试复制到 `results/l3plus_triage_20261224/<tag>/{a,b}`，分别用 Docker 镜像内 NumPy 2.2.2 与 1.26.4 重新运行并生成 `result_arrays.npz`；7 条两侧 `result.txt` 均为 `1`，均可复现。再用宿主隔离的 NumPy 2.5.5 运行同一最小测试（`c255/`），7 条输出在 `np.allclose(rtol=1e-7, equal_nan=True)` 下均与 2.2.2 侧一致、与 1.26.4 侧不一致。
- 共同特征：7 条最小测试的输入均含 `np.inf`；两版本输出数组的 shape、dtype 相同；在两侧均有限的元素上，有限值逐位或数值一致（`max_abs_diff=0.0`）；差异全部集中在 NaN/Inf 掩码位置。7 条均不是比较器 `inf + finite*j` 误报。

| 运行 / 候选 | 调用 | 输入（shape，`np.inf` 数） | 输出（shape，dtype） | NaN 数 2.2.2 / 1.26.4 | Inf 数 2.2.2 / 1.26.4 | 2.5.5 复核 |
|---|---|---|---:|---:|---:|---|
| b600 r2 `ch_IICzp2aZ` | `np.fft.ifft(a309, norm='ortho')` | `a309` `(1, 8)`，1 | `a312` `(1, 8)` complex128 | 0 / 4 | 8 / 8 | 与 2.2.2 一致 |
| b600 r3 `ch_PPkjg02S` | `np.fft.rfft2(a450, s=(8, 2))` | `a450` `(5, 10, 1)`，4 | `a482` `(5, 8, 2)` complex128 | 0 / 8 | 64 / 64 | 与 2.2.2 一致 |
| b600 r4 `ch_59Vk6DYS` | `np.fft.ifft2(a27, norm='forward', s=(8, 4))` | `a27` `(7, 10)`，7 | `a130` `(8, 4)` complex128 | 26 / 30 | 18 / 18 | 与 2.2.2 一致 |
| b600 r5 `ch_LYHXmBKu` | `np.fft.irfftn(a129, axes=(0, 1), s=(8, 2))` | `a129` `(8, 1)`，1 | `a152` `(8, 2)` float64 | 0 / 8 | 8 / 8 | 与 2.2.2 一致 |
| b1800 `ch_5dt2pNrB` | `np.fft.fftn(a547, norm='forward')` | `a547` `(1, 8)`，1 | `a4593` `(1, 8)` complex128 | 0 / 4 | 8 / 8 | 与 2.2.2 一致 |
| b1800 `ch_UEMcYY26` | `np.fft.fftn(a5219, norm='ortho', axes=(0, 1, 2, 3), s=(4, 3, 8, 8))` | `a5219` `(2, 2, 3, 2)`，4 | `a5343` `(4, 3, 8, 8)` complex128 | 720 / 736 | 224 / 152 | 与 2.2.2 一致 |
| b1800 `ch_VcZkoE8x` | `np.fft.fft(a6056, norm='forward')` | `a6056` `(1, 8)`，2 | `a7701` `(1, 8)` complex128 | 3 / 5 | 7 / 5 | 与 2.2.2 一致 |

- 其中 `ch_UEMcYY26`、`ch_VcZkoE8x` 的 Inf 掩码数量也不同（不仅 NaN 掩码），但两侧均有限的元素仍完全一致；结合 2.2.2/2.5.5 与 1.26.4 的版本差异，仍归类为同一类跨版本非有限值输出模式差异，不宣称新 bug。
- 结论：L3+ 批次新增的 7 条候选均归入本记录；加上 repeat3 的 `ch_kX5u4nQU`，在统一比较器下共有 8 条同类候选（5 条 b600、3 条 b1800）。状态保持“待确认”，分类“环境差异”，未提交上游 issue。

## 补充：RANDOM 消融 4 条同类差异（2026-12-25）

- 来源：离线机制消融 `-a RANDOM`（`--network none`，`-b 600 -i 6 -m 16`，其余 FFT hook 与比较器修复设置同 L3+）；运行 `results/ablation_random_b600/ga_KydMYn26`，候选时间 290.78–630.02 秒。
- 复核方式：原始 `a`/`b` 输出已保存；再将各 `reports/bugs/<ch>_minimal/a` 下的最小测试复制到 `results/ablation_random_triage_20261225/<ch>/c255`，用宿主隔离的 NumPy 2.5.5 重跑。4 条输出在 `np.allclose(rtol=1e-7, equal_nan=True)` 下均与 2.2.2 一致、与 1.26.4 不一致。
- 共同特征：4 条最小测试输入均含 `np.inf`；两版本输出 shape/dtype 相同，差异均为 NaN/Inf 掩码位置或数量，不是比较器 `inf + finite*j` 误报。

| 候选 | 调用 | 输入（shape，`np.inf` 数） | 输出（shape，dtype） | NaN 数 2.2.2 / 1.26.4 | Inf 数 2.2.2 / 1.26.4 | 2.5.5 复核 |
|---|---|---|---:|---:|---:|---|
| `8/ch_qW6xlIuY` | `np.fft.ifftn(a779, norm='ortho', axes=(0, 1), s=(8, 7))` | `a779` `(3, 1)`，1 | `a926` `(8, 7)` complex128 | 0 / 28 | 56 / 56 | 与 2.2.2 一致 |
| `9/ch_s2P268FI` | `np.fft.irfftn(a1278, axes=(1, 0, 2), norm='forward', s=(8, 1, 2))` | `a1278` `(1, 8, 1)`，2 | `a1284` `(1, 8, 2)` float64 | 2 / 10 | 14 / 6 | 与 2.2.2 一致 |
| `16/ch_ih7VE2WZ` | `np.fft.fftn(a2225, axes=(2, 1, 0), s=(2, 8, 8))` | `a2225` `(6, 1, 2)`，4 | `a4088` `(8, 8, 2)` complex128 | 88 / 104 | 56 / 40 | 与 2.2.2 一致 |
| `17/ch_1r0xgy80` | `np.fft.ifft2(a4373, axes=(2, 3), norm='forward', s=(8, 8))` | `a4373` `(2, 1, 2, 4, 2)`，5 | `a4479` `(2, 1, 8, 8, 2)` complex128 | 36 / 44 | 248 / 232 | 与 2.2.2 一致 |

- 结论：RANDOM 消融新增的 4 条候选均归入本记录；加上 repeat3、干净环境 2 条与 L3+ 7 条，本记录共收录 14 条同类候选（原始 repeat3 1 条、干净环境 2 条、L3+ 7 条、RANDOM 消融 4 条）。状态保持“待确认”，分类“环境差异”，不提交上游 issue。

## 补充：消融重复 6 次新增 17 条同类差异（2026-12-25）

- 来源：离线机制消融重复批次（`results/ablation_batch.log`，均 `--network none`、`-b 600 -i 6 -m 16`，其余 FFT hook 与比较器修复设置同 L3+）：
  - `RANDOM` repeat2：`results/ablation_random_b600_repeat2/ga_b0rO7Tt6`，2 条候选（`ch_4qrtuh8q`、`ch_LEi4A3eO`）
  - `RANDOM` repeat3：`results/ablation_random_b600_repeat3/ga_Bo2TfmW7`，9 条候选（`ch_Lu4VhO7a`、`ch_q9HG3SY6`、`ch_MLuaS6V7`、`ch_1c9sSj8c`、`ch_okFyYgfl`、`ch_ItO0dS49`、`ch_4iX6iJAT`、`ch_O51Mv3k8`、`ch_00dlgQUV`）
  - `no_semantic` repeat2：`results/ablation_no_semantic_b600_repeat2/ga_5iQ7LJYE`，1 条候选（`ch_03oQ31sY`）
  - `no_semantic` repeat3：`results/ablation_no_semantic_b600_repeat3/ga_5xOVSA8q`，1 条候选（`ch_7u5uB6Fi`）
  - `no_custom_fitness` repeat2：`results/ablation_no_custom_fitness_b600_repeat2/ga_cR56BZ44`，4 条候选（`ch_D0qBVAdm`、`ch_RsT05xyP`、`ch_1i4BgJB0`、`ch_CBkOZd44`）
  - `no_custom_fitness` repeat3：`results/ablation_no_custom_fitness_b600_repeat3/ga_3b9RR8AA`，0 条候选
- 复核方式：原始 a-side/b-side 输出已保存且两侧 `result.txt` 均为 `1`；将各 `reports/bugs/<ch>_minimal/a` 下的最小测试复制到 `results/ablation_triage_20261225/<ch>/c255`，用宿主隔离的 NumPy 2.5.5 重跑。17 条输出在 `np.allclose(rtol=1e-7, equal_nan=True)` 与 `np.array_equal(..., equal_nan=True)` 下均与 2.2.2 侧逐元素一致、与 1.26.4 侧不一致（其中 7 条在两侧均有限的元素上最大绝对差约 `4.4e-16`–`1.0e-14`，1 条为 `0.0`，9 条无两侧均有限元素）。全部差异集中在 NaN/Inf 掩码位置或数量，不是比较器 `inf + finite*j` 误报。

| 运行 / 候选 | 调用 | 输入（shape，`np.inf` 数） | 输出（shape，dtype） | NaN 数 2.2.2 / 1.26.4 | Inf 数 2.2.2 / 1.26.4 | 2.5.5 复核 |
|---|---|---|---:|---:|---:|---|
| RANDOM r2 `ch_4qrtuh8q` | `np.fft.ifftn(a374, axes=(0, 1), s=(8, 8))` | `a374` `(5, 3, 2)`，30 | `a696` `(8, 8, 2)` complex128 | 122 / 126 | 14 / 14 | 与 2.2.2 一致 |
| RANDOM r2 `ch_LEi4A3eO` | `np.fft.fftn(a961, axes=(1, 0))` | `a961` `(1, 8)`，2 | `a2515` `(1, 8)` complex128 | 2 / 6 | 6 / 6 | 与 2.2.2 一致 |
| RANDOM r3 `ch_Lu4VhO7a` | `np.fft.ifft(a116, axis=1)` | `a116` `(10, 8)`，10 | `a289` `(10, 8)` complex128 | 9 / 11 | 53 / 51 | 与 2.2.2 一致 |
| RANDOM r3 `ch_q9HG3SY6` | `np.fft.fft(a116, axis=-1)` | `a116` `(10, 8)`，10 | `a1679` `(10, 8)` complex128 | 9 / 11 | 53 / 51 | 与 2.2.2 一致 |
| RANDOM r3 `ch_MLuaS6V7` | `np.fft.fftn(a2608, axes=(0, 1), s=(8, 5))` | `a2608` `(4, 7)`，2 | `a2615` `(8, 5)` complex128 | 0 / 20 | 40 / 24 | 与 2.2.2 一致 |
| RANDOM r3 `ch_1c9sSj8c` | `np.fft.ifft(a116)` | `a116` `(10, 8)`，10 | `a2722` `(10, 8)` complex128 | 9 / 11 | 53 / 51 | 与 2.2.2 一致 |
| RANDOM r3 `ch_okFyYgfl` | `np.fft.fft2(a1195, axes=(1, 0), s=(8, 4))` | `a1195` `(8, 9, 1)`，6 | `a3401` `(4, 8, 1)` complex128 | 22 / 26 | 22 / 18 | 与 2.2.2 一致 |
| RANDOM r3 `ch_ItO0dS49` | `np.fft.ifftn(a3832, axes=(0, 1), norm='forward', s=(4, 8))` | `a3832` `(1, 8)`，2 | `a3861` `(4, 8)` complex128 | 8 / 24 | 24 / 24 | 与 2.2.2 一致 |
| RANDOM r3 `ch_4iX6iJAT` | `np.fft.ifft2(a2340)` | `a2340` `(1, 8)`，1 | `a4264` `(1, 8)` complex128 | 0 / 4 | 8 / 8 | 与 2.2.2 一致 |
| RANDOM r3 `ch_O51Mv3k8` | `np.fft.ifft(a116, axis=-1)` | `a116` `(10, 8)`，10 | `a5400` `(10, 8)` complex128 | 9 / 11 | 53 / 51 | 与 2.2.2 一致 |
| RANDOM r3 `ch_00dlgQUV` | `np.fft.ifft(a2987, axis=1, norm='forward')` | `a2987` `(1, 8)`，1 | `a6272` `(1, 8)` complex128 | 0 / 4 | 8 / 8 | 与 2.2.2 一致 |
| no_semantic r2 `ch_03oQ31sY` | `np.fft.rfft2(a171, axes=(0, 2))` | `a171` `(8, 5, 1)`，4 | `a173` `(8, 5, 1)` complex128 | 3 / 9 | 23 / 21 | 与 2.2.2 一致 |
| no_semantic r3 `ch_7u5uB6Fi` | `np.fft.ifft(a132, axis=0)` | `a132` `(8, 6)`，5 | `a541` `(8, 6)` complex128 | 2 / 10 | 30 / 30 | 与 2.2.2 一致 |
| no_custom r2 `ch_D0qBVAdm` | `np.fft.ifft2(a932, norm='ortho', s=(4, 8))` | `a932` `(1, 1, 4, 3, 3)`，4 | `a945` `(1, 1, 4, 4, 8)` complex128 | 16 / 32 | 80 / 80 | 与 2.2.2 一致 |
| no_custom r2 `ch_RsT05xyP` | `np.fft.fftn(a1365, norm='forward')` | `a1365` `(8, 1, 1)`，2 | `a1737` `(8, 1, 1)` complex128 | 3 / 5 | 7 / 5 | 与 2.2.2 一致 |
| no_custom r2 `ch_1i4BgJB0` | `np.fft.ifft2(a571, norm='forward', s=(8, 5))` | `a571` `(5, 6, 1)`，4 | `a2146` `(5, 8, 5)` complex128 | 25 / 45 | 55 / 55 | 与 2.2.2 一致 |
| no_custom r2 `ch_CBkOZd44` | `np.fft.fft2(a1020, s=(8, 8))` | `a1020` `(1, 7)`，2 | `a2401` `(8, 8)` complex128 | 16 / 48 | 48 / 48 | 与 2.2.2 一致 |

- 结论：新增 17 条候选全部归入本记录。加上原始 repeat3 1 条、干净环境 2 条、L3+ 7 条、RANDOM 首轮 4 条，本记录共收录 31 条同类候选（原始 repeat3 1 条、干净环境 2 条、L3+ 7 条、离线消融 9 次运行合计 21 条：RANDOM 15、no_semantic 2、no_custom_fitness 4）。状态保持“待确认”，分类“环境差异”，不提交上游 issue。

## 补充：固定种子 1 种子验证新增 5 条同类差异（2026-12-25）

- 来源：固定种子验证批次（`ARRAYDIFF_SEED=20261225`、`PYTHONHASHSEED=0`、`--network none`、`-b 600 -i 6 -m 16`，脚本 `scripts/run_ablation_experiments.sh`）：
  - `RANDOM`：`results/ablation_random_b600_seed20261225/ga_259Ricc5`，3 条候选（`ch_VyFaTE8f`、`ch_7DqcYN5B`、`ch_7XCBD8DQ`）
  - `no_semantic`：`results/ablation_no_semantic_b600_seed20261225/ga_259Ricc5`，1 条候选（`ch_062LODbz`）
  - `no_custom_fitness`：`results/ablation_no_custom_fitness_b600_seed20261225/ga_259Ricc5`，1 条候选（`ch_fr44GkWy`）
- 复核方式：原始 `a`/`b` 侧 `result.txt` 均为 `1`；将 a-side 测试与 `assert_utils.py` 复制到 `results/ablation_seed_triage_20261225/<ch>/c255`，用宿主隔离的 NumPy 2.5.5 重跑。5 条输出均与 2.2.2 侧 shape/dtype 相同、NaN/Inf 掩码一致、有限元素一致，且与 1.26.4 侧存在差异。全部输入含 `np.inf`，差异集中在 NaN/Inf 掩码位置或数量。
- 共同特征：5 条均不是比较器 `inf + finite*j` 误报；差异集中在 NaN/Inf 掩码。

| 运行 / 候选 | 调用 | 输入（shape，`np.inf` 数） | 输出（shape，dtype） | NaN 数 2.2.2 / 1.26.4 | Inf 数 2.2.2 / 1.26.4 | 2.5.5 复核 |
|---|---|---|---:|---:|---:|---|
| RANDOM `ch_VyFaTE8f` | `np.fft.ifft(a13, axis=0)` | `a13` `(8, 1)`，2 | `a162` `(8, 1)` complex128 | 3 / 5 | 7 / 5 | 与 2.2.2 一致 |
| RANDOM `ch_7DqcYN5B` | `np.fft.fftn(a13, axes=(0,))` | `a13` `(8, 1)`，2 | `a276` `(8, 1)` complex128 | 3 / 5 | 7 / 5 | 与 2.2.2 一致 |
| RANDOM `ch_7XCBD8DQ` | `np.fft.irfftn(a13, axes=(0, 1), s=(8, 2))` | `a13` `(8, 1)`，2 | `a335` `(8, 2)` float64 | 2 / 10 | 14 / 6 | 与 2.2.2 一致 |
| no_semantic `ch_062LODbz` | `np.fft.fftn(a812, axes=(0, 3, 1, 2, 4), norm='backward', s=(8, 2, 6, 8, 2))` | `a812` `(1, 5, 3, 1, 4)`，6 | `a817` `(8, 6, 8, 2, 2)` complex128 | 1184 / 1248 | 1088 / 832 | 与 2.2.2 一致 |
| no_custom_fitness `ch_fr44GkWy` | `np.fft.irfft2(a1646, axes=(2, 1), s=(8, 1))` | `a1646` `(1, 8, 4)`，5 | `a1665` `(1, 1, 8)` float64 | 0 / 4 | 4 / 4 | 与 2.2.2 一致 |

- 结论：固定种子验证新增的 5 条候选均归入本记录；加上前 31 条，本记录共收录 36 条同类候选（原始 repeat3 1 条、干净环境 2 条、L3+ 7 条、离线消融 9 次运行 21 条、固定种子验证 3 次运行 5 条）。状态保持“待确认”，分类“环境差异”，不提交上游 issue。

## 补充：固定种子扩展至 5 种子新增 29 条同类差异（2026-12-25）

- 来源：固定种子扩展批次（`ARRAYDIFF_SEED=20261226/20261227/20261228/20261229`、`PYTHONHASHSEED=0`、`--network none`、`-b 600 -i 6 -m 16`，脚本 `scripts/run_ablation_experiments.sh`，master log `results/ablation_batch.log`）：
  - `RANDOM`：seed 20261226（`results/ablation_random_b600_seed20261226/ga_8KZWuV7t`）4 条、seed 20261227（`..._seed20261227/ga_83WO8F8W`）7 条、seed 20261228（`..._seed20261228/ga_tB6zy3aQ`）2 条、seed 20261229（`..._seed20261229/ga_MV4pLd2E`）4 条，合计 17 条。
  - `no_semantic`：seed 20261226 0 条、seed 20261227 0 条、seed 20261228 0 条、seed 20261229（`results/ablation_no_semantic_b600_seed20261229/ga_MV4pLd2E`）2 条，合计 2 条。
  - `no_custom_fitness`：seed 20261226（`results/ablation_no_custom_fitness_b600_seed20261226/ga_8KZWuV7t`）2 条、seed 20261227（`..._seed20261227/ga_83WO8F8W`）5 条、seed 20261228（`..._seed20261228/ga_tB6zy3aQ`）2 条、seed 20261229（`..._seed20261229/ga_MV4pLd2E`）1 条，合计 10 条。
- 复核方式：原始 `a`/`b` 侧 `result.txt` 均为 `1`；将候选 a-side 测试与 `assert_utils.py` 复制到 `results/ablation_seed_triage_20261226_20261229/<ch>/c255`，用宿主隔离的 NumPy 2.5.5 重跑，汇总见同目录 `review_summary.json`。29 条输出均与 2.2.2 侧 shape/dtype 相同、NaN/Inf 掩码逐元素一致、有限元素完全一致（`max_abs_diff=0.0`），且与 1.26.4 侧存在差异。全部输入含 `np.inf`，差异集中在 NaN/Inf 掩码位置或数量（29 条中 19 条同时存在 Inf 掩码位置差异），不是比较器 `inf + finite*j` 误报。

| 运行 / 候选 | 调用 | 输入（shape，`np.inf` 数） | 输出（shape，dtype） | NaN 数 2.2.2 / 1.26.4 | Inf 数 2.2.2 / 1.26.4 | 2.5.5 复核 |
|---|---|---|---:|---:|---:|---|
| RANDOM 20261226 `ch_7OX70ERH` | `np.fft.fftn(a43, axes=(0, 1), s=(8, 6))` | `a43` `(10, 6)`，4 | `a676` `(8, 6)` complex128 | 44 / 46 | 18 / 14 | 与 2.2.2 一致 |
| RANDOM 20261226 `ch_fjRwRpaC` | `np.fft.fft(a385)` | `a385` `(1, 8)`，2 | `a898` `(1, 8)` complex128 | 3 / 5 | 7 / 5 | 与 2.2.2 一致 |
| RANDOM 20261226 `ch_e9W0R9Yp` | `np.fft.irfftn(a385, axes=(1, 0), s=(8, 2))` | `a385` `(1, 8)`，2 | `a1732` `(2, 8)` float64 | 2 / 10 | 14 / 6 | 与 2.2.2 一致 |
| RANDOM 20261226 `ch_BmkCAK7h` | `np.fft.rfftn(a3241, axes=(1, 3, 2), norm='backward', s=(8, 5, 5))` | `a3241` `(3, 4, 5, 2)`，16 | `a3268` `(3, 8, 3, 5)` complex128 | 336 / 346 | 70 / 50 | 与 2.2.2 一致 |
| no_custom_fitness 20261226 `ch_xMz1dgLA` | `np.fft.ifft(a17, norm='forward', n=8)` | `a17` `(5, 2, 3)`，7 | `a222` `(5, 2, 8)` complex128 | 3 / 7 | 47 / 47 | 与 2.2.2 一致 |
| no_custom_fitness 20261226 `ch_V8HM6L9E` | `np.fft.irfft2(a2014, norm='ortho')` | `a2014` `(8, 7)`，9 | `a2068` `(8, 12)` float64 | 93 / 95 | 3 / 1 | 与 2.2.2 一致 |
| RANDOM 20261227 `ch_R8Zep33I` | `np.fft.ifftn(a31, norm='backward', axes=(0, 1, 2, 3, 4), s=(6, 2, 8, 2, 2))` | `a31` `(3, 3, 3, 2, 2)`，18 | `a271` `(6, 2, 8, 2, 2)` complex128 | 381 / 383 | 9 / 9 | 与 2.2.2 一致 |
| RANDOM 20261227 `ch_5yc2AjYG` | `np.fft.ifft2(a6, axes=(0, 1), norm='backward', s=(4, 8))` | `a6` `(3, 5, 1, 1, 4)`，2 | `a868` `(4, 8, 1, 1, 4)` complex128 | 12 / 20 | 28 / 20 | 与 2.2.2 一致 |
| RANDOM 20261227 `ch_MPsL2McJ` | `np.fft.ifft(a706)` | `a706` `(1, 8)`，2 | `a2184` `(1, 8)` complex128 | 2 / 6 | 6 / 6 | 与 2.2.2 一致 |
| RANDOM 20261227 `ch_sb30ZZsc` | `np.fft.rfftn(a5, axes=(0, 2), s=(8, 6))` | `a5` `(5, 10, 1)`，7 | `a2517` `(8, 10, 4)` complex128 | 0 / 16 | 224 / 224 | 与 2.2.2 一致 |
| RANDOM 20261227 `ch_lF6qn00G` | `np.fft.ifft2(a706)` | `a706` `(1, 8)`，2 | `a4544` `(1, 8)` complex128 | 2 / 6 | 6 / 6 | 与 2.2.2 一致 |
| RANDOM 20261227 `ch_0ZXL0kAC` | `np.fft.ifftn(a706, norm='backward')` | `a706` `(1, 8)`，2 | `a5596` `(1, 8)` complex128 | 2 / 6 | 6 / 6 | 与 2.2.2 一致 |
| RANDOM 20261227 `ch_pe8sy30w` | `np.fft.ifft2(a706)` | `a706` `(1, 8)`，2 | `a5744` `(1, 8)` complex128 | 2 / 6 | 6 / 6 | 与 2.2.2 一致 |
| no_custom_fitness 20261227 `ch_2bo637JX` | `np.fft.irfft2(a123, s=(8, 2))` | `a123` `(8, 8, 1)`，5 | `a127` `(8, 8, 2)` float64 | 2 / 18 | 46 / 38 | 与 2.2.2 一致 |
| no_custom_fitness 20261227 `ch_uSiq88Iu` | `np.fft.fftn(a5, axes=(1,), s=(8,))` | `a5` `(5, 10, 1)`，7 | `a191` `(5, 8, 1)` complex128 | 3 / 7 | 31 / 31 | 与 2.2.2 一致 |
| no_custom_fitness 20261227 `ch_72J6HEnE` | `np.fft.irfft2(a30, norm='ortho', s=(8, 6))` | `a30` `(1, 10, 1)`，4 | `a865` `(1, 8, 6)` float64 | 30 / 42 | 18 / 6 | 与 2.2.2 一致 |
| no_custom_fitness 20261227 `ch_zmSXFpHz` | `np.fft.ifft(a809, axis=0)` | `a809` `(8, 9)`，8 | `a1666` `(8, 9)` complex128 | 8 / 18 | 38 / 32 | 与 2.2.2 一致 |
| no_custom_fitness 20261227 `ch_p71JKesS` | `np.fft.fftn(a195, axes=(0, 1), s=(8, 8))` | `a195` `(1, 8)`，2 | `a1761` `(8, 8)` complex128 | 24 / 40 | 56 / 40 | 与 2.2.2 一致 |
| RANDOM 20261228 `ch_pd4aa4MG` | `np.fft.fftn(a220, norm='backward', axes=(0, 1, 2), s=(8, 8, 8))` | `a220` `(4, 7, 1)`，3 | `a1018` `(8, 8, 8)` complex128 | 416 / 480 | 288 / 160 | 与 2.2.2 一致 |
| RANDOM 20261228 `ch_gKN0Lk1Y` | `np.fft.ifft(a12, axis=1, norm='forward')` | `a12` `(6, 8)`，6 | `a2157` `(6, 8)` complex128 | 6 / 14 | 38 / 38 | 与 2.2.2 一致 |
| no_custom_fitness 20261228 `ch_Wg3HlzgO` | `np.fft.fft(a297, axis=0, norm='forward')` | `a297` `(8, 9)`，12 | `a456` `(8, 9)` complex128 | 13 / 17 | 61 / 57 | 与 2.2.2 一致 |
| no_custom_fitness 20261228 `ch_i3nC9WP4` | `np.fft.rfft2(a1039)` | `a1039` `(8, 1)`，2 | `a1055` `(8, 1)` complex128 | 3 / 5 | 7 / 5 | 与 2.2.2 一致 |
| RANDOM 20261229 `ch_QkK1Jzk2` | `np.fft.fft(a41)` | `a41` `(9, 8)`，13 | `a375` `(9, 8)` complex128 | 21 / 27 | 47 / 45 | 与 2.2.2 一致 |
| RANDOM 20261229 `ch_05zqXaCy` | `np.fft.fft2(a41, norm='ortho', s=(3, 8))` | `a41` `(9, 8)`，13 | `a462` `(3, 8)` complex128 | 0 / 12 | 24 / 16 | 与 2.2.2 一致 |
| RANDOM 20261229 `ch_3n4iH510` | `np.fft.ifft2(a585, norm='forward', s=(8, 4))` | `a585` `(2, 1, 1, 4, 4)`，4 | `a590` `(2, 1, 1, 8, 4)` complex128 | 24 / 40 | 56 / 40 | 与 2.2.2 一致 |
| RANDOM 20261229 `ch_8XE1YB66` | `np.fft.fft(a41, norm='ortho')` | `a41` `(9, 8)`，13 | `a602` `(9, 8)` complex128 | 21 / 27 | 47 / 45 | 与 2.2.2 一致 |
| no_semantic 20261229 `ch_u75gSeTr` | `np.fft.ifftn(a24, axes=(0,), s=(8,))` | `a24` `(7,)`，2 | `a144` `(8,)` complex128 | 3 / 5 | 7 / 5 | 与 2.2.2 一致 |
| no_semantic 20261229 `ch_25599X8t` | `np.fft.rfftn(a341, axes=(0, 1), norm='forward', s=(8, 8))` | `a341` `(10, 1)`，1 | `a343` `(8, 5)` complex128 | 0 / 20 | 40 / 40 | 与 2.2.2 一致 |
| no_custom_fitness 20261229 `ch_uE2R7Bz4` | `np.fft.rfft2(a417, norm='ortho')` | `a417` `(2, 8, 1)`，5 | `a553` `(2, 8, 1)` complex128 | 9 / 11 | 13 / 11 | 与 2.2.2 一致 |

- 结论：固定种子扩展新增的 29 条候选均归入本记录；加上前 36 条，本记录共收录 65 条同类候选（原始 repeat3 1 条、干净环境 2 条、L3+ 7 条、无种子离线消融 9 次运行 21 条、固定种子 5 种子 ×3 组共 15 次运行 34 条：RANDOM 20、no_semantic 3、no_custom_fitness 11）。当时状态为“待确认”，分类为“未完全归因的环境差异（疑似 #25536）”；2026-12-27 归因更新见文末，不提交上游 issue。

## 归因收敛与后续策略（2026-12-26，离线文档整理）

- **统一表述**：65 条候选的输入均含 `np.inf`；输出 shape/dtype 相同、两侧均有限的元素一致（或仅有浮点舍入级差异），差异集中在 NaN/Inf 掩码位置或数量；隔离 NumPy 2.5.5 复核与 2.2.2 一致、与 1.26.4 不一致。版本证据显示 NumPy 2.0–2.5.5 共享 pocketfft submodule commit `33ae5dc94c9cdc7f1c78346504a85de87cadaa12`，1.26.4 使用旧 `numpy/fft/_pocketfft.c`；疑似来源是 2.0 的 pocketfft gufunc 重构 PR #25536，但当时尚未做源码级逐调用验证。因此分类当时收敛为“**未完全归因的环境差异（疑似 NumPy 2.0 pocketfft gufunc 重构 #25536）**”，不表述为“已定位根因”或“新 bug”。
- **后续过滤/标记策略（2026-12-26 当时尚未改动官方 handler；2026-12-27 项目只读 hook 已另行实现，见文末更新）**：默认搜索式 FFT 运行建议在生成器侧过滤含 `np.inf`/`np.nan` 的输入，或在测试元数据中标记 `has_non_finite_input` 并单独统计，不作为普通有效差异重复计入候选数；若要研究非有限值语义，则单列该维度并保留两侧输出对照。该策略是后续改进建议，本次未修改 artifact/handler，也未重跑，避免改变既有 37 次统计与 65 条候选口径。
- **不做的动作**：不提交上游 issue；不把 65 条计为 65 个独立 bug；不宣称已确认根因。若未来需要根因级确认，再针对 #25536 的调用路径做源码级逐调用对比或最小 C/ufunc 复现。

## 源码级归因与结论更新（2026-12-27）

- **核实来源**：2026-12-27 通过 WebSearch 检索（本环境 WebFetch/直接 curl 访问 GitHub/NumPy 受网络限制）并结合本地源码/安装包检查，核对 NumPy PR `numpy/numpy#25536`（标题 “MAINT, ENH: Implement calling pocketfft via gufunc and allow out argument”，作者 `mhvk`，2024-01-19 合并，merge commit `539dafa3fbd823bfb490f6355ac2d76d16eddc23`）。其中内部提交 `a62b581d1407ec213d593ccb7a9ee34ff91e158b`（“MAINT: Replace pocketfft with the C++ version and use it in ufuncs”）把 `#include "pocketfft/pocketfft.h"`（旧 C API）改为 `#include "pocketfft/pocketfft_hdronly.h"`（C++ header-only pocketfft），并把 `fft_loop` 从旧 C 的 `make_cfft_plan`/`cfft_function`/`destroy_cfft_plan` 替换为 `get_plan<pocketfft_c<double>>(npts)` 与 `plan->exec(...)`。NumPy 2.0.0 release notes 也列出了 gh-25536 与原生 `out` 参数支持。
- **版本边界**：本地只读源码/wrapper 对比确认 NumPy 1.26.4 使用旧 `numpy/fft/_pocketfft.c` / `_pocketfft_internal`（`pfi.execute`），2.2.2 起使用 `_pocketfft_umath`（`pfu.fft`/`ifft`/...，支持 `out`）；2.0–2.5.5 共享 pocketfft submodule commit `33ae5dc94c9cdc7f1c78346504a85de87cadaa12`。在同一最小复现 `np.fft.fft([0,0,0,0,0,0,np.inf,0])` 上，已实跑 NumPy 2.2.2、2.2.6、2.5.1、2.5.5、2.6.0rc1 均为 2.x 模式（有限/零实部 + ±inf 虚部，如 2.6.0rc1 输出 `[(inf+0j), infj, (-inf+0j), -infj, (inf+0j), infj, (-inf+0j), -infj]`），1.26.4 输出 `nan` 实部 + ±inf 虚部。
- **一致性判断**：65 条候选的输入均含 `np.inf`、输出 shape/dtype 相同、差异集中在 NaN/Inf 掩码；最小复现与 2.x 版本边界、PR #25536 的 C→C++ pocketfft/gufunc 变更一致。未找到 NumPy 上游专门报告这一非有限输入 NaN/Inf 模式的 issue；文档未保证 NaN/Inf 传播位置；第三方 Sagebrush issues `#3270`、`#3658` 与 PDLPorters/pdl issue `#577` 仅讨论实现/操作顺序依赖（旁证，不作为 NumPy 上游确认）。未做逐调用 NaN 传播追踪，因此不宣称根因已逐行定位。
- **结论**：将 65 条同类候选（37 次主统计内 63 条 + 干净环境检查 2 条）从“未完全归因的环境差异”更新为“**已知上游实现变更/环境差异（NumPy 2.0 PR #25536 的 C→C++ pocketfft 与 gufunc 变更；非有限值传播未文档化；非 bug）**”，状态更新为“已确认（已知上游实现变更/环境差异，非 bug）”，不提交上游 issue、不按独立 bug 计数。默认生成策略仍建议过滤或标记 `np.inf`/`np.nan` 输入；本次未改动官方 artifact/handler，以免改变既有 37 次统计与 65 条候选口径（项目 hook 后续另行实现了该策略，见文末 2026-12-27 更新）。

## 后续策略实现（2026-12-27，项目 hook，未改动官方 artifact）

- 在项目只读 hook `scripts/arraydiff_subset_hook/fft_handlers.py`、`sitecustomize.py` 中实现 `ARRAYDIFF_FFT_NONFINITE_MODE=off|mark|filter`，默认 `mark`：`mark` 对静态创建代码直接含 `np.inf`/`np.nan` 的 FFT 输入在生成语句末尾追加 `# fft_nonfinite_input`；`filter` 在 `semantic_filter` 中排除这些变量；`off` 保持原行为。`CreateFixedMultipleArraysBase` 按子数组解析创建代码，避免把有限兄弟数组误标；仅检测静态创建代码，不识别运行时派生非有限值。
- 离线验证：`scripts/fft_nonfinite_input_probe.py` 51 项检查通过；固定种子 20261227 的 mark/filter 各 1 轮离线 pilot 均 16 tests、0 invalid。该策略未用于重跑或改写既有 37 次统计与 65 条归因记录；原 2026-12-26 建议条目作为历史背景保留。
- 生成后静态审计补充（2026-12-27）：filter b600 事后审计发现 1 个测试的 `a41 = np.full((9, 1), np.inf)` 在选变量后被后续变异改写仍进入 `fftn`/`rfft`。为此新增 `scripts/arraydiff_subset_hook/fft_static_audit.py`，在 filter 模式下由 `sitecustomize.py` 包装 `DifferentPythonRunner.run`/`run_batch`，生成后执行前 AST 审计 14 个 FFT transform/shift API 的静态直接非有限输入；违规测试保留生成文件但跳过执行、不计 invalid（仍计入 `test_count`）、不产生候选，写 `<run_dir>/fft_static_audit.jsonl`。验证：`fft_nonfinite_input_probe.py` 扩展至 62 项通过、`fft_static_audit_probe.py` 集成探针通过、既有 b600 只读重审命中目标测试 a/b 共 4 处、1 轮离线 pilot 16 tests/0 invalid/0 跳过。仍不识别运行时派生非有限值；不改变 65 条归因与历史统计口径。
- 带审计 filter b600 验证（2026-12-27）：单次离线（`--network none`，对齐 L3+ 统一比较器配置，`-b 600 -i 6 -m 16`）退出码 0，`ga_3vq7W5hZ` `round=13,time=628.43,test_count=237,invalid_test_count=0`，0 候选、0 error/traceback；审计跳过 2 个违规测试并保留生成文件（`10/ch_dHD9otAP` 的 `ifft2(a130)`、`11/ch_gjRgP9fn` 的 `irfft2(a156)`，各 1 条 JSONL 事件），实际执行 235 个测试、470 个 `result.txt` 全 1，覆盖 16/16 API（执行测试 222/235 含 FFT、5580 次调用）；独立重审仅命中这 2 个测试的 a/b 共 4 处。未计入既有 37 次统计。
