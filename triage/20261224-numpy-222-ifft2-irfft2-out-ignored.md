# Triage 记录：20261224-numpy-222-ifft2-irfft2-out-ignored

## 基本信息

- 记录 ID：20261224-numpy-222-ifft2-irfft2-out-ignored
- 记录日期：2026-12-24
- 状态：待确认
- 分类：待确认（初步判断为疑似真实 bug：API 接受 `out` 但实际忽略，且与文档/源码签名约定不符）
- 框架对：NumPy 2.2.2 内部契约对照（API 文档/签名约定 vs 实际运行；非跨版本差分）
- API：`np.fft.ifft2`、`np.fft.irfft2`
- 来源：本次差分测试；脚本 `scripts/fft_param_diff_probe.py` 的 `out_ifft2`、`out_irfft2` 用例；结果 `results/fft_param_diff/numpy_222.json`；补充小脚本验证 `out` 内容与返回值

## 版本与环境

- Docker 镜像（名称:tag / 镜像 ID）：`arraydiff-numpy-222-1264:latest` / `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`
- 框架 A：NumPy 2.2.2（`py_310_numpy_222`，Python 3.10.16）
- 框架 B：NumPy 2.2.2 文档/源码约定（同一环境；另注：NumPy 1.26.4 不接受 `out`，已在跨版本记录中单独分类）
- Python / 其他依赖版本：Python 3.10.16；无其他依赖
- 运行参数（预算、轮次、种子等）：固定输入，无随机种子；重复验证 2 次结果一致

## 输入

- 原始生成测试或复现片段：

```python
import numpy as np

a = np.ones((2, 3))
out = np.full((2, 3), -99.0, dtype=np.complex128)
r = np.fft.ifft2(a, out=out)
print(np.__version__)
print("is_out=", r is out)
print("shares_memory=", np.shares_memory(r, out))
print("out_unchanged=", bool(np.all(out == -99.0)))
print("matches_no_out=", bool(np.allclose(r, np.fft.ifft2(a))))
```

- 输入说明（形状、dtype、参数合法性等）：`a` 形状 `(2, 3)`；`out` 形状 `(2, 3)`、dtype `complex128`，与 `ifft2` 的输出形状/dtype 匹配。`irfft2` 用例为 `a = np.ones((2, 2), dtype=np.complex128)`、`out = np.full((2, 2), -99.0, dtype=np.float64)`，调用 `np.fft.irfft2(a, s=(2, 2), out=out)`。

## 两框架输出

### 框架 A

```text
numpy 2.2.2
ifft2 is_out False shares False out_unchanged True matches_no_out True
irfft2 is_out False shares False out_unchanged True matches_no_out True
```

探测脚本中的对应结果：

```text
out_ifft2  OK shape=[2, 3] dtype=complex128 returned_is_out=False shares_memory=False out_changed=False
out_irfft2 OK shape=[2, 2] dtype=float64 returned_is_out=False shares_memory=False out_changed=False
```

### 框架 B

```text
NumPy 2.2.2 文档/源码约定：
- ifft2 docstring 对 out 参数写明："If provided, the result will be placed in this array."
- irfft2 docstring 对 out 参数写明："If provided, the result will be placed in this array."
- 两者签名均含 out=None（.. versionadded:: 2.0.0）
- 但实际源码未透传 out：
  ifft2:  return _raw_fftnd(a, s, axes, ifft, norm, out=None)
  irfft2: return irfftn(a, s, axes, norm, out=None)
```

实际运行中调用方传入的 `out` 没有被写入，返回的是独立的新数组（`shares_memory=False`），且不依赖 `out`；返回数组数值与不传 `out` 的结果一致（`matches_no_out=True`）。

- 差异摘要：2.2.2 中 `ifft2`/`irfft2` 接受 `out=` 关键字并返回形状/数值正确的新数组，但完全忽略调用方提供的 `out` 数组：`r is out` 为 `False`、`np.shares_memory(r, out)` 为 `False`，且 `out` 保持初始值 -99 不变。这与它们 docstring 的“结果写入该数组”约定以及同版本 `fft2`/`rfft2`/`ifftn`/`irfftn` 的实际行为不一致。
- 是否已有文档/行为约定说明：有；上述 docstring 明确说明 `out` 会接收结果；但源码把 `out=None` 硬编码在 `_raw_fftnd(...)` / `irfftn(...)` 调用中，尚未对照最新版本或已有 issue 核实。

## 最小复现

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python arraydiff-numpy-222-1264:latest -c "import numpy as np; a=np.ones((2, 3)); out=np.full((2, 3), -99.0, dtype=np.complex128); r=np.fft.ifft2(a, out=out); print(np.__version__, 'is_out=', r is out, 'shares=', np.shares_memory(r, out), 'out_unchanged=', bool(np.all(out == -99.0)), 'matches=', bool(np.allclose(r, np.fft.ifft2(a))))"
```

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python arraydiff-numpy-222-1264:latest -c "import numpy as np; a=np.ones((2, 2), dtype=np.complex128); out=np.full((2, 2), -99.0, dtype=np.float64); r=np.fft.irfft2(a, s=(2, 2), out=out); print(np.__version__, 'is_out=', r is out, 'shares=', np.shares_memory(r, out), 'out_unchanged=', bool(np.all(out == -99.0)), 'matches=', bool(np.allclose(r, np.fft.irfft2(a, s=(2, 2)))))"
```

- 最小化步骤：保留单个 `ifft2` 或 `irfft2` 调用；用形状和 dtype 匹配的 `out` 数组；对比 `r is out`、`np.shares_memory(r, out)`、`out` 是否保持哨兵值 -99、以及返回值是否等于不传 `out` 的结果。
- 复现稳定性（重复次数/是否稳定）：重复运行 2 次结果一致；`out` 始终未被修改且返回新数组。

## 核实与提交

- 最新版本是否仍可复现：待确认（尚未测试 NumPy 最新版本）
- 已检索的相关 issue/PR：未检索（待确认）
- 是否已提交 issue：否
- 提交日期与编号：
- 备注（待确认点、限制、后续动作）：按规则状态保持“待确认”，不宣称“已确认的新 bug”。已定位到 2.2.2 安装源码 `/opt/conda/envs/py_310_numpy_222/lib/python3.10/site-packages/numpy/fft/_pocketfft.py` 中 `ifft2`（约 1257 行）和 `irfft2`（约 1687 行）均传入 `out=None`。建议下一步核对 NumPy 最新版本是否修复，并检索已有 issue/PR；NumPy 1.26.4 因不支持 `out`，无法复现此单版本契约问题。
