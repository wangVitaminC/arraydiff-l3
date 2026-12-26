# Upstream issue draft: FFT `out` wrong shape broadcast

- 状态：已于 2026-12-24 提交为 numpy/numpy#33824（当前 open；截至 2026-12-26 无 labels、comments=2：2026-12-24 维护者 `ngoldbaum` 质疑 issue 文本疑似 AI 生成且缺少真实影响分析，2026-12-25 第三方用户 `yassinox-uz` 附议，未确认也未否认 bug；时间线中第三方 PR [numpy/numpy#33826](https://github.com/numpy/numpy/pull/33826) 因 NumPy AI policy 被关闭、[numpy/numpy#33827](https://github.com/numpy/numpy/pull/33827) 因维护者要求先等待维护者评论而被关闭，均未合并）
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

## 建议回复草稿（未发布，待用户审阅）

> 状态：**未发布**。截至 2026-12-26 的 issue 状态为 open、comments=2；本回复仅在本地起草，不自动发布，也不代表维护者已要求补充信息。若决定发布，请由提交者按本人语气人工改写并确认数字。

```markdown
Thanks for the feedback — the missing impact analysis is a fair criticism of the original report. Here is a short, factual version based on the testing I have done.

What happens:
When `out` has the right ndim and right length along the transformed axis, but a larger untransformed axis that broadcasts against an input axis of length 1, `_raw_fft` does not reject it. pocketfft writes the broadcast result into `out` and returns `out` with that wrong shape. In the minimal repro, `x` is `(1, 3)`, `out` is `(4, 3)`, and the return value is `out` with shape `(4, 3)` whose four rows all equal `np.fft.fft(x)`. The transform values are not miscomputed, and nothing is written outside `out`.

Why I think there is still a case for fixing it:
The `np.fft` docstring says `out` should be "of the appropriate shape", and the same `_raw_fft` check already raises `ValueError: output array has wrong shape.` for wrong ndim and for a wrong length along the transformed axis. Only this broadcastable size-1 untransformed-axis case is accepted silently. The practical impact is therefore a silent shape-contract violation (and an unexpected output shape / allocation for callers), not arithmetic corruption or memory unsafety. It is narrow: it needs the 2.x-only `out=` argument plus an untransformed input axis of length 1. I could not find an existing issue covering this specific path; #28890/#32973 and #33654 address different `out`/`axes`/`s` paths.

Scope observed so far:
- 14/14 `np.fft` functions that take `out` reproduce on NumPy 2.5.5 and 2.6.0rc1; 11/14 reproduce on 2.2.2 (the other 3 are affected by the older `out`-handling issue #30909).
- The same check is present in `numpy/fft/_pocketfft.py` on `main` at `65f89ed83667761ae728c513d40aa5642a868583`.
- In the N-D case with default axes, some functions return a new `(1, 3)` array while also writing into `out`, instead of returning `out`: this looks like the same validation gap combined with the N-D `out` path.

If ufunc-style `out` broadcasting is intentional for `np.fft`, then I think the docstring/tests should say so explicitly; otherwise validating `out.shape` against the expected result shape would make this path consistent with the existing wrong-shape errors. Either way, thanks for taking a look.
```

- 影响边界（内部核对）：`out` 内写入的是正确 FFT 结果的广播副本，4 行数值相同；未观测到越界写、内存破坏或 FFT 算术结果错误。可辩护的“真实影响”限于：`out=` 调用者在形状约定被破坏时没有报错（可能掩盖下游 shape 假设错误），以及默认 axes 的 N-D 情形出现“返回新数组但同步写入 `out`”的不一致。评审时不要把该问题描述为数据损坏或计算错误。
- 已核对的对照：同版本 `wrong_shape_axis`、`wrong_shape_other_axis` 均抛 `ValueError`；1.26.4 无 `out` 参数（`TypeError`），SciPy 1.18.0 也无 `out` 参数；`np.add` 等 ufunc 支持 `out` 广播，因此回复中主动承认“若维护者认为 ufunc 风格广播是有意设计，可改为澄清文档/测试”，避免坚持唯一修复方向。
- 两个第三方 PR（#33826/#33827）不是本项目提交或要求提交；回复中不引用它们作为支持证据。
