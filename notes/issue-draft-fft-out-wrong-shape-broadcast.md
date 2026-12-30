# Upstream issue draft: FFT `out` wrong shape broadcast

- 状态：已于 2026-12-24 提交为 numpy/numpy#33824（截至 2026-12-30 复核为 open/Backlog、无 labels/assignees/milestone、comments=5、updated_at=2026-12-27T17:05:32Z：2026-12-24 维护者 `ngoldbaum` 质疑 issue 文本疑似 AI 生成且缺少真实影响分析，2026-12-25 第三方用户 `yassinox-uz` 评论“Indeed, well spotted.”同意该批评（非维护者确认），2026-12-27T06:51:24Z 本项目已按用户确认发布英文回复（comment 8114234529），2026-12-27T13:01:49Z 维护者 `ngoldbaum` 新增反馈 “Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户 `yassinox-uz` 回复同意该反馈（comment 8125763432，非技术确认）；尚无新的技术结论或维护者确认，未确认也未否认 bug；时间线中第三方 PR [numpy/numpy#33826](https://github.com/numpy/numpy/pull/33826) 因 NumPy AI policy 被关闭、[numpy/numpy#33827](https://github.com/numpy/numpy/pull/33827) 因维护者要求先等待维护者评论而被关闭，均未合并）。2026-12-27 本地影响探测未观察到数值错误/越界，triage 分类更新为 API 契约/形状校验问题（待上游确认）；回复已发布。
- Issue 链接：https://github.com/numpy/numpy/issues/33824
- 目标仓库：`numpy/numpy`
- 对应 triage：`triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`
- 核验版本：NumPy 2.2.2、2.5.5、2.6.0rc1 均复现；`main` commit `65f89ed83667761ae728c513d40aa5642a868583`（2026-12-23）源码仍有相同形状检查逻辑

## 建议标题

`BUG: fft functions silently accept wrong-shaped out arrays when an untransformed axis has length 1`

## Issue 正文（可直接粘贴）

### Describe the issue

`numpy.fft` validates `out` only against `out.ndim` and its length along the transformed axis in `_raw_fft`. Other axes are left to the pocketfft ufunc's broadcasting rules. If an untransformed input axis has length 1, a wrong-shaped `out` whose corresponding axis is larger is accepted and the result is broadcast into `out` instead of raising an error. This conflicts with the docstring ("It should be of the appropriate shape and dtype") and is inconsistent with other wrong-shaped `out` arrays.

### Reproducing code example

```python
import numpy as np

print(np.__version__)

x = np.array([[1.0, 2.0, 3.0]])  # shape (1, 3)
out = np.full((4, 3), -1.0, dtype=np.complex128)
r = np.fft.fft(x, axis=-1, out=out)

print("r is out:", r is out)
print("r.shape:", r.shape)
print("expected shape:", np.fft.fft(x, axis=-1).shape)
print("rows all equal:", np.all(r == r[0]))
```

Actual output on NumPy 2.2.2, 2.5.5, and 2.6.0rc1:

```text
2.6.0rc1
r is out: True
r.shape: (4, 3)
expected shape: (1, 3)
rows all equal: True
```

Expected: `ValueError: output array has wrong shape.`

A similar N-D example with a partial axis selection:

```python
import numpy as np

x = np.array([[1.0, 2.0, 3.0]])  # shape (1, 3)
out = np.full((4, 3), -1.0, dtype=np.complex128)
r = np.fft.fftn(x, axes=(1,), out=out)
print(r is out, r.shape)
# Actual on 2.2.2 / 2.5.5 / 2.6.0rc1: True (4, 3)
# Expected: ValueError: output array has wrong shape.
```

For comparison, other wrong shapes do raise:

```python
import numpy as np

# Wrong length along the transformed axis:
np.fft.fft(np.zeros((2, 3)), axis=-1,
           out=np.zeros((2, 4), dtype=complex))
# -> ValueError: output array has wrong shape.

# Wrong length on an untransformed axis (not broadcastable):
np.fft.fft(np.zeros((2, 3)), axis=-1,
           out=np.zeros((3, 3), dtype=complex))
# -> ValueError (ufunc broadcast error)

# Wrong ndim:
np.fft.fft(np.zeros(30),
           out=np.zeros((5, 6), dtype=complex))
# -> ValueError: output array has wrong shape.
```

Only the broadcastable size-1 axis case is silently accepted.

All 14 `numpy.fft` functions that accept `out` are affected on NumPy 2.6.0rc1 when a size-1 axis is left untransformed: `fft`, `ifft`, `rfft`, `irfft`, `hfft`, `ihfft`, `fft2`, `ifft2`, `rfft2`, `irfft2`, `fftn`, `ifftn`, `rfftn`, and `irfftn`. A 178-case contract probe produced 14/14 `wrong_shape_accepted` cases on 2.6.0rc1.

### Relevant source

`numpy/fft/_pocketfft.py`, `_raw_fft` (on current `main` / 2.6.0rc1):

```python
if out is None:
    ...
    out = empty_like(a, shape=a.shape[:axis] + (n_out,) + a.shape[axis + 1:],
                     dtype=out_dtype)
elif ((shape := getattr(out, "shape", None)) is not None
      and (len(shape) != a.ndim or shape[axis] != n_out)):
    raise ValueError("output array has wrong shape.")

return ufunc(a, fct, axes=[(axis,), (), (axis,)], out=out)
```

The validation does not check the untransformed axes against the expected result shape. A full shape check, for example against `a.shape[:axis] + (n_out,) + a.shape[axis + 1:]`, would reject the broadcastable wrong-shape cases as well.

### Version and environment

- NumPy: 2.2.2, 2.5.5, 2.6.0rc1 (all reproduce); checked `main` at `65f89ed83667761ae728c513d40aa5642a868583` (2026-12-23), where the same check is still present.
- Python: 3.10.16 (2.2.2) and 3.12.9 (2.5.5 / 2.6.0rc1); Windows 11 and Linux container runs reproduced the same behavior.
- Current PyPI latest stable at verification time: 2.5.5; 2.6.0rc1 released 2026-12-08.

### Additional context

- Existing `test_fft_bad_out` in `numpy/fft/tests/test_pocketfft.py` only checks a 1-D input with a 2-D wrong-shaped `out`, so the broadcastable case is not covered.
- On 2.6.0rc1, with default axes for 2-D/N-D transforms and the same `x` `(1, 3)` / `out` `(4, 3)`, `fft2`, `ifft2`, `rfft2`, `fftn`, `ifftn`, and `rfftn` return a new `(1, 3)` array while also writing into `out` (`r is out` is `False`); with `axes=(1,)` they return `out` with shape `(4, 3)`. `irfft2` and `irfftn` return `out` shaped `(4, 4)` in both cases. This appears to be the same validation gap combined with the N-D `out` handling.
- This is separate from open PR #33654 (empty `axes` handling); its current diff only changes `_cook_nd_args` and does not touch this shape validation.

## 已发布回复（修订版，2026-12-27 发布）

> 状态：**已发布**。2026-12-27T06:51:24Z 由 `wangVitaminC` 通过 GitHub API 发布为 [comment 8114234529](https://github.com/numpy/numpy/issues/33824#issuecomment-8114234529)；发布前复核 issue 为 open、无 labels、comments=2，发布后当时为 open、无 labels、comments=3（尚无维护者后续回应）。截至 2026-12-30 复核为 open/Backlog、无 labels/assignees/milestone、comments=5：2026-12-27T13:01:49Z 维护者 `ngoldbaum` 新增反馈 “Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户 `yassinox-uz` 回复同意该反馈（comment 8125763432，非技术确认），尚无新的技术结论或维护者确认。以下正文与已发布内容逐字一致；API 响应摘要见 `results/issue_33824_comment_post_result.json`（gitignored）。

```markdown
Fair point about the original issue not explaining impact. I rechecked this on NumPy 2.5.5 and 2.6.0rc1 with the 178-case `out=` probe.

The main reproducer is narrow: for `x` of shape `(1, 3)`, `axis=-1`, and `out` of shape `(4, 3)`, `np.fft.fft` returns `out` with shape `(4, 3)` instead of raising `ValueError`. The four rows contain the broadcast copy of the `(1, 3)` result, so I did not observe an arithmetic error or an out-of-bounds write in this case. The issue is the silent shape-contract violation. Separately, on 2.6.0rc1 some default-axes N-D calls return a new `(1, 3)` array while still writing into `out`.

All 14 `np.fft` functions with `out=` show the broadcast acceptance on 2.5.5 and 2.6.0rc1; 11/14 do on 2.2.2, with the other three affected by the older `out`-ignored issue #30909. The same check is still present in `_raw_fft` on `main` at `65f89ed83667761ae728c513d40aa5642a868583`. I did not find an existing issue for this specific path; #28890/#32973 and #33654 cover different cases.

If ufunc-style `out` broadcasting is intentional here, the docstring and tests should say so explicitly; otherwise checking `out.shape` against the expected result shape would make this path consistent with the existing wrong-shape errors. I do not have a real-world failure to report, so I understand if this is treated as a low-priority contract/doc issue. I used AI assistance to draft the original issue; the reproducers and probe outputs above were executed and checked locally.
```

- 影响边界（内部核对）：主复现中 `out` 内写入的是正确 FFT 结果的广播副本，4 行数值相同；未观测到越界写、内存破坏或该复现中的 FFT 算术结果错误。2026-12-27 新增确定性影响探测 `scripts/fft_out_wrong_shape_impact_probe.py`（24 个用例，结果 `results/fft_out_contract/wrong_shape_impact_222.json`、`..._251.json`、`..._255.json`、`..._260rc1.json`）：2.2.2 上 11 个接受用例 11/11 与广播基线精确一致（另 3 个受 #30909 忽略 `out`），2.5.1/2.5.5/2.6.0rc1 均 14/14 精确一致（`max_abs_diff=0.0`）、数值不一致 0、输入被修改 0、哨兵残留 0；dtype 变体、多轴广播 `(1,1,3)→(2,4,3)`、非连续视图 `out` 视图外未改动；只读 `out`、错误被变换轴、不可广播未变换轴分别抛错；共享内存别名用例结果与广播基线一致但输入被覆盖（显式别名所致）。2.5.5 的 `nontrivial_s_size1_axis_out` 曾出现 `max_abs_diff=18.0`，2.6.0rc1 已由 #32973 修复，因此对外只对最小复现与上述影响探测限定“未观察到数值错误/越界写”，不说成内存安全结论。本条分类已更新为 API 契约/形状校验问题（待上游确认），不再表述为“疑似真实 bug”；回复已于 2026-12-27T06:51:24Z 发布为 comment 8114234529。
- 已核对的对照：同版本 `wrong_shape_axis`、`wrong_shape_other_axis` 均抛 `ValueError`；1.26.4 无 `out` 参数（`TypeError`），SciPy 1.18.0 也无 `out` 参数；`np.add` 等 ufunc 支持 `out` 广播，因此回复中主动承认“若维护者认为 ufunc 风格广播是有意设计，可改为澄清文档/测试”，避免坚持唯一修复方向。
- 两个第三方 PR（#33826/#33827）不是本项目提交或要求提交；回复中不引用它们作为支持证据。
- 修订要点（2026-12-26 审阅后）：压缩正文至约 200 词；移除小标题、项目符号和破折号；将“没有算错/没有越界写”限定为最小复现中未观察到；改为 ufunc 广播表述而非“pocketfft 自己广播”；补充“没有真实用户故障案例”的诚实边界和 AI 辅助披露句。2026-12-27 发布时正文与修订版逐字一致（保留 AI 辅助披露句）。
