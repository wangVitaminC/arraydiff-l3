# Triage 记录：20261230-numpy-222-1264-t11-svd-eig-degenerate-basis

## 基本信息

- 记录 ID：20261230-numpy-222-1264-t11-svd-eig-degenerate-basis
- 记录日期：2026-12-30
- 状态：非缺陷
- 分类：设计差异/数值算法差异（SVD/eig 退化或重复奇异值下的非唯一基选择、特征值顺序差异；非缺陷）
- 框架对：NumPy 2.2.2 vs NumPy 1.26.4
- API：`np.linalg.svd`（5 条）、`np.linalg.eig`（1 条）；其中 `ch_pW8SvQ0y` 的链路包含 `np.corrcoef` 与 `np.divide` 的微小浮点差异
- 来源：本次差分测试，T11 定向 11-API b1800 固定种子离线验证
  - seed20261227 `results/targeted11_b1800_seed20261227_postmutationfix/ga_83WO8F8W/`：`9/ch_Cg5VWAYN`、`9/ch_Di8D0m96`、`12/ch_KP1U8M4B`、`16/ch_5A69dIEo`
  - seed20261225 `results/targeted11_b1800_seed20261225_postmutationfix/ga_259Ricc5/`：`14/ch_bCeqCm6u`、`15/ch_pW8SvQ0y`
  - 6 条均为 `reports/bugs/bugs.csv` 中的 `array_data` 候选；原始测试两侧均 `result.txt=1`、无 `error.txt`；最小测试位于各自 `reports/bugs/<ch>_minimal/a/test_<id>_minimal.py`

## 版本与环境

- Docker 镜像（名称:tag / 镜像 ID）：`arraydiff-numpy-222-1264:latest` / `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`
- 框架 A：NumPy 2.2.2（容器环境 `/opt/conda/envs/py_310_numpy_222`，Python 3.10.16，Linux x86_64）
- 框架 B：NumPy 1.26.4（容器环境 `/opt/conda/envs/py_310_numpy_1264`，Python 3.10.18，Linux x86_64）
- 最新版本与宿主复核：宿主 Python 3.12.9（Windows 11 AMD64）NumPy 2.5.1 与隔离安装的 `numpy==2.6.0`（`results/triage_t11_linalg_degenerate_probe/numpy_260/`，gitignored；PyPI 当前最新版本为 2.6.0）
- Python / 其他依赖版本：Docker 内 Python 3.10；探针仅依赖 NumPy，无其他非标准依赖
- 运行参数（预算、轮次、种子等）：原始 T11 b1800 配置为 `ARRAYDIFF_ENABLE_TARGETED11=1`、`ARRAYDIFF_API_SUBSET=T11`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 1800 -i 6 -m 12 -r /target`、`ARRAYDIFF_SEED=<seed>`、不设 `ARRAYDIFF_MAX_ROUNDS`、`--network none`；使用含 `T11BinCount` 变异后置校验的 hook（`e03e7f7` 后状态），官方 artifact 未修改
- 探针产物（gitignored）：`results/triage_t11_linalg_degenerate_probe/{numpy_222,numpy_1264,host_numpy_251,host_numpy_260}.json`；Docker 2.2.2、1.26.4 各重复运行一次，输出字节完全一致（`*_repeat2.json` 与首次 `cmp -s` 相同）

## 输入

- 原始生成测试或复现片段（6 条最小 NumPy-only 输入，完整探针见 `scripts/t11_linalg_degenerate_probe.py`）：

```python
# ch_Cg5VWAYN
a603 = np.ones((6, 5), dtype="int64", order="C")
u, s, vh = np.linalg.svd(a603, compute_uv=True, full_matrices=True)  # 输出 U

# ch_Di8D0m96
a849 = np.tri(5, M=None, k=3, dtype="int64")
u, s, vh = np.linalg.svd(a849, compute_uv=True, full_matrices=True)  # 输出 Vh

# ch_KP1U8M4B
a393 = np.array([[0, 1, -1, -1, 1]], dtype="int64", order="C")
a394 = np.linalg.svd(a393, compute_uv=True, full_matrices=True)[2]
a1361 = np.swapaxes(a394, 1, 1)
w, v = np.linalg.eig(a1361)  # 输出特征值 w

# ch_5A69dIEo
a1832 = np.tri(8, M=None, k=6, dtype="int64")
u, s, vh = np.linalg.svd(a1832, compute_uv=True, full_matrices=True)  # 输出 U

# ch_bCeqCm6u
a188 = np.ones((1, 7), dtype="int64", order="C")
u1, s1, vh1 = np.linalg.svd(a188, compute_uv=True, full_matrices=True)
a190 = vh1
u2, s2, vh2 = np.linalg.svd(a190, compute_uv=True, full_matrices=False)  # 输出 Vh

# ch_pW8SvQ0y
a188 = np.ones((1, 7), dtype="int64", order="C")
a190 = np.linalg.svd(a188, compute_uv=True, full_matrices=True)[2]
a405 = np.ones((), dtype="float64", order="F")
a538 = np.corrcoef(a190)
a548 = np.divide(a538, a405)
u, s, vh = np.linalg.svd(a548, compute_uv=True, full_matrices=True)  # 输出 U
```

- 输入说明（形状、dtype、参数合法性等）：输入全为合法有限整数/浮点数组；`ch_Cg5VWAYN` 为 6×5 全 1（秩 1）、`ch_Di8D0m96` 为 5×5 上三角 0/1（秩 2）、`ch_KP1U8M4B` 为 1×5 行向量经 SVD 得到 5×5 正交 `Vh` 后转置再求特征值、`ch_5A69dIEo` 为 8×8 上三角（秩 2）、`ch_bCeqCm6u` 为 1×7 全 1 的 `Vh` 再做一次 SVD（第二次矩阵为 7×7 正交矩阵，7 个奇异值全为 1）、`ch_pW8SvQ0y` 在同类 7×7 正交矩阵上先做 `corrcoef`/`divide` 再做 SVD（出现 5 重近似为 1 的奇异值）。所有调用两侧均成功且无异常。

## 两框架输出

### 框架 A（NumPy 2.2.2，容器）

```text
ch_Cg5VWAYN U (6,6) float64: rank=1, S=[5.477225575051663, 4.440892098500624e-16, 7.638e-32, ...], recon_max=8.88e-16, orth_u=4.44e-16, orth_vh=2.22e-16
ch_Di8D0m96 Vh (5,5) float64: rank=2, S=[4.82842712474619, 0.82842712474619, 2.919e-17, ...], recon_max=7.77e-16, orth_u=3.33e-16, orth_vh=6.66e-16
ch_KP1U8M4B eigvals (5,) float64: [-1.0, 1.0, 0.9999999999999992, 0.9999999999999997, 0.9999999999999998]; eig_residual_max=6.66e-16, imag_max=0.0
ch_5A69dIEo U (8,8) float64: rank=2, S=[7.8874821936960595, 0.8874821936960613, 5.985e-17, ...], recon_max=5.55e-16, orth_u=8.88e-16, orth_vh=4.44e-16
ch_bCeqCm6u Vh_second (7,7) float64: first_S=[2.6457513110645907] (rank=1); second_S≈[1,1,1,1,1,1,1] (7-fold, rank=7), recon_max=7.77e-16, orth_u=6.66e-16, orth_vh=8.88e-16
ch_pW8SvQ0y U (7,7) float64: rank=7, S=[1.3779644730092273, 1.0, 1.0, 1.0, 0.9999999999999999, 0.9999999999999999, 0.6220355269907729], recon_max=4.44e-16, orth_u=5.55e-16, orth_vh=7.77e-16
```

### 框架 B（NumPy 1.26.4，容器）

```text
ch_Cg5VWAYN U (6,6) float64: rank=1, S=[5.477225575051663, 4.440892098500624e-16, 1.8961876068584592e-47, 9.916034199679902e-79, 1.881770173056094e-110], recon_max=8.88e-16, orth_u=5.55e-16, orth_vh=4.44e-16
ch_Di8D0m96 Vh (5,5) float64: rank=2, S=[4.82842712474619, 0.8284271247461902, 6.632685665669057e-17, 3.506087982884271e-33, 1.2205528613218578e-50], recon_max=7.77e-16, orth_u=4.44e-16, orth_vh=4.44e-16
ch_KP1U8M4B eigvals (5,) float64: [0.9999999999999999, -1.0, 0.9999999999999998, 1.0, 0.9999999999999998]; eig_residual_max=3.33e-16, imag_max=0.0
ch_5A69dIEo U (8,8) float64: rank=2, S=[7.8874821936960595, 0.8874821936960616, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], recon_max=7.77e-16, orth_u=2.22e-16, orth_vh=4.44e-16
ch_bCeqCm6u Vh_second (7,7) float64: first_S=[2.6457513110645907] (rank=1); second_S=[1.0000000000000002, 1.0000000000000002, 1.0, 1.0, 1.0, 1.0, 0.9999999999999999] (7 重, rank=7), recon_max=4.44e-16, orth_u=4.44e-16, orth_vh=5.55e-16
ch_pW8SvQ0y U (7,7) float64: rank=7, S=[1.3779644730092273, 0.9999999999999999, 0.9999999999999999, 0.9999999999999998, 0.9999999999999998, 0.9999999999999998, 0.6220355269907727], recon_max=4.44e-16, orth_u=6.66e-16, orth_vh=4.44e-16
```

- 差异摘要（逐候选，兼容上述探针输出）：

| 候选 | 输出/链 | 2.2.2 vs 1.26.4 output max_abs | 重复/零奇异值或特征值结构 | 诊断结论 |
|---|---|---:|---|---|
| `ch_Cg5VWAYN` | `svd(ones(6,5))` 的 `U` | 1.414213562373095 | 秩 1；4 个零奇异值组 | `U` 的零空间 4 列基不唯一；两侧重建/正交误差 ≤8.88e-16 |
| `ch_Di8D0m96` | `svd(tri(5,k=3))` 的 `Vh` | 1.5998781656183674 | 秩 2；3 个零奇异值组 | 零空间/退化子空间基选择不同；重建/正交误差 ≤7.77e-16 |
| `ch_KP1U8M4B` | 行向量 `Vh`→`swapaxes`→`eig` 特征值 | 2.0（元素顺序差异）；排序后多重集差 5.55e-16 | 1 个 `-1` 与 4 个 ≈1 的特征值 | 特征值无固定顺序；两侧残差 ≤6.66e-16，虚部 0 |
| `ch_5A69dIEo` | `svd(tri(8,k=6))` 的 `U` | 1.3037845727817787 | 秩 2；6 个零奇异值组 | 零空间 6 列基不同；重建/正交误差 ≤8.88e-16 |
| `ch_bCeqCm6u` | `ones(1,7)` 的 `Vh`→第二次 `svd` 的 `Vh` | 1.1740692509926216 | 第二次 SVD 的 7 个奇异值全 ≈1（7 重） | 整个 7 维正交基不唯一；两侧重建/正交误差 ≤8.88e-16 |
| `ch_pW8SvQ0y` | `ones(1,7)` 的 `Vh`→`corrcoef`→`divide`→`svd` 的 `U` | 1.2523021982751148；中间 `a538`/`a548` 差 2.032988459827904e-17 | 5 重近似 1 的奇异值组 | 2e-17 级输入浮点差被重复奇异值放大为不同 `U` 基；两侧重建/正交误差 ≤7.77e-16 |

- 更新版本核对（宿主隔离实跑）：NumPy 2.5.1 与 2.6.0 下，5 个 SVD 候选仍给出与 2.2.2/1.26.4 不同的正交基（output max_abs 约 1.19–1.73），但重建误差均 ≤1.32e-15、正交误差均 ≤7.77e-16；`ch_5A69dIEo` 的 2.5.1/2.6.0 输出与 2.2.2 最大差仅 3.89e-16/4.44e-16。`ch_KP1U8M4B` 在 2.5.1/2.6.0 返回 `complex128`（虚部全 0），排序后特征值与 2.2.2 差 ≤6.66e-16、残差 ≤2.22e-16/3.33e-16；该 dtype 表现与 NumPy 后续使 `eig/eigvals` 始终返回复数的变更一致（见下方 issue #29000）。
- 是否已有文档/行为约定说明：`numpy.linalg.eig` 文档明确说明“特征值不保证按顺序返回，并按重数重复”；SVD 在存在零/重复奇异值或退化子空间时，奇异向量基不唯一，且不同版本/算法路径可因舍入选择不同但同样合法的基。上游 issue `numpy/numpy#12341`（“Numerical noise cause large change in SVD?”，closed/completed，2018-11-06）中维护者说明：退化非零奇异值也存在同类问题，块内相同奇异值可通过任意正交变换得到等价解，`U @ S @ V = M` 仍是同一矩阵；`numpy/numpy#29000`（“Make eig/eigvals always return complex eigenvalues”，closed/completed，2026-03-06）解释 `eig` 返回 dtype 的变更。相关文档和 issue 支持“非唯一基/顺序差异”归因。
- 截图/输出摘要：2.2.2 与 1.26.4 在所有 6 个候选上均通过重建与正交/特征方程残差检验；没有观察到数值错误、异常或单一版本错误。

## 最小复现

```bash
# 在宿主（NumPy 2.5.1；或把 numpy 换为隔离目录的 2.6.0）运行 6 条完整探针
cd "D:/paper reproduction/arraydiff-l3"
python -I scripts/t11_linalg_degenerate_probe.py > results/triage_t11_linalg_degenerate_probe/host_numpy_251.json

# 在 NumPy 2.2.2 Docker 容器运行同一探针（离线、只读挂载 scripts/）
MSYS_NO_PATHCONV=1 docker run --rm --network none --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/probe,type=bind,readonly' \
  arraydiff-numpy-222-1264 /probe/t11_linalg_degenerate_probe.py \
  > results/triage_t11_linalg_degenerate_probe/numpy_222.json

# 在 NumPy 1.26.4 Docker 容器运行同一探针
MSYS_NO_PATHCONV=1 docker run --rm --network none --entrypoint /opt/conda/envs/py_310_numpy_1264/bin/python \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/probe,type=bind,readonly' \
  arraydiff-numpy-222-1264 /probe/t11_linalg_degenerate_probe.py \
  > results/triage_t11_linalg_degenerate_probe/numpy_1264.json

# 直接验证其中一个退化/重复奇异值例子的重建和正交性
python -I -c "import numpy as np; a=np.ones((6,5),dtype=np.int64); u,s,vh=np.linalg.svd(a,full_matrices=True); print(np.__version__, np.max(np.abs(u[:,:5]@np.diag(s[:5])@vh-a)), np.max(np.abs(u.T@u-np.eye(6))), s)"
```

- 最小化步骤：从原始生成测试保留 6 个独立核心操作即可：`np.linalg.svd` 单独调用（`ch_Cg5VWAYN`、`ch_Di8D0m96`、`ch_5A69dIEo`），`np.linalg.svd` 的 `Vh` 经 `np.swapaxes` 后 `np.linalg.eig`（`ch_KP1U8M4B`），连续两次 `np.linalg.svd`（`ch_bCeqCm6u`），以及 `Vh`→`np.corrcoef`→`np.divide`→`np.linalg.svd` 链路（`ch_pW8SvQ0y`）；`pW8SvQ0y` 保留微小的 `corrcoef/divide` 中间差以复现基选择变化。
- 复现稳定性（重复次数/是否稳定）：Docker 2.2.2 与 1.26.4 各连续运行 2 次，输出 JSON 字节完全一致（`cmp -s` 无差异）；宿主 2.5.1 与 2.6.0 均可重复得到各自等价基。差异是稳定的版本/算法路径基选择差异，但所有输出均稳定满足数学重建与正交约束。

## 核实与提交

- 最新版本是否仍可复现：是（现象仍在：2.6.0 与 2.5.1 上 SVD 输出仍与 2.2.2/1.26.4 为不同但数学等价的正交基，重建/正交误差 ≤1.32e-15）；这是非唯一基选择而非缺陷，不能写成新 bug。
- 已检索的相关 issue/PR：
  - [numpy/numpy#12341](https://github.com/numpy/numpy/issues/12341)“Numerical noise cause large change in SVD?”（closed/completed，2018-11-06；维护者解释 SVD 非唯一、退化非零奇异值同样存在大基差，`U @ S @ V` 等价解）
  - [numpy/numpy#29000](https://github.com/numpy/numpy/issues/29000)“Make eig/eigvals always return complex eigenvalues”（closed/completed，2026-03-06；解释 2.5.1/2.6.0 `eig` 返回 `complex128` 而容器 2.2.2/1.26.4 返回 `float64`）
  - NumPy 官方文档：`numpy.linalg.eig` “The eigenvalues are not necessarily ordered... each repeated according to its multiplicity”，`numpy.linalg.svd` 对奇异向量基无唯一性约定；检索 SVD/eig 退化基、特征值顺序相关 issue 未发现与本组完全相同的未修复开放 bug（未重复提交）。
- 是否已提交 issue：否。
- 提交日期与编号：不适用。
- 备注（待确认点、限制、后续动作）：6 条 raw candidates 统一归为 `非缺陷`（数值非唯一基/特征值顺序差异），不构成新确认 bug；原始 `bugs.csv` 保留未改动，本记录为其 triage 结论。后续在比较包含 `linalg.svd`/`linalg.eig` 的输出时，应比较重建矩阵、正交性、奇异值多重集或排序后的特征值（而非逐元素原始矩阵/顺序），避免退化子空间或重复奇异值造成无效候选。新确认 bug 仍为 0，0 LLM/GPU 调用；探针输出位于 gitignored 的 `results/triage_t11_linalg_degenerate_probe/`，不提交大产物。
