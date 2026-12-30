# Triage 记录：20261224-numpy-222-1264-fft-out-parameter

## 基本信息

- 记录 ID：20261224-numpy-222-1264-fft-out-parameter
- 记录日期：2026-12-24
- 状态：已确认（有意 API 变更，非缺陷）
- 分类：设计差异（NumPy 2.0 起全部 FFT 例程新增 `out=` 参数，非缺陷）
- 框架对：NumPy 2.2.2（`py_310_numpy_222`） vs NumPy 1.26.4（`py_310_numpy_1264`）
- API：`np.fft.fft`、`np.fft.ifft`、`np.fft.rfft`、`np.fft.irfft`、`np.fft.fft2`、`np.fft.ifft2`、`np.fft.rfft2`、`np.fft.irfft2`、`np.fft.fftn`、`np.fft.ifftn`、`np.fft.rfftn`、`np.fft.irfftn`
- 来源：本次差分测试；脚本 `scripts/fft_param_diff_probe.py`；结果 `results/fft_param_diff/numpy_222.json`、`results/fft_param_diff/numpy_1264.json`

## 版本与环境

- Docker 镜像（名称:tag / 镜像 ID）：`arraydiff-numpy-222-1264:latest` / `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`
- 框架 A：NumPy 2.2.2（Python 3.10.16）
- 框架 B：NumPy 1.26.4（Python 3.10.18）
- Python / 其他依赖版本：两环境均为 Python 3.10；无其他依赖
- 运行参数（预算、轮次、种子等）：`fft_param_diff_probe.py`，15 个固定用例；确定性输入，无随机种子

## 输入

- 原始生成测试或复现片段：

```python
import numpy as np

a = np.array([1.0, 2.0, 3.0])
out = np.full(3, -99.0, dtype=np.complex128)
r = np.fft.fft(a, out=out)
print(np.__version__, r.shape, r.dtype, r is out, bool(np.any(out != -99.0)))
```

- 输入说明（形状、dtype、参数合法性等）：`a` 为长度 3 的 float64 一维数组；`out` 为形状 `(3,)`、dtype `complex128` 的合法输出数组，初始填充 -99 以检测是否被写入。完整脚本对 12 个 FFT API 分别提供形状/dtype 匹配的 `out`；另含一个 `fft` 的错误形状 `out`（形状 `(2,)`）作为补充用例。

## 两框架输出

### 框架 A

```text
out_fft     OK shape=[3] dtype=complex128 returned_is_out=True shares_memory=True out_changed=True
out_ifft    OK shape=[3] dtype=complex128 returned_is_out=True shares_memory=True out_changed=True
out_rfft    OK shape=[2] dtype=complex128 returned_is_out=True shares_memory=True out_changed=True
out_irfft   OK shape=[4] dtype=float64 returned_is_out=True shares_memory=True out_changed=True
out_fft2    OK shape=[2, 3] dtype=complex128 returned_is_out=True shares_memory=True out_changed=True
out_ifft2   OK shape=[2, 3] dtype=complex128 returned_is_out=False shares_memory=False out_changed=False
out_rfft2   OK shape=[2, 2] dtype=complex128 returned_is_out=True shares_memory=True out_changed=True
out_irfft2  OK shape=[2, 2] dtype=float64 returned_is_out=False shares_memory=False out_changed=False
out_fftn    OK shape=[2, 3] dtype=complex128 returned_is_out=True shares_memory=True out_changed=True
out_ifftn   OK shape=[2, 3] dtype=complex128 returned_is_out=True shares_memory=True out_changed=True
out_rfftn   OK shape=[2, 2] dtype=complex128 returned_is_out=True shares_memory=True out_changed=True
out_irfftn  OK shape=[2, 2] dtype=float64 returned_is_out=True shares_memory=True out_changed=True
out_fft_wrong_shape ERR ValueError: output array has wrong shape.
```

### 框架 B

```text
out_fft     ERR TypeError: fft() got an unexpected keyword argument 'out'
out_ifft    ERR TypeError: ifft() got an unexpected keyword argument 'out'
out_rfft    ERR TypeError: rfft() got an unexpected keyword argument 'out'
out_irfft   ERR TypeError: irfft() got an unexpected keyword argument 'out'
out_fft2    ERR TypeError: fft2() got an unexpected keyword argument 'out'
out_ifft2   ERR TypeError: ifft2() got an unexpected keyword argument 'out'
out_rfft2   ERR TypeError: rfft2() got an unexpected keyword argument 'out'
out_irfft2  ERR TypeError: irfft2() got an unexpected keyword argument 'out'
out_fftn    ERR TypeError: fftn() got an unexpected keyword argument 'out'
out_ifftn   ERR TypeError: ifftn() got an unexpected keyword argument 'out'
out_rfftn   ERR TypeError: rfftn() got an unexpected keyword argument 'out'
out_irfftn  ERR TypeError: irfftn() got an unexpected keyword argument 'out'
out_fft_wrong_shape ERR TypeError: fft() got an unexpected keyword argument 'out'
```

- 差异摘要：NumPy 2.2.2 的 12 个 FFT 函数签名均接受 `out=`，其中 10 个按预期写入并返回 `out`；`ifft2`、`irfft2` 虽接受 `out=` 但未写入 `out`（单独记录于 `triage/20261224-numpy-222-ifft2-irfft2-out-ignored.md`）。NumPy 1.26.4 的 12 个函数均不接受 `out=`，统一抛出 `TypeError: <func>() got an unexpected keyword argument 'out'`。错误形状 `out` 用例在 2.2.2 为 `ValueError: output array has wrong shape.`，在 1.26.4 仍为上述 `TypeError`。
- 是否已有文档/行为约定说明：NumPy 2.2.2 的 `fft`/`fft2`/`fftn` 等 docstring 在 `out` 参数处标注 `.. versionadded:: 2.0.0`，并说明结果将写入该数组；NumPy 1.26.4 签名不含 `out`。据此初步判断为跨版本新增参数的 API 设计差异，而非 1.26.4 的缺陷。

## 最小复现

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python arraydiff-numpy-222-1264:latest -c "import numpy as np; a=np.array([1.0, 2.0, 3.0]); out=np.full(3, -99.0, dtype=np.complex128); r=np.fft.fft(a, out=out); print(np.__version__, r.shape, r.dtype, r is out, bool(np.any(out != -99.0)))"
```

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_1264/bin/python arraydiff-numpy-222-1264:latest -c "import numpy as np; a=np.array([1.0, 2.0, 3.0]); out=np.full(3, -99.0, dtype=np.complex128); np.fft.fft(a, out=out)" 2>&1 | tail -n 1
```

- 完整脚本复现：

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' arraydiff-numpy-222-1264:latest /scripts/fft_param_diff_probe.py
```

- 最小化步骤：保留单个 `np.fft.fft` 调用；使用长度 3 的 float64 输入与形状/ dtype 匹配的 `complex128` 输出数组；分别切换到两个 conda 环境运行。
- 复现稳定性（重复次数/是否稳定）：探测脚本在两个环境各运行 2 次，结果一致；12 个 API 的接受/拒绝行为稳定。

## 2026-12-30 复核（最新版与上游证据）

- 宿主 NumPy 2.5.1（Python 3.12.9）与隔离安装的 NumPy 2.6.0 均运行 `scripts/fft_param_diff_probe.py`（结果 `results/triage_fft_pending_recheck/fft_param_host_numpy_251.json`、`fft_param_numpy_260.json`，gitignored）：12 个 FFT API 均返回 `status=ok`，全部 `returned_is_out=True`、`shares_memory=True`、`out_changed=True`；与 2.2.2 不同，2.5.1/2.6.0 上 `ifft2`/`irfft2` 也已正确写入并返回 `out`（#30909 已在 2.5.0 修复）。错误形状 `out` 在 2.5.1/2.6.0 仍抛 `ValueError: output array has wrong shape.`。
- NumPy 2.0.0 release notes 明确写明：“Furthermore, all FFT routines have gained an `out` argument that can be used for in-place calculations.”（`gh-25536` / PR #25536）；2.2.2/2.6.0 docstring 的 `out` 参数标注 `.. versionadded:: 2.0.0`。1.26.4 的 12 个函数均无 `out` 参数。

## 核实与提交

- 最新版本是否仍可复现：是（差异为有意 API 演进）：2.2.2、宿主 2.5.1、隔离 2.6.0 均接受 `out=`；2.5.1/2.6.0 上 12/12 API 均正确写入 `out`（2.2.2 的 `ifft2`/`irfft2` 忽略 `out` 已在 2.5.0 修复，见独立记录）；1.26.4 仍对全部 12 个 API 抛 `TypeError`，错误形状 `out` 亦是。
- 已检索的相关 issue/PR：numpy/numpy#25536（NumPy 2.0 FFT 例程新增 `out` 参数并改用 C++ pocketfft；release notes `gh-25536`）；相关 `ifft2`/`irfft2` 忽略 `out` 的 #30909 / #30910 已在 2.5.0 修复。
- 是否已提交 issue：否。该差异是 NumPy 2.0 起有意的 API 新增，不是缺陷，不重复提交。
- 提交日期与编号：不适用
- 备注（待确认点、限制、后续动作）：2026-12-30 复核后将状态由“待确认”更新为“已确认（有意 API 变更，非缺陷）”；不按 bug 计数。2.2.2 中 `ifft2`/`irfft2` 忽略 `out` 的行为另见独立记录 `triage/20261224-numpy-222-ifft2-irfft2-out-ignored.md`。
