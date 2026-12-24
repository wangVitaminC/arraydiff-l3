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

[待补充：完整命令行、镜像挂载、日志路径、重复次数说明；参考 `notes/command-log.md`。]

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
- [待补充：方差原因分析，可引用 `notes/fft-experiment-summary.md` 第 3 节。]

### 5.3 各 FFT API 覆盖情况

[待补充：从 `notes/fft-experiment-summary.md` 表 3 复制 16 个 API 的覆盖数表，并分析覆盖波动。]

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

[待补充：测试 `ch_11VNJCsU`，`np.fft.fftn(a372, axes=(2, 1), s=(5, 6))`，比较器差异原因，以及为何判为无效差异。参考 `triage/20261224-numpy-222-1264-fftn-inf-allclose-false-positive.md`。]

### 6.3 repeat3 候选差异（跨版本非有限值模式）

[待补充：测试 `ch_kX5u4nQU`，`np.fft.fft(a157, norm='forward')`；2.2.2 vs 1.26.4 的 NaN/Inf 差异、NumPy 2.5.5 复核结果、不提交 issue 的判断。参考 `triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`。]

### 6.4 系统化 `out=` 契约探测发现

[待补充：178 用例 × 3 版本结果；#30909 已修复确认；空 `axes=()` 已知上游问题；#33824 主发现；同源 `nontrivial_s_size1_axis_out` 在 2.6.0rc1 已修复。参考 `notes/fft-experiment-summary.md` 第 5.3 节与三份相关 triage。]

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

[待补充：最小复现已保存；讨论为何作为环境差异而非 bug 提交。]

### 7.3 比较器非有限值误报与修复

[待补充：对比官方比较器和 `ARRAYDIFF_COMPARE_FIX=1` 的行为、对结果统计的影响。]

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

[待补充：从 `notes/command-log.md` 整理 Docker 运行命令、FFT 子集配置、隔离 NumPy 2.5.5/2.6.0rc1 安装与 probe 命令。]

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

- [ ] 补写第 3.1 节选型理由与第 4.3 节复现命令。
- [ ] 补入表 3 并分析 API 覆盖方差。
- [ ] 补写各 triage 小节和两个次要案例。
- [ ] 补写与论文对比、局限与改进方向。
- [ ] 整理附录 A/B/C。
- [ ] 通读检查所有链接、版本号和状态表述，确保未把“待确认”写成“已确认”。
