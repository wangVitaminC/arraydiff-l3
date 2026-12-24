# Triage 记录：20261224-numpy-222-1264-fft-freq-device-parameter

## 基本信息

- 记录 ID：20261224-numpy-222-1264-fft-freq-device-parameter
- 记录日期：2026-12-24
- 状态：待确认
- 分类：设计差异
- 框架对：NumPy 2.2.2（`py_310_numpy_222`） vs NumPy 1.26.4（`py_310_numpy_1264`）
- API：`np.fft.fftfreq`、`np.fft.rfftfreq`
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

r = np.fft.fftfreq(4, d=1.0, device="cpu")
print(np.__version__, r.shape, r.dtype, r.tolist())
```

- 输入说明（形状、dtype、参数合法性等）：`n=4`、`d=1.0`、`device="cpu"` 为合法参数；同样测试 `np.fft.rfftfreq(4, d=1.0, device="cpu")`。`device="cpu"` 在 2.2.2 的签名和 docstring 中有明确说明（`device : str, optional; The device on which to place the created array. Default: None.`）。

## 两框架输出

### 框架 A

```text
device_fftfreq  OK shape=[4] dtype=float64 values=[0.0, 0.25, -0.5, -0.25]
device_rfftfreq OK shape=[3] dtype=float64 values=[0.0, 0.25, 0.5]
```

### 框架 B

```text
device_fftfreq  ERR TypeError: fftfreq() got an unexpected keyword argument 'device'
device_rfftfreq ERR TypeError: rfftfreq() got an unexpected keyword argument 'device'
```

- 差异摘要：NumPy 2.2.2 的 `fftfreq`/`rfftfreq` 接受 `device="cpu"` 并返回正确频率数组；NumPy 1.26.4 两函数均不接受 `device=`，抛出 `TypeError: <func>() got an unexpected keyword argument 'device'`。
- 是否已有文档/行为约定说明：NumPy 2.2.2 的 `fftfreq`/`rfftfreq` docstring 均包含 `device : str, optional`；NumPy 1.26.4 对应 docstring 无 `device` 条目且签名为 `(n, d=1.0)`。初步判断为跨版本 API 设计差异，而非 1.26.4 的缺陷。

## 最小复现

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python arraydiff-numpy-222-1264:latest -c "import numpy as np; r=np.fft.fftfreq(4, d=1.0, device='cpu'); print(np.__version__, r.shape, r.dtype, r.tolist())"
```

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_1264/bin/python arraydiff-numpy-222-1264:latest -c "import numpy as np; r=np.fft.fftfreq(4, d=1.0, device='cpu'); print(r)" 2>&1 | tail -n 1
```

- 最小化步骤：保留单个 `np.fft.fftfreq(4, d=1.0, device="cpu")`；对 `np.fft.rfftfreq` 重复相同操作；分别切换到两个 conda 环境运行。
- 复现稳定性（重复次数/是否稳定）：探测脚本在两个环境各运行 2 次，结果一致；两个函数的接受/拒绝行为稳定。

## 核实与提交

- 最新版本是否仍可复现：待确认（目前仅核对固定镜像中的 2.2.2 与 1.26.4，未测试最新 NumPy 版本）
- 已检索的相关 issue/PR：未检索（待确认）
- 是否已提交 issue：否
- 提交日期与编号：
- 备注（待确认点、限制、后续动作）：状态按规则保持“待确认”；需核对 NumPy 最新版本和已有 issue/PR 后再判断是否属于正常版本演进。仅 `fftfreq`/`rfftfreq` 支持 `device`，其他 FFT 变换函数在 2.2.2 中签名同样没有 `device`。
