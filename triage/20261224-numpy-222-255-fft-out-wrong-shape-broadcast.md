# Triage 记录：20261224-numpy-222-255-fft-out-wrong-shape-broadcast

## 基本信息

- 记录 ID：20261224-numpy-222-255-fft-out-wrong-shape-broadcast
- 记录日期：2026-12-24
- 状态：已提交（numpy/numpy#33824，2026-12-24 创建，当前 open/Backlog，截至 2026-12-30 复核 comments=5、updated_at=2026-12-27T17:05:32Z；含 2026-12-27T06:51:24Z 本项目回复 comment 8114234529，以及 2026-12-27T13:01:49Z 维护者 ngoldbaum 新增反馈 “Don't copy/paste from an LLM. Use your own words.”（comment 8120933396）和第三方用户回应（comment 8125763432，非技术确认）；尚无新的技术结论或维护者确认，等待上游维护者确认）
- 分类：API 契约/形状校验问题（待上游确认；2026-12-27 本地影响分析未观察到数值错误、越界写或内存破坏，不再表述为“疑似真实 bug”；不是已确认 bug）
- 框架对：NumPy 2.2.2 / 2.5.5 / 2.6.0rc1 同版本契约对照（API 文档/签名约定 vs 实际运行；非跨版本差分），并只读核验 `main` 源码
- API：全部 14 个支持 `out=` 的 FFT 函数：`fft`、`ifft`、`rfft`、`irfft`、`hfft`、`ihfft`、`fft2`、`ifft2`、`rfft2`、`irfft2`、`fftn`、`ifftn`、`rfftn`、`irfftn`
- 来源：系统化 `out=` 契约探测脚本 `scripts/fft_out_contract_probe.py`（178 个固定用例）；结果文件：
  - `results/fft_out_contract/numpy_222.json`（NumPy 2.2.2）
  - `results/fft_out_contract/numpy_255.json`（NumPy 2.5.5）
  - 相关用例：`wrong_shape_broadcastable`（1D API）、`restricted_axes_broadcastable_wrong_shape`（2D/ND API）；次要相关用例：`nontrivial_s_size1_axis_out`

## 版本与环境

- Docker 镜像（名称:tag / 镜像 ID）：`arraydiff-numpy-222-1264:latest` / `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`
- 框架 A：NumPy 2.2.2（Docker `py_310_numpy_222`，Python 3.10.16）
- 框架 B：NumPy 2.5.5（隔离安装目录 `C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255`，Python 3.12.9）
- 框架 C：NumPy 2.6.0rc1（隔离安装目录 `C:/Users/Len/AppData/Local/Temp/arraydiff-numpy260rc1`，Python 3.12.9；2026-12-08 发布的预发布版）
- 对照约定：NumPy 2.2.2 / 2.5.5 / 2.6.0rc1 `np.fft` docstring 对 `out` 均写明 “If provided, the result will be placed in this array. It should be of the appropriate shape and dtype.”
- 运行参数：固定输入，无随机种子；探测脚本在 2.2.2 与 2.5.5 各运行一次，结果稳定

## 输入

### 主最小复现

```python
import numpy as np

x = np.array([[1.0, 2.0, 3.0]])                 # shape (1, 3)
out = np.full((4, 3), -1.0, dtype=np.complex128)  # 期望输出 shape 是 (1, 3)，不是 (4, 3)
r = np.fft.fft(x, axis=-1, out=out)
print(np.__version__, r is out, r.shape)
print(r.nonzero()[0].tolist())
```

- 输入说明：`x` 形状 `(1, 3)`，沿 `axis=-1` 做 FFT，不传 `out` 时 `np.fft.fft(x, axis=-1)` 的结果形状为 `(1, 3)`。`out` 形状为 `(4, 3)`，沿被变换轴 `axis=-1` 长度为 3，但未变换的第 0 轴长度 4 与结果长度 1 不同；按 docstring 应视为 “wrong shape”。
- 预期结果：抛出 `ValueError: output array has wrong shape.`（或等价形状错误）。
- 实际结果（2.5.5 与 2.2.2 均如此）：`r is out` 为 `True`，`r.shape` 为 `(4, 3)`；`out` 的 4 行全被写入相同的一行结果，即 `np.fft.fft(x, axis=-1)` 的广播副本（广播到 `(4, 3)`），没有报错。

### 2D/ND 类似复现

```python
import numpy as np

x = np.array([[1.0, 2.0, 3.0]])                 # shape (1, 3)
out = np.full((4, 3), -1.0, dtype=np.complex128)
r = np.fft.fftn(x, axes=(1,), out=out)          # 不传 out 时结果 shape 是 (1, 3)
print(np.__version__, r is out, r.shape)
```

- 输入说明：`fftn` 只变换 `axes=(1,)`，未变换的第 0 轴长度为 1；`out` 的第 0 轴长度为 4。
- 预期结果：`out` 形状错误，应抛出 `ValueError: output array has wrong shape.`。
- 实际结果：2.5.5 与 2.2.2 均返回 `out`，`r.shape == (4, 3)`，第 0 轴被广播复制 4 份；`rfftn` 对应写出 `(4, 2)`，`irfftn` 对应写出 `(4, 2)` 等。

### 额外复现（非平凡 `s` + size-1 轴，次要）

```python
import numpy as np

x = np.array([[1.0, 2.0, 3.0]])
kw = dict(s=(4, 5), axes=(0, 1))
expected = np.fft.fftn(x, **kw)
out = np.zeros(expected.shape, dtype=np.complex128)
r = np.fft.fftn(x, out=out, **kw)
print(np.__version__, r is out, float(np.max(np.abs(r - expected))))
```

- 在 2.5.5 和 2.2.2 上输出 `True 18.0`：不报错且结果数值错误（与不传 `out` 的 `fftn(x, s=(4, 5), axes=(0, 1))` 最大绝对差为 18.0）。该用例属于 `nontrivial_s_size1_axis_out`，受影响 API 为 `fft2`、`ifft2`、`rfft2`、`fftn`、`ifftn`、`rfftn`；`irfft2`、`irfftn` 因 `out` 只用于最后一步而未受此路径影响。该用例与主复现同源于中间步骤把 `out` 当成输出缓冲时发生广播。

## 两框架输出

### 框架 A（NumPy 2.2.2）

```text
numpy 2.2.2
fft x.shape=(1,3) out.shape=(4,3) r is out True r.shape=(4,3)
rows equal to fft(x) broadcast: True
```

- 178 个探测用例中，真正“错误形状但被接受并广播写入”的用例为 11 个：`fft`、`ifft`、`rfft`、`irfft`、`ihfft`、`fft2`、`rfft2`、`fftn`、`ifftn`、`rfftn`、`irfftn`。其余 3 个 API（`hfft`、`ifft2`、`irfft2`）在 2.2.2 中直接忽略 `out`，属于已确认的上游 issue #30909，不是本条的广播路径。
- `nontrivial_s_size1_axis_out` 中，2.2.2 的 `fft2`、`rfft2`、`fftn`、`ifftn`、`rfftn` 出现 `values_match_no_out=False`（`ifft2` 因忽略 `out` 没有写入，单独归类为 #30909）。

### 框架 B（NumPy 2.5.5）

```text
numpy 2.5.5
fft x.shape=(1,3) out.shape=(4,3) r is out True r.shape=(4,3)
rows equal to fft(x) broadcast: True
```

- 178 个探测用例中，真正“错误形状但被接受并广播写入”的用例为 14 个，覆盖全部 14 个支持 `out=` 的 FFT API：
  - 1D（输入 `(1, 3)` 或 `(1, 2)`，`axis=-1`）：`fft`、`ifft` 输出 `(4, 3)`；`rfft`、`irfft`、`hfft`、`ihfft` 输出 `(4, 2)`；`returned_is_out=True`、`return_shape == out_shape`、`return_shape != expected_shape`、`values_match_broadcast_baseline=True`。
  - 2D/ND（`axes=(1,)`）：`fft2`、`ifft2`、`fftn`、`ifftn` 输出 `(4, 3)`；`rfft2`、`irfft2`、`rfftn`、`irfftn` 输出 `(4, 2)`；同样全部被广播接受。
- `wrong_shape_axis`（被变换轴长度错误，如 `fft` 输入 `(2, 3)`、`out` 形状 `(2, 4)`）和 wrong ndim 在 2.5.5/2.6.0rc1 抛出 `ValueError: output array has wrong shape.`；`wrong_shape_other_axis`（未变换轴长度 2→3，如 `out` 形状 `(3, 3)`）在 2.5.5/2.6.0rc1 抛出的是 ufunc 广播 `ValueError`（`operands could not be broadcast together ...`），不是显式形状检查错误；问题只在未变换轴输入长度为 1 时可被 ufunc 广播“吞掉”，完全不报错。

### 框架 C（NumPy 2.6.0rc1）

- 2026-12-24 隔离安装并运行 NumPy 2.6.0rc1（Python 3.12.9），178 用例 probe 结果：`results/fft_out_contract/numpy_260rc1.json`，`case_count=178`，`flagged_cases=36`，`wrong_shape_accepted` 14/14 个 API，与 2.5.5 的主复现一致：`fft` 输入 `(1, 3)`、`out` `(4, 3)` 返回 `out` 且 `r.shape == (4, 3)`；`fftn(..., axes=(1,))` 同样返回 `out` `(4, 3)`。
- 同源次要数值错误 `nontrivial_s_size1_axis_out` 在 2.6.0rc1 已不再复现（`max_abs_diff == 0.0`），说明已合并的 PR #32973 修复了该路径；主复现仍存在。
- 2.6.0rc1 源码 `_raw_fft` 的形状检查仍与 2.5.5 相同（仅检查 `len(shape) != a.ndim or shape[axis] != n_out`）。

### 源码位置与原因

- NumPy 2.5.5 隔离安装源码 `numpy/fft/_pocketfft.py` 中 `_raw_fft`（约 58–101 行）：
  - 非空 `out` 时仅检查 `len(shape) != a.ndim or shape[axis] != n_out`，未检查其他轴长度是否等于结果形状；
  - 随后直接调用 `ufunc(a, fct, axes=[(axis,), (), (axis,)], out=out)`；
  - 未变换轴上输入长度为 1 时，NumPy ufunc 广播规则允许输入维度 1 广播到 `out` 的更大维度，于是错误形状被接受并重复写入同一结果。
- 2026-12-24 通过 GitHub API 检查 NumPy `main`（commit `65f89ed83667761ae728c513d40aa5642a868583`，2026-12-23）的 `numpy/fft/_pocketfft.py`，`_raw_fft` 约 97–101 行的形状检查和 `ufunc(..., out=out)` 仍保持相同逻辑（main 已合并 #32973，但其只调整 N-D 中间步骤的 `out` 使用时机，没有补全 `_raw_fft` 对其他轴的形状校验）。
- 文档契约明确要求 `out` 具有 “appropriate shape”；因此当前行为与同版本 `wrong_shape_axis`、`wrong_shape_other_axis` 抛错的行为不一致。

## 最小复现

```bash
# NumPy 2.5.5（隔离安装）
ARRAYDIFF_PROBE_NUMPY_PATH="C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255" \
  /d/Python312/python.exe -I -c 'import numpy as np; x=np.array([[1.,2.,3.]]); out=np.full((4,3),-1.0,dtype=np.complex128); r=np.fft.fft(x,axis=-1,out=out); print(np.__version__, r is out, r.shape, bool(np.allclose(r, np.broadcast_to(np.fft.fft(x,axis=-1), r.shape))))'

# NumPy 2.6.0rc1（隔离安装）
ARRAYDIFF_PROBE_NUMPY_PATH="C:/Users/Len/AppData/Local/Temp/arraydiff-numpy260rc1" \
  /d/Python312/python.exe -I -c 'import numpy as np; x=np.array([[1.,2.,3.]]); out=np.full((4,3),-1.0,dtype=np.complex128); r=np.fft.fft(x,axis=-1,out=out); print(np.__version__, r is out, r.shape, bool(np.allclose(r, np.broadcast_to(np.fft.fft(x,axis=-1), r.shape))))'

# NumPy 2.2.2（Docker）
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python \
  arraydiff-numpy-222-1264:latest -c 'import numpy as np; x=np.array([[1.,2.,3.]]); out=np.full((4,3),-1.0,dtype=np.complex128); r=np.fft.fft(x,axis=-1,out=out); print(np.__version__, r is out, r.shape, bool(np.allclose(r, np.broadcast_to(np.fft.fft(x,axis=-1), r.shape))))'
```

- 最小化步骤：输入数组保留一个长度为 1 的未变换轴；`out` 保持相同 ndim 和被变换轴长度，只放大未变换轴；观察是否应报 `ValueError("output array has wrong shape.")`。
- 复现稳定性：2.2.2、2.5.5、2.6.0rc1 均稳定复现；2.5.5/2.6.0rc1 上 14/14 个函数均受影响，2.2.2 上 11/14 个函数受影响（另 3 个受 #30909 忽略 `out` 影响）。

## 上游核实结果（2026-12-24）

- 已检索 GitHub issues/PR（GitHub REST search API，关键词包括 `fft out shape broadcast`、`output array has wrong shape fft`、`fft out wrong shape`、`fft out broadcast axis`、`fft out shape size 1`、`fft out size 1` 等）：
  - 最接近的是已关闭的 **numpy/numpy#28890** “BUG: N-D FFTs fail when both `out` and `s` are given”（关闭于 2026-11-16），由 **PR #32973**（“BUG: fft: allow out together with any s in N-D transforms”）解决；该 PR 已合并到 main（合并时间 2026-11-16，晚于最新稳定版 2.5.5 的发布时间 2026-11-15）。它处理的是非平凡 `s` 与 `out` 的中间形状问题，没有修复本记录中的“错误 `out` 形状被 ufunc 广播接受”。
  - **numpy/numpy#33654** “BUG: fft: return a copy and honor out for empty axes”截至 2026-12-24 仍为 open（updated 2026-12-23），处理 `axes=()` 空轴边界，与本题不同；检查其当前 PR 文件 diff，只修改 `_cook_nd_args`/`_raw_fftnd` 空 axes 处理、测试与 release note，不触及 `_raw_fft` 的形状校验。
  - 未检索到直接报告“FFT `out` 形状错误但在 size-1 未变换轴上被广播接受”的 issue/PR；按项目规则保留状态“待确认”，不自行宣称已确认新 bug。
- 最新版本是否仍可复现：是；本地隔离目录实际运行 NumPy 2.5.5（当前 PyPI 最新稳定版，GitHub release `v2.5.5` 发布于 2026-11-15）与 NumPy 2.6.0rc1（PyPI 预发布版，上传于 2026-12-08）均复现；只读检查 `main` commit `65f89ed83667761ae728c513d40aa5642a868583`（2026-12-23）源码，`_raw_fft` 形状检查仍未变化。
- 是否已提交 issue：是（numpy/numpy#33824，2026-12-24 通过 GitHub 网页提交，当前 open；草稿见 `notes/issue-draft-fft-out-wrong-shape-broadcast.md`）。
- 提交日期与编号：2026-12-24 / numpy/numpy#33824（https://github.com/numpy/numpy/issues/33824）。
- 提交后 GitHub API 核实：标题 `BUG: fft functions silently accept wrong-shaped out arrays when an untransformed axis has length 1`，作者 `wangVitaminC`，状态 `open`，创建时间 `2026-12-24T09:02:04Z`，labels 为空，comments 0。
- 备注（待确认点、限制、后续动作）：
  - 该行为与 `np.fft` docstring 的 “appropriate shape” 契约冲突，且错误发生时无警告、返回 `out` 本身的错误形状；建议后续若提交上游，附 `fft` 和 `fftn` 两个最小复现、与 `wrong_shape_axis` 的对照以及 `_raw_fft` 源码位置。
  - `nontrivial_s_size1_axis_out` 数值错误（max abs diff 18.0）在 2.5.5 存在，在 2.6.0rc1 已不再复现（`max_abs_diff == 0.0`），说明 PR #32973 已修复该路径；主复现（无 `s` 的 `fft`/`fftn` 错误 `out` 形状）在 2.6.0rc1 与 main 的 `_raw_fft` 中仍存在。
  - 2.6.0rc1 上还存在默认 axes 的延伸表现：`x` `(1, 3)`、`out` `(4, 3)` 时 `fft2`/`ifft2`/`rfft2`/`fftn`/`ifftn`/`rfftn` 返回新的 `(1, 3)` 数组但仍向 `out` 写入（`r is out == False`）；`irfft2`/`irfftn` 返回 `out` `(4, 4)`；与 `axes=(1,)` 时返回 `out` `(4, 3)` 的行为不一致，已写入 issue 草稿的 Additional context 供上游判断。
  - 上游 issue 草稿：`notes/issue-draft-fft-out-wrong-shape-broadcast.md`（含标题、复现、实际/预期、源码位置、版本与相关 PR 说明）；已于 2026-12-24 提交为 numpy/numpy#33824，当前 open，等待上游回复。
  - 本次系统化探测还确认 2.2.2 的 `hfft`/`ifft2`/`irfft2` 忽略 `out` 已在 2.5.5 修复（upstream #30909/#30910），并记录空 `axes=()` 的已知上游 PR #33654 行为，详见 `triage/20261224-numpy-222-255-fft-empty-axes-out.md`。

## 上游跟进（2026-12-24 复查）

- 复查方式：GitHub API 连接超时后，通过 `curl -4` 抓取 issue/PR 网页并解析页面内嵌数据。
- issue 状态：numpy/numpy#33824 仍为 `open`，labels、assignees、milestone 均为空，`comments=0`，`timelineItems.totalCount=0`；`updatedAt` 仍为创建时间 `2026-12-24T09:02:04Z`，尚无维护者在该 issue 下直接回复。
- 关联 PR：numpy/numpy#33826（“BUG: Validate full output shape in numpy.fft”，作者 `ege-arhan`）于 2026-12-24T11:56:00Z 创建，正文写明 `Fixes #33824`；AI Disclosure 说明补丁和测试由 Codex 生成、尚未经人工审核。GitHub bot 于 11:56:14Z 添加 label `00 - Bug`；numpy member `jorenham` 于 11:59:35Z 评论引用 “They have not yet been reviewed by a human” 并提示阅读 NumPy AI policy（https://numpy.org/devdocs/dev/ai_policy.html），同日关闭该 PR（state=CLOSED，未合并）。
- 影响：issue #33824 本身未被关闭，仍等待维护者确认；本次核实未改变本条 triage 状态（已提交 / 待确认）。后续仅在维护者要求补充信息时响应，不重复提交 AI 生成 PR。

## 补充核验（2026-12-25）

- 版本矩阵补充：宿主 NumPy 2.5.1 主复现同样返回 `out`、`shape=(4,3)`、无异常；隔离 NumPy 2.5.5 与 2.6.0rc1 再次确认 `is_out=True`、`shape=(4,3)`、4 行均为 `fft(x)` 广播副本；Docker 内 NumPy 1.26.4 对 `out=` 抛 `TypeError: fft() got an unexpected keyword argument 'out'`（`out` 参数尚未引入，不能作为行为对照）。
- 外部对照：宿主 SciPy 1.18.0 的 `scipy.fft.fft` / `fftn` 同样不接受 `out` 关键字（`TypeError: fft() got an unexpected keyword argument 'out'`），因此 SciPy 不能作为 `out` 契约的直接对照；本条的内部一致性证据改为同版本 `wrong_shape_axis`、`wrong_shape_other_axis` 用例均报错，而 size-1 未变换轴的 `wrong_shape_broadcastable` 不报错。
- 证据链状态：最小复现、5 个 NumPy 版本（1.26.4 无 `out`、2.2.2、2.5.1、2.5.5、2.6.0rc1）、178 用例探测、`_raw_fft` 源码位置、上游 issue 状态与 #33826 关闭原因均已记录；未做 `git bisect`。

## 上游跟进（2026-12-25 复查）

- 复查方式：`curl https://api.github.com/repos/numpy/numpy/issues/33824`、`.../issues/33824/comments`、`.../pulls/33826`、`.../issues/33826/comments` 与 `.../issues/33826/timeline`（2026-12-25）。
- issue 状态：`state=open`、labels 为空、`comments=1`、`updated_at=2026-12-24T14:21:52Z`（创建于 `09:02:04Z`）。
- 维护者评论：NumPy maintainer `ngoldbaum` 于 `2026-12-24T14:21:52Z` 评论原文：“The issue text appears to be AI-generated and there is no analysis about real-world impact.”
- 关联 PR：numpy/numpy#33826 于 `2026-12-24T11:56:00Z` 创建，`11:56:14Z` 被 bot 标记 `00 - Bug`；`jorenham` 于 `11:59:35Z` 评论 “They have not yet been reviewed by a human” 并引用 NumPy AI policy，随即关闭 PR（created → closed 约 3 分 35 秒，`merged=false`，无 review comment）。关闭原因是 AI policy / 人工审核流程，不是对补丁技术内容或 bug 是否成立的评审结论。
- 影响与定位：维护者评论既不是“确认 bug”，也不是“明确否认 bug”；它指出 issue 文本疑似 AI 生成且缺少真实影响分析。当时（2026-12-25）本条状态保持“已提交 / 待确认（疑似真实 bug）”，但对外必须注明上游反馈；不宣称已确认新 bug（2026-12-27 更新：本地影响分析后分类改为 API 契约/形状校验问题、待上游确认，不再表述为“疑似真实 bug”，见文末“本地影响分析”）。若后续长期无回复或被明确否认，应将本条归类为“待确认行为/设计差异”。除 2026-12-27 按用户明确指示发布的含 AI 辅助披露句的回复外，之后不再主动在 issue 下补充其他 AI 生成内容，也不重复提交 AI 生成 PR；如维护者要求，再由人工撰写并核对真实影响说明（如具体下游代码受错误形状影响）作简短回应。

## 上游跟进（2026-12-26 复查）

- 复查方式：通过备用 GitHub API 地址 `curl --resolve api.github.com:443:140.82.112.5 ...` 抓取 issue #33824、comments、timeline 以及 PR #33826/#33827 与其 comments；API 快照见 `results/upstream_issue_33824_20261226/`（gitignored）。
- issue 状态（2026-12-26 复查快照；2026-12-27 发布回复后状态见文末）：仍为 `open`，labels、assignees、milestone 为空，创建于 `2026-12-24T09:02:04Z`，`updated_at=2026-12-25T11:29:01Z`，`comments=2`；时间线无关闭、重开或标签事件。
- 评论：除 2026-12-24 维护者 `ngoldbaum` 的质疑评论外，2026-12-25T11:27:50Z 新增第三方用户 `yassinox-uz` 评论“Indeed, well spotted.”，实际是同意维护者上述关于 AI 文本/缺影响分析的批评，不是对 issue 技术主张的支持，也不是维护者确认。
- 关联 PR：时间线显示两个第三方 PR，均已关闭且未合并：
  - #33826（`ege-arhan`，`BUG: Validate full output shape in numpy.fft`）：`2026-12-24T11:56:00Z` 创建，`11:59:35Z` 关闭；`jorenham` 提示未人工审核并引用 NumPy AI policy。
  - #33827（`FaazAbidi`，`BUG: fft: check the full shape of the out argument`）：`2026-12-24T12:03:26Z` 创建，`14:20:23Z` 关闭；`ngoldbaum` 评论 “Please don’t open PRs for issues that have not yet had a maintainer comment on them”。
- 状态结论：上游仍未确认也未明确否认 bug，也没有技术 review 或修复合并；本条保持“已提交 / 待上游确认”（2026-12-27 本地影响分析后将分类更新为 API 契约/形状校验问题，不再表述为“疑似真实 bug”），继续不宣称已确认新 bug。2026-12-27 已按用户明确指示发布一次经确认的回复（含 AI 辅助披露句，见下）；此后未经明确批准不发布其他评论或 PR。
- 回复与影响边界：已根据维护者“缺少真实影响分析”的反馈，在 `notes/issue-draft-fft-out-wrong-shape-broadcast.md` 起草并通过用户确认的英文回复，**已于 2026-12-27T06:51:24Z 发布**（[comment 8114234529](https://github.com/numpy/numpy/issues/33824#issuecomment-8114234529)；正文与草稿逐字一致，发布后复核 open、无 labels、comments=3，尚无维护者后续回应）。诚实影响边界是“错误形状 `out` 被静默接受并按 ufunc 广播写入正确 FFT 结果的副本，未观测到算术错误、越界写或内存破坏”；可辩护的实际风险限于静默破坏 `out=` 形状契约、可能掩盖调用方 shape 假设，以及 N-D 默认 axes 下返回新数组但同步写入 `out` 的不一致。草稿同时列出 2.2.2/2.5.5/2.6.0rc1 矩阵、178 用例探测和重复 issue 检索结果，并注明若维护者认为 ufunc 风格广播是有意设计，可改为澄清文档/测试；两个第三方 PR #33826/#33827 不作为支持证据。

## 本地影响分析（2026-12-27）

- **目的与脚本**：针对维护者提出的“缺少真实影响分析”，新增确定性脚本 `scripts/fft_out_wrong_shape_impact_probe.py`（无网络/LLM 调用，支持 `ARRAYDIFF_PROBE_NUMPY_PATH` 注入隔离 NumPy）。共 24 个用例：14 个 API 的 `wrong_shape_broadcastable` 主用例（每个 API 1 条），加 10 个额外/对照用例（`dtype_float32_complex64`、`dtype_complex64_complex64`、`dtype_complex128_complex128`、`multi_axis_broadcast`、`wrong_shape_noncontiguous_out`、`wrong_shape_out_shares_input_memory`、`wrong_shape_readonly_out`、`control_wrong_transformed_axis_length`、`control_untransformed_axis_not_broadcastable`、`nontrivial_s_size1_axis_out_control`）。结果位于 gitignored 的 `results/fft_out_contract/wrong_shape_impact_222.json`（NumPy 2.2.2）、`..._251.json`（2.5.1）、`..._255.json`（2.5.5）、`..._260rc1.json`（2.6.0rc1）。
- **主错误形状广播路径（14 个 API）**：
  - NumPy 2.2.2：11 个 API 接受并返回 `out`（`hfft`/`ifft2`/`irfft2` 3 个受旧 issue #30909 忽略 `out` 影响，哨兵值残留）；11/11 接受用例与“不传 `out` 的 FFT 结果广播到 `out.shape`”逐元素精确一致（`max_abs_diff_vs_broadcast_baseline=0.0`），数值不一致 0，输入被修改 0，哨兵残留 0（除 3 个忽略 `out` 的用例外）。
  - NumPy 2.5.1 / 2.5.5 / 2.6.0rc1：14/14 个 API 接受并返回 `out`；14/14 与广播基线逐元素精确一致（`max_abs_diff_vs_broadcast_baseline=0.0`），数值不一致 0，输入被修改 0，哨兵残留 0。即 `out` 的每一行/每个广播副本都写入正确 FFT 结果的副本，没有观察到错误算术结果或未写入的哨兵单元。
- **额外行为与对照**：
  - dtype 变体（`float32→complex64`、`complex64→complex64`、`complex128→complex128`）、多轴广播（输入 `(1,1,3)`、`out` `(2,4,3)`）、非连续视图 `out`（`container[:, ::2]`）：各版本均与广播基线精确一致（`max_abs_diff=0.0`）；非连续视图之外的元素保持未改动。
  - 只读 `out`：抛出 `ValueError: output array is read-only`（不是形状错误）；被变换轴长度错误：抛出 `ValueError: output array has wrong shape.`；未变换轴不可广播：抛出 ufunc 广播 `ValueError`（与既有 `wrong_shape_other_axis` 观察一致）。
  - `out` 与输入共享内存（`alias_base[:1]` 作为输入、`alias_base` 作为 `out`）：返回结果仍与广播基线精确一致，但由于输入/输出共享内存，输入数组被写入（`input_changed=True`）；这是调用方显式别名导致的内存覆盖，不是 FFT 数值计算错误，主 14 个无别名用例输入被修改数均为 0。
  - 对照 `nontrivial_s_size1_axis_out_control`（`x` `(1,3)`、`s=(4,5), axes=(0,1)`、`out` `(4,5)`）：2.2.2 / 2.5.1 / 2.5.5 的 `max_abs_diff=18.0`，2.6.0rc1 已为 `0.0`；该数值错误属于 PR #32973 修复的旧稳定版路径，与本条主错误形状广播路径分开记录。
- **影响结论与状态**：在本场景（`x` 形状 `(1,3)`、`out` 形状 `(4,3)`/`(2,4,3)` 等、含 dtype/非连续视图变体）中，主错误形状广播路径只产生正确 FFT 结果的广播副本，**未观察到数值错误、越界写、哨兵残留或内存破坏**。因此本条归类为 **API 契约/形状校验问题（静默接受并写入不符合“appropriate shape”契约的错误形状 `out`，可能掩盖调用方 shape 假设）**，而非已观察到的数值缺陷；待上游维护者判断是否属于有意 ufunc 广播/设计行为。状态保持“已提交、等待上游确认”，不宣称已确认 bug；第三方 PR #33826/#33827 仍不计入本项目贡献。
- **上游状态口径**：2026-12-26 的 API 复查记录为 open、无 labels、comments=2、updated_at=2026-12-25T11:29:01Z；2026-12-27 发布前只读复查 HTML 确认仍为 open、无 labels、comments=2（维护者质疑文本与影响分析；第三方用户评论“Indeed, well spotted.”实为同意维护者上述批评，非维护者确认），关联 PR #33826/#33827 均关闭未合并。2026-12-27T06:51:24Z 本项目通过 GitHub API 发布回复（HTTP 201，id 8114234529，正文与本地草稿逐字一致；响应摘要 `results/issue_33824_comment_post_result.json`）；发布后 API 复核：open、无 labels、comments=3、updated_at=2026-12-27T06:51:24Z、locked=false，尚无维护者后续回应。本地影响分析仅按已执行可复核范围在回复中引用，仍不宣称已确认 bug；后续不自动发布其他回复。

## 上游状态复查（2026-12-30）

- 复查方式：GitHub issue HTML 页面内嵌 JSON（2026-12-30；当日 GitHub API 连接超时，未修改 issue 或发布评论）。
- 当前状态：`OPEN` / `Backlog`，无 labels、assignees、milestone，`totalCommentsCount=5`，`updated_at=2026-12-27T17:05:32Z`，`locked=false`。
- 此前 3 条：2026-12-24T14:21:52Z 维护者 `ngoldbaum` 评论“The issue text appears to be AI-generated and there is no analysis about real-world impact.”（comment 8036021243）；2026-12-25T11:27:50Z 第三方用户 `yassinox-uz` 评论“Indeed, well spotted.”（comment 8064687812，非维护者确认）；2026-12-27T06:51:24Z 本项目回复（comment 8114234529）。
- 新增 2 条：2026-12-27T13:01:49Z 维护者 `ngoldbaum` 评论“Don't copy/paste from an LLM. Use your own words.”（comment 8120933396）；2026-12-27T17:05:32Z 第三方用户 `yassinox-uz` 回复同意该反馈（comment 8125763432，非技术确认）。
- 结论：仍无新的技术结论、技术性确认/否认、标签、里程碑或修复 PR 进展；triage 状态保持 **已提交 / API 契约/形状校验问题（待上游确认）**，不宣称已确认新 bug，继续不主动发布评论或 PR。
