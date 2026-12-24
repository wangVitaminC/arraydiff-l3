# Triage 记录：20261224-numpy-222-255-fft-empty-axes-out

## 基本信息

- 记录 ID：20261224-numpy-222-255-fft-empty-axes-out
- 记录日期：2026-12-24
- 状态：待确认（已知上游 open PR #33654；前置 PR #32973 已合并 main，但最新稳定版 2.5.5 尚未包含；不重复提交 issue）
- 分类：真实 bug（已知上游问题：空 `axes=()` 的 N 维 FFT 返回输入数组并忽略 `out`，或抛出 `IndexError`）
- 框架对：NumPy 2.2.2 / NumPy 2.5.5 同版本契约对照（API 文档/签名约定 vs 实际运行；非跨版本差分）
- API：`fft2`、`ifft2`、`rfft2`、`irfft2`、`fftn`、`ifftn`、`rfftn`、`irfftn`
- 来源：系统化 `out=` 契约探测脚本 `scripts/fft_out_contract_probe.py`；结果文件：
  - `results/fft_out_contract/numpy_222.json`
  - `results/fft_out_contract/numpy_255.json`
  - 相关用例：`empty_axes_no_out`、`empty_axes_with_out`、`empty_axes_s_empty_with_out`

## 版本与环境

- Docker 镜像（名称:tag / 镜像 ID）：`arraydiff-numpy-222-1264:latest` / `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`
- 框架 A：NumPy 2.2.2（Docker `py_310_numpy_222`，Python 3.10.16）
- 框架 B：NumPy 2.5.5（隔离安装目录 `C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255`，Python 3.12.9，当前 PyPI 最新稳定版；GitHub release `v2.5.5` 发布于 2026-11-15）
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
- 预期结果（按 #33654 目标）：N 维函数要么返回正确的新 complex 数组，要么把结果写入并返回 `out`；空轴在 2.6 中弃用并最终抛 `ValueError`；`irfftn/irfft2` 应抛 `ValueError` 而不是 `IndexError`。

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

## 源码位置与上游核实结果（2026-12-24）

- 2.5.5 隔离安装源码 `numpy/fft/_pocketfft.py`：
  - `_raw_fftnd`（约 741–748 行）：`itl = list(range(len(axes))); itl.reverse()`，`axes=()` 时循环不执行，直接 `return a`，因此 `fft2/ifft2/fftn/ifftn` 返回输入并忽略 `out`。
  - `rfftn`（约 1385–1390 行）与 `irfftn`（约 1604–1609 行）在空 `axes` 下访问 `s[-1]`/`axes[-1]`，抛 `IndexError`。
  - `_cook_nd_args`（约 704–738 行）未对空 `axes` 做处理。
- 上游记录：
  - **numpy/numpy#28890** “BUG: N-D FFTs fail when both `out` and `s` are given”（closed）：由 **PR #32973** “BUG: fft: allow out together with any s in N-D transforms” 解决。PR #32973 于 **2026-11-16** 合并到 `main`（合并提交 `728a00b2d7468d37e24f3a1577ed7a104ef7a4f1`），修改 `_raw_fftnd` 使 `out` 只在最终形状步骤使用，并提到 `rfftn(x, axes=())` 原先抛 `IndexError`，现在像 `fftn` 一样返回输入。
  - **PR #32973 合并时间晚于最新稳定版 2.5.5 发布时间（2026-11-15）**，因此 2.5.5 仍保留旧行为。
  - **numpy/numpy#33654** “BUG: fft: return a copy and honor out for empty axes”（open，创建于 2026-12-11，updated 2026-12-23；是 #32973 的后续）：PR 描述称 `axes=()` 的 N-D FFT 将返回新 complex 数组（与 1-D `fft` 相同 dtype），或在填充 `out` 后返回它；为 `fftn/ifftn/rfftn/fft2/ifft2/rfft2` 及 0-d 输入新增测试；对无 axes 的 N-D FFT 引入 NumPy 2.6 deprecation warning；`irfftn/irfft2` 空 axes 从 `IndexError` 改为 `ValueError`；`_cook_nd_args` 增加 `allow_empty_axes=False`，`_raw_fftnd` 传 `allow_empty_axes=True`。
- 最新版本是否仍可复现：是；本地实际运行 2.5.5 复现；`main` 只在 #32973 之后部分改变 `rfftn` 空轴行为，#33654 尚未合并。
- 已检索的相关 issue/PR：numpy/numpy#28890（closed）、numpy/numpy#32973（merged 到 main）、numpy/numpy#33654（open）。
- 是否已提交 issue：否（已有上游 PR #33654 跟踪；不重复提交）。
- 提交日期与编号：无（本次未新建 issue）。
- 备注（待确认点、限制、后续动作）：
  - 本条与 `triage/20261224-numpy-222-ifft2-irfft2-out-ignored.md` 不同：后者是默认非空 `axes` 下 `hfft/ifft2/irfft2` 忽略 `out`（#30909，已在 2.5.0 修复）；本条是 `axes=()` 空轴的边界行为（#33654 尚未合并）。
  - 与 `triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md` 的广播形状问题不同：本条是空 `axes` 直接返回输入/抛 `IndexError`。
