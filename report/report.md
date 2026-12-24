# ArrayDiff L3 复现与扩展报告

> 状态：骨架草稿（2026-12-24）
>
> 论文：*LLM-Assisted Input-Requirement-Aware Differential Testing of Array Programming Frameworks*，FSE 2026（PACMSE Vol. 3, pp. 3510–3533），DOI：<https://doi.org/10.1145/3808162>
>
> 作者 / 学号 / 日期：[待填写]

## 摘要

[待补充：用 200–300 字概括复现对象、L3 扩展选择（NumPy FFT API 类别）、实验规模、主要定量结果、triage 结论和上游 issue #33824。]

## 1. 引言与目标

### 1.1 论文与官方 artifact 简述

[待补充：论文解决的问题、ArrayDiff 流程（LLM 输入需求迁移、IRA-ACG、搜索式测试进化、差分执行、triage）、官方 artifact 范围与论文主要数字。]

### 1.2 本项目 L3 目标与范围

- 目标：在官方 artifact 基础上，扩展到论文未覆盖的 **FFT API 类别**（16 个 handler），完成差分执行、triage，并争取提交上游 issue/PR。
- 范围：NumPy 2.2.2 vs NumPy 1.26.4 官方框架对；FFT 子集实验；同版本 FFT `out=` 契约探测；不包含 CuPy/GPU 框架对。
- 成功标准：扩展流程端到端可运行，结果可复现、可对比；是否被上游确认为新 bug 不作唯一标准。

## 2. 官方 artifact 复现

### 2.1 Artifact 来源与结构检查

- 来源：Zenodo v2（<https://zenodo.org/records/19312972>），本地文件 `artifact/array_diff_artifact.zip`，大小 3,645,757,574 字节（约 3.6 GB），MD5 `bf975a01133e36e0f06d929b131e3144`，与 Zenodo 元数据一致。
- 解压位置：`artifact/extracted/array_diff_artifact/`（`artifact/` 不提交 git）。解压后共 2,771,009 个文件，与 zip 文件清单逐项比对全部匹配；最长路径 184 字符，无路径截断问题。
- 顶层内容包括 `README.md`、`INSTALL.md`、`REQUIREMENTS.md`、`STATUS.md`、`paper.pdf`、`code/`、`rq1/`、`rq2/`、`differences/`、`differences_with_valid_input.md`、`differences_with_invalid_input.md` 和 Docker 镜像 tar `arraydiff.tar`（约 1.98 GB）。
- 官方文档说明：
  - `differences_with_valid_input.md` 汇总 51 条有效输入差异，`differences_with_invalid_input.md` 汇总 54 条无效输入差异。
  - 官方原型通过 Docker 运行；官方 INSTALL 的示例命令使用 NumPy 2.2.2 vs NumPy 1.26.4，不涉及 GPU。
  - 运行 ArrayDiff 原型本身不需要 LLM API；LLM 仅用于 RQ1 的 API 映射（相关入口 `api_matcher.py` 位于 Docker 镜像 `/run` 内，artifact 压缩包的 `code/` 中不包含，且未提供 API key 配置）。
  - artifact 压缩包未提供 Dockerfile，只包含预构建的 `arraydiff-numpy-222-1264:latest` 镜像；CuPy、Octave、跨架构等其他框架对的运行镜像未随 artifact 提供。
- 代码一致性检查：artifact `code/` 与镜像 `/run` 的 54 个文件中有 53 个 SHA-256 一致，仅 `__main__.py` 因 argparse 帮助文本不同而不一致；镜像 `/run` 是一个 git 仓库，HEAD 为 `50ad4ca`（2025-08-28，`fix`）。

### 2.2 环境与版本

| 项目 | 值 |
|---|---|
| Docker 镜像 | `arraydiff-numpy-222-1264:latest` |
| 镜像 ID | `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338` |
| 框架 A | NumPy 2.2.2（`/opt/conda/envs/py_310_numpy_222`，Python 3.10.16） |
| 框架 B | NumPy 1.26.4（`/opt/conda/envs/py_310_numpy_1264`，Python 3.10.18） |
| 镜像内主进程环境 | `/opt/conda/bin/python`，Python 3.12.8，NumPy 2.2.6 |
| 镜像工作目录 | `/run` |
| 宿主复核环境 | Python 3.12.9；隔离安装 NumPy 2.5.5、2.6.0rc1 |
| artifact 目录 | `artifact/`（不提交 git） |

### 2.3 镜像加载与官方示例运行

加载镜像：

```bash
cd "D:/paper reproduction/arraydiff-l3/artifact/extracted/array_diff_artifact"
docker load --input arraydiff.tar
```

结果：加载成功，退出码 0，耗时约 21 秒，镜像 `arraydiff-numpy-222-1264:latest` 占用 4.09 GB（镜像 ID `3c6611a3032d`）。

在 Git Bash 下首次运行官方示例失败：MSYS 将 `-r /target` 自动转换为 Windows 路径 `D:/LeStoreDownload/Git/target`，容器内报 `FileNotFoundError`。统一在命令前加 `MSYS_NO_PATHCONV=1`，并将 `--mount` 的 `src` 指定为绝对路径后运行成功。三次官方示例运行结果如下：

| 运行参数 | 输出运行 ID | 实际耗时 | `statistics.csv` 轮次 / time | 测试数 | 无效测试数 | 候选差异 |
|---|---|---:|---:|---:|---:|---:|
| `-b 10 -i 5 -m 10` | `ga_YT6EIzf4` | 约 57 秒 | `round=1` / `time=56.94` | 21 | 0 | 0 |
| `-b 60 -i 10 -m 20` | `ga_98aVWuOj` | 约 82 秒 | `round=1` / `time=78.35` | 42 | 0 | 0 |
| `-b 300 -i 10 -m 20` | `ga_nb08qvb5` | 约 324 秒 | `round=6` / `time=322.26` | 152 | 1 | 0 |

结果说明：

- 三次运行退出码均为 0，日志分别保存为 `results/example_numpy_222_1264_run.log`、`results/example_numpy_222_1264_b60_run.log`、`results/example_numpy_222_1264_b300_run.log`。
- `-b 10` 与 `-b 60` 仅完成第 0 轮：第 0 轮初始种群执行时间（56.94 秒、78.35 秒）已超过预算，未进入后续演化；`-b 300` 完成了第 0–5 共 6 轮。
- 三次运行为 21、42、152 个测试生成的两版本 `result.txt` 全部一致，`reports/bugs/` 均未生成，候选差异为 0。
- `-b 300` 中唯一无效测试为 `4/ch_rSUTy1yn`，两个版本均触发 `Singular matrix`（`np.linalg.tensorinv`），属于无效输入而非框架差异。
- 镜像内 `running_mark.md` 记录的论文实验参数为 `-b 86400 -i 50 -m 200` 量级，远大于上述 5 分钟级运行。因此上述结果用于验证 artifact 可运行及作为小预算基线，不能据此判断 ArrayDiff 的差异检测能力或与论文数字直接对比。

### 2.4 典型差异 NumPy-27902 核验

- artifact 中没有以 27902 命名的独立示例脚本；NumPy-27902 是 `differences_with_valid_input.md` 第 6 条差异（`numpy.dot` 在含 `nan` 输入下随输入 shape 改变结果）。
- 在镜像的两个 NumPy 环境分别执行 artifact 给出的复现片段：

```python
import numpy as np
print(np.dot(np.array([[np.nan]]), np.array(0.)))
print(np.dot(np.array([[np.nan, np.nan]]), np.array(0.)))
```

- 结果：NumPy 2.2.2 与 NumPy 1.26.4 均输出 `[[nan]]` 和 `[[0. 0.]]`，与 artifact 记录的 Output 一致。
- 该条差异状态为 `Fixed`，两个版本行为已经相同，因此不能仅用这两个环境复现“跨版本差异”；复现修复前行为需要更早版本或上游 issue 历史（`numpy/numpy#27902`）。

### 2.5 本节复现范围与未覆盖内容

- 本节已完成：artifact 解压与完整性校验、镜像加载、官方示例三次运行（b10/b60/b300）、典型差异 NumPy-27902 核验、artifact 代码与镜像内代码一致性检查。
- 本节未覆盖：论文 RQ1 的 5 个模型 API 映射完整重跑、RQ2 全量实验与 5 个框架对复现、CuPy/GPU 与 Octave/跨架构环境搭建、`-b 86400` 量级长时间运行。
- 复现中发现 artifact 文档的小不一致：README 称 RQ2 为 “four experimental testing pairs”，但实际列出并存在 5 项（含 `numpy_archs`）；`rq2/` 还包含 README 未提及的两个 `run_results_*` 目录。
- 详细记录见 `notes/artifact-readme-notes.md`、`notes/command-log.md` 与 `notes/fuzzer-mechanics.md`。

## 3. FFT API 扩展设计

### 3.1 选择 FFT 的理由

[待补充：论文未覆盖的 API 类别；只依赖 CPU NumPy 环境；参数空间包含 `n/s/axes/norm/out` 等可测试契约。]

### 3.2 扩展的 16 个 FFT handler

- 1D：`FftForward`、`FftInverse`、`FftRealForward`、`FftRealInverse`
- 2D：`Fft2Forward`、`Fft2Inverse`、`Fft2RealForward`、`Fft2RealInverse`
- N-D：`FftNForward`、`FftNInverse`、`FftNRealForward`、`FftNRealInverse`
- shift：`FftShift`、`FftInverseShift`
- freq：`FftFreq`、`FftRealFreq`

实现位置：`scripts/arraydiff_subset_hook/fft_handlers.py`；运行时通过 `ARRAYDIFF_ENABLE_FFT=1`、`ARRAYDIFF_API_SUBSET=Fft` 启用。

### 3.3 比较器与可选修复

- 官方比较器：`np.allclose(..., rtol=1e-7, equal_nan=True)`；对复数非有限值存在误报风险。
- 项目新增可选修复：`ARRAYDIFF_COMPARE_FIX=1` 启用 `NumpyProxy` / `non_finite_allclose`，分别检查 shape、NaN 掩码、Inf 掩码/符号和有限值容差；默认关闭以保持官方基线。
- 实现位置：`scripts/arraydiff_subset_hook/array_compare.py`、`sitecustomize.py`。

### 3.4 同版本 `out=` 契约探测

- 脚本：`scripts/fft_out_contract_probe.py`（178 个固定用例，覆盖 14 个支持 `out=` 的 FFT API）。
- 目的：补充随机/搜索式测试难以稳定覆盖的 `out` 形状、dtype、连续性、只读、别名、`n`、空 `axes` 等边界。
- 结果索引：`results/fft_out_contract/numpy_222.json`、`numpy_255.json`、`numpy_260rc1.json`。

## 4. 实验设置

### 4.1 框架对、预算与参数

- 框架对：NumPy 2.2.2 vs NumPy 1.26.4
- 公共参数：`-i 6 -m 16 -r /target`
- 预算：b100 为 100 秒；b600 三次均为 600 秒
- 随机种子：运行未传入随机种子参数
- 比较器：b100、b600、b600 repeat2 使用官方比较器；b600 repeat3 开启 `ARRAYDIFF_COMPARE_FIX=1`

### 4.2 指标口径

- **候选差异**：`reports/bugs/bugs.csv` 中的行数。
- **有效差异**：核实为两版本真实输出差异（包含状态为“待确认”的环境差异），不等同于已确认 bug。
- **无效差异**：比较器/测试问题导致的误报等非缺陷。
- 测试数、API 覆盖只统计 a-side，排除 `reports/` 下副本。

### 4.3 可复现性

- 运行环境：Git Bash（Windows 11）+ Docker Desktop；所有命令在仓库根目录 `D:/paper reproduction/arraydiff-l3` 下执行，镜像为 `arraydiff-numpy-222-1264:latest`。
- Git Bash 路径处理：所有 Docker 命令前加 `MSYS_NO_PATHCONV=1`，并将 `--mount` 的 `src` 写为绝对路径，避免 `-r /target` 被 MSYS 自动转换。
- Hook 挂载方式：只读挂载 `scripts/arraydiff_subset_hook` 到容器 `/hook`，通过环境变量启用：
  - `PYTHONPATH=/hook`
  - `ARRAYDIFF_ENABLE_FFT=1`
  - `ARRAYDIFF_API_SUBSET=Fft`
  - repeat3 额外设置 `ARRAYDIFF_COMPARE_FIX=1`（b100、b600、repeat2 不设置，保持官方比较器行为）
- 四次主实验使用相同参数 `-i 6 -m 16 -r /target`，仅预算、输出目录、运行名称和比较器开关不同：

| 运行 | 输出目录 | 预算参数 | 比较器修复 | 日志 | 运行 ID |
|---|---|---:|---|---|---|
| b100 | `results/main_fft_subset_b100` | `-b 100` | 关闭 | `results/main_fft_subset_b100_run.log` | `ga_EUlA3o5t` |
| b600 | `results/main_fft_subset_b600` | `-b 600` | 关闭 | `results/main_fft_subset_b600_run.log` | `ga_Csvz9Isu` |
| b600 repeat2 | `results/main_fft_subset_b600_repeat2` | `-b 600` | 关闭 | `results/main_fft_subset_b600_repeat2_run.log` | `ga_C2a61p9L` |
| b600 repeat3 | `results/main_fft_subset_b600_repeat3` | `-b 600` | 开启 | `results/main_fft_subset_b600_repeat3_run.log` | `ga_u7dVPgSK` |

- 重复方式：b600 共独立运行 3 次（b600、repeat2、repeat3）；由于程序未提供/未传入随机种子参数，三次运行并非固定种子重复，而是同一配置的独立重复采样，因此按样本标准差（`ddof=1`）报告波动。
- 结果保存：每次运行的日志写入 `results/*_run.log`，完整输出目录包含 `reports/statistics.csv`、生成的测试和 `reports/bugs/`（如有）；`results/` 已被 `.gitignore` 忽略，不进入 git。
- 探测与复核：`scripts/fft_param_diff_probe.py` 与 `scripts/fft_out_contract_probe.py` 使用固定输入、无随机种子；NumPy 2.5.5 与 2.6.0rc1 安装在宿主临时目录并通过 `ARRAYDIFF_PROBE_NUMPY_PATH` 注入，不修改宿主 NumPy 环境。
- 完整可执行命令见 [10.2 核心复现命令](#102-核心复现命令)；所有命令、输出摘要和文件路径记录在 `notes/command-log.md`。

## 5. 实验结果

### 5.1 主结果

表 1：b100 与三次 b600 主结果

| 运行 | 预算(s) | 墙钟耗时(s) | 完成轮次 | 测试数 | 含 FFT 测试数 | 覆盖 API 数 | 候选差异 | 有效差异 | 无效差异 | 备注 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| b100 (`ga_EUlA3o5t`) | 100 | 154.79 | 1 | 33 | 27 (81.8%) | 12/16 | 0 | 0 | 0 | 第 0 轮初始化已超预算，未进入演化 |
| b600 (`ga_Csvz9Isu`) | 600 | 605.20 | 8 | 152 | 146 (96.1%) | 16/16 | 0 | 0 | 0 | b600 第 1 次 |
| b600 repeat2 (`ga_C2a61p9L`) | 600 | 644.71 | 9 | 169 | 152 (89.9%) | 16/16 | 1 | 0 | 1 | 比较器对 `inf+finite*j` false positive |
| b600 repeat3 (`ga_u7dVPgSK`) | 600 | 641.06 | 11 | 203 | 183 (90.1%) | 16/16 | 1 | 1* | 0 | `np.inf` 输入下跨版本 FFT 输出差异，状态待确认；比较器修复已开启 |

\* repeat3 的 1 条有效差异是已核实的真实数组输出差异（NaN 模式在 2.2.x/2.5.5 与 1.26.4 间不同），但尚未确认为上游 bug，未提交 issue。

### 5.2 重复实验方差

表 2：三次 b600 的重复方差（样本方差/标准差按 `ddof=1`）

| 指标 | 三次 b600 观测值 | 均值 ± 样本标准差 | 样本方差 | 范围 |
|---|---|---|---:|---:|
| 完成轮次 | 8, 9, 11 | 9.33 ± 1.53 | 2.33 | 8–11 |
| 测试数 | 152, 169, 203 | 174.67 ± 25.97 | 674.33 | 152–203 |
| 墙钟耗时(s) | 605.20, 644.71, 641.06 | 630.32 ± 21.83 | 476.72 | 605.20–644.71 |
| 含 FFT 测试数 | 146, 152, 183 | 160.33 ± 19.86 | 394.33 | 146–183 |
| 覆盖 API 数 | 16, 16, 16 | 16.00 ± 0.00 | 0.00 | 16–16 |
| 候选差异 | 0, 1, 1 | — | — | 0–1 |
| 有效差异（含待确认） | 0, 0, 1 | — | — | 0–1 |
| 无效差异 | 0, 1, 0 | — | — | 0–1 |

- b600 三次合计 524 个测试，均覆盖全部 16 个 FFT API；总候选差异 2 条（有效 1 条待确认、无效 1 条）。
- 方差原因：三次 b600 的实际耗时较稳定（605.20–644.71 秒，样本标准差 21.83 秒），但完成轮次（8–11）和测试数（152–203）波动明显。日志显示每次运行第 0 轮生成 33 个测试，后续每轮生成 17 个测试，因此测试数差异主要来自预算检查发生在轮次之间：单轮耗时波动会使一次运行比另一次多完成 1–2 轮。
- 程序未传入固定随机种子，生成的测试内容与执行耗时存在不确定性；小预算下轮次差异被放大，API 覆盖数也随轮次变化。由于候选差异仅 0/1/1 条，本实验不足以估计稳定的差异检出率，但足以说明 FFT 子集在 600 秒预算下可覆盖全部 16 个 API。

### 5.3 各 FFT API 覆盖情况

表 3：各 FFT API 的测试覆盖数（每格为包含该 API 调用的测试数；同一测试可含多个 API）

| API | b100 | b600 | b600 repeat2 | b600 repeat3 | b600 三次均值 ± 样本标准差 |
|---|---:|---:|---:|---:|---:|
| `fft` | 0 | 35 | 55 | 82 | 57.33 ± 23.59 |
| `fft2` | 3 | 28 | 26 | 40 | 31.33 ± 7.57 |
| `fftfreq` | 7 | 50 | 74 | 82 | 68.67 ± 16.65 |
| `fftn` | 6 | 31 | 52 | 97 | 60.00 ± 33.72 |
| `fftshift` | 6 | 19 | 67 | 46 | 44.00 ± 24.06 |
| `ifft` | 2 | 28 | 51 | 82 | 53.67 ± 27.10 |
| `ifft2` | 4 | 33 | 8 | 95 | 45.33 ± 44.79 |
| `ifftn` | 0 | 64 | 50 | 49 | 54.33 ± 8.39 |
| `ifftshift` | 0 | 55 | 17 | 111 | 61.00 ± 47.29 |
| `irfft` | 3 | 49 | 45 | 85 | 59.67 ± 22.03 |
| `irfft2` | 0 | 45 | 36 | 64 | 48.33 ± 14.29 |
| `irfftn` | 2 | 69 | 17 | 48 | 44.67 ± 26.16 |
| `rfft` | 3 | 28 | 40 | 84 | 50.67 ± 29.48 |
| `rfft2` | 5 | 16 | 54 | 53 | 41.00 ± 21.66 |
| `rfftfreq` | 1 | 50 | 74 | 94 | 72.67 ± 22.03 |
| `rfftn` | 3 | 61 | 24 | 70 | 51.67 ± 24.38 |

- b100 未生成 `fft`、`ifftn`、`irfft2`、`ifftshift`（覆盖 12/16）；三次 b600 均覆盖全部 16 个 API（16/16）。
- 三次 b600 中单 API 覆盖波动较大的有 `ifft2`（8–95）、`ifftshift`（17–111）、`irfftn`（17–69）；`fftfreq`、`rfftfreq`、`fft` 等覆盖相对较高。
- 波动原因与 5.2 节一致：每轮仅生成约 17 个测试，API 由随机/搜索式生成过程选择，不同运行完成的轮次不同，因此单个 API 的覆盖数对运行轮次和执行顺序较敏感。

### 5.4 与官方基线/论文数字对比

[待补充：与第 2 节 L2 基线及论文原报告结果对比；明确口径差异，不强行对齐数字。]

## 6. 差异 Triage

### 6.1 Triage 总览

| 记录 | 状态 | 分类 | 是否提交上游 |
|---|---|---|---|
| `ifft2`/`irfft2`/`hfft` 忽略 `out` | 已确认 | 真实 bug（上游 #30909，2.5.0 起修复） | 否（已修复） |
| FFT `freq`/`device` 参数差异 | 待确认 | 设计差异 | 否 |
| FFT `out` 参数差异 | 待确认 | 设计差异 | 否 |
| `fftn` `inf+finite*j` 比较器误报 | 非缺陷 | 无效输入或测试问题 | 否 |
| `np.inf` 输入下跨版本 NaN/Inf 模式差异 | 待确认 | 环境差异 | 否 |
| 空 `axes=()` 下返回输入/忽略 `out`/`IndexError` | 待确认 | 已知上游问题（#28890、#32973、#33654） | 否（不重复提交） |
| 错误形状 `out` 在 size-1 未变换轴上被广播接受 | 已提交 | 待确认（疑似真实 bug） | 是：numpy/numpy#33824（open） |

记录位于 `triage/`，状态规则见 `triage/README.md`。

### 6.2 repeat2 候选差异（比较器 false positive）

- 来源：b600 repeat2，运行 `ga_C2a61p9L`，round 7 测试 `7/ch_11VNJCsU`。
- 最小测试保留 `np.fft.fftn(a372, axes=(2, 1), s=(5, 6))`，其中 `a372` 为形状 `(3, 5, 3)` 的 `float64` 数组，含 5 个 `np.inf`。
- 两版本输出 `a374` 形状均为 `(3, 6, 5)`、dtype 为 `complex128`，NaN 数均为 29、Inf 数均为 35。差异来自 16 个元素不满足逐元素相等：15 个有限复数差异最大绝对值约 `1.60e-14`；另 1 个元素 `(1, 5, 0)` 为 `inf + 0.8664813575272332j` 与 `inf + 0.866481357527233j`，仅虚部相差 1 ULP。
- 根因是 artifact 比较器 `np.allclose(..., rtol=1e-7, equal_nan=True)`：对复数 `inf + finite*j`，NumPy 2.2.x（比较器主进程 NumPy 2.2.6，以及 2.2.2）因实部 `inf - inf` 产生 NaN 而判为 False，NumPy 1.26.4 对同一对数组判为 True。单元素复现：`np.allclose(np.array([np.inf+0.8664813575272332j]), np.array([np.inf+0.866481357527233j]), rtol=1e-7, equal_nan=True)` 在 2.2.2/2.2.6 为 `False`，在 1.26.4 为 `True`。
- 结论：属于比较器对含无穷大复数的误报，不是 `np.fft.fftn` 的功能缺陷；分类为“无效输入或测试问题”，未提交上游 issue。该发现促成了可选的 `ARRAYDIFF_COMPARE_FIX=1` 比较器修复（见 7.3 节）。记录：`triage/20261224-numpy-222-1264-fftn-inf-allclose-false-positive.md`。

### 6.3 repeat3 候选差异（跨版本非有限值模式）

- 来源：b600 repeat3，运行 `ga_u7dVPgSK`，round 7 测试 `7/ch_kX5u4nQU`，已开启 `ARRAYDIFF_COMPARE_FIX=1`。
- 输入 `a157` 为形状 `(3, 8)` 的 `float64` 数组，含 5 个 `np.inf`；调用 `np.fft.fft(a157, norm="forward")`。两版本输出 `a377` 形状均为 `(3, 8)`、dtype 为 `complex128`，Inf 总数均为 22，虚部分量比较一致；但 NaN 总数不同：NumPy 2.2.2 为 6，NumPy 1.26.4 为 10。第 0 行索引 `1/3/5/7` 在 2.2.2 中为有限/零实部 + ±inf 虚部，在 1.26.4 中实部为 `nan`、虚部仍为 ±inf。
- 最小复现：`np.fft.fft([0, 0, 0, 0, 0, 0, np.inf, 0])`。NumPy 2.2.2/2.2.6/2.5.1/2.5.5 输出有限/零实部 + ±inf 虚部；NumPy 1.26.4 输出 `nan` 实部 + ±inf 虚部；`norm=None/forward/backward/ortho` 均存在同类差异。
- 最新稳定版复核：在隔离目录实际安装 NumPy 2.5.5 后，用同一 `a157` 重新计算的结果与保存的 2.2.2 侧 `a377` 在 `np.array_equal(..., equal_nan=True)` 下逐元素完全一致，与 1.26.4 侧仍存在 4 个实部位置差异（NaN 数 6 vs 10）。因此该差异不是旧版本已修复问题，最新稳定版 2.5.5 仍复现。
- 可能来源：NumPy 2.0 的 pocketfft gufunc 重构（PR `numpy/numpy#25536`），但尚未做源码级逐调用验证，标记为待确认。
- 提交判断：输入含 `np.inf` 时 FFT 结果在数学上未定义，NumPy 文档未承诺 NaN/Inf 传播模式，维护者可能视为实现细节。因此分类为“环境差异（待确认）”，不宣称新 bug，不提交 issue。记录：`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`。

### 6.4 系统化 `out=` 契约探测发现

- 固定 probe 覆盖 14 个支持 `out=` 的 FFT API，每个版本 178 个用例，分别在 NumPy 2.2.2、2.5.5、2.6.0rc1 上运行；机械 flagged 用例数分别为 60、36、36。主要结论如下：

1. **#30909 已修复确认（`ifft2`/`irfft2`/`hfft` 忽略 `out`）**：2.2.2 接受 `out=` 但实际忽略，返回新数组且不修改 `out`；2.5.5 上 14/14 个 API 的基础有效 `out` 用例均返回 `out`、共享内存且数值与不传 `out` 一致。上游 issue `#30909` 由 PR `#30910` 修复，首次进入 2.5.0rc1，首个稳定版为 2.5.0。记录：`triage/20261224-numpy-222-ifft2-irfft2-out-ignored.md`（状态：已确认）。
2. **空 `axes=()` 已知上游问题**：2.2.2 与 2.5.5 行为一致，`fft2/ifft2/fftn/ifftn` 返回输入本身并忽略 `out`；`rfft2/rfftn` 抛 `IndexError: list index out of range`；`irfft2/irfftn` 抛 `IndexError: tuple index out of range`。相关上游记录为 `#28890`（closed，由 PR `#32973` 解决）、`#32973`（merged 到 `main`，但晚于 2.5.5 发布）和 `#33654`（open，继续处理空 axes 返回 copy/尊重 `out` 与异常类型）；本项目未重复提交。记录：`triage/20261224-numpy-222-255-fft-empty-axes-out.md`。
3. **待上游确认的候选契约缺陷（已提交 #33824）**：当未变换轴输入长度为 1 时，错误形状的 `out` 会被 ufunc 广播接受并写入错误形状。例如 `x` 形状 `(1, 3)`、`out` 形状 `(4, 3)`、`np.fft.fft(x, axis=-1, out=out)` 返回 `out` 且 `out.shape == (4, 3)`，无 `ValueError`。2.5.5 与 2.6.0rc1 均 14/14 API 复现，2.2.2 为 11/14（另 3 个受 #30909 忽略 `out` 影响）。源码原因是 `_raw_fft` 仅检查 `len(shape) != a.ndim or shape[axis] != n_out`，其余轴交给 ufunc 广播；`main` commit `65f89ed8`（2026-12-23）仍保持该逻辑。已记录 `triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`（状态：已提交，分类：待确认/疑似真实 bug），上游 issue 为 [numpy/numpy#33824](https://github.com/numpy/numpy/issues/33824)。
4. **同源次要数值错误（2.6.0rc1 已修复）**：多轴 `s` 且输入存在长度为 1 的未变换轴时，`out` 形状匹配期望但数值与不传 `out` 不同（如 `x` 形状 `(1, 3)`、`s=(4, 5), axes=(0, 1)`、`fftn`，`max_abs_diff=18.0`）。2.5.5 与 2.2.2 受影响，`irfft2/irfftn` 正确；2.6.0rc1 实跑 `max_abs_diff == 0.0`，确认 PR `#32973` 已修复该路径。
- 其他观察：非连续步长 2 的 `out` 在 2.5.5 全部正常；只读 `out` 在 2.5.5 全部抛 `ValueError`，2.2.2 的 #30909 三个函数因忽略 `out` 而接受；别名 `out=x` 在 2.5.5 的 6 个 complex 输入函数原地正常；实数输出函数接受 complex128 `out` 属于 safe cast，窄 dtype 转换产生精度损失，未作为缺陷提交。

## 7. 案例研究

### 7.1 上游 issue numpy/numpy#33824（主要案例）

- 标题：`BUG: fft functions silently accept wrong-shaped out arrays when an untransformed axis has length 1`
- 链接：<https://github.com/numpy/numpy/issues/33824>
- 提交时间：2026-12-24；当前状态：open，labels 为空，comments 0（截至 2026-12-24）
- 最小复现：

```python
import numpy as np
x = np.array([[1., 2., 3.]])
out = np.full((4, 3), -1.0, dtype=np.complex128)
r = np.fft.fft(x, axis=-1, out=out)
```

- 实际行为：`r is out` 为 True，`r.shape == (4, 3)`，无 `ValueError`，4 行均为 `fft(x)` 的广播副本。
- 源码原因：`_raw_fft` 对非空 `out` 仅检查 `len(shape) != a.ndim or shape[axis] != n_out`，随后交给 ufunc 广播；未变换轴输入长度为 1 时错误形状被接受。
- 版本核实：2.2.2（11/14 API）、2.5.5（14/14）、2.6.0rc1（14/14）均复现；`main` commit `65f89ed8`（2026-12-23）源码仍未变化。
- 上游状态：`open`，等待维护者确认；分类保持“待确认（疑似真实 bug）”。
- [待补充：后续维护者反馈与处理结果，如补充复现、标签、修复 PR 等。]

### 7.2 跨版本 `np.inf` 输入下的 FFT 输出差异

- 场景：repeat3 中 `np.fft.fft(a157, norm="forward")` 的输入 `a157` 含 5 个 `np.inf`，两版本输出在 NaN 模式上不同（2.2.2 的 NaN 数为 6，1.26.4 为 10；Inf 总数均为 22）。
- 最小复现：`np.fft.fft([0, 0, 0, 0, 0, 0, np.inf, 0])`。NumPy 2.2.2/2.2.6/2.5.1/2.5.5 输出有限/零实部 + ±inf 虚部；NumPy 1.26.4 输出 `nan` 实部 + ±inf 虚部。该差异对 `norm=None/forward/backward/ortho` 均存在。
- 版本核实：隔离安装的 NumPy 2.5.5 与 2.2.2 结果逐元素一致（`equal_nan=True`），与 1.26.4 仍有 4 个实部位置差异。可能来源是 NumPy 2.0 的 pocketfft gufunc 重构（PR `numpy/numpy#25536`），但未做源码级逐调用验证，标记为待确认。
- 为何不作为 bug 提交：输入含 `np.inf` 时 FFT 结果数学上未定义，文档未承诺 NaN/Inf 传播模式，上游可能将其视为实现细节；因此本项目仅将其记录为“跨版本真实输出差异 / 环境差异（待确认）”，作为有效差异保留，不提交 issue。记录：`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`。

### 7.3 比较器非有限值误报与修复

- 官方比较器使用 `np.allclose(a, b, rtol=1e-7, equal_nan=True)`（`artifact/extracted/array_diff_artifact/code/chromosome/runner.py:612`）。对于复数 `inf + finite*j`，NumPy 2.2.x 会因实部 `inf - inf` 产生 NaN 而判为不接近，即使两个版本 Inf 位置一致且有限值误差远小于容差；NumPy 1.26.4 对同一对数组判为接近。这导致 repeat2 产生一条比较器误报（见 6.2 节）。
- 项目新增可选修复：设置 `ARRAYDIFF_COMPARE_FIX=1` 时，hook 将 `chromosome.runner` 使用的 `np` 替换为 `NumpyProxy`，由 `non_finite_allclose` 分别处理 shape、NaN 掩码、Inf 掩码/符号以及实部/虚部的有限值容差比较。实现文件：`scripts/arraydiff_subset_hook/array_compare.py`、`scripts/arraydiff_subset_hook/sitecustomize.py`；验证脚本：`scripts/arraydiff_compare_probe.py`。
- 验证结果：
  - 比较器 probe 对 repeat2 的 `ch_11VNJCsU`：开关关闭时原 `np.allclose` 返回 `False`；开关开启时输出 `[arraydiff-hook] non-finite array comparison fix enabled`，实际 `a374` 数组比较返回 `True`，修复了误报。
  - 短 pilot（`-b 20 -i 6 -m 4`，开启修复）生成 8 个测试，两版本结果一致，无错误、无候选差异。
  - repeat3 主实验开启修复后仍检出了 `ch_kX5u4nQU` 的真实跨版本输出差异（见 6.3 节），说明修复只消除复无穷大误报，没有掩盖真实差异。
- 对统计的影响：b100、b600、repeat2 保持官方比较器行为（默认关闭修复），repeat2 的 1 条候选差异判为无效；repeat3 开启修复后候选差异 1 条、有效差异 1 条（跨版本 NaN 模式差异，待确认）。默认关闭修复以保持官方基线可复现。记录：`triage/20261224-numpy-222-1264-fftn-inf-allclose-false-positive.md`。

## 8. 讨论

### 8.1 与论文工作的关系

[待补充：本扩展如何复用论文框架、补充论文未覆盖的 API 类别，以及发现的契约问题类型与论文报告差异的异同。]

### 8.2 局限与威胁

[待补充，可围绕以下已识别点展开：]

- 只覆盖 NumPy CPU 框架对与 FFT 子集，不能直接外推到其他框架。
- 三次 b600 无随机种子，轮次和测试数存在波动，API 覆盖方差较大。
- 预算较小（100/600 秒），候选差异数量少。
- 契约探测是手工设计的固定用例，不是自动生成全覆盖。
- #33824 尚未获上游维护者确认，不能宣称“已确认新 bug”。

### 8.3 改进方向

[待补充：固定随机种子、增加重复次数、扩展其他 API 类别、为 #33824 准备修复补丁/PR 等。]

## 9. 结论

[待补充：重申 L3 交付是否达成、关键数字、triage 结论和上游提交情况，避免夸大。]

## 10. 交付物与复现指南

### 10.1 仓库结构

| 路径 | 内容 |
|---|---|
| `scripts/arraydiff_subset_hook/` | FFT handler、比较器修复、sitecustomize hook |
| `scripts/fft_out_contract_probe.py` | 178 用例 FFT `out=` 契约探测 |
| `scripts/fft_param_diff_probe.py` | FFT 参数差异探测 |
| `notes/` | 实验记录、命令日志、机制笔记、issue 草稿 |
| `triage/` | 差异 triage 记录与状态规则 |
| `results/` | 运行日志与探测结果（被 `.gitignore` 忽略，不入 git） |
| `report/` | 本报告 |

### 10.2 核心复现命令

以下命令在仓库根目录 `D:/paper reproduction/arraydiff-l3` 下执行；若仓库路径或宿主 Python 路径不同，请相应修改路径（本机宿主 Python 为 `/d/Python312/python.exe`）。所有 Docker 命令均加 `MSYS_NO_PATHCONV=1`。

#### 10.2.1 安装并加载镜像

```bash
cd "D:/paper reproduction/arraydiff-l3/artifact/extracted/array_diff_artifact"
docker load --input arraydiff.tar
cd "D:/paper reproduction/arraydiff-l3"
```

#### 10.2.2 FFT 子集主实验

b100（100 秒预算，实际约 155 秒）：

```bash
mkdir -p results/main_fft_subset_b100
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-main-fft-b100 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/main_fft_subset_b100,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 100 -i 6 -m 16 -r /target > results/main_fft_subset_b100_run.log 2>&1
```

b600 第 1 次：

```bash
mkdir -p results/main_fft_subset_b600
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-main-fft-b600 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/main_fft_subset_b600,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 600 -i 6 -m 16 -r /target > results/main_fft_subset_b600_run.log 2>&1
```

b600 第 2 次（repeat2，官方比较器）：

```bash
mkdir -p results/main_fft_subset_b600_repeat2
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-main-fft-b600-repeat2 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/main_fft_subset_b600_repeat2,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 600 -i 6 -m 16 -r /target > results/main_fft_subset_b600_repeat2_run.log 2>&1
```

b600 第 3 次（repeat3，开启非有限数组比较器修复）：

```bash
mkdir -p results/main_fft_subset_b600_repeat3
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-main-fft-b600-repeat3 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft -e ARRAYDIFF_COMPARE_FIX=1 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/main_fft_subset_b600_repeat3,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 600 -i 6 -m 16 -r /target > results/main_fft_subset_b600_repeat3_run.log 2>&1
```

#### 10.2.3 比较器修复验证（可选）

对 repeat2 的候选差异测试运行比较器 probe；去掉 `-e ARRAYDIFF_COMPARE_FIX=1` 即对比官方比较器行为：

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/bin/python3 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_COMPARE_FIX=1 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/main_fft_subset_b600_repeat2/ga_C2a61p9L/7/ch_11VNJCsU,target=/case,type=bind,readonly' \
  arraydiff-numpy-222-1264:latest /scripts/arraydiff_compare_probe.py /case
```

#### 10.2.4 FFT 参数差异与 `out=` 契约探测

`out=` / `device=` 参数探测（Docker 内 2.2.2 与 1.26.4）：

```bash
mkdir -p results/fft_param_diff
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  arraydiff-numpy-222-1264:latest -c '/opt/conda/envs/py_310_numpy_222/bin/python /scripts/fft_param_diff_probe.py' \
  > results/fft_param_diff/numpy_222.json
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  arraydiff-numpy-222-1264:latest -c '/opt/conda/envs/py_310_numpy_1264/bin/python /scripts/fft_param_diff_probe.py' \
  > results/fft_param_diff/numpy_1264.json
```

178 用例 `out=` 契约探测（Docker 内 NumPy 2.2.2）：

```bash
mkdir -p results/fft_out_contract
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  arraydiff-numpy-222-1264:latest -c \
  '/opt/conda/envs/py_310_numpy_222/bin/python /scripts/fft_out_contract_probe.py' \
  > results/fft_out_contract/numpy_222.json
```

隔离安装并探测 NumPy 2.5.5 与 2.6.0rc1（不修改宿主 NumPy 环境）：

```bash
/d/Python312/python.exe -m pip install --no-deps --only-binary=:all: --disable-pip-version-check \
  --target "C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255" "numpy==2.5.5"
/d/Python312/python.exe -m pip install --no-deps --only-binary=:all: --disable-pip-version-check \
  --target "C:/Users/Len/AppData/Local/Temp/arraydiff-numpy260rc1" "numpy==2.6.0rc1"

ARRAYDIFF_PROBE_NUMPY_PATH="C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255" \
  /d/Python312/python.exe -I scripts/fft_out_contract_probe.py \
  > results/fft_out_contract/numpy_255.json
ARRAYDIFF_PROBE_NUMPY_PATH="C:/Users/Len/AppData/Local/Temp/arraydiff-numpy260rc1" \
  /d/Python312/python.exe -I scripts/fft_out_contract_probe.py \
  > results/fft_out_contract/numpy_260rc1.json
```

#### 10.2.5 结果检查

- 主实验：查看各输出目录下的 `reports/statistics.csv` 与 `reports/bugs/bugs.csv`（如有）；日志位于 `results/main_fft_subset_*_run.log`。
- 契约探测：检查 `results/fft_out_contract/numpy_222.json`、`numpy_255.json`、`numpy_260rc1.json` 中的 `case_count` 与 `flagged_cases`。
- 完整命令、输出和路径说明见 `notes/command-log.md`；相关机制说明见 `notes/fuzzer-mechanics.md`。

### 10.3 结果文件索引

| 文件 | 说明 |
|---|---|
| `results/fft_out_contract/numpy_222.json` | NumPy 2.2.2 的 178 用例探测结果 |
| `results/fft_out_contract/numpy_255.json` | NumPy 2.5.5 的 178 用例探测结果 |
| `results/fft_out_contract/numpy_260rc1.json` | NumPy 2.6.0rc1 的 178 用例探测结果 |
| `results/main_fft_subset_b100_run.log` | b100 主实验日志 |
| `results/main_fft_subset_b600_run.log` | b600 第 1 次日志 |
| `results/main_fft_subset_b600_repeat2_run.log` | b600 第 2 次日志 |
| `results/main_fft_subset_b600_repeat3_run.log` | b600 第 3 次日志 |

## 附录

- 附录 A：完整 triage 记录清单与链接（[待补充]）
- 附录 B：运行 ID、日志与原始 `reports/` 路径（[待补充]）
- 附录 C：术语表（候选差异、有效差异、无效差异、triage 状态等）

## 写作待办

- [ ] 补写摘要、引言、结论。
- [x] 核对并补写第 2 节官方 artifact 基线结果。
- [x] 补写第 4.3 节与第 10.2 节复现命令。
- [ ] 补写第 3.1 节选型理由。
- [x] 补入表 3 并分析 API 覆盖方差。
- [x] 补写各 triage 小节和两个次要案例。
- [ ] 补写与论文对比、局限与改进方向。
- [ ] 整理附录 A/B/C。
- [ ] 通读检查所有链接、版本号和状态表述，确保未把“待确认”写成“已确认”。
