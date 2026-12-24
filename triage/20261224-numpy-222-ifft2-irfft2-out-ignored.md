# Triage 记录：20261224-numpy-222-ifft2-irfft2-out-ignored

## 基本信息

- 记录 ID：20261224-numpy-222-ifft2-irfft2-out-ignored
- 记录日期：2026-12-24
- 状态：已确认（上游已有 issue #30909，修复 PR #30910，NumPy 2.5.0 起）
- 分类：真实 bug（已在上游确认并修复：API 接受 `out` 但实际忽略，且与文档/源码签名约定不符）
- 框架对：NumPy 2.2.2 内部契约对照（API 文档/签名约定 vs 实际运行；非跨版本差分）
- API：`np.fft.ifft2`、`np.fft.irfft2`（同一上游 issue 还涉及 `np.fft.hfft`）
- 来源：本次差分测试；脚本 `scripts/fft_param_diff_probe.py` 的 `out_ifft2`、`out_irfft2` 用例；结果 `results/fft_param_diff/numpy_222.json`；补充小脚本验证 `out` 内容与返回值；系统化 `out=` 契约探测 `scripts/fft_out_contract_probe.py`（178 用例，`results/fft_out_contract/numpy_222.json` 与 `numpy_255.json`）进一步确认 2.2.2 的 `hfft`/`ifft2`/`irfft2` 忽略 `out`，2.5.5 已全部正常写入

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
- 是否已有文档/行为约定说明：有；上述 docstring 明确说明 `out` 会接收结果；源码把 `out=None` 硬编码在 `_raw_fftnd(...)` / `irfftn(...)` 调用中，已由上游 issue/PR 与后续发布版本证实是 bug。

## 最小复现

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python arraydiff-numpy-222-1264:latest -c "import numpy as np; a=np.ones((2, 3)); out=np.full((2, 3), -99.0, dtype=np.complex128); r=np.fft.ifft2(a, out=out); print(np.__version__, 'is_out=', r is out, 'shares=', np.shares_memory(r, out), 'out_unchanged=', bool(np.all(out == -99.0)), 'matches=', bool(np.allclose(r, np.fft.ifft2(a))))"
```

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python arraydiff-numpy-222-1264:latest -c "import numpy as np; a=np.ones((2, 2), dtype=np.complex128); out=np.full((2, 2), -99.0, dtype=np.float64); r=np.fft.irfft2(a, s=(2, 2), out=out); print(np.__version__, 'is_out=', r is out, 'shares=', np.shares_memory(r, out), 'out_unchanged=', bool(np.all(out == -99.0)), 'matches=', bool(np.allclose(r, np.fft.irfft2(a, s=(2, 2)))))"
```

- 最小化步骤：保留单个 `ifft2` 或 `irfft2` 调用；用形状和 dtype 匹配的 `out` 数组；对比 `r is out`、`np.shares_memory(r, out)`、`out` 是否保持哨兵值 -99、以及返回值是否等于不传 `out` 的结果。
- 复现稳定性（重复次数/是否稳定）：重复运行结果一致；`out` 始终未被修改且返回新数组。

## 上游核实结果（2026-12-24）

- 已有 issue：**numpy/numpy#30909** — “BUG: np.fft.hfft ignores the 'out' parameter [DeepTest]”
  - 链接：https://github.com/numpy/numpy/issues/30909
  - 状态：closed（`state_reason=completed`）；创建于 2026-03-02T01:27:04Z，关闭于 2026-03-02T07:16:42Z
  - 标签：`00 - Bug`、`component: numpy.fft`；无 milestone
  - 报告环境：NumPy 2.3.5、Python 3.13.12；报告者通过 DeepTest Python Verifier 发现
  - 维护者 WarrenWeckesser 于 2026-03-02T02:08:03Z 评论确认：“three functions that have this problem: `hfft`, `ifft2`, and `irfft2`”，并给出 `_pocketfft.py` 第 628、1263、1693 行链接
- 修复 PR：**numpy/numpy#30910** — “BUG: fft: Fix handling of out parameter for hfft, ifft2 and irfft2.”
  - 链接：https://github.com/numpy/numpy/pull/30910
  - 状态：merged；创建于 2026-03-02T03:06:23Z，合并于 2026-03-02T07:16:41Z
  - 合并提交：`f4a9e6561293871d790d67e724a8784a7d0155f7`（base：`numpy:main`）
  - 修改文件：`numpy/fft/_pocketfft.py`（3 行修改）、`numpy/fft/tests/test_pocketfft.py`（新增 3 个测试）
  - 关键修改：
    - `hfft`: `irfft(..., out=None)` → `irfft(..., out=out)`
    - `ifft2`: `_raw_fftnd(a, s, axes, ifft, norm, out=None)` → `out=out`
    - `irfft2`: `irfftn(a, s, axes, norm, out=None)` → `out=out`
  - 新增测试：`test_ifft2_out`、`test_irfft2_out`、`test_hfft_out`，断言 `result is out`
- 版本核实（直接检查 GitHub tag 的 `numpy/fft/_pocketfft.py` 源码；PyPI 日期来自 pypi.org JSON）：
  - `v2.4.2`（2026-01-31）、`v2.4.3`（2026-03-09）、`v2.4.4`（2026-03-29）、`v2.4.5`（2026-05-15）、`v2.4.6`（2026-05-18）：`hfft`/`ifft2`/`irfft2` 仍传 `out=None`，未包含修复（2.4.3 虽晚于合并日期，但未进入 2.4.x 分支）
  - `v2.5.0rc1`（2026-06-02）、`v2.5.0`（2026-06-21）、`v2.5.5`（2026-11-15，当前 PyPI 最新稳定版）、`main`：三处均已透传 `out=out`
  - 结论：首次包含修复的预发布版本为 **2.5.0rc1**，首次稳定版本为 **2.5.0**；2.2.2 受影响（早于修复）
- 相关但不是同一问题：**numpy/numpy#33654**（“BUG: fft: return a copy and honor out for empty axes”，2026-12-11 打开，截至核实仍为 open）— 处理 `axes=()` 空轴时 N 维 FFT 返回输入并忽略 `out`，是 #32973 的后续；当前记录使用的是默认非空 axes，不受该 PR 影响，也不改变本结论
- 最新版本是否仍可复现：否（基于 `v2.5.5` tag 源码确认三处已透传 `out=out`；另于 2026-12-24 在隔离目录实际安装并运行 NumPy 2.5.5，178 用例系统化 probe 中 `hfft`/`ifft2`/`irfft2` 的 `basic_valid`、`noncontiguous_out`、`n_changed_valid` 均返回 `out` 并写入正确结果，确认已修复）
- 已检索的相关 issue/PR：numpy/numpy#30909（issue，已关闭）、numpy/numpy#30910（修复 PR，已合并）、numpy/numpy#33654（后续 open PR，空 axes 边界，不同问题）
- 是否已提交 issue：否（已有上游 issue #30909 并已修复，无需重复提交）
- 提交日期与编号：无（本次未新建 issue）
- 备注（待确认点、限制、后续动作）：
  - 已定位 2.2.2 安装源码 `/opt/conda/envs/py_310_numpy_222/lib/python3.10/site-packages/numpy/fft/_pocketfft.py` 中 `ifft2`（约 1257 行）和 `irfft2`（约 1687 行）均传入 `out=None`，与上游 issue 指出的第 1263、1693 行一致。
  - 核实方式：由于 WebFetch 对 github.com/raw.githubusercontent.com 域名受限，改用 `curl` 访问 GitHub REST API（issue/PR/评论/文件 diff）和 `raw.githubusercontent.com` 发布 tag 源码，以及 PyPI JSON。
  - NumPy 1.26.4 因不支持 `out`，无法复现此单版本契约问题；该差异已在跨版本记录中单独分类。
