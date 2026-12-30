# Triage 记录：20261224-numpy-222-255-fft-empty-axes-out

## 基本信息

- 记录 ID：20261224-numpy-222-255-fft-empty-axes-out
- 记录日期：2026-12-24
- 状态：已确认（已知上游问题；PR #33654 已合并并随 #33840 回移植进入 NumPy 2.6.0：空 `axes` 发出 DeprecationWarning，`irfft2`/`irfftn` 改抛 `ValueError`；不重复提交 issue）
- 分类：真实 bug（已知上游问题：空 `axes=()` 的 N 维 FFT 返回输入数组并忽略 `out`，或抛出 `IndexError`；2.6.0 起改为弃用警告/`ValueError`）
- 框架对：NumPy 2.2.2 / NumPy 2.5.5 同版本契约对照（API 文档/签名约定 vs 实际运行；非跨版本差分）
- API：`fft2`、`ifft2`、`rfft2`、`irfft2`、`fftn`、`ifftn`、`rfftn`、`irfftn`
- 来源：系统化 `out=` 契约探测脚本 `scripts/fft_out_contract_probe.py`；结果文件：
  - `results/fft_out_contract/numpy_222.json`
  - `results/fft_out_contract/numpy_255.json`
  - 相关用例：`empty_axes_no_out`、`empty_axes_with_out`、`empty_axes_s_empty_with_out`

## 版本与环境

- Docker 镜像（名称:tag / 镜像 ID）：`arraydiff-numpy-222-1264:latest` / `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`
- 框架 A：NumPy 2.2.2（Docker `py_310_numpy_222`，Python 3.10.16）
- 框架 B：NumPy 2.5.5（隔离安装目录 `C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255`，Python 3.12.9，记录创建时 PyPI 最新稳定版；GitHub release `v2.5.5` 发布于 2026-11-15）
- 最新版复核：宿主 NumPy 2.5.1（Python 3.12.9）与隔离安装的 NumPy 2.6.0（Python 3.12.9）；GitHub tag `v2.6.0` 提交 `58ae584403051dcd2056843dab10787c4647df74` 日期 2026-12-28；2026-12-30 结果 `results/triage_fft_pending_recheck/fft_out_contract_host_numpy_251.json`、`fft_out_contract_numpy_260.json`（gitignored，178 用例）
- 运行参数：固定输入，无随机种子；结果稳定

## 输入

```python
import numpy as np

x = np.ones((2, 3), dtype=np.float64)
out = np.full((2, 3), -99.0, dtype=np.complex128)
r = np.fft.fftn(x, axes=(), out=out)
print(np.__version__, r is x, r is out, r.dtype, r.shape, bool(np.all(out == -99.0)))
```

- 输入说明：`x` 形状 `(2, 3)`；`out` 形状 `(2, 3)`、dtype `complex128`、初始值 -99；调用 `fftn/fft2/ifftn/ifft2` 时传入 `axes=()`（以及 `s=(), axes=()` 变体）。`rfft2/rfftn/irfft2/irfftn` 使用相同形状输入（`irfft*` 为 `complex128` 输入，其他为 `float64`）。
- 预期结果（按 #33654 标题的目标，2026-12-24 记录）：N 维函数要么返回正确的新 complex 数组，要么把结果写入并返回 `out`；空轴在 2.6 中弃用并最终抛 `ValueError`；`irfftn/irfft2` 应抛 `ValueError` 而不是 `IndexError`。实际 2.6.0 最终合并行为（弃用警告 + `irfft*` `ValueError`，未实现 copy/`out` 写入）见 2026-12-30 复核。

## 两框架输出

### 框架 A（NumPy 2.2.2）与框架 B（NumPy 2.5.5）结果相同

对 2.2.2 与 2.5.5，以下行为均复现：

| API | `axes=()` 无 `out` | `axes=()` 带 `out`（`complex128`，形状 `(2,3)`） | `s=(), axes=()` 带 `out` |
|---|---|---|---|
| `fftn` / `ifftn` / `fft2` / `ifft2` | 返回输入 `x` 本身（`r is x=True`），dtype 仍为 `float64`（不转 complex） | 返回输入 `x` 本身（`returned_is_input=True`），`returned_is_out=False`，`out` 完全未被写入（`out_changed=False`） | 同样返回输入 `x` 本身并忽略 `out` |
| `rfftn` / `rfft2` | `IndexError: list index out of range` | `IndexError: list index out of range` | `IndexError: list index out of range` |
| `irfftn` / `irfft2` | `IndexError: tuple index out of range` | `IndexError: tuple index out of range` | `IndexError: list index out of range` |

例如 2.5.5 实测：

```text
numpy 2.5.5
fft2 empty_axes_with_out: status=ok returned_is_input=True returned_is_out=False return_dtype=float64 out_changed=False
ifft2 empty_axes_with_out: status=ok returned_is_input=True returned_is_out=False return_dtype=float64 out_changed=False
fftn empty_axes_with_out: status=ok returned_is_input=True returned_is_out=False return_dtype=float64 out_changed=False
ifftn empty_axes_with_out: status=ok returned_is_input=True returned_is_out=False return_dtype=float64 out_changed=False
rfft2 empty_axes_with_out: status=error error_type=IndexError error_message=list index out of range
irfft2 empty_axes_with_out: status=error error_type=IndexError error_message=tuple index out of range
rfftn empty_axes_with_out: status=error error_type=IndexError error_message=list index out of range
irfftn empty_axes_with_out: status=error error_type=IndexError error_message=tuple index out of range
```

- 差异摘要：在 2.2.2 和 2.5.5 上，`fftn/ifftn/fft2/ifft2` 在 `axes=()` 时直接返回原始输入对象（不复制、不转 complex、也不写 `out`）；`rfftn/rfft2/irfftn/irfft2` 则直接抛 `IndexError`。这与 docstring 的 `out` 写入约定不一致。
- 是否已有文档/行为约定说明：有；`out` docstring 写明结果写入该数组。上游已有明确记录和修复尝试。

## 最小复现

```python
import numpy as np

x = np.ones((2, 3), dtype=np.float64)
out = np.full((2, 3), -99.0, dtype=np.complex128)
r = np.fft.fftn(x, axes=(), out=out)
print(np.__version__, r is x, r is out, r.dtype, r.shape, bool(np.all(out == -99.0)))
```

- 2.2.2 / 2.5.5 实际输出：`r is x` 为 `True`、`r is out` 为 `False`、`r.dtype` 为 `float64`、`r.shape == (2, 3)`、`np.all(out == -99.0)` 为 `True`。
- 最小化步骤：只保留一个 N-D FFT 调用，传入空 `axes=()` 和形状匹配的 `out`；无需额外参数或随机种子。
- 复现稳定性：固定输入下结果确定；已在 NumPy 2.2.2（Docker）与 2.5.5（隔离安装）实跑复现。

## 源码位置与上游核实结果（2026-12-24，2026-12-30 更新）

- 2.5.5 隔离安装源码 `numpy/fft/_pocketfft.py`（历史 2.5.5 现状）：
  - `_raw_fftnd`（约 741–748 行）：`itl = list(range(len(axes))); itl.reverse()`，`axes=()` 时循环不执行，直接 `return a`，因此 `fft2/ifft2/fftn/ifftn` 返回输入并忽略 `out`。
  - `rfftn`（约 1385–1390 行）与 `irfftn`（约 1604–1609 行）在空 `axes` 下访问 `s[-1]`/`axes[-1]`，抛 `IndexError`。
  - `_cook_nd_args`（约 704–738 行）未对空 `axes` 做处理。
- 上游记录与时间线（2026-12-30 更新）：
  - **numpy/numpy#28890** “BUG: N-D FFTs fail when both `out` and `s` are given”（closed）：由 **PR #32973** “BUG: fft: allow out together with any s in N-D transforms” 解决。PR #32973 于 **2026-11-16** 合并到 `main`（合并提交 `728a00b2d7468d37e24f3a1577ed7a104ef7a4f1`），修改 `_raw_fftnd` 使 `out` 只在最终形状步骤使用，并提到 `rfftn(x, axes=())` 原先抛 `IndexError`，现在像 `fftn` 一样返回输入。
  - **PR #32973 合并时间晚于 2.5.5 发布时间（2026-11-15）**，因此 2.5.5 仍保留旧行为；宿主 NumPy 2.5.1 实测同样保留旧行为。
  - **numpy/numpy#33654** “BUG: fft: return a copy and honor out for empty axes”：原记录时（2026-12-24）为 open；现已合并进 `main`（提交 `9c81814df74626f0dd72cee360e391de1d2baa3b`，2026-12-24T21:10:56-05:00），并由 PR #33840（回移植提交 `3af239aae0a96ad94da114504d3235f853743ccb`，合并提交 `847be6b8009fd7021e5f47aec80a6536f6c070f2`，2026-12-25）进入 v2.6.0 tag（`58ae584403051dcd2056843dab10787c4647df74`，2026-12-28）。最终 diff 为 `_cook_nd_args` 增加 `allow_empty_axes=False`：空 `axes` 且不允许时抛 `ValueError: N-D transforms need at least one axis to transform.`；允许时发出 `DeprecationWarning: N-D transforms with no axes to transform are deprecated and will raise a ValueError in a future version of NumPy. (Deprecated NumPy 2.6)`。**最终合并实现并未按 PR 标题返回 copy 或写入 `out`**；`_raw_fftnd` 传 `allow_empty_axes=True`，空 `axes` 时仍返回原输入。
- 2026-12-30 最新版实测（隔离官方 PyPI NumPy 2.6.0，结果 `results/triage_fft_pending_recheck/fft_out_contract_numpy_260.json`，178 用例）：
  - `fft2`/`ifft2`/`rfft2`/`fftn`/`ifftn`/`rfftn` 在 `empty_axes_no_out`、`empty_axes_with_out`、`empty_axes_s_empty_with_out` 全部 `status=ok` 且发出上述 `DeprecationWarning`；仍 `returned_is_input=True`、`returned_is_out=False`、返回 dtype `float64`，带 `out` 时 `out_changed=False`（`rfft2`/`rfftn` 不再抛 `IndexError`，改为与 complex 函数相同的弃用路径）。
  - `irfft2`/`irfftn` 在三种空 `axes` 用例均 `status=error`、`error_type=ValueError`、`error_message=N-D transforms need at least one axis to transform.`，无 warning；`out` 未被写入。
  - 作为对照，宿主 NumPy 2.5.1（`fft_out_contract_host_numpy_251.json`）与 2.2.2/2.5.5 旧行为一致：`fft2/ifft2/fftn/ifftn` 返回输入并忽略 `out`；`rfft2/rfftn` 抛 `IndexError: list index out of range`；`irfft2/irfftn` 抛 `IndexError: tuple/list index out of range`，无 warning。
- 最新版本是否仍可复现：部分/已变化。2.5.5（及 2.5.1）仍复现旧行为；2.6.0 对 6 个 complex/`rfft*` N-D 函数改为弃用警告但仍返回输入并忽略 `out`，`irfft2`/`irfftn` 改为 `ValueError`。`main` HEAD `552d2031d46fa30dd916a15c0e575bd8e675c53f`（2026-12-30 浅克隆核对）与 2.6.0 一致。
- 已检索的相关 issue/PR：numpy/numpy#28890（closed）、numpy/numpy#32973（merged 到 main，2026-11-16，未进入 2.5.5）、numpy/numpy#33654（merged 到 main，提交 `9c81814d`，并由 PR #33840 回移植为 `3af239aa`，进入 2.6.0）、numpy/numpy#33840（backport PR，merged）。
- 是否已提交 issue：否（上游已有 PR #33654/#33840 跟踪并进入 2.6.0；不重复提交）。
- 提交日期与编号：无（本次未新建 issue）。
- 备注（待确认点、限制、后续动作）：
  - 2026-12-30 复核后将状态由“待确认”更新为“已确认（已知上游问题）”；该问题在 2.2.2/2.5.5 为静默错误行为，2.6.0 起已弃用并将在未来版本改为 `ValueError`；不按本项目新确认 bug 计数，不重复提交 issue。
  - 本条与 `triage/20261224-numpy-222-ifft2-irfft2-out-ignored.md` 不同：后者是默认非空 `axes` 下 `hfft/ifft2/irfft2` 忽略 `out`（#30909，已在 2.5.0 修复）；本条是 `axes=()` 空轴的边界行为（#33654 已合并并经 #33840 进入 2.6.0）。
  - 与 `triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md` 的广播形状问题不同：本条是空 `axes` 直接返回输入/抛 `IndexError`。
