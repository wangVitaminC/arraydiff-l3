# ArrayDiff L3 项目交接摘要

> 生成于 2026-12-24，供编码/Agent 会话独立使用。
> 说明：这是 AI 整理稿，论文数字、版本和 artifact 细节请以论文原文与官方 README 为准。
> 本项目独立推进，不要与其他复现项目混在同一个仓库里。

## 1. 使用者背景与目标

- 软件工程专业大三本科生，准备浙江大学考研复试，同时考虑就业；更偏好 Python，Java 较弱。
- 本项目是主项目，目标水准为 **L3**：在复现论文官方 artifact 的基础上，做出一个可验证的扩展，而不是只停留在“跑通”。
- 需要形成可展示成果：GitHub 仓库、复现/扩展报告、结果表、triage 记录和复试 PPT。

## 2. 论文与官方 artifact

- 论文：*LLM-Assisted Input-Requirement-Aware Differential Testing of Array Programming Frameworks*，FSE 2026（PACMSE Vol. 3, pp. 3510–3533），作者 Zhichao Zhou、Jingzhu He（ShanghaiTech）。
- DOI：<https://doi.org/10.1145/3808162>
- FSE 2026 Distinguished Artifact。
- 官方 artifact：
  - v2：<https://zenodo.org/records/19312972>
  - v1：<https://zenodo.org/records/18706800>
  - 压缩包约 3.6 GB，解压后约 30 GB，提供 Docker 镜像/环境。
- 论文涉及 5 个数组编程框架对（含 NumPy、CuPy、Octave 等）；CuPy 属于 GPU 框架，需要 NVIDIA/CUDA。
- 论文报告的结果（仅作对照参考，以原文为准）：
  - 47 个有效输入差异、39 个无效输入差异；
  - 23 个已确认的 bug/文档问题；
  - CuPy 相关 15 个已验证 bug，其中 14 个新发现、3 个已修复；
  - 典型例子：NumPy-27902、NumPy-18445；
  - 对比 TitanFuzz（26 个有效差异、3 个独有）和 Ghostwriter（1 个差异）。
- 方法关键词：LLM 将 NumPy API 的输入语义需求迁移到其他框架；IRA-ACG 生成满足需求的 API 调用；搜索式测试进化；差分执行；差异合法性与 bug triage。

## 3. 本项目的 L3 定义（已确定）

### 主目标

在论文 5 个框架对之外，选一个**新的框架对**（或论文未覆盖的**新的 API 类别**），使用官方 artifact 跑通完整流程：

1. 从 NumPy API 语义需求迁移到目标框架；
2. IRA-ACG 生成 API 调用；
3. 在框架对上做差分执行；
4. 收集有效/无效差异；
5. 人工 triage（真 bug、文档问题、设计差异、测试问题等）；
6. 得到一张能和原文对比的扩展结果表。

### 加分目标

- 提交 1–2 个有最小复现的 issue/PR；若能维护者确认，是最好的结果。
- 注意：**不要把“必须发现并确认新 bug”设为唯一成功标准**，存在运气成分；扩展实验本身做扎实才是可控目标。

### 不算 L3 核心

- 把论文 5 个框架对的全部主表完整复现一遍，属于 L2+ 或完整复现，不是 L3 的新贡献，可作为背景结果。

## 4. 建议执行步骤（约 8–11 周，每周 10–15 小时）

| 阶段 | 时间 | 主要工作 | 产出 |
|---|---|---|---|
| 0. 准备 | 第 1 周 | 读论文 RQ 与 artifact README；Docker 跑通；复现 NumPy-27902 等典型例子；记录版本、磁盘、环境报错 | 环境笔记、项目仓库 |
| 1. L2 基线 | 第 2–3 周 | 选一个不需要 GPU 的框架对，限定 API 子集跑通；做小规模差异收集和 triage；对照论文部分数字；做 LLM API 成本 pilot | 基线结果表、triage 模板 |
| 2. 定扩展 | 第 3–4 周 | 确定新框架对或新 API 类别；写适配器、执行器和 API 映射；拿极小样本试跑 | 扩展方案 + 可运行原型 |
| 3. 主实验 | 第 5–7 周 | 扩大 API/测试规模；记录调用成本；去重、分类、生成最小复现 | 扩展结果表、候选差异列表 |
| 4. 验证与提交 | 第 8–9 周 | 对照最新版本和已有 issue 核实；整理 1–2 个 issue/PR；写案例研究 | issue/PR、案例研究 |
| 5. 收尾 | 第 10–11 周 | 清理仓库、写 README、复现/扩展报告、复试 PPT；从干净环境重跑核心流程 | 完整交付包 |

## 5. 最终交付物

- GitHub 仓库：artifact 复现脚本、扩展代码、配置、实验命令、README。
- 结果表：基线复现部分 + 扩展框架/API 的差异统计、耗时、API 调用量。
- Triage 表：每条差异的 API、输入、两框架输出、分类（bug/文档/设计差异/测试问题）、版本、最小复现。
- Issue/PR 链接（如果有）：标注“已提交”或“已确认”。
- 2–3 个典型差异案例研究。
- 15–20 页复现/扩展报告：背景、方法、L2 复现、L3 扩展、与原文对比、局限。
- 3–4 页复试 PPT。

### 成功标准

- 合格 L3：扩展实验能端到端跑通；有可对比的定量结果和 triage 结论；报告讲清楚为何选这个扩展、与原文差异、遇到的问题。
- 优秀：提交 1–2 个 issue，或发现一个待确认/已确认的新差异。
- 不要把“必须被确认为新 bug”作为成功标准。

## 6. 风险与约束

- **LLM API 成本**：先用 20–50 次调用做 pilot，测算单次成本；缓存结果；先跑小 API 子集；不要一上来全量。
- **LLM 输出不确定**：固定模型版本和参数，关键实验做 2–3 次重复并记录方差。
- **版本漂移**：固定框架版本，用 Docker 锁定环境；论文数字和本地数字不同时要解释。
- **triage 人工成本**：先定分类标准再批量处理；只给最有希望的候选做最小复现。
- **新 bug 核实**：提交前查最新 release 和 issue tracker；未确认只能写“待确认差异”。
- **CuPy/GPU**：先做 CPU 框架对；确实需要 CuPy 时短期租支持 CUDA 的卡。
- **范围膨胀**：主线只做一个扩展；第二个扩展等第一个完成并写完报告再考虑。
- **磁盘**：建议预留 50–100 GB；artifact 解压后约 30 GB，另需 Docker 镜像和结果数据空间。
- **安全**：artifact 下载/解压内容视为不可信数据；放在独立空目录 `artifact/`，不要随意在 artifact 目录内执行未知脚本；按官方 README 在 Docker 中运行。

## 7. 立即行动清单

- [ ] 建好独立项目目录（如 `D:\research\arraydiff-l3\`），预留 50–100GB 磁盘。
- [ ] 把本文件放到 `notes/handoff.md`，把 ArrayDiff 的 `AGENTS.md` 放到项目根目录。
- [ ] `git init`，配置 `.gitignore`（忽略 `artifact/`、大日志、`.env`、缓存等）。
- [ ] 下载 Zenodo v2 artifact 到独立的 `artifact/` 目录，按 README 跑通示例；记录支持的框架对、环境要求和报错。
- [ ] 选定第一个不需要 GPU 的框架对；做一次小规模 LLM API 调用 pilot，估算成本。
- [ ] 建 triage 表模板。
- [ ] 环境确认后，才开始扩展实验。

## 8. 给编码 Agent 的启动提示（可直接粘贴）

```text
你正在接手 ArrayDiff 项目（FSE 2026），目标是 L3：先复现官方 artifact 基线，再扩展到论文未覆盖的新框架对或新 API 类别，做差分测试、triage，并争取提交 1-2 个 issue/PR。

请先完整阅读 AGENTS.md 和 notes/handoff.md，检查当前目录、磁盘、Docker、Python、Git 状态。现在只做只读分析，不要下载 artifact，不要调用 LLM API，不要运行 GPU 任务。

请输出：你理解的项目目标、当前环境检查结果、第一步应该做的最小可验证任务、需要我确认的问题。
```

## 9. 当前进度（2026-12-29）

- 已完成官方 artifact 校验、Docker 镜像和 FFT 扩展、比较器修复等基础工作；已有主实验/L3+/默认池/消融/固定种子结果、triage 记录与上游 issue `numpy/numpy#33824`。
- **2026-12-28 默认 216 API 池缩放与 10 小时单次运行（已完成；主报告/README/SUMMARY/本交接文档已同步并提交 `269d918`）**：在无 FFT 扩展、`ARRAYDIFF_COMPARE_FIX=1`、`-i 6 -m 16` 的默认池配置下完成 1 次 b1800（`ga_Wi0ZKd1G`，713 tests、41 rounds、54 invalid、16 条 raw candidates，169 MiB/8,797 文件）和 1 次 b36000/10 小时单次运行（`ga_D20FRsiD`，容器 `e49db7a7aa64`，2026-12-28 08:42:43–18:43:17 +08:00，退出码 0，`round=599, time=36031.78, test_count=10199, invalid_test_count=1871`，结果对 `(1,1)/(0,0)/(1,0)/(0,1)=8283/1871/44/1`，85 条 raw candidates = shape 39、array_data 1、error_trigger 45，4,460.2 MiB/126,857 文件）。invalid 中 1,705 两侧同错、166 异错（38 种错误对），均不计候选；85 条去重 5 类根因：`np.diagflat` 25、`np.delete` 16、`np.trunc` 12、`np.ceil` 2、`np.linalg.solve` 30，均为已知上游问题/有意 API 变更，新确认 bug 0；a-side 覆盖官方清单 203/214（94.9%）。b36000 相对原始 b1800 单次耗时 19.915×、测试数 14.304×、轮次 14.61×，测试速率 -28.2%（相对 b600 均值 -39.4%），raw candidate 率 0.833% 但高度重复于 5 类，不作为 bug 产出率；相对 b1800 4 次均值见下条。新增 `triage/20261228-numpy-222-1264-default-solve-broadcast.md`，更新 `triage/20261225-numpy-222-1264-default-trunc-int-out.md`；容器已清理；该 10 小时运行为默认池单一框架对单次缩放验证，不是论文原 5 框架对/5 模型 10 小时全量复现，也不计入 37 次主统计。此前 10h 分析/文档更新已提交并推送 `3fecd4f`；后续主报告/README/SUMMARY/handoff 同步已提交并推送 `269d918`。b1800 追加重复（repeat2–4）与 `np.ldexp` triage 文档更新已提交并推送 `57c4343`。
- **2026-12-28 默认 216 API 池 b1800 追加 3 次重复（已完成；文档已同步并提交 `57c4343`）**：在相同默认池配置（无 FFT 扩展、`ARRAYDIFF_COMPARE_FIX=1`、`-b 1800 -i 6 -m 16`）下顺序完成 repeat2 `ga_yuAT26EZ`（`round=36, time=1848.18, test_count=628, invalid_test_count=56`，5 条 raw candidates，133.1 MiB/7,690 文件）、repeat3 `ga_9p2KQA3v`（`round=28, time=2168.30, test_count=492, invalid_test_count=36`，4 条 raw candidates，81.7 MiB/6,011 文件）、repeat4 `ga_zz2MSh11`（`round=37, time=1848.03, test_count=645, invalid_test_count=54`，7 条 raw candidates，111.6 MiB/7,907 文件），运行时间 2026-12-28T19:00:10–20:38:04 +08:00，退出码均 0；状态日志 `results/default_api_b1800_repeats_run_status.log`，容器均 `--rm`，`docker ps -a` 为空。连同原始 `ga_Wi0ZKd1G`，b1800 4 次均值±样本标准差：测试 619.50 ± 92.59（492–713）、墙钟 1918.44 ± 167.58 秒（1809.25–2168.30）、轮次 35.50 ± 5.45（28–41）、invalid 50.00 ± 9.38（36–56）、raw candidates 8.00 ± 5.48（4–16）、测试速率 0.32745 ± 0.07110 tests/s（CV 21.7%，范围 0.22691–0.39409）；合计 2,478 tests、200 invalid（193 两侧同错 + 7 异错，均不计候选）、32 raw candidates。32 条去重 5 类：`np.delete` 13（5/4/2/2，#28824）、`np.diagflat` 11（7/1/2/1，#16477/#27783）、`np.trunc`/`np.ceil` 5（原始 4 + repeat4 `ch_7QlZw4Jq` 下游 `np.lcm`，PR #26766）、`np.linalg.solve` 2（repeat4 `ch_BeSntXR5`/`ch_M5dNjTj7`，shape `(1,1,1)` vs `(1,1)`，PR #25914）、`np.ldexp` 1（repeat4 `ch_fqEwHQuB`，1.26.4 `float16` vs 2.2.2/宿主 2.5.1 `float64`，NEP 50 类型提升设计差异，非缺陷），新确认 bug 0。覆盖 202/203/202/202，并集 203/214（94.9%），未覆盖 11 个与 10 小时一致（`linalg.tensorinv` 仅 repeat2 出现）。新增 `triage/20261228-numpy-222-1264-default-ldexp-promotion.md`（状态已确认、设计差异；上游 #29182/#29597 仅检索到不同输入形态/未直接核实，未提交），补充 delete/diagflat、trunc、solve triage 的 b1800 证据；triage 共 11 条（已确认 6 条、已提交 1 条、非缺陷 1 条、待确认 3 条）。b36000 相对原始 b1800 耗时 19.915×/测试 14.304×/速率 -28.2%，相对 b1800 4 次均值耗时 18.782×/测试 16.463×/速率 -13.6%，其速率 0.28306 tests/s 位于 b1800 4 次范围内，不宜把原始单次 -28.2% 解读为确定减速。已同步更新 `report/report.md`、`README.md`、`SUMMARY.md`、`notes/handoff.md`、`notes/command-log.md` 与 triage；该批文档更新已提交并推送 `57c4343`，不计入 37 次主统计，无 LLM/GPU 调用。
- **2026-12-28 默认 216 API 池 b1800 再追加 2 次重复（repeat5、repeat6；已完成，文档已同步，已提交并推送 `80eba5c`）**：在相同默认池配置（无 FFT 扩展、`ARRAYDIFF_COMPARE_FIX=1`、`-b 1800 -i 6 -m 16`、`--rm`）下顺序运行 2026-12-28T21:17:59–22:19:41 +08:00，退出码均 0；状态日志 `results/default_api_b1800_repeats_run_status.log`（追加 `START/END` 4 行），批次后 `docker ps -a` 为空。repeat5 `ga_cJNpzrbr`：`round=39, time=1851.43, test_count=679, invalid_test_count=55`，12 条 raw candidates，149.8 MiB/8,347 文件；`statistics.csv` 计 679 tests，但磁盘实际 678 对 `ch_*` 结果（678 对均有 a/b `result.txt`；round 0 有 33 个、round 2 有 16 个、其余 37 轮各 17 个，与 679 差 1），官方 `ga/base.py` 先 `test_count += 2` 再检查空语句染色体，可能计入被丢弃/未执行的空染色体，具体被丢弃染色体未追踪，标“待确认/官方计数口径”，汇总沿用 `statistics.csv` 并同时报告 678。repeat6 `ga_5z7ShD1a`：`round=33, time=1840.71, test_count=577, invalid_test_count=46`，7 条 raw candidates，118.1 MiB/7,075 文件。连同原始 + repeat2–4，b1800 6 次均值±样本标准差：测试 622.33 ± 78.76（492–713，合计 3,734）、墙钟 1894.32 ± 135.12 秒（1809.25–2168.30，合计 11,365.90）、轮次 35.67 ± 4.63（28–41）、invalid 50.17 ± 7.81（36–56，合计 301 = 292 两侧同错 + 9 异错；同错中 `Singular matrix` 221、`Series must have maximum degree of at least 1.` 52、infs/NaNs 12、All-NaN 4、负整数幂 1、lcm 类型 1、safe cast 1）、raw candidates 8.50 ± 4.59（4–16，合计 51）、测试速率 0.33167 ± 0.05797 tests/s（CV 17.5%，范围 0.22691–0.39409，合计口径 0.32853）；结果对存储 `(1,1)/(1,0)/(0,0)=3423/9/301` 共 3,733 对，加 repeat5 统计计数但未存储的 1 个测试为 3,734。51 条去重 5 类根因（新确认 bug 0）：`np.delete` 24（5/4/2/2/6/5，#28824；repeat5 直接 shape `ch_0j43TeLi`/`ch_FtbISCjY`/`ch_93DayEQu`/`ch_KtwffhL6`/`ch_wh10XM3Z` + 下游 `ch_6hSpwO6P`，`np.delete(np.float64(-inf),0)` 2.2.2 `(0,)` vs 1.26.4 0-d scalar，下游 `np.dstack` 维度差异；repeat6 5 条 `ch_QYcixDp5`/`ch_JT22LZoH`/`ch_ZPqQM0Ew`/`ch_Qf7TAMQf`/`ch_a38qH2NP`）、`np.diagflat` 16（7/1/2/1/4/1，#16477/#27783；repeat5 `ch_P4spEQ1U` k=1、`ch_46BZxY9Z` k=-3、`ch_c5Pa339W` k=-1、`ch_CCy63r2y` k=1；repeat6 `ch_O6x3f8kJ` k=-2）、`np.trunc`/`np.ceil` 6（trunc 5 + ceil 1；repeat6 `ch_mXkN46MT`：`np.diagonal` int64 `(2,1)`，`np.trunc` 2.2.2 int64 vs 1.26.4 float64，下游 `np.invert` int64 vs TypeError；repeat5 0；#26766）、`np.linalg.solve` 4（repeat4 2 + repeat5 2 `ch_CA8Oxk1h`/`ch_jgV1v6VR`：a `(1,1,1)`、b `(1,)`，2.2.2 返回 `(1,1)` vs 1.26.4 operand-1 not enough dimensions；repeat6 0；PR #25914）、`np.ldexp` 1（仅 repeat4 `ch_fqEwHQuB`，NEP 50 类型提升设计差异，repeat5/6 无新增）。覆盖 202/203/202/202/203/203，6 次均值 202.50 ± 0.55（94.6%），并集 203/214（94.9%）；6 次均缺 `bincount`/`corrcoef`/`divide`/`histogram`/`linalg.eig`/`linalg.svd`/`row_stack`/`sinc`/`split`/`swapaxes`/`tensordot`，`linalg.tensorinv` 在 repeat2/5/6 出现（3/6）。缩放：b36000 相对 6 次 b1800 均值耗时 19.021×、测试数 16.388×、轮次 16.794×、速率 -14.7%（按 6 次均值速率线性预测约 11,952 tests，实际 10,199 低 14.7%），相对原始 b1800 单次仍为 19.915×/14.304×/-28.2%；b36000 速率 0.28306 tests/s 位于 b1800 6 次范围 0.22691–0.39409 内（CV 17.5%），不宜解读为确定减速；raw candidate 率 b1800 6 次 51/3,734=1.366%、b36000 0.833%。已同步更新 `report/report.md`、`README.md`、`SUMMARY.md`、`notes/handoff.md`、`notes/command-log.md` 与 triage（delete/diagflat、trunc、solve、ldexp）；该批文档更新已提交并推送 `80eba5c`，不计入 37 次主统计，无 LLM/GPU 调用。
- **2026-12-28 默认 216 API 池 b900 单次缩放运行（已完成；文档已同步，已提交并推送 `4e379a5`）**：用户指示“跑一次 b900 吧”，在相同默认池配置（无 FFT 扩展、`ARRAYDIFF_COMPARE_FIX=1`、`-b 900 -i 6 -m 16 -r /target`、`--rm`）下运行 2026-12-28T22:31:52–22:48:00 +08:00，退出码 0；状态日志 `results/default_api_b900_run_status.log` 记录 `START/END` 两行，容器 `arraydiff-default-api_b900` 已由 `--rm` 清理，`docker ps -a` 为空。结果 `results/default_api_b900/ga_Qif3lo6w/reports/statistics.csv`：`round=14, time=958.7, max_pop=16, budget=900, test_count=254, invalid_test_count=5`；磁盘 40.0 MiB（`du -sk` 41,007 KiB）/3,059 文件，`reports/` 只有 `statistics.csv`（无 `reports/bugs/`，0 raw candidates）。磁盘实际 254 个 `ch_*` 测试（round 0 有 33 个、round 1–13 各 17 个，合计 254 与统计一致）；结果对 `(1,1)=249, (0,0)=5`，无单侧错误/候选；5 条 invalid 均两侧同错：4 条 `Singular matrix`（`5/ch_Pu79U1rD`、`10/ch_QGyQTCsE`、`11/ch_8Ct3HrEo`、`13/ch_9ALlSOr1`）+ 1 条 `Series must have maximum degree of at least 1.`（`13/ch_LHtoO10c`）。a-side API 覆盖 196/214（91.6%），未覆盖 18 个：`arcsin`、`bincount`、`corrcoef`、`cross`、`divide`、`dot`、`histogram`、`linalg.eig`、`linalg.svd`、`linalg.tensorinv`、`linalg.tensorsolve`、`mod`、`polynomial.polyutils.trimseq`、`row_stack`、`sinc`、`split`、`swapaxes`、`tensordot`；清单外仍为 `amax`/`amin`/`conjugate`/`less_equal`/`tri`/`unique`。测试速率 254/958.7=0.26494 tests/s；相对 b600 3 次均值耗时 1.555×、测试数 0.882×、速率 -43.3%，相对 b1800 6 次均值耗时 0.506×、测试数 0.408×、速率 -20.1%，速率位于 b1800 6 次范围 0.22691–0.39409 内，单次且 0 候选，仅作探索性中间预算点，不作长预算减速结论。已同步 `report/report.md`、`README.md`、`SUMMARY.md`、本交接文档与 `notes/command-log.md`；未新增 triage 条目（11 条状态不变，新确认 bug 0）；该次文档更新已提交并推送 `4e379a5`，不计入 37 次主统计或 b1800 6 次统计，未改代码/官方 artifact，无 LLM/GPU 调用。
- **2026-12-29 交付前冻结检查与 b36000 速率修订（已完成；已提交并推送 `45d354a`）**：只读冻结检查仓库卫生、敏感信息、37 次主统计与默认池缩放数字、triage 状态、脚本语法、核心文档链接和过期措辞，零阻断问题；仅发现 b36000 速率此前舍入偏低，按 `10,199 / 36,031.78` 四舍五入 5 位统一为 `0.28306 tests/s`（5 个文档 13 处），并在 `notes/command-log.md` 记录 2026-12-29 冻结检查；Docker Desktop 守护进程未运行，检查未重跑容器；未改代码、官方 artifact、实验数据或 37 次主统计，无 LLM/GPU 调用。
- 已完成 LLM 需求迁移最小试点和 LLM spec handler 子集接回验证。
- 已完成需求语义进入生成器 3 arm 小实验，以及固定轮次对照实验扩至 3 arm ×10 种子 ×6 轮共 30 次（首批 5 种子 2026-12-25，追加 5 种子 2026-12-26）：30 次均 6 轮/56 tests、1680 tests、12 个两侧同错 `Singular matrix` invalid、0 候选、0 意外 NumPy 调用；`statistics.csv` time 均值 baseline 168.48 ± 48.60s、reference_aware 148.44 ± 25.68s、consensus_aware 159.38 ± 48.16s，覆盖 15.70 ± 0.48 / 15.20 ± 1.32 / 15.40 ± 0.97，目标调用 321.30 ± 59.69 / 256.00 ± 42.00 / 278.10 ± 39.28/次。首 5 种子 15 次已提交并推送（`73bf2a7`）；10 种子实验与文档更新已提交并推送（`39e5a2f`）；报告终稿检查后的文档修订已提交并推送（`bb43e5a`）。
- 结论边界：固定轮次结果仍非严格 CRN，10 个种子仍不足以做显著性/因果结论；`violations=0` 是当前 AST 类型口径，不等于语义满足；新确认 bug 数仍为 0。
- 交付前脱网干净环境复检已完成（2026-12-26，全新容器/输出目录 `results/clean_env_check_20261226/`、`--network none`）：官方示例、FFT b10 与固定轮次 3 轮 pilot 三次退出码均为 0，测试数 21/21/32、invalid 均 0、0 候选、无 error/traceback；固定轮次 pilot 审计 `unexpected_np_calls` 为空、`candidate_bug_rows=0`，未新增候选，环境差异记录仍为 65 条。
- 上游 issue `numpy/numpy#33824` 最新核查（2026-12-27 回复发布后）：`open`、无 labels、`comments=3`（2026-12-24 维护者 `ngoldbaum` 质疑 AI 文本/缺影响分析；2026-12-25 第三方用户 `yassinox-uz` 评论“Indeed, well spotted.”，同意维护者上述批评，非维护者确认；2026-12-27T06:51:24Z 本项目已按用户确认发布英文回复，comment 8114234529，尚无维护者后续回应）；时间线中第三方 PR #33826、#33827 均已关闭未合并；triage 状态保持“已提交 / 待上游确认”，2026-12-27 本地影响分析后将分类更新为 API 契约/形状校验问题（不再表述为“疑似真实 bug”），新确认 bug 数仍为 0。已发布回复与影响边界说明见 `notes/issue-draft-fft-out-wrong-shape-broadcast.md`（[comment 8114234529](https://github.com/numpy/numpy/issues/33824#issuecomment-8114234529)）。
- 2026-12-26 离线收敛：报告/README 增加一页速览、架构图与漏斗图，并修正 37 次主统计 69 候选（63 `np.inf` + 5 默认池 + 1 比较器误报）与 65 条 triage（含 2 条干净环境）的口径；LLM 试点增加逐模型错误分类、合法记录敏感度与零候选下限效应；当时将 65 条 `np.inf` 统一为“未完全归因的环境差异（疑似 #25536）”，2026-12-27 已按源码级核对更新为“已知上游实现变更/环境差异（PR #25536 C→C++ pocketfft/gufunc，非 bug）”，后续默认过滤/标记非有限输入；LLM 后续动作可行性与成本估算见 `notes/llm-followup-feasibility-and-cost.md`（8 条截断补跑事前上限约 0.95–4.74 元 @8192）。
- **2026-12-27 归因与影响分析更新（无 LLM API 调用；后续已提交并推送）**：
  - `#25536` 源码级核对：PR `numpy/numpy#25536`（2024-01-19 合并，merge commit `539dafa3...`，内部提交 `a62b581d...`）把 C `pocketfft.h` 替换为 C++ `pocketfft_hdronly.h` 并改用 gufunc；1.26.4 使用旧 `_pocketfft.c`/`_pocketfft_internal`，2.0.0+ 使用 C++ 实现；2.0–2.5.5 共享 submodule commit `33ae5dc...`。同一最小复现已实跑 2.2.2/2.2.6/2.5.1/2.5.5/2.6.0rc1 均为 2.x 模式，1.26.4 不同；未找到专门报告该非有限值模式的 NumPy issue，文档未保证 NaN/Inf 传播；未做逐调用 NaN 传播追踪。65 条候选（37 次统计内 63 + 干净环境 2）更新为“已确认（已知上游实现变更/环境差异，非 bug）”，triage 状态由待确认改为已确认，仍不提交 issue、不按 bug 计数。
  - `#33824` 本地影响分析：新增 `scripts/fft_out_wrong_shape_impact_probe.py`（24 用例，结果 `results/fft_out_contract/wrong_shape_impact_{222,251,255,260rc1}.json`，gitignored）。2.2.2 接受 11 条/忽略 `out` 3 条，2.5.1/2.5.5/2.6.0rc1 均接受 14 条；所有接受用例与广播基线精确一致（`max_abs_diff=0.0`）、数值不一致 0、输入被修改 0、哨兵残留 0（2.2.2 的 3 个 #30909 用例外）；dtype 变体、多轴广播、非连续视图正常，只读/错误被变换轴/不可广播未变换轴抛错，共享内存别名用例结果正确但输入被覆盖。未观察到数值错误、越界写或内存破坏，归类为 API 契约/形状校验问题（待上游判断是否设计行为），不宣称已确认 bug；状态保持已提交、等待上游确认（2026-12-27 发布回复前 open、无 labels、comments=2；发布后复核 open、无 labels、comments=3、updated_at=2026-12-27T06:51:24Z，尚无维护者后续回应）。
  - 已同步更新 `triage/` 两条记录、`notes/issue-draft-fft-out-wrong-shape-broadcast.md`、`notes/fft-experiment-summary.md`、`notes/fuzzer-mechanics.md`、`report/report.md`、`README.md`，并新增两页 `SUMMARY.md`；`#33824` 回复当时未发布（2026-12-27 已发布，见上）。该轮更新已提交并推送（`57bed0b`，最新已推送提交以 `git log` 为准）。
- **2026-12-27 FFT 非有限输入过滤/标记实现（无 LLM API 调用；后续已提交并推送）**：
  - 新增/修改：`scripts/arraydiff_subset_hook/fft_handlers.py`、`sitecustomize.py` 增加 `ARRAYDIFF_FFT_NONFINITE_MODE=off|mark|filter`（默认 `mark`；`mark` 对静态创建代码直接含 `np.inf`/`np.nan` 的 FFT 输入在生成语句末尾加 `# fft_nonfinite_input`，`filter` 在 `semantic_filter` 中排除，`off` 保持原行为）；新增确定性探测 `scripts/fft_nonfinite_input_probe.py`。官方 artifact/handler 未修改。
  - 修正：`CreateFixedMultipleArraysBase` 子数组共享 wrapper，首轮 mark pilot 误标有限的 `a13`；改为按 `ArrayVariableManager` 中共享 `creation.o` 的兄弟顺序解析子数组创建代码后，同种子重跑不再误标。
  - 验证：容器 `/opt/conda/bin/python` 下探测 51 项全部通过；固定种子 `20261227` 一轮 mark/filter pilot（`-b 240 -i 4 -m 8`、`ARRAYDIFF_MAX_ROUNDS=1`、`--network none`）均 16 tests、0 invalid，filter 生成测试的 FFT 输入均有限。静态检测不识别运行时派生非有限值（如 `log(0)`、除以零）。
  - 状态：文档已同步（`notes/fuzzer-mechanics.md` 6.16、`README.md`、`report/report.md`、`triage/`、`SUMMARY.md`、`notes/fft-experiment-summary.md`、`notes/command-log.md`）；策略未回填既有 37 次统计/65 条归因；代码与文档已提交并推送（`4bd5ae7`，`main -> main`），随后追加的提交/推送日志另成一提交。
- **2026-12-27 FFT filter 策略 b600 对照实验（脱网、CPU、0 LLM 调用）**：按 L3+ 统一比较器配置（`ARRAYDIFF_COMPARE_FIX=1`、`ARRAYDIFF_FFT_NONFINITE_MODE=filter`、`-b 600 -i 6 -m 16`、`--network none`）运行单次 b600，输出 `results/fft_nonfinite_filter_b600/`（42MB，gitignored）。退出码 0；`ga_kCzmZQ0c`：`round=12,time=615.25,test_count=220,invalid_test_count=0`，440 个 result.txt 全 1，0 候选，202/220 测试含 FFT，覆盖 16/16 API（4732 次调用）。静态审计发现 1 个测试（`5/ch_f2dcRDiY`）仍有 2 个 `np.inf` 输入的 FFT 调用（`a41=np.full((9,1),np.inf)` 被 `fftn/rfft` 使用），因 filter 只在选变量时生效、后续变异可改写创建语句；该测试 0 候选。结果记入 `notes/command-log.md`、`report/report.md` 8.4、`notes/fuzzer-mechanics.md` 6.16、`SUMMARY.md`、`README.md`；文档更新已提交并推送（`cc123a1`；提交/推送日志另见后续提交），不计入 37 次统计。
- **官方 `api_matcher.py` 单 API 前置标定（2026-12-26，离线 dry-run，0 外部 LLM 调用）**：新增 `scripts/octave_calib.Dockerfile`，基于原官方镜像安装 Debian Octave 7.3.0 构建本地校准镜像 `arraydiff-octave-calib:20261226`（非官方 `llm.Dockerfile` 的 Octave 10.1.0）；新增 `scripts/octave_matcher_stub.py` 本地 OpenAI 兼容桩，驱动未修改官方 `/run/api_matcher.py` 完成 `sin` 三阶段流程（映射、NumPy/Octave 等价代码执行与 `npy-matlab` 比较、可选参数提取）。结果：3 次本地 loopback 请求、0 外部 LLM 调用，脚本判定两 API 等价，输出 `sin.yaml` 与官方 `rq1/deepseek-chat/exp_1/sin.yaml` 一致；产物在 `results/official_matcher_calib_20261226/`（gitignored）。静态细化：16 API 基础 48 次调用 prompt 共 327,031 字符；参考流程约 77–90 次/模型，5 家约 460–675 次（含 20%–50% 重试；理论上限约 1,155–1,350 次）；单 `sin` 三阶段链路由离线 stub 验证，真实标定其后获批准执行（见下条）。
- **官方 `api_matcher.py` 真实单 API 标定（2026-12-26，`deepseek-flash` × `sin`，3 次外部调用）**：经用户批准，在同一校准镜像中通过新增的仅回环转发代理 `scripts/openai_usage_proxy.py` 连接 DeepSeek（代理最多 3 次外部请求，日志只记录元数据与 usage，不含 key/Authorization）。结果：退出码 0，3/3 HTTP 200、`finish_reason=stop`、0 重试；prompt 4,487 + completion 232 = **4,719 tokens**（reasoning 125），逐次延迟 0.509/1.032/0.853 s；输出 `sin.yaml` 与官方 `rq1/deepseek-chat/exp_1/sin.yaml` 一致，`run_path` 无残留，产物在 `results/official_matcher_calib_20261226/real_sin/`（gitignored）。该标定只覆盖单个 API、单模型、`temperature=1.0` 单次采样；同日获批的 5 模型 ×16 API 批量随后完成 5 个模型（4 个完整模型 + Moonshot 两阶段补齐，见下）。
- **官方 `api_matcher.py` 单模型 16 API 批量标定（2026-12-26，`deepseek-flash`，86 次外部调用）**：经用户批准，在同一校准镜像中对 16 个 API（`sum/mean/sort/conv/zeros/ones/diag/reshape/transpose/all/diff/trace/max/eye/inv/sin`）运行未修改官方 `/run/api_matcher.py --model-name deepseek-flash --temperature 1.0`，代理硬上限 `--max-requests 270`。结果：退出码 0，实际 86 次请求（基础 48 + NumPy 参数需求映射 10 + 参数证明 5 + 其余 Octave 参数需求 23），0 次被上限拦截、86/86 HTTP 200、`finish_reason=stop`、0 重试；总 182,706 tokens（prompt 106,516 / completion 76,190 / reasoning 73,465），延迟合计 424.478 s（均值 4.936 s、最大 40.569 s）；按 10/30/50 元每百万混合单价约 1.83/5.48/9.14 元。16/16 `corresponding_numpy_api` 与官方 `deepseek-chat` 参考一致，6/16 YAML 完全一致（`conv/transpose/all/trace/inv/sin`），其余 10 个仅可选参数/需求列表不同；`run_path` 无残留、代理日志为空、请求记录不含鉴权字段；产物在 `results/official_matcher_calib_20261226/real_16api/`（gitignored）。同批 `sin` 重采样 4,898 tokens（prompt 4,487 / completion 411 / reasoning 304）与更早单 API `sin` 4,719 tokens 不同，说明存在采样方差；仍为单模型单次采样。同日 5 模型 ×16 API 批量结果见下一条。
- **官方 `api_matcher.py` 5 模型 ×16 API 批量标定（2026-12-26；5 个模型完整；已获批准并执行）**：新增 `scripts/run_official_matcher_5models.sh`（支持 `PROVIDERS`/`APIS` 子集与动态期望 YAML 数），在本地校准镜像（Debian Octave 7.3.0，非官方 10.1.0）中对未修改官方 `/run/api_matcher.py`（16 API、`temperature=1.0`）按 provider 串行运行；首轮仅 DeepSeek 完整、DashScope 部分、Zhipu/Ark/Moonshot 各 270 次 HTTP 502 失败（根因待确认，记录保留），修复脚本增加 `verified_exit_code` 校验后重试完成 DashScope（81 次/305,118 tokens）、Zhipu（83 次/416,110 tokens）、Ark（79 次/139,526 tokens）；4 个完整模型（含 DeepSeek 首轮 87 次/219,367 tokens）共 330/330 HTTP 200/`stop`、64/64 YAML、映射 64/64 与官方参考一致、27/64 YAML 完全一致、1,080,121 tokens、两两 YAML 完全一致 5–7/16。Moonshot 重试因 RPM 3 次/分钟限流失败，经代理 `--min-interval 21` 节流重跑完成 11/16（170 条日志：61 次 200、26 次 502、83 次 429，163,750 tokens）；用户充值并批准继续后，以 `APIS=eye,inv,max,sin,trace`、`MIN_INTERVAL=21`、`MAX_REQUESTS=45` 补齐 5 个 API（20 条日志：19 次 200、1 次 502 重试、42,682 tokens、5/5 YAML、映射 5/5、4/5 YAML 完全一致），两阶段合并 16/16 YAML、映射 16/16 一致、7/16 YAML 完全一致、80 次 200/206,432 tokens（`zeros.yaml` 不可解析待确认，不宣称 bug），`combined_output/` 与 `combined_manifest.json` 记录来源与哈希。5 模型合计 520 条日志/410 次成功响应、80/80 YAML、映射 80/80 一致、34/80 YAML 完全一致、成功响应 1,286,553 tokens；自 5 模型批次批准以来累计消耗 1,521,751 tokens（含首轮失败/部分 162,793、重试 Moonshot 71,826、preflight 579，以及成功响应 1,286,553；按 10/30/50 元每百万约 15.22/45.65/76.09 元，以平台账单为准），连同此前单 API/单模型共 1,709,176 tokens。Moonshot 补跑前后余额均 9.8709 元（可能账单延迟）。代理错误体脱敏已补齐（代理对 `>=400` 响应体转发/记录前脱敏并通过离线自测，`matcher.log` 已就地脱敏且扫描无残留）；产物均在 `results/official_matcher_calib_20261226/`（gitignored）。详见报告 5.8.5 节与 `notes/llm-followup-feasibility-and-cost.md`。
- **官方 `api_matcher.py` 字段级差异定向重采样（2026-12-27，经用户批准执行；50 次外部调用、159,878 tokens）**：按 `notes/matcher-targeted-experiment-design.md`，沿用校准镜像与未修改官方 `/run/api_matcher.py`，仅对 `deepseek-flash`/`qwen3.8-flash` × `mean/diff/diag/reshape` 运行（新目录 `results/official_matcher_calib_20261226/targeted_4api_20261227/`，`MAX_REQUESTS=60`/provider、`MAX_TOTAL_TOKENS=250000` provider 间门槛，provider 串行；既有基线未改写）。两 provider 均 `verified_exit_code=0`，26+24=50 次全部 HTTP 200/`stop`、0 非 200/0 拦截；DeepSeek 26 次/61,390 tokens（prompt 30,849 / completion 30,541 / reasoning 29,706），DashScope 24 次/98,488 tokens（31,559 / 66,929 / 66,070），合计 159,878 tokens（按 10/30/50 元每百万约 1.60/4.80/7.99 元）；8/8 YAML 可解析且 `corresponding_numpy_api` 8/8 与官方参考一致，原始/解析完全一致 0/8；`batch.log` 记录 `BATCH_DONE overall_status=0 cumulative_tokens=159878`，未触发 25 万门槛。新增离线脚本 `scripts/analyze_targeted_matcher_resampling.py`（无网络调用）仅 3/8 复现基线全部主要结构类别、2/8 严格同集合（DeepSeek 3/4、2/4；DashScope 0/4、0/4），按预注册 ≥6/8 阈值倾向 H2（采样方差，n=2 探索性）；Unicode `…` 与 ASCII `...` 按字段名精确区分，即使合并变体仍不足 6/8。5 模型批次及本批累计 1,681,629 tokens，官方 matcher 累计 1,869,054 tokens。结果目录 31 个文件扫描无 key/Authorization，JSONL 50 行合法，既有基线 mtime 未变。
- **官方 `api_matcher.py` 定向重采样追加两次至 n=4（2026-12-27，经用户批准执行；rep2 49 次/145,393 tokens，rep3 50 次/157,071 tokens）**：用户明确指示“再跑两次，凑到 n=4”，按事前约 32 万 tokens（3.20/9.60/15.98 元）估算批准，在同一校准镜像/未修改官方脚本与 prompt 下串行追加 rep2、rep3（分别写入 `results/official_matcher_calib_20261226/targeted_4api_20261227_rep2/` 与 `..._rep3/`，`MAX_REQUESTS=60`/`MAX_TOTAL_TOKENS=250000`、`APIS=mean,diff,diag,reshape`、`PROVIDERS=deepseek,dashscope`；既有基线未改写）。实际：rep2 49 次请求全部 HTTP 200/`stop`、0 拦截、145,393 tokens（DeepSeek 26 次/61,799；DashScope 23 次/83,594），rep3 50 次请求全部 HTTP 200/`stop`、0 拦截、157,071 tokens（DeepSeek 27 次/67,310；DashScope 23 次/89,761）；两次合计 99 次请求、302,464 tokens、16/16 YAML 可解析且映射一致，各 provider `verified_exit_code=0`、`BATCH_DONE overall_status=0`。三次定向重采样合计 149 次请求、462,342 tokens（约 4.62/13.87/23.12 元）；5 模型批次及全部定向重采样累计 1,984,093 tokens（约 19.84/59.52/99.20 元），连同单 API/单模型官方 `api_matcher.py` 累计 2,171,518 tokens（约 21.72/65.15/108.58 元）。新增只读汇总脚本 `scripts/aggregate_targeted_matcher_n4.py`（无网络/LLM 调用）合并基线 + run1 + rep2 + rep3 为 n=4（8 组合共 32 个组合×观测；24 个重采样观测），输出到 `results/official_matcher_calib_20261226/targeted_4api_n4_analysis_20261227/`（`targeted_n4_summary.json`、`targeted_n4_per_combo.csv`、`targeted_n4_sample_categories.csv`、`targeted_n4_per_category.csv`、`targeted_n4_report.md`）。结果：逐次复现基线全部主要结构类别 3/8、4/8、3/8，严格同集合 2/8、3/8、3/8，三次独立判定均未达到 ≥6/8 阈值，标签均为 `H2_sampling_variance_or_more_repeats_needed`；24 个重采样观测中复现全部 10/24、严格同集合 8/24；三次重采样均严格同集合仅 `deepseek:mean`（1/8），三次均复现全部类别为 `deepseek:mean`、`deepseek:reshape`（2/8），三次均未复现全部基线类别为 `deepseek:diag`、`dashscope:diag`、`dashscope:reshape`（3/8）；三次重采样类别集合彼此相同仅 `deepseek:mean`、`dashscope:diag`，n=4 中 7/8 组合类别集合变化；省略号归一化后复现全部 11/24、严格同集合 9/24，H2 倾向不变。校验：rep2/rep3 各 31 个文件扫描无 key/Authorization，JSONL 26+23 与 27+23 行全部合法/HTTP 200/0 拦截；`py_compile scripts/aggregate_targeted_matcher_n4.py` 通过；既有基线/官方参考 mtime 未变。n=4 仍为 2 个国产模型 ×4 API 的探索性重复采样证据，不作显著性结论、不修改既有 80 输出主口径、不产生新 bug 结论。
- **已知差异正对照基准（2026-12-27，脱网、CPU、无 LLM API 调用）**：新增 `scripts/arraydiff_subset_hook/known_diff_semantics.py`（`ARRAYDIFF_KNOWN_DIFF_SEMANTICS=1` 内存 patch `DiagFlat`/`Delete`/`Trunc`）、`sitecustomize.py` 中的 `ARRAYDIFF_BENCH_TRACE_PATH` 候选结构追踪、`scripts/known_diff_probe.py`、`scripts/run_known_diff_positive_control.sh`、`scripts/analyze_known_diff_positive_control.py` 与 `notes/known-diff-positive-control.md`。仅比较官方 `baseline` 与人为构建的 `trigger_aware` 两臂（不沿用/虚构第三 arm），目标为 3 个已确认差异：`np.delete` 标量输入 #28824、`np.diagflat` 标量输入 #16477/#27783、`np.trunc` 整数输入+整数 `out` #26766（2.1 有意 API 变更）。确定性探针（每 handler 200 样本、seed 20261225）：baseline DiagFlat/Delete/Trunc 16/200、16/200、1/200；`trigger_aware` 均 200/200。6 轮 pilot 中 `trigger_aware` 仅 2 候选（无 `diagflat`），故统一提高到 12 轮（104 tests）；12 轮 pilot baseline 0 候选、`trigger_aware` 13 候选覆盖 3 类。完整矩阵 2 arm ×5 seeds（`20261225`–`20261229`）×12 轮共 10 次（`--network none`、`PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 600 -i 5 -m 8`）均退出码 0、104 tests、0 invalid、无 early-stop；每 arm 合计 520 tests。`statistics.csv` time 合计 baseline 1002.77 s、`trigger_aware` 884.64 s。baseline 候选事件 2.40 ± 1.52（合计 12），命中目标类 4/5 次，仅 `delete`/`diagflat`（各 4/5）；`trigger_aware` 12.20 ± 3.42（合计 61），命中 5/5 次，覆盖 `delete`/`diagflat`/`trunc` 三类（`trunc` 5/5/38 次 vs baseline 0/5/0 次；`diagflat` 5/5/9 次 vs 4/5/6 次；但 `delete` 3/5/14 次低于 baseline 4/5/6 次）；所有候选结构字段均匹配已知触发，未分类目标 API 事件与非目标事件 0。`trigger_aware` 3/5 次运行同时覆盖 3 类，baseline 0/5。该对照仅验证追踪/分类与阳性触发，不宣称新 bug、不计入 37 次主统计，**新确认 bug 数仍为 0**；结果在 gitignored 的 `results/known_diff_positive_control/`。
- **2026-12-27 FFT filter 生成后静态审计实现（无 LLM API 调用；后续已提交并推送）**：新增 `scripts/arraydiff_subset_hook/fft_static_audit.py` 与 `scripts/fft_static_audit_probe.py`，修改 `scripts/arraydiff_subset_hook/sitecustomize.py`、`scripts/fft_nonfinite_input_probe.py`。仅在 `ARRAYDIFF_ENABLE_FFT=1` 且 `ARRAYDIFF_FFT_NONFINITE_MODE=filter` 时内存包装 `DifferentPythonRunner.run`/`run_batch`，生成后执行前 AST 审计 14 个 FFT transform/shift API 的静态直接非有限输入；违规测试保留生成文件但不执行、不计 invalid（仍计入 `test_count`）、不产生候选，写 `<run_dir>/fft_static_audit.jsonl` 与 stderr。验证：62 项确定性探测通过（`results/fft_nonfinite_probe_post_audit.json`）；runner 集成探针通过（`results/fft_static_audit_probe.json`）；只读重审既有 b600 命中 `ga_kCzmZQ0c/5/ch_f2dcRDiY` a/b 共 4 处（`results/fft_static_audit_b600_recheck.json`）；固定种子 1 轮离线 pilot 16 tests、0 invalid、0 跳过、0 错误（`results/fft_static_audit_filter_pilot/`）。不识别运行时派生非有限值；代码与文档已提交并推送（`89c77f0`），不计入 37 次统计。
- **2026-12-27 带生成后审计的 filter b600 对照（脱网、CPU、0 LLM 调用）**：按 L3+ 统一比较器配置（`ARRAYDIFF_COMPARE_FIX=1`、`ARRAYDIFF_FFT_NONFINITE_MODE=filter`、`-b 600 -i 6 -m 16`、`--network none`）运行 1 次 b600，输出 `results/fft_static_audit_filter_b600/`（46MB，gitignored），日志 `results/fft_static_audit_filter_b600_run.log`。退出码 0；`ga_3vq7W5hZ`：`round=13,time=628.43,test_count=237,invalid_test_count=0`，0 候选、0 error/traceback；审计跳过 2 个测试并保留生成文件（`10/ch_dHD9otAP` 的 `ifft2(a130)`，`a130` 第 11 行含 `np.inf`；`11/ch_gjRgP9fn` 的 `irfft2(a156)`，`a156` 第 36 行 `np.full(..., np.inf)`），各写 1 条 `<round>/fft_static_audit.jsonl` 并打印 stderr；实际执行 235 个测试，470 个 `result.txt` 全为 1，执行测试中 222/235 含 FFT、覆盖 16/16 API（5580 次调用）。独立重审仅命中这 2 个测试的 a/b 共 4 处，无其他静态直接非有限 FFT 输入。结果记入 `notes/command-log.md`、`report/report.md` 8.5、`notes/fuzzer-mechanics.md` 6.16、`notes/fft-experiment-summary.md` 8.2、`SUMMARY.md`、`README.md`；文档更新已提交并推送（`2d82023`），不计入 37 次统计。
- 下一步：默认 216 API 池 b900 单次、b1800 ×6（1 原始 + 5 重复）与 b36000（10 小时单次）缩放已完成并同步主报告/README/SUMMARY/本交接文档（b900 单次 254 tests、0 候选、覆盖 196/214，仅探索性对照；b1800 6 次均值 622.33 ± 78.76 tests、速率 CV 17.5%、并集覆盖 203/214；b36000 相对 b1800 6 次均值速率 -14.7%，不解读为确定减速；repeat5 统计 679/磁盘 678 对差 1 为官方计数口径/待确认；repeat5/6 文档更新已提交并推送 `80eba5c`，b900 文档更新已提交并推送 `4e379a5`，2026-12-29 冻结检查与 b36000 速率修订已提交并推送 `45d354a`，当前工作区干净、无运行中容器）；后续若继续，优先明确是否做 10 小时重复、更多框架对或第二 API 类别，涉及 LLM/GPU/大规模下载仍先估算成本并等待用户批准；2026-12-27 已按用户指示发布 `numpy/numpy#33824` 回复（comment 8114234529，尚无维护者后续回应），等待维护者回复；5 模型 ×16 API 批量已完成 5 个模型（4 个完整模型 + Moonshot 两阶段补齐，80/80 YAML、映射 80/80 一致、34/80 YAML 完全一致；`zeros.yaml` 不可解析待确认，不宣称 bug），当前不再重复调用；2026-12-27 已完成定向重采样并追加两次重复至 n=4（`notes/matcher-targeted-experiment-design.md`：`deepseek-flash`/`qwen3.8-flash` × `mean/diff/diag/reshape`，三次重采样合计 149 次请求、462,342 tokens、24/24 YAML、映射 24/24 一致，离线逐次 3/8、4/8、3/8 复现基线全部主要结构类别、严格同集合 2/8、3/8、3/8，均倾向 H2 采样方差，n=4 中仅 `deepseek:mean` 三次严格同集合、7/8 组合类别集合变化），当前不再重复调用；后续若继续需另行批准增加重复、扩展到 glm/doubao 或论文原 5 模型/更广 API；单 API、单模型 16 API、5 模型批量及全部定向重采样用量见 `notes/llm-followup-feasibility-and-cost.md` 第 3–4 节；复试 PPT 已按用户要求暂缓（文件尚未创建）。截至 2026-12-27，已知差异正对照基准已提交（`ce8b928`），定向重采样 run1 文档已提交并推送（`c15cd64`），提交日志已提交并推送（`b443761`），n=4 追加重复结果已提交并推送（`4d96b66`、`b991547`）；`#25536` 归因、`#33824` 影响分析与两页 `SUMMARY.md` 更新已提交并推送（`57bed0b`）；2026-12-27 FFT 非有限输入过滤/标记改动（见上条）已提交并推送（`4bd5ae7`），filter b600 对照与文档已提交并推送（`cc123a1`）；filter 生成后静态审计改动已提交并推送（`89c77f0`）；带审计的 filter b600 对照文档更新已提交并推送（`2d82023`，最新提交以 `git log` 为准）。
- **LLM 8 条截断补跑已完成**（2026-12-26，经用户明确批准 8 次调用）：仅对原冻结试点中 8 条 `max_tokens=4096` 截断对以 `max_tokens=8192`、`timeout=600`、`temperature=1.0`、单并发补跑，写入独立目录 `results/llm_pilot_rerun_8_8192_20261226/`，原冻结目录未改写。8/8 HTTP 200、`finish_reason=stop`、schema 合法、映射正确，0 重试；实际总 51,028 tokens（prompt 29,287 / completion 21,741 / reasoning 20,604），按 10/30/50 元每百万约 0.51/1.53/2.55 元。关键限制：这是 `temperature=1.0` 下的新采样而非原截断轨迹续写，且 7/8 新采样 completion <4096（仅 `zhipu:zeros` 为 5,307），不能推断原轨迹只需略增预算或估计稳定截断率；8 条新输出 TP/FP/FN=9/5/1，替换后事后敏感性整体 P/R/F1 0.8065/0.8824/0.8427，不替换冻结 4096 主口径。详见报告 5.8.4 节、`notes/llm-pilot-protocol.md` 补跑记录、`notes/llm-followup-feasibility-and-cost.md` 2.4 节与 `notes/command-log.md`。

## 10. 参考链接

- 论文 DOI：<https://doi.org/10.1145/3808162>
- Artifact v2：<https://zenodo.org/records/19312972>
- Artifact v1：<https://zenodo.org/records/18706800>
