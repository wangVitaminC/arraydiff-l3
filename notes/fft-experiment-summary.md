# ArrayDiff FFT 扩展实验定量汇总（2026-12-24）

## 1. 实验范围与口径

- 框架对：NumPy 2.2.2（`py_310_numpy_222`） vs NumPy 1.26.4（`py_310_numpy_1264`）
- Docker 镜像：`arraydiff-numpy-222-1264:latest`（`sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`）
- API 扩展：`scripts/arraydiff_subset_hook/fft_handlers.py` 新增 16 个 FFT handler；运行时启用 `ARRAYDIFF_ENABLE_FFT=1`、`ARRAYDIFF_API_SUBSET=Fft`
- 公共参数：`-i 6 -m 16 -r /target`；b100 预算为 100 秒，b600 三次预算均为 600 秒；无随机种子参数
- 比较器：b100、b600、b600 repeat2 使用官方比较器行为；b600 repeat3 额外启用 `ARRAYDIFF_COMPARE_FIX=1`
- 口径定义：
  - **候选差异**：`reports/bugs/bugs.csv` 中的行数
  - **有效差异**：核实为两版本真实输出差异（包含状态为“待确认”的环境差异），**不等同于已确认 bug**
  - **无效差异**：比较器/测试问题导致的误报等非缺陷
  - 四组运行的 `statistics.csv` 中 `invalid_test_count` 均为 0；测试数、API 覆盖只统计 a-side，排除 `reports/` 下副本

## 2. 表 1：b100 与三次 b600 主结果

| 运行 | 预算(s) | 墙钟耗时(s) | 完成轮次 | 测试数 | 含 FFT 测试数 | 覆盖 API 数 | 候选差异 | 有效差异 | 无效差异 | 备注 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| b100 (`ga_EUlA3o5t`) | 100 | 154.79 | 1 | 33 | 27 (81.8%) | 12/16 | 0 | 0 | 0 | 第 0 轮初始化已超预算，未进入演化 |
| b600 (`ga_Csvz9Isu`) | 600 | 605.20 | 8 | 152 | 146 (96.1%) | 16/16 | 0 | 0 | 0 | b600 第 1 次 |
| b600 repeat2 (`ga_C2a61p9L`) | 600 | 644.71 | 9 | 169 | 152 (89.9%) | 16/16 | 1 | 0 | 1 | 比较器对 `inf+finite*j` false positive |
| b600 repeat3 (`ga_u7dVPgSK`) | 600 | 641.06 | 11 | 203 | 183 (90.1%) | 16/16 | 1 | 1* | 0 | `np.inf` 输入下跨版本 FFT 输出差异，状态待确认；比较器修复已开启 |

\* repeat3 的 1 条有效差异是已核实的真实数组输出差异（NaN 模式在 2.2.x/2.5.5 与 1.26.4 间不同），但尚未确认为上游 bug，未提交 issue。

## 3. 表 2：三次 b600 的重复方差

样本方差/标准差按 `ddof=1`（3 次独立运行）计算：

| 指标 | 三次 b600 观测值 | 均值 ± 样本标准差 | 样本方差 | 范围 |
|---|---|---|---:|---:|
| 完成轮次 | 8, 9, 11 | 9.33 ± 1.53 | 2.33 | 8–11 |
| 测试数 | 152, 169, 203 | 174.67 ± 25.97 | 674.33 | 152–203 |
| 墙钟耗时(s) | 605.20, 644.71, 641.06 | 630.32 ± 21.83 | 476.72 | 605.20–644.71 |
| 含 FFT 测试数 | 146, 152, 183 | 160.33 ± 19.86 | 394.33 | 146–183 |
| 覆盖 API 数 | 16, 16, 16 | 16.00 ± 0.00 | 0.00 | 16–16 |
| 候选差异 | 0, 1, 1 | — | — | 0–1 |
| 有效差异（含待确认） | 0, 0, 1 | — | — | 0–1 |
| 无效差异 | 0, 1, 0 | — | — | 0–1 |

- b600 三次合计 524 个测试（152+169+203），均覆盖全部 16 个 FFT API；总候选差异 2 条（有效 1 条待确认、无效 1 条）。
- 测试数和轮次波动的主要原因是预算只在轮间检查且运行无随机种子；墙钟耗时相对稳定（约 605–645 秒），但测试数会随生成测试的执行耗时变化。

## 4. 表 3：各 FFT API 的测试覆盖数

每格为“包含该 API 调用的测试数”（同一测试可含多个 API）：

| API | b100 | b600 | b600 repeat2 | b600 repeat3 | b600 三次均值 ± 样本标准差 |
|---|---:|---:|---:|---:|---:|
| `fft` | 0 | 35 | 55 | 82 | 57.33 ± 23.59 |
| `fft2` | 3 | 28 | 26 | 40 | 31.33 ± 7.57 |
| `fftfreq` | 7 | 50 | 74 | 82 | 68.67 ± 16.65 |
| `fftn` | 6 | 31 | 52 | 97 | 60.00 ± 33.72 |
| `fftshift` | 6 | 19 | 67 | 46 | 44.00 ± 24.06 |
| `ifft` | 2 | 28 | 51 | 82 | 53.67 ± 27.10 |
| `ifft2` | 4 | 33 | 8 | 95 | 45.33 ± 44.79 |
| `ifftn` | 0 | 64 | 50 | 49 | 54.33 ± 8.39 |
| `ifftshift` | 0 | 55 | 17 | 111 | 61.00 ± 47.29 |
| `irfft` | 3 | 49 | 45 | 85 | 59.67 ± 22.03 |
| `irfft2` | 0 | 45 | 36 | 64 | 48.33 ± 14.29 |
| `irfftn` | 2 | 69 | 17 | 48 | 44.67 ± 26.16 |
| `rfft` | 3 | 28 | 40 | 84 | 50.67 ± 29.48 |
| `rfft2` | 5 | 16 | 54 | 53 | 41.00 ± 21.66 |
| `rfftfreq` | 1 | 50 | 74 | 94 | 72.67 ± 22.03 |
| `rfftn` | 3 | 61 | 24 | 70 | 51.67 ± 24.38 |

- b100 未生成 `fft`、`ifftn`、`irfft2`、`ifftshift`；三次 b600 均覆盖全部 16 个 API。
- b600 三次中单 API 覆盖波动较大的有 `ifft2`（8–95）、`ifftshift`（17–111）、`irfftn`（17–69），说明小预算重复的单 API 统计方差较大。

## 5. 差异 triage 与 NumPy 2.5.5 复核

### 5.1 repeat2 候选差异（无效/非缺陷）

- 测试 `ch_11VNJCsU`，`np.fft.fftn(a372, axes=(2, 1), s=(5, 6))`
- 原因：比较器 `np.allclose(rtol=1e-7, equal_nan=True)` 对复数 `inf + finite*j` 虚部 1 ULP 差异返回 False（NumPy 2.2.6/2.2.2）而 NumPy 1.26.4 返回 True，属于比较器 false positive。
- 记录：`triage/20261224-numpy-222-1264-fftn-inf-allclose-false-positive.md`（状态：非缺陷；分类：无效输入或测试问题）。

### 5.2 repeat3 候选差异（有效待确认/环境差异）

- 测试 `ch_kX5u4nQU`，`np.fft.fft(a157, norm='forward')`；`a157` 为 `(3, 8)` `float64`，含 5 个 `np.inf`。
- 2.2.2 侧 `a377`：6 个 NaN、22 个 Inf；1.26.4 侧 `a377`：10 个 NaN、22 个 Inf；`real_close=False`、`imag_close=True`；第 0 行索引 1/3/5/7 在 2.x 为有限/零实部 + ±inf 虚部，在 1.26.4 为 `nan` 实部 + ±inf 虚部。
- 最小复现：`np.fft.fft([0,0,0,0,0,0,np.inf,0])`；2.2.2/2.2.6/2.5.1/2.5.5 输出有限实部 + ±inf 虚部，1.26.4 输出 `nan` 实部 + ±inf 虚部；对 `norm=None/forward/backward/ortho` 均存在同类差异。
- **NumPy 2.5.5 实际复核**：在隔离目录 `C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255` 安装并运行 PyPI 最新稳定版 NumPy 2.5.5（`numpy.__version__ == '2.5.5'`，`numpy.__file__` 指向隔离目录）。最小复现输出与 2.2.x 一致；用保存的 `a157` 重新计算 `np.fft.fft(a157, norm="forward")`，结果与保存的 2.2.2 侧 `a377` 在 `np.array_equal(..., equal_nan=True)` 下逐元素完全一致，与 1.26.4 侧 `a377` 仍为 `real_close=False`、`imag_close=True`，NaN 数 6 vs 10、Inf 数 22 vs 22。
- 结论：该差异不是旧版本已修复问题，最新稳定版 2.5.5 仍复现；可能源于 2.0 的 pocketfft 重构（PR `numpy/numpy#25536`），未找到 NumPy 上游直接对应的 issue。
- 提交判断：**不建议直接作为 bug issue 提交**。输入含 `np.inf` 时 FFT 结果在数学上未定义，文档未承诺 NaN/Inf 传播模式，维护者很可能将其视为实现细节；若需要上游反馈，只适合考虑低优先级的文档/兼容性询问。当前不提交。
- 记录：`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`（状态：待确认；分类：环境差异）。

### 5.3 系统化 `out=` 契约探测（2026-12-24）

- 新增固定 probe `scripts/fft_out_contract_probe.py`，覆盖 14 个 FFT 函数（`fft/ifft/rfft/irfft/hfft/ihfft/fft2/ifft2/rfft2/irfft2/fftn/ifftn/rfftn/irfftn`），每版本 178 个用例；结果分别为 `results/fft_out_contract/numpy_222.json`（Python 3.10.16）与 `results/fft_out_contract/numpy_255.json`（Python 3.12.9，隔离安装 NumPy 2.5.5）。
- 2.5.5 基础有效 `out` 用例：14/14 个函数全部返回 `out`、共享内存、写入正确结果且与不传 `out` 数值一致；2.2.2 中 `hfft`/`ifft2`/`irfft2` 忽略 `out`（已确认 #30909，2.5.0 起修复）。
- **待确认候选契约缺陷**：错误形状的 `out` 在未变换轴输入长度为 1 时被 ufunc 广播接受并写入错误形状（如 `x` 形状 `(1,3)`、`out` 形状 `(4,3)`、`np.fft.fft(x, axis=-1, out=out)` 返回 `out` 且 4 行均为结果广播副本，无 `ValueError`）。2.5.5 上 14/14 个 API 可复现，2.2.2 上 11/14 个（#30909 三个函数走忽略 `out` 路径）；源因为 `_raw_fft` 仅检查 `len(shape) != a.ndim or shape[axis] != n_out`，其余轴交给 ufunc 广播；2026-12-24 进一步隔离安装 NumPy 2.6.0rc1（178 用例结果 `results/fft_out_contract/numpy_260rc1.json`）实跑确认 14/14 仍复现，并检查 `main` commit `65f89ed8`（2026-12-23）源码仍未变化；未检索到直接对应上游 issue/PR（#33654 只处理空 axes，不触及此形状检查）；记录 `triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`（状态：已提交；分类：待确认/疑似真实 bug；已提交 numpy/numpy#33824，当前 open），issue 草稿见 `notes/issue-draft-fft-out-wrong-shape-broadcast.md`。
- **同源次要数值错误**：多轴 `s` 且输入某个未变换轴长度为 1 时，`out` 形状匹配期望但数值与不传 `out` 不同（`x` 形状 `(1,3)`、`s=(4,5), axes=(0,1)`、`fftn`，`max_abs_diff=18.0`）；2.5.5 的 `fft2/ifft2/rfft2/fftn/ifftn/rfftn` 与 2.2.2 的 5 个（`ifft2` 忽略 out）复现，`irfft2/irfftn` 正确；上游 PR `#32973` 已合并 `main`（2026-11-16，晚于 2.5.5 发布），2.6.0rc1 实跑已不再复现（`max_abs_diff == 0.0`），确认为旧稳定版路径。
- **空 `axes=()`**：2.2.2 与 2.5.5 行为一致：`fft2/ifft2/fftn/ifftn` 返回输入本身（`r is x=True`，dtype 不变）并忽略 `out`；`rfft2/rfftn` 抛 `IndexError: list index out of range`；`irfft2/irfftn` 抛 `IndexError`；属已知上游问题（`#28890` 由 `#32973` 解决一半、`#33654` open），记录 `triage/20261224-numpy-222-255-fft-empty-axes-out.md`（状态：待确认/已知上游问题；未重复提交）。
- 其他观察：非连续 `out`、只读 `out`、别名 `out=x`、dtype 提升/窄化均按预期或属于 safe cast/精度损失观察，详见 probe JSON 与 triage 备注。

## 6. 可复现命令摘要

```bash
# 1) 安装隔离的 NumPy 2.5.5
/d/Python312/python.exe -m pip install --no-deps --only-binary=:all: \
  --target "C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255" "numpy==2.5.5"

# 2) 用隔离目录中的 NumPy 2.5.5 复核（-I 避免加载宿主 NumPy）
/d/Python312/python.exe -I - <<'PY'
import sys
sys.path.insert(0, r"C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255")
import numpy as np
x = np.array([0,0,0,0,0,0,np.inf,0], dtype=float)
print(np.__version__, np.fft.fft(x).tolist())
PY
```

- 运行配置和完整输出见 `notes/command-log.md`；机制细节见 `notes/fuzzer-mechanics.md` 第 6.9–6.15 节。
