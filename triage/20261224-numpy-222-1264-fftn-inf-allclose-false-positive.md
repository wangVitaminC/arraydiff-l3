# Triage 记录：20261224-numpy-222-1264-fftn-inf-allclose-false-positive

## 基本信息

- 记录 ID：20261224-numpy-222-1264-fftn-inf-allclose-false-positive
- 记录日期：2026-12-24
- 状态：非缺陷
- 分类：无效输入或测试问题（测试比较器 false positive；输入本身为合法 `float64` 数组）
- 框架对：NumPy 2.2.2（`py_310_numpy_222`） vs NumPy 1.26.4（`py_310_numpy_1264`）
- API：`np.fft.fftn`、`np.fft.fftshift`
- 来源：本次第 2 次 b600 FFT 重复实验；运行 `results/main_fft_subset_b600_repeat2/ga_C2a61p9L`；测试 `7/ch_11VNJCsU`；报告 `reports/bugs/ch_11VNJCsU` 与 `reports/bugs/ch_11VNJCsU_minimal`

## 版本与环境

- Docker 镜像（名称:tag / 镜像 ID）：`arraydiff-numpy-222-1264:latest` / `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`
- 框架 A：NumPy 2.2.2（Python 3.10.16）
- 框架 B：NumPy 1.26.4（Python 3.10.18）
- Python / 其他依赖版本：两个评测环境均为 Python 3.10，无额外依赖
- 运行参数（预算、轮次、种子等）：`arraydiff -b 600 -i 6 -m 16 -r /target`；无随机种子参数；该测试在 round 7 生成，耗时约 586.05 秒时记录

## 输入

- 原始生成测试或复现片段：

```python
import numpy as np

a372 = np.array([
    [[np.pi, np.euler_gamma, np.euler_gamma], [np.e, np.inf, np.pi], [-1.0, 1.0, np.inf], [1.0, -16.04, 0.0], [-82.79, 1.0, np.inf]],
    [[np.e, 1.0, np.inf], [0.0, 0.0, np.euler_gamma], [np.pi, 0.0, 1.0], [-1.0, np.euler_gamma, -1.0], [1.0, np.e, 0.0]],
    [[0.0, np.pi, 1.0], [1.0, np.euler_gamma, 1.0], [np.pi, np.euler_gamma, 65.02], [np.euler_gamma, np.e, np.e], [-1.0, np.pi, np.e]],
], dtype="float64")
a373 = np.fft.fftn(a372)
a374 = np.fft.fftn(a372, axes=(2, 1), s=(5, 6))
a375 = np.fft.fftshift(a374)
```

- 输入说明（形状、dtype、参数合法性等）：`a372` 为形状 `(3, 5, 3)` 的 `float64` 数组，其中包含 5 个 `np.inf`；`axes=(2, 1)` 与 `s=(5, 6)` 长度匹配且轴合法。最小化测试只保留 `np.fft.fftn(a372, axes=(2, 1), s=(5, 6))`，见 `reports/bugs/ch_11VNJCsU_minimal/`。

## 两框架输出

### 框架 A

```text
result.txt: 1
a374.shape=(3, 6, 5), dtype=complex128, nan=29, inf=35
a374[1,5,0] = inf+0.8664813575272332j
比较器主进程 NumPy 2.2.6: np.allclose(a374_a, a374_b, rtol=1e-7, equal_nan=True) -> False
NumPy 2.2.2: np.isclose(...) 唯一 False 元素: (1,5,0)
```

### 框架 B

```text
result.txt: 1
a374.shape=(3, 6, 5), dtype=complex128, nan=29, inf=35
a374[1,5,0] = inf+0.866481357527233j
有限元素最大绝对误差: 1.5988753456670228e-14
nan/inf 位置与框架 A 完全一致
NumPy 1.26.4: np.allclose(a374_a, a374_b, rtol=1e-7, equal_nan=True) -> True
```

- 差异摘要：`a374` 有 16 个元素不满足逐元素 `==`/同位置 NaN 判定：其中 15 个是有限复数的微小数值差异，最大绝对误差约 `1.60e-14`；另 1 个是 `(1, 5, 0)` 的复数无穷大 `inf + finite*j`，两版本的虚部仅相差 1 ULP。`np.isclose(..., rtol=1e-7, equal_nan=True)` 只有该 `inf` 元素为 False；因此 artifact 第 612 行 `np.allclose(..., rtol=1e-7, equal_nan=True)` 返回 False，并报告 `array_data`。`a372`、`a373`、`a375` 也做过检查，形状和数值分布一致；差异不是框架输出结构或异常行为不一致。
- 是否已有文档/行为约定说明：artifact 比较器 `artifact/extracted/array_diff_artifact/code/chromosome/runner.py:612` 使用 `np.allclose(rtol=1e-7, equal_nan=True)`。对复数 `inf + finite*j`，NumPy 2.2.x 的 `allclose`/`isclose` 会因实部 `inf - inf` 产生 NaN 而把该元素判为不接近，即使两版本 NaN/Inf 位置一致且有限值误差远小于 `rtol` 和默认 `atol`。进一步核对发现，比较器主进程使用镜像默认 `/opt/conda/bin/python`（NumPy 2.2.6），对完整 `a374` 的 `np.allclose` 返回 `False`；而 NumPy 1.26.4 对同一对数组返回 `True`，NumPy 2.2.2 返回 `False`。这属于比较器对含无穷大复数的误报（且比较结果受执行环境 NumPy 版本影响），不是 `np.fft.fftn` 的功能缺陷。

## 最小复现

```bash
cd "D:/paper reproduction/arraydiff-l3"
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python \
  arraydiff-numpy-222-1264:latest -c "import numpy as np; a=np.array([np.inf+0.8664813575272332j]); b=np.array([np.inf+0.866481357527233j]); print('allclose=', np.allclose(a,b,rtol=1e-7,equal_nan=True), 'isclose=', np.isclose(a,b,rtol=1e-7,equal_nan=True))"
```

```text
allclose= False isclose= [False]
```

- 完整用例复现：

```bash
cd "D:/paper reproduction/arraydiff-l3"
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/bin/python3 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/main_fft_subset_b600_repeat2/ga_C2a61p9L/7/ch_11VNJCsU,target=/case,type=bind,readonly' \
  arraydiff-numpy-222-1264:latest -c "import numpy as np; A=np.load('/case/a/result_arrays.npz'); B=np.load('/case/b/result_arrays.npz'); a=A['a374']; b=B['a374']; print(a.shape, a.dtype, int(np.isnan(a).sum()), int(np.isinf(a).sum())); print(a[1,5,0], b[1,5,0]); print(bool(np.allclose(a,b,rtol=1e-7,equal_nan=True)), int((~np.isclose(a,b,rtol=1e-7,equal_nan=True)).sum()))"
```

- 最小化步骤：保留含 `np.inf` 的 `a372` 输入和单个 `np.fft.fftn(a372, axes=(2, 1), s=(5, 6))`；比较两个版本保存的 `result_arrays.npz`；再用单个 `inf + finite*j` 元素验证 `np.allclose` 的误报行为。
- 复现稳定性（重复次数/是否稳定）：已用保存的 a/b 输出数组重新加载并验证一次；完整数组与单元素 `np.allclose` 比较在 NumPy 2.2.2、2.2.6 下均稳定返回 `False`，在 NumPy 1.26.4 下返回 `True`（Comparator 主进程为 2.2.6，因此生成了本次 `array_data` 报告）。

## 核实与提交

- 最新版本是否仍可复现：不适用（分类为测试比较器 false positive，不是框架真实缺陷；仅核对固定镜像中的 NumPy 2.2.2 与 1.26.4，未安装最新版本另外实跑）
- 已检索的相关 issue/PR：未检索（非缺陷候选，不作 issue 提交）
- 是否已提交 issue：否
- 提交日期与编号：
- 备注（待确认点、限制、后续动作）：本次差异来自 artifact 的比较逻辑对 `inf + finite*j` 复数的判定局限，属于无效差异/测试夹具问题；同时比较器自身运行于 NumPy 2.2.6，而 `np.allclose` 在 1.26.4 与 2.2.x 对该复无穷大的判定不同。建议保留记录用于统计有效/无效差异，不向 NumPy 上游申报。现已通过项目 hook 增加可选修复：设置 `ARRAYDIFF_COMPARE_FIX=1` 后，`scripts/arraydiff_subset_hook/array_compare.py` 会替换 `chromosome.runner` 的 `np` 比较逻辑，按 NaN/Inf 掩码与有限值容差比较；probe 和短 pilot 已验证，默认关闭以保留官方基线行为。
