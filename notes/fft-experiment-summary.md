# ArrayDiff FFT 扩展实验定量汇总（2026-12-24）

## 1. 实验范围与口径

- 框架对：NumPy 2.2.2（`py_310_numpy_222`） vs NumPy 1.26.4（`py_310_numpy_1264`）
- Docker 镜像：`arraydiff-numpy-222-1264:latest`（`sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`）
- API 扩展：`scripts/arraydiff_subset_hook/fft_handlers.py` 新增 16 个 FFT handler；运行时启用 `ARRAYDIFF_ENABLE_FFT=1`、`ARRAYDIFF_API_SUBSET=Fft`
- 公共参数：`-i 6 -m 16 -r /target`；b100 预算为 100 秒，b600 三次预算均为 600 秒；无随机种子参数
- 比较器：b100、b600、b600 repeat2 使用官方比较器行为；b600 repeat3 额外启用 `ARRAYDIFF_COMPARE_FIX=1`
- L3+ 增强批次另新增 4 次统一比较器 b600、1 次 b1800 FFT 和 1 次 LinAlg b600 对照，详见第 7 节；第 2–4 节保留原始主实验口径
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
- 结论：该差异不是旧版本已修复问题，最新稳定版 2.5.5 与预发布 2.6.0rc1 仍复现；2026-12-27 已核对 PR `numpy/numpy#25536`（2024-01-19 合并）：它把旧 C pocketfft 替换为 C++ `pocketfft_hdronly.h` 并改用 gufunc，版本边界为 1.26.4 旧 C `_pocketfft.c` vs 2.0.0+ C++ 实现（2.0–2.5.5 共享 pocketfft submodule commit `33ae5dc...`）；已实跑 2.2.2/2.2.6/2.5.1/2.5.5/2.6.0rc1 均为 2.x 模式。未找到 NumPy 上游专门报告该非有限值模式的 issue，文档未保证 NaN/Inf 传播；未做逐调用 NaN 传播追踪，但按已知上游实现变更/环境差异归类，不按 bug 计数。
- 提交判断：**不建议直接作为 bug issue 提交**。输入含 `np.inf` 时 FFT 结果在数学上未定义，文档未承诺 NaN/Inf 传播模式；归类为已知上游实现变更/环境差异，当前不提交。
- 记录：`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`（状态：已确认（已知上游实现变更/环境差异，非 bug）；分类：NumPy 2.0 PR #25536 C→C++ pocketfft/gufunc 变更）。后续默认生成策略建议过滤或单独标记含 `np.inf`/`np.nan` 的输入；2026-12-27 已在项目只读 hook 实现 `ARRAYDIFF_FFT_NONFINITE_MODE=off|mark|filter`（默认 `mark`，`filter` 可排除静态直接非有限输入），官方 artifact/handler 未改动。

### 5.3 系统化 `out=` 契约探测（2026-12-24）

- 新增固定 probe `scripts/fft_out_contract_probe.py`，覆盖 14 个 FFT 函数（`fft/ifft/rfft/irfft/hfft/ihfft/fft2/ifft2/rfft2/irfft2/fftn/ifftn/rfftn/irfftn`），每版本 178 个用例；结果分别为 `results/fft_out_contract/numpy_222.json`（Python 3.10.16）与 `results/fft_out_contract/numpy_255.json`（Python 3.12.9，隔离安装 NumPy 2.5.5）。
- 2.5.5 基础有效 `out` 用例：14/14 个函数全部返回 `out`、共享内存、写入正确结果且与不传 `out` 数值一致；2.2.2 中 `hfft`/`ifft2`/`irfft2` 忽略 `out`（已确认 #30909，2.5.0 起修复）。
- **已提交候选契约/形状校验问题**：错误形状的 `out` 在未变换轴输入长度为 1 时被 ufunc 广播接受并写入错误形状（如 `x` 形状 `(1,3)`、`out` 形状 `(4,3)`、`np.fft.fft(x, axis=-1, out=out)` 返回 `out` 且 4 行均为结果广播副本，无 `ValueError`）。2.5.5 上 14/14 个 API 可复现，2.2.2 上 11/14 个（#30909 三个函数走忽略 `out` 路径）；源因为 `_raw_fft` 仅检查 `len(shape) != a.ndim or shape[axis] != n_out`，其余轴交给 ufunc 广播；2026-12-24 进一步隔离安装 NumPy 2.6.0rc1（178 用例结果 `results/fft_out_contract/numpy_260rc1.json`）实跑确认 14/14 仍复现，并检查 `main` commit `65f89ed8`（2026-12-23）源码仍未变化；未检索到直接对应上游 issue/PR（#33654 只处理空 axes，不触及此形状检查）；记录 `triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`（状态：已提交、待上游确认；分类：API 契约/形状校验问题；已提交 numpy/numpy#33824，当前 open/Backlog；截至 2026-12-30 复核共 5 条评论、updated_at=2026-12-27T17:05:32Z，维护者质疑 AI 文本/影响分析、第三方用户同意该批评、2026-12-27T06:51:24Z 本项目已发布回复 comment 8114234529，2026-12-27T13:01:49Z 维护者 `ngoldbaum` 新增反馈 “Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户 `yassinox-uz` 回复同意该反馈（comment 8125763432，非技术确认），尚无新的技术结论或维护者确认；第三方 PR #33826、#33827 均关闭未合并），issue 记录与已发布回复见 `notes/issue-draft-fft-out-wrong-shape-broadcast.md`。2026-12-27 本地影响探测（`scripts/fft_out_wrong_shape_impact_probe.py`，24 用例，结果 `results/fft_out_contract/wrong_shape_impact_{222,251,255,260rc1}.json`）：2.2.2 接受 11 条、忽略 `out` 3 条，2.5.1/2.5.5/2.6.0rc1 均接受 14 条，全部与广播基线精确一致（`max_abs_diff=0.0`）、数值不一致 0、输入被修改 0、哨兵残留 0（2.2.2 的 3 个 #30909 用例外）；dtype 变体、多轴广播 `(1,1,3)→(2,4,3)`、非连续视图 `out` 视图外未改动；只读 `out`/错误被变换轴/不可广播未变换轴均抛错；共享内存别名用例结果正确但输入被覆盖。未观察到数值错误、越界写或内存破坏，故不再表述为“疑似真实 bug”，待上游判断是否属于设计行为。
- **同源次要数值错误**：多轴 `s` 且输入某个未变换轴长度为 1 时，`out` 形状匹配期望但数值与不传 `out` 不同（`x` 形状 `(1,3)`、`s=(4,5), axes=(0,1)`、`fftn`，`max_abs_diff=18.0`）；2.5.5 的 `fft2/ifft2/rfft2/fftn/ifftn/rfftn` 与 2.2.2 的 5 个（`ifft2` 忽略 out）复现，`irfft2/irfftn` 正确；上游 PR `#32973` 已合并 `main`（2026-11-16，晚于 2.5.5 发布），2.6.0rc1 实跑已不再复现（`max_abs_diff == 0.0`），确认为旧稳定版路径；2026-12-27 影响探测在 2.2.2/2.5.1/2.5.5 复现 `max_abs_diff=18.0`、2.6.0rc1 为 `0.0`，与主错误形状广播路径分开记录。
- **空 `axes=()`**：2.2.2 与 2.5.5（及宿主 2.5.1）行为一致：`fft2/ifft2/fftn/ifftn` 返回输入本身（`r is x=True`，dtype 不变）并忽略 `out`；`rfft2/rfftn` 抛 `IndexError: list index out of range`；`irfft2/irfftn` 抛 `IndexError`；属已知上游问题（`#28890` 由 `#32973` 解决一半；PR `#33654` 已合并 main（`9c81814d`）并经 PR `#33840` 回移植（`3af239aa`）进入 NumPy 2.6.0）。2026-12-30 隔离 2.6.0 实测：`fft2/ifft2/rfft2/fftn/ifftn/rfftn` 发 `DeprecationWarning` 仍返回输入并忽略 `out`，`irfft2/irfftn` 改抛 `ValueError`；最终 diff 未实现 copy/`out` 写入。记录 `triage/20261224-numpy-222-255-fft-empty-axes-out.md`（状态：已确认/已知上游问题；未重复提交）。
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

## 7. L3+ 增强实验（2026-12-24）

- 目的：在原始 b100/三次 b600 主实验之外，补齐统一比较器口径的重复实验、更长预算运行和非 FFT 类别对照。
- 批次脚本：`scripts/run_l3plus_experiments.sh`；顺序执行 6 次运行，时间线 `results/l3plus_batch.log`（2026-12-24T18:15:06+08:00 至 19:37:51+08:00，约 83 分钟），6 次退出码均为 0，日志无 error/traceback。
- 比较器与 hook：FFT 运行统一设置 `PYTHONPATH=/hook`、`ARRAYDIFF_ENABLE_FFT=1`、`ARRAYDIFF_API_SUBSET=Fft`、`ARRAYDIFF_COMPARE_FIX=1`；LinAlg 对照设置 `PYTHONPATH=/hook`、`ARRAYDIFF_API_SUBSET=LinAlg`、`ARRAYDIFF_COMPARE_FIX=1`（不启用 FFT）。
- 口径：测试数、含 FFT 测试数和 API 覆盖只统计 a-side 的 `test_*.py`，排除 `reports/` 下副本；候选差异为 `reports/bugs/bugs.csv` 行数。

### 7.1 统一比较器 b600 ×5（含 repeat3）

| 运行 | 运行 ID | 墙钟耗时(s) | 完成轮次 | 测试数 | 含 FFT 测试数 | 覆盖 API 数 | 候选差异 | 有效差异 | 无效差异 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| repeat3 (`main_fft_subset_b600_repeat3`) | `ga_u7dVPgSK` | 641.06 | 11 | 203 | 183 (90.1%) | 16/16 | 1 | 1* | 0 |
| b600 r2 | `ga_16HhhKrg` | 607.90 | 10 | 186 | 175 (94.1%) | 16/16 | 1 | 1* | 0 |
| b600 r3 | `ga_z2p7J1F1` | 600.24 | 9 | 169 | 161 (95.3%) | 16/16 | 1 | 1* | 0 |
| b600 r4 | `ga_lYyWcn8j` | 654.26 | 10 | 186 | 175 (94.1%) | 16/16 | 1 | 1* | 0 |
| b600 r5 | `ga_WtF1Wm0Y` | 619.58 | 9 | 169 | 152 (89.9%) | 16/16 | 1 | 1* | 0 |

| 指标 | 五次观测值 | 均值 ± 样本标准差（ddof=1） | 范围 |
|---|---|---:|---:|
| 完成轮次 | 11, 10, 9, 10, 9 | 9.80 ± 0.84 | 9–11 |
| 测试数 | 203, 186, 169, 186, 169 | 182.60 ± 14.22 | 169–203 |
| 墙钟耗时(s) | 641.06, 607.90, 600.24, 654.26, 619.58 | 624.61 ± 22.63 | 600.24–654.26 |
| 含 FFT 测试数 | 183, 175, 161, 175, 152 | 169.20 ± 12.46 | 152–183 |
| 覆盖 API 数 | 16, 16, 16, 16, 16 | 16.00 ± 0.00 | 16–16 |

- 五次 b600 合计 913 个测试，均覆盖全部 16 个 FFT API；候选差异 5 条（每次 1 条），全部复核为 `np.inf` 输入下跨版本非有限值输出模式差异（有效差异；2026-12-27 归因为已知上游实现变更/环境差异，PR #25536，非 bug），无效差异 0 条。
- 与原始三次 b600 对比：统一比较器消除了 repeat2 的 `inf + finite*j` 比较器误报；在 5 次统一口径运行中不再出现无效差异，但 `np.inf` 输入的非有限值模式差异在较小预算下即可反复被检出（每次 1 条）。
- 对新增 4 条 b600 候选（`ch_IICzp2aZ`、`ch_PPkjg02S`、`ch_59Vk6DYS`、`ch_LYHXmBKu`）及 b1800 的 3 条候选，均在 Docker 内重新用 NumPy 2.2.2 与 1.26.4 运行最小测试并比较 `result_arrays.npz`；用宿主隔离 NumPy 2.5.5 运行同一脚本，输出在 `np.allclose(rtol=1e-7, equal_nan=True)` 下均与 2.2.2 一致、与 1.26.4 不一致。复核产物位于 `results/l3plus_triage_20261224/`。

### 7.2 b1800 FFT 与 LinAlg b600 对照

| 运行 | 运行 ID | 预算(s) | 墙钟耗时(s) | 完成轮次 | 测试数 | 含 FFT 测试数 / API | 候选差异 | 有效差异 | 无效差异 | 备注 |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| b1800 FFT (`l3plus_b1800_fix`) | `ga_11rVp35e` | 1800 | 1812.26 | 26 | 458 | 444 (96.9%) / 16/16 | 3 | 3* | 0 | 3 条均为 `np.inf` 非有限值模式差异 |
| LinAlg b600 (`l3plus_linalg_b600_fix`) | `ga_iW406Z7s` | 600 | 656.10 | 10 | 186 | 8 个 `np.linalg` API | 0 | 0 | 0 | 4 个 invalid tests 两版本均为 `Singular matrix` |

- b1800 的 3 条候选为 `ch_5dt2pNrB`（`fftn(a547, norm='forward')`）、`ch_UEMcYY26`（`fftn(a5219, norm='ortho', axes=(0,1,2,3), s=(4,3,8,8))`）、`ch_VcZkoE8x`（`fft(a6056, norm='forward')`）；输入均含 `np.inf`，复核结果见 `triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md` 补充章节。
- LinAlg b10 预检（`l3plus_linalg_b10_pilot`，`ga_1lCCpaXK`）生成 21 个测试、1 个 `norm` API、无候选；正式 b600 对照生成 8 个 `np.linalg` API：`det`、`inv`、`matrix_power`、`matrix_rank`、`norm`、`pinv`、`solve`、`tensorinv`；4 个 invalid tests（`ch_0ASSy532`、`ch_u73laHkh`、`ch_BnWD0sBf`、`ch_IGmu9C5U`）在 a/b 两侧均触发 `Singular matrix`，不是跨版本差异，且未生成 `reports/bugs/`。该运行说明现有官方 LinAlg handler 子集可在相同 hook 与比较器下运行并得到 0 候选。
- 新增磁盘占用约 264 MB（r2 30M、r3 29M、r4 33M、r5 28M、b1800 110M、LinAlg b600 31M、LinAlg b10 3.1M 及日志）。
- 记录：7 条新增 L3+ 候选已补入 `triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`，2026-12-27 归因为已知上游实现变更/环境差异（PR #25536，非 bug），未提交上游 issue。

### 7.3 默认 216 API 池 b600 重复对照（2026-12-25）

- 运行方式：默认官方 API 池、不加载 FFT 扩展、开启 `ARRAYDIFF_COMPARE_FIX=1`，参数 `-b 600 -i 6 -m 16`；共 3 次独立重复。

| 运行 | 运行 ID | 墙钟耗时(s) | 轮次 | 测试数 | invalid | 官方清单覆盖 | 候选 / 有效 / 无效 |
|---|---|---:|---:|---:|---:|---:|---|
| 默认池 b600 | `ga_DIFm0qg0` | 613.0 | 15 | 271 | 2 | 200/214（93.5%） | 2 / 2 / 0 |
| default_api_b600_repeat2 | `ga_FHJ6wJMe` | 629.62 | 18 | 322 | 9 | 203/214（94.9%） | 3 / 3 / 0 |
| default_api_b600_repeat3 | `ga_iT2e3Exi` | 606.97 | 15 | 271 | 8 | 200/214（93.5%） | 0 / 0 / 0 |

- 汇总：三次测试数 288.00 ± 29.44，轮次 16.00 ± 1.73，墙钟耗时 616.53 ± 11.73 秒，覆盖官方清单 201.0/214（93.9% ± 1.73 个）；三次并集覆盖 203/214（94.9%），仍有 11 个 API 三次均未出现（`bincount`、`corrcoef`、`divide`、`histogram`、`linalg.eig`、`linalg.svd`、`row_stack`、`sinc`、`split`、`swapaxes`、`tensordot`）；测试中不同名称数为 206/209/206，每次均含清单外 6 个 `amax`、`amin`、`conjugate`、`less_equal`、`tri`、`unique`。
- API 覆盖：从镜像提取官方 `numpy_functions.csv` 216 行（去重 214 个名称）到 `results/default_api_b600/official_numpy_functions_216.txt`。
- 候选差异：共 5 条（2/3/0），去重 3 类，全部为真实行为差异/API 变更，比较器无效差异 0：
  - `np.diagflat`（第 1 次 `ch_Lr5P6N5Z`、第 2 次 `ch_mD3cOGzF`，最小 `np.diagflat(np.float64(1.0), k=2)`：2.2.2 `(3,3)` vs 1.26.4 `()` 的 `0.0`；上游 #16477/#27783，PR #27807 在 2.x 修复）。
  - `np.delete`（第 1 次 `ch_c0twQOfH`、第 2 次 `ch_phzRn051`，最小 `np.delete(np.float64(0.0), 0)`：2.2.2 `(0,)` 空数组 vs 1.26.4 `()` 未初始化内存；上游 #28824，1.26.4 bug、2.2.2 已修复）。
  - `np.trunc`（第 2 次 `ch_B7nOYbS9`：`np.trunc(np.linspace(-12,-44,12,dtype="int64"), out=np.empty(12,dtype="int64",order="F"))`；2.2.2 成功、1.26.4 报 `Cannot cast ufunc 'trunc' output from dtype('float64') to dtype('int64') with casting rule 'same_kind'`；根因是 NumPy 2.1 为 `floor`/`ceil`/`trunc` 增加整数输入循环，PR #26766，属于有意 API 变更，不是 bug）。宿主 NumPy 2.5.1 与 2.2.2 一致。
- 无效测试：19 个（2/9/8），均为 a/b 两侧相同错误（15 个 `Singular matrix`、2 个 `Series must have maximum degree of at least 1.`、2 个 `array must not contain infs or NaNs`），不是跨版本差异。
- 记录：`triage/20261225-numpy-222-1264-default-delete-diagflat.md`（已确认；真实 bug（已知上游问题，2.x 已修复）；未重复提交）；`triage/20261225-numpy-222-1264-default-trunc-int-out.md`（已确认；设计差异（NumPy 2.1 有意 API 变更，非 bug）；未重复提交）。

### 7.4 机制消融（2026-12-25，脱网）

- 运行方式：Docker `--network none`，FFT 16 API 子集，参数 `-b 600 -i 6 -m 16`，`PYTHONPATH=/hook`、`ARRAYDIFF_ENABLE_FFT=1`、`ARRAYDIFF_API_SUBSET=Fft`、`ARRAYDIFF_COMPARE_FIX=1`；三组各 3 次独立重复（首轮 + repeat2 + repeat3，共 9 次），无 LLM API 调用。
- 脚本与日志：`scripts/run_ablation_experiments.sh`（支持 `_repeatN` 后缀 tag）；批次时间线 `results/ablation_batch.log`。

| 配置 | 参数 | 运行 ID（首轮 / repeat2 / repeat3） | 墙钟耗时(s) | 完成轮次 | 测试数 | invalid | 候选 / 有效 / 无效（3 次合计） | 覆盖 API |
|---|---|---|---:|---:|---:|---:|---|---:|
| 基线（统一比较器 b600 ×5） | MOSA + 语义 + custom fitness | 见 7.1 | 624.61 ± 22.63 | 9.80 ± 0.84 | 182.60 ± 14.22 | 0 | 5 / 5 / 0 | 16/16 |
| `RANDOM` | `-a RANDOM` | `ga_KydMYn26` / `ga_b0rO7Tt6` / `ga_Bo2TfmW7` | 631.45 ± 1.43 | 16.67 ± 2.31 | 299.33 ± 39.26 | 0 | 15 / 15 / 0 | 16/16 |
| `no_semantic` | `-e` | `ga_Sv3Wyy03` / `ga_5iQ7LJYE` / `ga_5xOVSA8q` | 615.40 ± 9.76 | 16.67 ± 2.31 | 299.33 ± 39.26 | 43.33 ± 4.73 | 2 / 2 / 0 | 16/16 |
| `no_custom_fitness` | `-n` | `ga_0S5z1h8s` / `ga_cR56BZ44` / `ga_3b9RR8AA` | 629.81 ± 8.59 | 12.67 ± 4.93 | 231.33 ± 83.86 | 0 | 4 / 4 / 0 | 16/16 |

- 单次明细：`RANDOM` 322/254/322 tests、4/2/9 候选；`no_semantic` 254/322/322 tests、38/45/47 invalid、0/1/1 候选；`no_custom_fitness` 135/288/271 tests、0/4/0 候选。
- 三组 9 次共 21 条候选全部为既有 `np.inf` 非有限值环境差异，未产生新根因类别；`RANDOM` 15 条、`no_semantic` 2 条、`no_custom_fitness` 4 条均在最小测试重跑与隔离 NumPy 2.5.5 下与 2.2.2 一致、与 1.26.4 不一致（新增 17 条与 2.2.2 逐元素一致，`results/ablation_triage_20261225/`；首轮 4 条在 `results/ablation_random_triage_20261225/`）。已追加至 `triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`（加上固定种子 5 种子 34 条后该记录共 65 条同类候选）。
- `no_semantic`：130 个 invalid 全部为 a/b 同错：66 个 `index -2 is out of bounds for axis 0 with size 1`、27 个 `axis -2 is out of bounds for array of dimension 1`、28 个 `Invalid number of FFT data points (0) specified.`、3 个 `cannot do a non-empty take from an empty axes.`、4 个 `tuple index out of range`、2 个 `list index out of range`。语义检查主要抑制非法输入。
- `no_custom_fitness`：3 次测试数 135–288，均值 231.33 ± 83.86，与基线 182.60 ± 14.22 重叠且方差大，不能判断 custom fitness 降低生成规模；仅 1/3 次命中 4 条同类候选。
- 首次 `no_semantic` 在 round 4 失败（134s，运行 ID `ga_VaRmKNkl`）：关闭语义约束后选到 0 维变量，FFT handler 的 `range(-ndim, ndim)` 为空触发 `IndexError`。已为 `fft_handlers.py` 增加低维/0 维防护并保留失败目录 `results/ablation_no_semantic_b600_failed_ga_VaRmKNkl`；重跑 `no_semantic` 与 `no_custom_fitness` 均成功。
- 解释边界：三组各 3 次、无固定随机种子、与基线 5 次样本不配对，只作方向性消融，不做显著性结论。
### 7.5 固定种子 5 种子机制消融（2026-12-25，脱网）

- 实现：正式 `scripts/arraydiff_subset_hook/sitecustomize.py` 读取 `ARRAYDIFF_SEED` 并在导入官方搜索代码前调用标准库 `random.seed`；`scripts/run_ablation_experiments.sh` 设置 `PYTHONHASHSEED=0`、向容器传入 `ARRAYDIFF_SEED`、输出目录追加 `_seed<seed>`。未修改官方 artifact/Docker，未加入固定轮数机制，仍使用官方 `-b 600 -i 6 -m 16` 墙钟预算。
- 种子与批次：保留试点 seed `20261225`，补跑 seed `20261226`、`20261227`、`20261228`、`20261229`；每个种子运行 `RANDOM`、`no_semantic`、`no_custom_fitness` 三组，共 15 次有效运行。批次日志 `results/ablation_batch.log`，2026-12-25 15:11:16 至 17:16:16 完成 seed26–29 的 12 次补跑，全部退出码 0；每份 run log 均记录一次 `[arraydiff-hook] random seed set: <seed>`。
- 汇总（每组 n=5，均值 ± 样本标准差，ddof=1）：

| 配置 | 墙钟耗时(s) | 完成轮次 | 测试数 | invalid / 次 | 候选 / 次 | 候选合计 | 含 FFT 测试数 | API 覆盖 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `RANDOM` | 619.69 ± 12.24 | 16.60 ± 2.07 | 298.20 ± 35.25 | 0.00 ± 0.00 | 4.00 ± 1.87 | 20 | 279.00 ± 32.56 | 16/16 |
| `no_semantic` | 621.46 ± 17.08 | 15.20 ± 2.05 | 274.40 ± 34.84 | 40.80 ± 7.09 | 0.60 ± 0.89 | 3 | 260.80 ± 36.81 | 16/16 |
| `no_custom_fitness` | 622.12 ± 17.84 | 15.00 ± 3.00 | 271.00 ± 51.00 | 0.00 ± 0.00 | 2.20 ± 1.64 | 11 | 250.40 ± 47.39 | 16/16 |

- 15 次明细：

| seed | 配置 | 运行 ID | 轮次 | 墙钟耗时(s) | 测试数 | invalid | 候选 |
|---|---|---|---:|---:|---:|---:|---:|
| 20261225 | `RANDOM` | `ga_259Ricc5` | 19 | 621.43 | 339 | 0 | 3 |
| 20261225 | `no_semantic` | `ga_259Ricc5` | 17 | 611.51 | 305 | 45 | 1 |
| 20261225 | `no_custom_fitness` | `ga_259Ricc5` | 15 | 620.23 | 271 | 0 | 1 |
| 20261226 | `RANDOM` | `ga_8KZWuV7t` | 17 | 609.19 | 305 | 0 | 4 |
| 20261226 | `no_semantic` | `ga_8KZWuV7t` | 16 | 607.17 | 288 | 49 | 0 |
| 20261226 | `no_custom_fitness` | `ga_8KZWuV7t` | 18 | 617.62 | 322 | 0 | 2 |
| 20261227 | `RANDOM` | `ga_83WO8F8W` | 18 | 624.00 | 322 | 0 | 7 |
| 20261227 | `no_semantic` | `ga_83WO8F8W` | 17 | 636.13 | 305 | 43 | 0 |
| 20261227 | `no_custom_fitness` | `ga_83WO8F8W` | 18 | 606.25 | 322 | 0 | 5 |
| 20261228 | `RANDOM` | `ga_tB6zy3aQ` | 14 | 606.80 | 254 | 0 | 2 |
| 20261228 | `no_semantic` | `ga_tB6zy3aQ` | 13 | 608.89 | 237 | 32 | 0 |
| 20261228 | `no_custom_fitness` | `ga_tB6zy3aQ` | 12 | 613.90 | 220 | 0 | 2 |
| 20261229 | `RANDOM` | `ga_MV4pLd2E` | 15 | 637.05 | 271 | 0 | 4 |
| 20261229 | `no_semantic` | `ga_MV4pLd2E` | 13 | 643.60 | 237 | 35 | 2 |
| 20261229 | `no_custom_fitness` | `ga_MV4pLd2E` | 12 | 652.61 | 220 | 0 | 1 |

- 合计与方向性结论：15 次共 9316.38s、4218 tests（其中含 FFT 测试 3951）、204 invalid、34 条候选（RANDOM 20、no_semantic 3、no_custom_fitness 11）。三次方向与无种子 9 次消融一致（`RANDOM` 候选率最高，`no_semantic` 产生全部 invalid 且候选最少），但每组仅 5 个种子、且不是严格配对设计，仍只作方向性描述，不做显著性结论。
- 无效测试：204 个全部为 a/b 两侧相同错误，按原因合计 `index -2 is out of bounds for axis 0 with size 1` 123、`axis -2 is out of bounds for array of dimension 1` 40、`Invalid number of FFT data points (0) specified.` 31、`list index out of range` 3、`tuple index out of range` 2、`not enough values to unpack (expected 2, got 0)` 2、`axis -1 is out of bounds for array of dimension 0` 1、`axis -2 is out of bounds for array of dimension 0` 1、`cannot do a non-empty take from an empty axes.` 1。
- 候选复核：全部 34 条（seed25 5 条 + seed26–29 29 条）输入含 `np.inf`，a/b 两侧 `result.txt` 均为 `1`，输出 shape/dtype 相同，差异集中在 NaN/Inf 掩码位置或总数（有限元素最大绝对差约 `7.11e-15`）。seed26–29 新增 29 条复制到 `results/ablation_seed_triage_20261226_20261229/<ch>/c255`，在宿主隔离 NumPy 2.5.5 下 29/29 退出码 0、`result.txt=1`，shape/dtype、NaN/Inf 掩码与有限元素均与 2.2.2 侧完全一致（`max_abs_diff=0.0`），与 1.26.4 侧存在差异，汇总见 `review_summary.json`；seed25 5 条复核产物在 `results/ablation_seed_triage_20261225/`。34 条按 API：`fftn` 6、`ifft` 5、`fft` 4、`ifft2` 4、`irfft2` 4、`rfftn` 3、`ifftn` 3、`irfftn` 2、`rfft2` 2、`fft2` 1，共 33 个不同 `locate` 字符串。已全部追加至 `triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`，该记录同类候选总数 65。
- 配对性限制（重要更正）：同一种子三组第 0 轮测试 ID 两两交集为 0；但按测试文件内容 SHA-256 检查，每个种子下 `RANDOM` 与 `no_custom_fitness` 第 0 轮共享 16/33 个字节完全相同的测试（文件名/ID 不同），`no_semantic` 与这两组的内容交集按 seed 依次为 0/0、2/2、0/0、2/2、1/1。这说明初始种群存在部分共享内容，但三组 RNG 消耗路径不同，不是严格 common random numbers 配对；同时官方墙钟截断只在每轮开头检查，种子相同仍可能轮次数不同（同种子内三组轮次差 1–3），固定种子只保证已完成轮次为严格前缀。此前“第 0 轮测试 ID/内容无交集”的表述不准确，已更正。
- 成本口径：前序 37 次 fuzzer 有效运行（含固定种子 15 次、无种子消融 9 次，不含失败运行）共 23792.05s（约 6 小时 37 分）、9483 tests、69 条候选（68 有效 / 1 无效）；这 37 次 fuzzer 运行 LLM API 调用 0 次、token 0。早期 22/25/37 次合计曾把无种子消融首轮 3 次（1884.09s、711 tests）重复计入，已按逐运行 `statistics.csv` 更正。另于 2026-12-25 完成 LLM 需求迁移最小试点（5 国产模型 ×16 Octave API = 80 对、424,752 tokens，80/80 HTTP 200、schema/映射 72/80），详见 `report/report.md` 5.8 节与 `notes/llm-pilot-protocol.md`；该试点本身不产生 bug 结论，也不改变上述 fuzzer 统计。随后 2 次 120 秒脱网 handler 子集接回验证（共 273.15s、64 tests、0 invalid、0 候选、14/16 API 覆盖、无 LLM API 调用）为独立接线/合规性检查，不计入 37 次合计，详见报告 5.8.1 节与 `notes/llm-pilot-fuzzer-validation.md`。


## 8. FFT 非有限输入 filter b600 对照（2026-12-27）

- 配置：单次离线（`--network none`）FFT b600，对齐 L3+ 统一比较器 b600 ×5（`ARRAYDIFF_COMPARE_FIX=1`、`ARRAYDIFF_FFT_NONFINITE_MODE=filter`、`-b 600 -i 6 -m 16`）；输出 `results/fft_nonfinite_filter_b600/`（gitignored，42MB），不计入既有 37 次统计。
- 结果：`ga_kCzmZQ0c`，`round=12, time=615.25, test_count=220, invalid_test_count=0`；440 个 `result.txt` 全为 1，0 候选；202/220 个测试含 FFT 调用，覆盖 16/16 API（共 4732 次调用）。与 L3+ 统一比较器 b600 ×5（测试 182.60±14.22、候选 5/5）相比方向一致，但仅单次无种子，不能作因果/显著性结论。
- 静态审计：发现 1/220 个测试（`5/ch_f2dcRDiY`）仍含 2 个静态直接 `np.inf` FFT 调用（`a41 = np.full((9, 1), np.inf, ...)` 被 `fftn/rfft` 使用）；原因是 filter 只在 FFT handler 选择变量时生效，后续变异可把已选数组的创建语句改写为含 `np.inf` 的 `Full`。该测试两侧一致、0 候选；严格排除需生成后审计或约束创建语句变异。完整记录见 `notes/command-log.md` 与 `report/report.md` 8.4。

### 8.1 `filter` 生成后静态审计（2026-12-27）

- 实现：新增 `scripts/arraydiff_subset_hook/fft_static_audit.py`（AST 扫描 14 个 FFT transform/shift API，解析 `np.inf`/`np.nan` 创建赋值、多目标 `np.atleast_*` 对齐、有限重赋值清除和函数体）；`sitecustomize.py` 在 `ARRAYDIFF_ENABLE_FFT=1` 且 `ARRAYDIFF_FFT_NONFINITE_MODE=filter` 时内存包装 `DifferentPythonRunner.run`/`run_batch`，执行前审计生成测试。违规时保留生成文件、跳过执行（不产生结果、候选或 invalid），写入 `<run_dir>/fft_static_audit.jsonl` 与 stderr，启动日志输出 `FFT post-generation static audit enabled`。`dry_run=True` 的报告复读路径不触发跳过；未改官方 artifact。
- 验证：扩展 `scripts/fft_nonfinite_input_probe.py` 至 62 项检查全部通过（`passed=true`、`failures=[]`）；新增 `scripts/fft_static_audit_probe.py` 集成探针通过（`run_batch`/`run` 均跳过违规测试、生成文件存在、无 `result.txt`、2 条 JSONL 事件、1 个 `fft.fft`/`a_bad` 违规）；只读重审既有 filter b600 结果准确命中 `ga_kCzmZQ0c/5/ch_f2dcRDiY` 的 a/b 两侧共 4 处（每侧 `fft.fftn`/`fft.rfft` 各 1，输入 `a41`，定义 `a41 = np.full((9, 1), np.inf, dtype="float64")`），未命中其他测试；1 轮离线 pilot（`ARRAYDIFF_MAX_ROUNDS=1`、`-b 240 -i 4 -m 8`、固定种子 `20261227`、`--network none`）`round=1,time=37.2,test_count=16,invalid_test_count=0`，32 个测试文件、0 审计跳过、0 错误。
- 边界与状态：仅检测静态直接含 `np.inf`/`np.nan` 的创建来源（及直接字面量参数），不识别 `log(0)`、除以零等运行时派生非有限值；被跳过测试仍计入 GA 的 `test_count`。结果在 gitignored `results/fft_static_audit_*`；代码与文档已提交并推送（`89c77f0`），不计入既有 37 次统计。

### 8.2 带生成后审计的 filter b600 对照（2026-12-27）

- 配置：单次离线（`--network none`）FFT b600，对齐 L3+ 统一比较器配置（`ARRAYDIFF_COMPARE_FIX=1`、`ARRAYDIFF_FFT_NONFINITE_MODE=filter`、`-b 600 -i 6 -m 16`）；输出 `results/fft_static_audit_filter_b600/`（46MB，gitignored），日志 `results/fft_static_audit_filter_b600_run.log`，不计入既有 37 次统计。
- 结果：退出码 0；日志含 `FFT non-finite input policy: filter`、`FFT post-generation static audit enabled`，无 error/traceback；`ga_3vq7W5hZ`：`round=13, time=628.43, max_pop=16, budget=600, test_count=237, invalid_test_count=0`，墙钟约 629.8s。a/b 各 237 个测试文件（共 474），执行 235 个测试，470 个 `result.txt` 全为 `1`，0 候选；执行的 235 个 a-side 测试中 222 个含 FFT（94.5%），覆盖 16/16 API，共 5580 次调用（含跳过则 224/237、5713 次）。
- 审计与跳过：2 条 JSONL 事件、2 个违规，未执行且无 `result.txt`：第 10 轮 `10/ch_dHD9otAP`（`ifft2(a130, ...)`，`a130` 第 11 行含 `np.inf`），第 11 轮 `11/ch_gjRgP9fn`（`irfft2(a156, s=(6, 2))`，`a156 = np.full((5, 6, 1), np.inf, ...)` 第 36 行）。独立重审 `results/fft_static_audit_filter_b600_reaudit.json` 仅命中这 2 个测试的 a/b 共 4 个文件、4 处违规，无其他静态直接非有限 FFT 输入。
- 比较/边界：与未审计 filter b600（12 轮、220 tests、0 候选、1 个漏网测试）及 L3+ 统一比较器 b600 ×5（轮次 9.80±0.84、测试 182.60±14.22、候选 5/5）方向一致，但单次无种子，不作显著性/因果结论；只检测静态直接非有限输入，跳过测试仍计入 `test_count` 但不计 invalid/候选。
