# ArrayDiff L3 复现与 FFT 扩展

本项目复现 FSE 2026 论文 *LLM-Assisted Input-Requirement-Aware Differential Testing of Array Programming Frameworks*（ArrayDiff，DOI：<https://doi.org/10.1145/3808162>）的官方 artifact，并在其基础上完成 L3 扩展：为论文未覆盖的 **NumPy FFT API 类别**新增 16 个 handler，在 NumPy 2.2.2 vs NumPy 1.26.4 框架对上进行差分测试、triage 和上游问题核验。

完整实验设计、结果、案例研究和复现命令见 [report/report.md](report/report.md)。

**复现边界**：本项目是 L3 部分复现 + L3+ FFT 扩展，不是论文全量复现。官方 artifact/baseline、差分测试与 triage 已复现；RQ1 LLM 需求迁移未完整复现（2026-12-25 仅完成 5 个国产模型 × 16 个 Octave API 的 80 对单提示词最小试点，不是官方多阶段 `api_matcher.py` 或论文原 5 模型），论文原 5 个框架对/5 个模型与 10 小时全量实验未复现（详见报告第 0 节复现矩阵与 4.8/5.8 节；另于 2026-12-28 在默认 216 API 池完成 6 次 b1800（1 原始 + 5 重复；622.33 ± 78.76 tests、51 条 raw candidates 去重为 4 类已知上游问题/API 变更与 1 条 `np.ldexp` NEP 50 类型提升设计差异，新确认 bug 0；repeat5 `statistics.csv` 计 679、磁盘存储 678 对结果，差 1 为官方计数口径/待确认）、1 次 b900 单次（254 tests、5 invalid 均两侧同错、0 raw candidates、覆盖 196/214）与 1 次 36000 秒/10 小时单次缩放运行（10,199 tests、85 条 raw candidates 去重为 5 类已知根因），非论文 5 框架对全量复现，也不计入 37 次主统计）；2026-12-26 另完成官方 `api_matcher.py` 的 `deepseek-flash` 单 API（`sin`）、单模型 16 API 标定及 5 模型 ×16 API 批量（5 个模型完整：4 个完整模型 `deepseek-flash`、`qwen3.8-flash`、`glm-5.3-flash`、`doubao-seed-2-2-turbo-261215` 共 330 次请求、1,080,121 tokens、64/64 YAML、映射 64/64 与官方 `deepseek-chat` 参考一致、YAML 完全一致 27/64；第 5 个 `kimi-k3` 经 21 秒节流重跑与充值后补齐 `eye/inv/max/sin/trace` 5 个 API，两阶段合并 80 次成功响应、206,432 tokens、16/16 YAML、映射 16/16 一致、YAML 完全一致 7/16；5 模型合计 80/80 YAML、映射 80/80 一致、YAML 完全一致 34/80、成功响应 1,286,553 tokens；2026-12-27 离线字段级分析：79/80 可解析，基础字段 79/79、需求名称 F1 0.879518、type 97.26%、描述精确 41.1%；`zeros.yaml` 仍不可解析待确认）；2026-12-27 另经批准完成 2 模型 ×4 API 定向重采样 n=4（`deepseek-flash`/`qwen3.8-flash` × `mean/diff/diag/reshape`；既有基线 + 3 次同流程重采样）：三次重采样分别 50/49/50 次请求、159,878/145,393/157,071 tokens，合计 149 次请求、462,342 tokens、24/24 YAML、映射 24/24 一致、0 拦截；离线字段级逐次仅 3/8、4/8、3/8 复现基线全部主要结构类别，严格同集合 2/8、3/8、3/8，n=4 中仅 `deepseek:mean` 三次重采样均严格同集合，按预注册规则倾向 H2（采样方差，n=4 探索性）；5 模型批次及全部定向重采样累计 1,984,093 tokens（其中定向重采样 462,342），连同单 API/单模型官方 `api_matcher.py` 累计 2,171,518 tokens；仍不是论文原 5 模型/Octave 10.1.0/多次采样复现。2026-12-25 另做 2 次 120 秒脱网 handler 子集接回验证，但官方 fuzzer 运行时不读取 requirement，仅验证 spec→精确 handler 筛选→离线生成→审计接线与 API/参数语法合规性；随后另做 3 arm × 2 seed 共 6 次 120 秒脱网“需求语义进入生成器”小实验，以预设有界规则在内存中 patch handler 采样，只验证规则生效与局部合规性，样本不足以推断检出效果；再以新增 `ARRAYDIFF_MAX_ROUNDS` 固定轮次完成 3 arm ×10 seed ×6 轮共 30 次脱网对照（1680 tests、0 候选；首批 5 种子 2026-12-25，追加 5 种子 2026-12-26），消除墙钟轮次漂移，但同种子各 arm 仍非严格配对，仍不足以推断检出效果。上述三项均不构成 LLM 需求提升检出效果的因果证据。结果口径按“测试数 → 候选差异 → 去重行为类别 → 有效/无效输入差异 → 确认 bug”逐级 triage：本项目**新确认 bug 数为 0**，`numpy/numpy#33824` 仍待上游确认（本地影响探测未观察到数值错误、越界写或内存破坏；截至 2026-12-30 复核为 open/Backlog、共 5 条评论，2026-12-27 维护者新增反馈要求不要复制 LLM 文本、用自己的话说明，尚无新的技术结论或维护者确认）；“有效差异”包含已知上游实现变更/环境差异：37 次主统计内 63 条 `np.inf` 候选，连同干净环境检查 2 条后 triage 记录共 65 条，经源码级核对归因为 NumPy 2.0 PR #25536 的 C→C++ pocketfft/gufunc 重构（1.26.4 旧 C 实现 vs 2.0.0+ C++ 实现；文档未保证 NaN/Inf 传播，无针对性上游 issue），标记为已知上游实现变更/环境差异（非 bug），不等于 bug。

## 一页速览

| 模块 | 状态 | 关键数字 | 解释边界 |
|---|---|---|---|
| 官方 artifact / baseline | 已复现 | 2,771,009 个文件校验；3 组官方示例；NumPy-27902 核验 | 基线可加载/可运行，不等于全量复现 |
| 差分测试主统计 | 已复现并扩展 | 37 次有效运行、9483 tests、69 候选（68 有效/1 无效）、新确认 bug 0 | 63 条 `np.inf` 已知上游实现变更/环境差异（PR #25536 C→C++ pocketfft）+ 5 条默认池已知问题/API 变更 + 1 条比较器误报；triage 记录共 65 条 `np.inf`（含干净环境 2 条） |
| 默认 216 API 池缩放验证（2026-12-28） | 已完成 6 次 b1800（1 原始 + 5 重复）+ 单次 10 小时 + b900 单次 + b600 ×3 | b1800 ×6：622.33 ± 78.76 tests、35.67 ± 4.63 rounds、50.17 ± 7.81 invalid、51 raw candidates（delete 24、diagflat 16、trunc/ceil 6、solve 4、ldexp 1）、并集覆盖 203/214（94.9%）；b900 单次 254 tests、14 rounds、5 invalid（均两侧同错）、0 raw candidates、覆盖 196/214（91.6%）、0.26494 tests/s；b36000 10,199 tests、599 rounds、1,871 invalid、85 raw candidates（5 类根因）、覆盖 203/214（94.9%） | 单一框架对、默认 216 API 池、无 FFT 扩展；b1800、b900 与 10 小时为独立缩放运行，不计入 37 次主统计；10 小时仍为单次运行，新确认 bug 0；repeat5 统计 679/磁盘 678 对（官方计数口径/待确认）；非论文原 5 框架对/5 模型 10 小时全量复现 |
| FFT 扩展与契约探测 | 已扩展 | 16 个 FFT handler；178 个 `out=` 用例 × 3 版本；`#33824` 已提交 | `#33824` 为 API 契约/形状校验问题（待上游确认）；本地 24 用例影响探测未见数值错误/越界写；不宣称新 bug |
| LLM 最小试点 | 可行性试点 | 5 个国产模型 ×16 Octave API =80 对；424,752 tokens；schema 72/80；合法输出映射 72/72；8 条截断在 8192 下补跑 8/8 合法（51,028 tokens，新采样） | 单提示词单次采样，非官方多阶段 `api_matcher.py` 或论文原 5 模型；补跑不替换 4096 主口径 |
| LLM 官方 `api_matcher.py` 标定 | 单 API + 单模型 + 5/5 模型批量 + 定向重采样 n=4 | `deepseek-flash` ×`sin` 3 次/4,719 tokens；×16 API 86 次/182,706 tokens；5 模型 ×16 API 批量 5 个模型完整（4 个完整模型 330 次/1,080,121 tokens、64/64 YAML、映射 64/64 一致、27/64 完全一致；`kimi-k3` 两阶段合并 80 次成功响应/206,432 tokens、16/16 YAML、映射 16/16 一致、7/16 完全一致），合计 410 次成功响应、80/80 YAML、映射 80/80 一致、34/80 完全一致、1,286,553 tokens；2026-12-27 离线字段级分析（可解析 79/80）：基础字段 79/79、optional_parameters 集合 57/79、需求名称 F1 0.879518、type 一致 97.26%、描述精确 41.1%；定向重采样 n=4（基线 + 3 次，合计 149 次请求/462,342 tokens、24/24 YAML、映射 24/24 一致、0 拦截）：逐次 3/8、4/8、3/8 复现基线全部主要结构类别（严格同集合 2/8、3/8、3/8），三次均严格同集合仅 `deepseek:mean`（倾向 H2）；5 模型批次及全部定向重采样累计 1,984,093 tokens（连同单 API/单模型 2,171,518 tokens） | 国产模型非论文原 5 模型；Octave 7.3.0 非 10.1.0；`temperature=1.0` 单次采样；首轮 502 根因待确认；`zeros.yaml` 不可解析待确认；Moonshot 补跑前后余额均 9.8709 元（可能账单延迟）；字段级描述仅统计字面精确一致率，不作语义判定；定向重采样仅 2 模型 ×4 API、n=4 探索性，不改变主口径 |
| 需求语义固定轮次实验 | 机制/合规性 | 30 次 ×56 tests=1680 tests；0 候选；12 个两侧同错 invalid | 零事件下限效应明显（运行率 95% 单侧上界约 9.50%），不能推断检出效果 |
| 上游状态 | 已提交、待上游确认 | `#33824` open/Backlog、5 条评论（含 2026-12-27 本项目回复及维护者要求不要复制 LLM 文本的新反馈）；第三方 PR #33826/#33827 均关闭未合并 | 分类为 API 契约/形状校验问题（待上游确认）；本地影响探测未见数值错误/越界；2026-12-27 已发布回复（comment 8114234529），尚无新的技术结论或维护者确认；未确认也未否认 bug |

```mermaid
flowchart LR
    subgraph S1[输入与生成]
        A[16 个 FFT API<br/>手写 handler + 冻结需求 spec] --> B[MOSA / RANDOM<br/>搜索式生成测试序列]
    end
    subgraph S2[差分执行]
        B --> C[同一测试在 Docker 双环境执行<br/>NumPy 2.2.2 vs 1.26.4]
        C --> D{比较器<br/>官方 allclose / 可选非有限值修复}
    end
    subgraph S3[Triage 与上游]
        D -->|一致| E[通过]
        D -->|不一致| F[候选差异]
        F --> G[已知上游问题 / 有意 API 变更]
        F --> H[比较器误报]
        F --> I[已知上游实现变更/环境差异<br/>PR #25536 C→C++ pocketfft]
        P[178 个 out= 契约用例<br/>14 个 API] --> Q[#33824 已提交<br/>API 契约/形状校验问题、待上游确认]
    end
```

```mermaid
flowchart TB
    A["37 次有效运行"] --> B["9,483 个测试"]
    B --> C["69 条候选差异"]
    C --> D["1 条无效：比较器误报"]
    C --> E["68 条有效"]
    E --> F["63 条 np.inf 已知上游实现变更/环境差异<br/>（37 次统计内，PR #25536）"]
    E --> G["5 条默认 216 API 池候选<br/>4 条已知上游 + 1 条有意 API 变更"]
    F -. "加干净环境检查 2 条（不计入 37 次）" .-> H["triage 记录合计 65 条同类 np.inf"]
    D --> X["最终新确认 bug：0"]
    G --> X
    H --> X
```

- 漏斗：69 条候选不能直接读作 69 个 bug；本统计内 63 条为同一类 `np.inf` 已知上游实现变更/环境差异（PR #25536 C→C++ pocketfft/gufunc，1.26.4 旧 C 实现 vs 2.0.0+ C++ 实现，非 bug），5 条为默认池已知问题/API 变更，1 条为比较器误报；`#33824` 来自固定契约探测，不在这 69 条内，分类为 API 契约/形状校验问题（待上游确认），本地影响探测未见数值错误/越界写。默认池 b1800 6 次另有 51 条 raw candidates，去重为 4 类已知上游问题/有意 API 变更与 1 条 `np.ldexp` NEP 50 类型提升设计差异（非缺陷）；默认池 b900 单次 0 条 raw candidates；默认池 10 小时单次运行另有 85 条 raw candidates，去重为 5 类已知上游问题/有意 API 变更（见 5.6.1 节）；以上均不计入 37 次主统计与新确认 bug 口径。

## 已完成内容

- 校验官方 Zenodo v2 artifact：2,771,009 个文件与清单匹配，54 个代码文件中 53 个与 Docker 镜像一致。
- 加载并运行官方预构建镜像 `arraydiff-numpy-222-1264:latest`，完成 3 组官方示例和典型差异 NumPy-27902 核验。
- 在全新容器、全新输出目录完成干净环境复现检查：2026-12-24 官方示例和 FFT b10 冒烟均通过，FFT 检查发现 2 条与既有记录同类的 `fft2(np.inf)` 候选差异（后经源码级核对为已知上游实现变更/环境差异，非 bug）；2026-12-26 以 `--network none` 复检官方示例、FFT b10 与固定轮次 3 轮 pilot 均通过（0 invalid、0 候选、无 error/traceback）。
- 新增 16 个 FFT handler（1D/2D/N-D 正逆变换、实数变换、shift、freq）及可选的非有限值比较器修复；2026-12-27 起 hook 支持 `ARRAYDIFF_FFT_NONFINITE_MODE=off|mark|filter`（默认 `mark`，标记静态含 `np.inf`/`np.nan` 的 FFT 输入；`filter` 可排除），并完成 1 次 filter b600 离线对照（12 轮、220 tests、0 invalid、0 候选、16/16 API；事后静态审计发现 1 个测试仍有 2 个非有限输入 FFT 调用，filter 仅在选变量时生效）。随后为 `filter` 加入生成后 AST 静态审计：执行前发现生成测试仍含静态非有限 FFT 输入则跳过执行并写入 `<run_dir>/fft_static_audit.jsonl`（保留生成文件，不计 invalid 仍计入 `test_count`）；新增 62 项确定性探测、runner 集成探针和 1 轮离线 pilot（16 tests、0 invalid、0 跳过）。2026-12-27 随后按相同 L3+ 统一比较器配置完成 1 次带审计的 filter b600 对照（13 轮、237 tests、0 invalid、0 候选、16/16 API；审计跳过 2 个违规测试、保留生成文件且不执行，独立重审仅这 2 个测试的 a/b 共 4 处违规），历史批次统计口径不变。
- 完成 1 次 b100、3 次独立 b600 主实验；三次 b600 均覆盖 16/16 个 FFT API。
- 完成 L3+ 增强实验：统一比较器 b600 ×5（含 repeat3）、b1800 FFT 和 LinAlg b600 对照；L3+ 新增 7 条候选全部复核为同类 `np.inf` 非有限值模式差异。
- 完成 3 次默认 216 API 池 b600 重复对照：测试数 288.00 ± 29.44、覆盖官方清单均值 201.0/214 个 API 名（93.9%，并集 203/214），候选差异 2/3/0 共 5 条（去重 3 类：`np.delete` #28824、`np.diagflat` #16477/#27783 为 1.26.4 已知上游问题；`np.trunc` 为 NumPy 2.1 有意 API 变更），无无效差异。
- 完成默认 216 API 池预算缩放验证（2026-12-27/28，无 FFT 扩展、单一框架对）：6 次 b1800（原始 `ga_Wi0ZKd1G` + repeat2 `ga_yuAT26EZ`、repeat3 `ga_9p2KQA3v`、repeat4 `ga_zz2MSh11`、repeat5 `ga_cJNpzrbr`、repeat6 `ga_5z7ShD1a`，2026-12-28 顺序追加 5 次，退出码均 0；结果 713/628/492/645/679/577 tests、墙钟 1809.25/1848.18/2168.30/1848.03/1851.43/1840.71 秒、轮次 41/36/28/37/39/33、invalid 54/56/36/54/55/46；repeat5 `statistics.csv` 计 679 tests，磁盘实际 678 对结果，差 1 为官方 `test_count += 2` 早于空染色体跳过所致、具体被丢弃染色体未追踪，待确认），6 次均值 622.33 ± 78.76 tests、1894.32 ± 135.12 秒、35.67 ± 4.63 rounds、50.17 ± 7.81 invalid、测试速率 0.33167 ± 0.05797 tests/s（CV 17.5%）；51 条 raw candidates（16/5/4/7/12/7）去重为 `np.delete` 24、`np.diagflat` 16、`np.trunc`/`np.ceil` 6、`np.linalg.solve` 4、`np.ldexp` 1，新确认 bug 0；6 次覆盖 202/203/202/202/203/203，并集 203/214（94.9%）。2026-12-28 22:31:52–22:48:00 另完成 1 次默认池 b900 单次（`ga_Qif3lo6w`，`round=14, time=958.70, test_count=254, invalid_test_count=5`，5 invalid 均两侧同错：4 `Singular matrix` + 1 `Series ...`，0 raw candidates，40.0 MiB/3,059 文件，覆盖 196/214（91.6%），0.26494 tests/s；日志 `results/default_api_b900_run.log`/`results/default_api_b900_run_status.log`；单次探索性对照，不计入 37 次或 b1800 6 次统计）；另完成 1 次 b36000/10 小时单次（`ga_D20FRsiD`，10,199 tests、599 rounds、1,871 invalid、85 条 raw candidates，4,460.2 MiB/126,857 文件，退出码 0）；结果对 `(1,1)/(0,0)/(1,0)/(0,1)=8283/1871/44/1`，invalid 中 1,705 两侧同错、166 异错（38 种错误对），均不计候选；85 条 raw candidates 去重 5 类已知根因（`np.diagflat` 25、`np.delete` 16、`np.trunc` 12、`np.ceil` 2、`np.linalg.solve` 30），覆盖 203/214（94.9%）。b1800 6 次 invalid 合计 301（292 两侧同错 + 9 异错）。缩放：b36000 相对原始 b1800 耗时 19.915×、测试数 14.304×、速率 -28.2%，相对 6 次 b1800 均值耗时 19.021×、测试数 16.388×、轮次 16.794×、速率 -14.7%，相对 b600 均值速率 -39.4%；但 b1800 自身方差较大（速率范围 0.22691–0.39409 tests/s，CV 17.5%），b36000 速率位于其范围内，不宜解读为确定的长预算减速；`np.ldexp` 为 NumPy 2.0 NEP 50 类型提升设计差异（1.26.4 `float16` vs 2.2.2/宿主 2.5.1 `float64`），非缺陷。以上均不计入 37 次主统计，不是论文原 5 框架对/5 模型 10 小时全量复现。
- 完成 3 组各 3 次共 9 次 600 秒无种子离线机制消融（`--network none`）：`RANDOM` 测试数 299.33 ± 39.26、15 条同类 `np.inf` 候选；`no_semantic` 测试数 299.33 ± 39.26、invalid tests 43.33 ± 4.73/次（合计 130 个，均两侧同错）、2 条同类候选；`no_custom_fitness` 测试数 231.33 ± 83.86、4 条同类候选；9 次均覆盖 16/16 API。另加入可选固定种子支持并完成 5 种子（`20261225`–`20261229`）×3 组共 15 次 600 秒离线消融（含 seed25 试点，不重复计入）：`RANDOM` 测试数 298.20 ± 35.25、20 条同类候选；`no_semantic` 测试数 274.40 ± 34.84、invalid tests 40.80 ± 7.09/次（合计 204 个，均两侧同错）、3 条同类候选；`no_custom_fitness` 测试数 271.00 ± 51.00、11 条同类候选；15 次均覆盖 16/16 API，34 条候选均为同类 `np.inf` 环境差异并在隔离 NumPy 2.5.5 下与 2.2.2 一致。37 次有效实验合计 23792.05 秒、9483 tests、69 条候选（68 有效 / 1 无效），前序 fuzzer 实验 LLM 调用与 token 成本为 0。
- 完成 **LLM 需求迁移最小试点**（2026-12-25，非官方多阶段 RQ1 复现）：5 个国产 OpenAI 兼容模型（`deepseek-flash`、`qwen3.8-flash`、`glm-5.3-flash`、`doubao-seed-2-2-turbo-261215`、`kimi-k3`）×16 个 Octave API ×1 次采样 = 80 对；80/80 HTTP 成功，schema 合法 72/80、映射正确 72/80（schema 合法中 72/72），需求 P/R/F1 为 0.8824/0.8824/0.8824、0.8333/0.8824/0.8571、0.8824/0.8824/0.8824、0.9286/0.7647/0.8387、0.6154/0.4706/0.5333；8/80 因 reasoning 耗尽 `max_tokens=4096` 截断，66/66 条 TP 描述人工抽查语义一致，13 个 FP 均为参考标签边界族；成功响应共 424,752 tokens（prompt 295,182 / completion 129,570），按 10/30/50 元每百万混合单价约 4.25/12.74/21.24 元，以平台账单为准。2026-12-26 经批准对 8 条截断在独立目录以 `max_tokens=8192` 补跑 8 次（不替换主口径）：8/8 HTTP 200、`stop`、schema 合法、映射正确，0 重试，51,028 tokens；因 `temperature=1.0` 下为新采样且 7/8 completion 小于 4096，不能当作原截断轨迹续写或预算因果结论，详见报告 5.8.4 节与 [notes/llm-pilot-protocol.md](notes/llm-pilot-protocol.md)。该试点本身不产生 bug 结论，不改变“新确认 bug 数为 0”的口径。
- 完成 **官方 `api_matcher.py` 单 API、单模型与 5 模型 ×16 API 批量标定**（2026-12-26；4 个完整模型 + Moonshot 部分，非论文原 5 模型全量）：基于原官方镜像安装 Debian Octave 7.3.0 构建本地校准镜像（非官方 `llm.Dockerfile` 的 Octave 10.1.0，不改原镜像），先以本地 stub 做 `sin` 离线 dry-run（3 次本地请求、0 外部 LLM 调用，输出与官方参考一致），随后经批准使用仅回环转发代理（记录元数据与 usage，不记录 key/Authorization；支持请求上限、`--min-interval` 节流与错误体脱敏）运行未修改官方 `/run/api_matcher.py`：`deepseek-flash` × `sin` 3/3 HTTP 200、0 重试、4,719 tokens、输出与官方参考一致；`deepseek-flash` ×16 API 单模型 86 次调用、86/86 HTTP 200/`stop`、0 重试、182,706 tokens、16/16 映射一致、6/16 YAML 完全一致。同日获批 5 模型 ×16 API 批量中，`deepseek-flash`（87 次/219,367 tokens）、`qwen3.8-flash`（81 次/305,118 tokens）、`glm-5.3-flash`（83 次/416,110 tokens）、`doubao-seed-2-2-turbo-261215`（79 次/139,526 tokens）4 个模型完整成功：共 330/330 HTTP 200/`stop`、64/64 YAML、映射 64/64 与官方参考一致、YAML 完全一致 27/64、1,080,121 tokens。`kimi-k3` 因组织 RPM 3 次/分钟限制先完成 11/16（21 秒节流重跑 61 次 HTTP 200/163,750 tokens），随后用户充值并批准继续后补齐 `eye/inv/max/sin/trace` 5 个 API（19 次 HTTP 200 + 1 次 502 重试、42,682 tokens）；两阶段合并 80 次 HTTP 200、206,432 tokens、16/16 YAML、映射 16/16 一致、7/16 YAML 完全一致，`zeros.yaml` 不可解析待确认（不宣称 bug）。5 模型合计 410 次成功响应、1,286,553 tokens、80/80 YAML、映射 80/80 一致、34/80 YAML 完全一致。首轮 5 模型批次遇 502 故障（DashScope 部分、其余 3 家 0 YAML，根因待确认，失败记录保留）后重试；全部批次累计消耗 1,521,751 tokens（含失败/重试与预检；按 10/30/50 元每百万约 15.22/45.65/76.09 元，以平台账单为准；连同单 API/单模型共 1,709,176 tokens）。产物在 `results/official_matcher_calib_20261226/`（gitignored），详见 [notes/llm-followup-feasibility-and-cost.md](notes/llm-followup-feasibility-and-cost.md) 与报告 5.8.5–5.8.6 节。
- 完成 **官方 `api_matcher.py` 输出字段级离线分析**（2026-12-27，无 LLM API 调用）：使用 `scripts/analyze_official_matcher_fields.py` 只读对比 80 个已有 YAML 与官方 `deepseek-chat/exp_1` 参考，输出位于 `results/official_matcher_calib_20261226/field_level_analysis_20261227/`（gitignored）。原始完全一致 34/80；原始 `corresponding_numpy_api` 80/80 一致；PyYAML 可解析 79/80（`moonshot:zeros` 仍报 `ScannerError`，待确认）；解析后完全一致 34/79（可解析口径 43.04%，全部文件口径 42.5%）。可解析文件中 `name`/`html_filename`/`parameters`/`corresponding_numpy_api` 均 79/79（100%）；`optional_parameters` presence 76/79、集合 57/79、顺序 55/79；顶层键 72/79；需求 presence 73/79、列表完全一致 39/79、名称集合 66/79、名称顺序 62/79；需求名称 micro P/R/F1 0.890244/0.869048/0.879518，匹配需求 type 71/73（97.26%），description 精确一致 30/73（41.1%），词面相似度均值 0.81013（非语义判定）。`sum`/`sort` 原始 0/5 但需求名称/类型 10/10，说明 34/80 原始完全一致会低估结构一致性；详见报告 5.8.6 节。
- 完成 **官方 `api_matcher.py` 字段级差异定向重采样 n=4**（2026-12-27，经用户批准；run1 50 次/159,878 tokens、rep2 49 次/145,393 tokens、rep3 50 次/157,071 tokens）：在同一校准镜像与未修改官方 `/run/api_matcher.py` 下，对 `deepseek-flash`/`qwen3.8-flash` × `mean/diff/diag/reshape` 8 个组合先做一次重采样（`results/official_matcher_calib_20261226/targeted_4api_20261227/`），后经批准追加两次重复（`..._rep2/`、`..._rep3/`）；每 provider `MAX_REQUESTS=60`、provider 间 `MAX_TOTAL_TOKENS=250000`，既有基线未改写。三次重采样均两 provider `verified_exit_code=0`，合计 149 次请求全部 HTTP 200/`stop`、0 非 200、0 拦截，24/24 YAML 可解析且 `corresponding_numpy_api` 与官方参考一致，合计 462,342 tokens（按 10/30/50 元每百万约 4.62/13.87/23.12 元），5 模型批次及全部定向重采样累计 1,984,093 tokens，官方 matcher 累计 2,171,518 tokens。离线分析使用 `scripts/analyze_targeted_matcher_resampling.py` 与新增 `scripts/aggregate_targeted_matcher_n4.py`（均无网络/LLM 调用）：三次逐次复现基线全部主要结构类别为 3/8、4/8、3/8，严格同集合 2/8、3/8、3/8，按预注册 ≥6/8 阈值均倾向 H2（采样方差，n=4 探索性）；n=4 汇总中三次均严格同集合仅 `deepseek:mean`（1/8），三次均复现全部基线类别为 `deepseek:mean`/`deepseek:reshape`（2/8），24 个重采样观测复现全部 10/24、严格同集合 8/24；省略号归一化后为 11/24、9/24，H2 不变。详见设计笔记、报告 5.8.7 节、`targeted_4api_n4_analysis_20261227/` 与各批 `field_level_analysis/`。
- 完成 **LLM 试点 handler 子集接回验证**（2026-12-25，脱网、无 LLM API 调用）：由冻结 raw 记录生成参考 spec 与 LLM 共识 spec，扩展 `sitecustomize.py` 支持 `ARRAYDIFF_LLM_SPEC_PATH` 精确匹配 handler 类（保留 13 个创建 handler，目标 13 个操作 handler，精确匹配不误伤 `Sinh`/`Sind` 等），两 spec 各运行 1 次 120 秒 MOSA（固定种子 `20261225`、`PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 120 -i 5 -m 8`）。两次均退出码 0、32 tests、0 invalid、0 候选、14/16 目标 API 覆盖（`np.convolve`/`np.linalg.inv` 未调用）、111 次目标 API 调用、0 次意外 NumPy 调用；可观测参数审计 present/absent 为参考 58/22、共识 64/16，语法违规 0。两 spec 映射 16/16 相同、handler 池相同，同种子 31/32 测试文件字节一致，唯一不同仅交换两个独立赋值语句顺序；官方 fuzzer 不读取 requirement，因此只验证接线/合规性，不能证明需求语义提升检出，也不计入 37 次统计。
- 完成 **需求语义进入生成器小实验**（2026-12-25，脱网、无 LLM API 调用）：新增 `ARRAYDIFF_REQUIREMENT_SEMANTICS=1` 运行时内存 patch，在不修改官方 artifact/Docker 的前提下按冻结 spec 将已映射 `dynamic_range`/`static_range` 需求约束 `Sum/Mean/All/Max` 的 `axis`、`Sort` 的 `axis`、`Convolve` 的 `mode`、`Diff` 的 `n`/`axis`、共识 `Diag` 的 `k`（创建 handler 的 `dtype` 已始终显式，仅登记）；3 种模式各 200 个固定样本的确定性探针确认已映射参数显式率 100% 且排除 `None`/负轴。3 arm ×2 seed 共 6 次 120 秒 MOSA（`baseline`、`reference_aware`、`consensus_aware`，种子 `20261225`/`20261226`）均退出码 0、0 invalid、0 候选、0 意外 NumPy 调用，合计 232 tests；已观测 mapped requirement 的 AST 合规率 100%、违规 0，但 aware arm 覆盖 10–14/16 与 baseline 15–16/16 的差异受随机路径、墙钟截断和未调用 `np.convolve` 影响，非严格配对且仅 2 个种子，不能推断需求语义改善检出，不计入 37 次统计。
- 完成 **需求语义固定轮次 ×10 种子对照**（2026-12-25/26，脱网、无 LLM API 调用）：新增可选 `ARRAYDIFF_MAX_ROUNDS` 固定轮次 hook（`-b` 保留为安全时间上限，提前触发时 warning），pilot 验证 3 轮/32 tests/0 invalid 后，完成 3 arm ×10 seed ×6 轮共 30 次 MOSA（首批种子 `20261225`–`20261229`，2026-12-26 追加 `20261230`–`20270103`，`-b 600 -i 5 -m 8`）；全部无 early-stop，每次 56 tests，合计 1680 tests、12 invalid（均为两侧同错 `Singular matrix`）、0 候选、0 意外 NumPy 调用（官方 `Empty` 的 `np.empty` 已补入审计 allowlist 并重审）。`statistics.csv` time 均值：baseline `168.48 ± 48.60` 秒、reference_aware `148.44 ± 25.68` 秒、consensus_aware `159.38 ± 48.16` 秒；覆盖 15.70 ± 0.48 / 15.20 ± 1.32 / 15.40 ± 0.97（满分 16），目标调用 321.30 ± 59.69 / 256.00 ± 42.00 / 278.10 ± 39.28；固定轮次消除墙钟轮次漂移，但同种子仍非严格 CRN，10 种子仍不足以推断检出效果，不产生 bug 结论，不计入 37 次统计。
- 完成 **已知差异正对照基准**（2026-12-27，脱网、无 LLM API 调用）：以 3 个已确认的 NumPy 2.2.2 vs 1.26.4 差异为已知目标（`np.delete`/`np.diagflat` 标量输入 #28824、#16477/#27783；`np.trunc` 整数输入+整数 `out` 属 2.1 有意 API 变更 #26766），在相同 API 子集与 12 轮固定轮次下对照官方 `baseline` 与内存 patch 构建的 `trigger_aware`（不虚构第三 arm，不宣称新 bug）。确定性探针（每 handler 200 样本）中 baseline 的 DiagFlat/Delete/Trunc 触发率分别为 16/200、16/200、1/200，`trigger_aware` 均 200/200。完整 2 arm ×5 seed（`20261225`–`20261229`）共 10 次离线运行均完成 12 轮/104 tests/0 invalid：baseline 候选事件 2.40 ± 1.52（合计 12，目标类命中 4/5 次，仅 `delete`/`diagflat`），`trigger_aware` 12.20 ± 3.42（合计 61，命中 5/5 次，覆盖 `delete`/`diagflat`/`trunc` 三类；其中 `trunc` 5/5 vs baseline 0/5、`diagflat` 5/5 vs 4/5，但 `delete` 3/5 低于 baseline 4/5）；全部候选结构上匹配已知触发，未分类 0，详见报告 5.9 节与 [notes/known-diff-positive-control.md](notes/known-diff-positive-control.md)。
- 用 178 个固定用例在 NumPy 2.2.2、2.5.5、2.6.0rc1 上探测 `out=` 契约。
- 完成 **T11 定向 11-API 离线 CPU 探索**（2026-12-29/30，单一框架对）：新增可选 targeted hook（`bincount`、`corrcoef`、`divide`、`histogram`、`linalg.eig`、`linalg.svd`、`row_stack`、`sinc`、`split`、`swapaxes`、`tensordot`），修复 `T11SinC out` 与 `T11BinCount` 变异后置校验；b480/r4 修复后 5 种子 320 tests、0 候选、`(1,1)/(0,0)=317/3`；b1800 5 种子 1,984 tests、143 invalid 全部两侧同错（120 `histogram` + 13 `eig` 非有限 + 9 `svd` 不收敛 + 1 条 `bincount` 负输入两侧同报 `'list' argument must have no negative elements`，双方 `(0,0)` 同错非缺陷）、8 条 raw candidates、0 单侧错误；8 条 raw candidates（5 条 `linalg.svd` 含 2 条链路 + 3 条 `linalg.eig` 含 2 条链路）经 2.2.2/1.26.4 最小复现与 2.5.1/2.6.0 复核，6 条为 SVD/eig 退化或重复奇异值基选择非唯一/特征值顺序差异，2 条为 `eig` 特征值顺序/重复零近零舍入差异（排序后差 0.0/1.776e-15、残差 ≤ 1.55e-15，非缺陷，2.6.0 仍为等价结果），0 新确认 bug，不计入既有 37 次主统计。
- 形成 13 条 triage 记录（含 2026-12-30 T11 线性代数 6 条 SVD/eig 退化基候选与 2 条 eig 顺序差异候选两条非缺陷记录），并向 NumPy 上游提交 [numpy/numpy#33824](https://github.com/numpy/numpy/issues/33824)（当前 open/Backlog；截至 2026-12-30 共 5 条评论：维护者 `ngoldbaum` 2026-12-24 评论质疑文本疑似 AI 生成且缺少真实影响分析，2026-12-25 第三方用户同意维护者上述批评（非维护者确认），2026-12-27T06:51:24Z 本项目已发布回复 [comment 8114234529](https://github.com/numpy/numpy/issues/33824#issuecomment-8114234529)，2026-12-27T13:01:49Z 维护者 `ngoldbaum` 新增反馈 “Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户 `yassinox-uz` 回复同意该反馈（comment 8125763432，非技术确认）；尚无新的技术结论或维护者确认，未确认 bug；关联 PR #33826、#33827 均被关闭未合并）。2026-12-27 本地 24 用例影响探测（`scripts/fft_out_wrong_shape_impact_probe.py`，结果 `results/fft_out_contract/wrong_shape_impact_{222,251,255,260rc1}.json`）未观察到数值错误、越界写或内存破坏，分类更新为 API 契约/形状校验问题（待上游确认），不再表述为“疑似真实 bug”。2026-12-28 新增默认池 `np.linalg.solve` 30 条 API 变更记录（10 小时；NumPy 2.0 PR #25914，非 bug）与 `np.ldexp` 类型提升差异记录（b1800 repeat4；NEP 50 设计差异，非缺陷），并补充 `np.delete`、`np.diagflat`、`np.trunc`/`np.ceil`、`np.linalg.solve` 的 b1800 ×6 与 10 小时证据；b900 单次 0 候选，未新增 triage 条目。

## 环境与版本

| 项目 | 值 |
|---|---|
| 官方镜像 | `arraydiff-numpy-222-1264:latest` |
| 框架 A | NumPy 2.2.2，Python 3.10.16 |
| 框架 B | NumPy 1.26.4，Python 3.10.18 |
| 镜像主进程环境 | `/opt/conda/bin/python`，Python 3.12.8，NumPy 2.2.6 |
| 宿主复核环境 | Python 3.12（仅用于契约探测与 NumPy 2.5.5/2.6.0rc1 隔离安装） |
| 运行方式 | Docker Desktop + Git Bash（Windows 11） |

官方 artifact 位于本地 `artifact/`，实验输出位于 `results/`；两者均被 `.gitignore` 忽略，不进入 git。首次运行前需按 [report/report.md](report/report.md) 第 2、10.2 节加载官方镜像并准备目录。

## 仓库结构

| 路径 | 内容 |
|---|---|
| [SUMMARY.md](SUMMARY.md) | 两页总结（正结果与负结果分开；含 37 次统计漏斗、`#25536` 归因、`#33824` 影响分析、正对照去重类别与首次命中时机） |
| [report/report.md](report/report.md) | L3 复现与扩展报告（摘要、基线、FFT 扩展、结果、triage、讨论、附录） |
| [scripts/arraydiff_subset_hook/](scripts/arraydiff_subset_hook/) | FFT handler（`fft_handlers.py`）、可选比较器修复、固定种子/固定轮次支持（`sitecustomize.py`）、需求语义内存 patch（`requirement_semantics.py`）、已知差异 trigger-aware patch（`known_diff_semantics.py`）与候选事件追踪 |
| [scripts/run_l3plus_experiments.sh](scripts/run_l3plus_experiments.sh) | L3+ 增强实验批次脚本（4×b600 FFT、b1800 FFT、LinAlg b600 对照） |
| [scripts/run_ablation_experiments.sh](scripts/run_ablation_experiments.sh) | 600 秒离线机制消融脚本（`RANDOM`、`no_semantic`、`no_custom_fitness`，均 `--network none`；支持可选 `ARRAYDIFF_SEED`） |
| [scripts/fft_out_contract_probe.py](scripts/fft_out_contract_probe.py) | 178 个固定用例的 FFT `out=` 契约探测 |
| [scripts/fft_out_wrong_shape_impact_probe.py](scripts/fft_out_wrong_shape_impact_probe.py) | 24 用例 FFT 错误形状 `out` 数值影响探测（2026-12-27） |
| [scripts/fft_nonfinite_input_probe.py](scripts/fft_nonfinite_input_probe.py) | FFT 非有限输入 `off`/`mark`/`filter` 策略及生成后静态审计 62 项确定性探测（2026-12-27） |
| [scripts/fft_static_audit_probe.py](scripts/fft_static_audit_probe.py) | `filter` 生成后静态审计 runner 集成探针（生成文件保留、跳过执行、JSONL 日志，2026-12-27） |
| [scripts/fft_param_diff_probe.py](scripts/fft_param_diff_probe.py) | FFT 参数差异探测 |
| [scripts/llm_pilot_migrate.py](scripts/llm_pilot_migrate.py) | LLM 需求迁移最小试点（单提示词、结构化 JSON、支持 `--pairs` 精确重跑、dry-run/汇总；key 仅从环境变量读取） |
| [scripts/llm_pilot_to_fuzzer.py](scripts/llm_pilot_to_fuzzer.py) | 冻结试点输出 → handler 选择 spec（参考/共识）、离线 AST 审计（allowlist 含官方 `Empty` 的 `np.empty`）与对比汇总 |
| [scripts/requirement_semantics_probe.py](scripts/requirement_semantics_probe.py) | 需求语义确定性 handler 采样探针（200 固定样本） |
| [scripts/run_requirement_semantics_fixed_rounds.sh](scripts/run_requirement_semantics_fixed_rounds.sh) | 固定轮次 ×3 arm 脱网批次脚本（可选环境变量覆盖、可复用已有种子并追加新种子、逐运行审计与聚合） |
| [scripts/analyze_requirement_semantics.py](scripts/analyze_requirement_semantics.py) | 聚合需求语义审计 JSON（含 arm 均值/样本标准差汇总） |
| [scripts/known_diff_probe.py](scripts/known_diff_probe.py) | 已知差异 handler 确定性采样探针（每 handler 200 样本） |
| [scripts/run_known_diff_positive_control.sh](scripts/run_known_diff_positive_control.sh) | 已知差异正对照离线批次（`baseline` vs `trigger_aware`，5 种子 ×12 轮、探针与自动汇总） |
| [scripts/analyze_known_diff_positive_control.py](scripts/analyze_known_diff_positive_control.py) | 按结构字段分类已知触发并汇总两臂指标（无网络调用） |
| [notes/requirement-semantics-experiment.md](notes/requirement-semantics-experiment.md) | 需求语义进入生成器小实验：规则、探针、运行、审计与边界 |
| [notes/known-diff-positive-control.md](notes/known-diff-positive-control.md) | 已知差异正对照基准：两臂定义、探针、pilot、5 种子结果与限制 |
| [notes/llm-pilot-protocol.md](notes/llm-pilot-protocol.md) | LLM 最小试点冻结协议、参考标签与费用估算 |
| [notes/llm-pilot-fuzzer-validation.md](notes/llm-pilot-fuzzer-validation.md) | LLM 试点 handler 子集接回验证：实现、命令、结果、可观测参数审计与边界 |
| [notes/llm-followup-feasibility-and-cost.md](notes/llm-followup-feasibility-and-cost.md) | LLM 后续动作可行性、成本估算与 8 条截断补跑结果（含官方 `api_matcher.py` 单 API 离线前置标定、真实单 API、单模型 16 API 与 5 模型 ×16 API 批量 5 个模型完整结果、Moonshot 两阶段合并、定向重采样 n=4 与累计调用量/费用估算） |
| [scripts/octave_calib.Dockerfile](scripts/octave_calib.Dockerfile) | 基于官方镜像安装 Debian Octave 7.3.0 的本地校准镜像定义（非官方 Octave 10.1.0） |
| [scripts/octave_matcher_stub.py](scripts/octave_matcher_stub.py) | 本地离线 OpenAI 兼容 stub，仅用于验证官方 `api_matcher.py` 的 `sin` 三阶段执行链路，不发外部请求 |
| [scripts/openai_usage_proxy.py](scripts/openai_usage_proxy.py) | 仅回环 OpenAI 兼容转发代理，带请求上限、`--min-interval` 节流、错误响应体脱敏与 usage 记录，不记录 key/Authorization（单 API、单模型与 5 模型批量标定） |
| [scripts/run_official_matcher_5models.sh](scripts/run_official_matcher_5models.sh) | 官方 `api_matcher.py` 5 模型 ×16 API 批量脚本（校准镜像、代理上限/token 预算门槛、逐 provider 结果校验 `verified_exit_code`） |
| [scripts/analyze_official_matcher_fields.py](scripts/analyze_official_matcher_fields.py) | 5 模型 ×16 API 官方 matcher 输出字段级离线分析（对比官方参考 YAML，生成 JSON/CSV/Markdown，无网络调用） |
| [scripts/analyze_targeted_matcher_resampling.py](scripts/analyze_targeted_matcher_resampling.py) | 定向重采样单批 2 模型 ×4 API 字段级离线分析（与官方参考和既有基线对比，执行 H1/H2 预注册判定，无网络调用） |
| [scripts/aggregate_targeted_matcher_n4.py](scripts/aggregate_targeted_matcher_n4.py) | 合并基线 + 三次定向重采样为 n=4 的逐组合稳定性、类别频次与省略号归一化敏感性离线汇总（无网络调用） |
| [notes/matcher-targeted-experiment-design.md](notes/matcher-targeted-experiment-design.md) | 官方 matcher 字段级差异定向重采样实验设计与执行结果：2 模型 ×4 API、预算门槛、run1 与追加两次重复至 n=4 的执行/验证汇总及 H2 倾向 |
| [scripts/arraydiff_compare_probe.py](scripts/arraydiff_compare_probe.py) | 比较器修复验证脚本 |
| [triage/](triage/) | 13 条差异 triage 记录、状态规则与模板 |
| [notes/](notes/) | 交接笔记、命令日志、实验汇总、fuzzer 机制与 issue 草稿 |
| `results/` | 本地实验日志、探测结果和 `reports/`（被 git 忽略） |
| `artifact/` | 本地官方 artifact（被 git 忽略） |

## 关键结果

| 运行 | 预算(s) | 测试数 | 含 FFT 测试数 | API 覆盖 | 候选差异 | 有效差异 | 无效差异 |
|---|---:|---:|---:|---:|---:|---:|---:|
| b100 (`ga_EUlA3o5t`) | 100 | 33 | 27 | 12/16 | 0 | 0 | 0 |
| b600 (`ga_Csvz9Isu`) | 600 | 152 | 146 | 16/16 | 0 | 0 | 0 |
| b600 repeat2 (`ga_C2a61p9L`) | 600 | 169 | 152 | 16/16 | 1 | 0 | 1 |
| b600 repeat3 (`ga_u7dVPgSK`) | 600 | 203 | 183 | 16/16 | 1 | 1\* | 0 |

\* repeat3 的有效差异为 `np.inf` 输入下跨版本 NaN 模式差异（已知上游实现变更/环境差异，PR #25536，非 bug），不等于已确认 bug。

- 三次 b600 的测试数均值 ± 样本标准差为 174.67 ± 25.97，轮次为 9.33 ± 1.53，API 覆盖均为 16/16。
- repeat2 的候选差异是官方 `np.allclose` 对复数 `inf + finite*j` 的比较器误报（无效差异），不是 FFT 功能缺陷。
- 178 个 `out=` 契约用例在 NumPy 2.2.2、2.5.5、2.6.0rc1 上的机械 flagged 用例数分别为 60、36、36；相关结论见报告第 6.4 节和 [triage/](triage/)。

### L3+ 增强实验（2026-12-24）

| 运行 | 运行 ID | 预算(s) | 墙钟(s) | 轮次 | 测试数 | 含 FFT 测试数 | API 覆盖 | 候选 / 有效 / 无效 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| b600 r2 | `ga_16HhhKrg` | 600 | 607.90 | 10 | 186 | 175 (94.1%) | 16/16 | 1 / 1\* / 0 |
| b600 r3 | `ga_z2p7J1F1` | 600 | 600.24 | 9 | 169 | 161 (95.3%) | 16/16 | 1 / 1\* / 0 |
| b600 r4 | `ga_lYyWcn8j` | 600 | 654.26 | 10 | 186 | 175 (94.1%) | 16/16 | 1 / 1\* / 0 |
| b600 r5 | `ga_WtF1Wm0Y` | 600 | 619.58 | 9 | 169 | 152 (89.9%) | 16/16 | 1 / 1\* / 0 |
| b1800 FFT | `ga_11rVp35e` | 1800 | 1812.26 | 26 | 458 | 444 (96.9%) | 16/16 | 3 / 3\* / 0 |
| LinAlg b600 对照 | `ga_iW406Z7s` | 600 | 656.10 | 10 | 186 | — | 8 个 `np.linalg` API | 0 / 0 / 0 |

- 统一比较器 b600 ×5（含上述 r2–r5 与 repeat3）：均覆盖 16/16 API，测试数 182.60 ± 14.22、轮次 9.80 ± 0.84、墙钟耗时 624.61 ± 22.63 秒；候选/有效/无效为 5/5/0，5 条均为已知上游实现变更/环境差异（`np.inf` 输入下跨版本 NaN/Inf 模式差异，PR #25536，非 bug），不是比较器误报。
- b1800 的 3 条候选（`ch_5dt2pNrB`、`ch_UEMcYY26`、`ch_VcZkoE8x`）与 b600 的 4 条新候选均经 Docker 内 2.2.2/1.26.4 重跑及隔离 NumPy 2.5.5 复核：输出 shape/dtype 相同、有限值一致，差异集中在 NaN/Inf 掩码；2.5.5 均与 2.2.2 一致。7 条均补入 [triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md](triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md)，2026-12-27 源码级核对后归类为“已确认（已知上游实现变更/环境差异，非 bug）”。
- LinAlg b600 对照的 4 个 invalid tests 两版本均报 `Singular matrix`，不是跨版本差异；该运行无候选差异。

### 默认 216 API 池 b600 重复对照（2026-12-25）

| 运行 | 运行 ID | 预算(s) | 墙钟(s) | 轮次 | 测试数 | 官方 API 清单覆盖 | 候选 / 有效 / 无效 |
|---|---|---:|---:|---:|---:|---:|---|
| 默认池 b600 | `ga_DIFm0qg0` | 600 | 613.0 | 15 | 271 | 200/214（93.5%） | 2 / 2 / 0 |
| 默认池 b600 repeat2 | `ga_FHJ6wJMe` | 600 | 629.62 | 18 | 322 | 203/214（94.9%） | 3 / 3 / 0 |
| 默认池 b600 repeat3 | `ga_iT2e3Exi` | 600 | 606.97 | 15 | 271 | 200/214（93.5%） | 0 / 0 / 0 |

- 三次均值 ± 样本标准差：测试数 288.00 ± 29.44，轮次 16.00 ± 1.73，墙钟耗时 616.53 ± 11.73 秒，覆盖官方清单 201.0/214（93.9%）± 1.73 个；三次并集覆盖 203/214（94.9%），仍有 11 个 API 三次均未出现。
- 5 条候选差异去重后为 3 类：`np.delete(np.float64(0.0), 0)`（[#28824](https://github.com/numpy/numpy/issues/28824)）与 `np.diagflat(np.float64(1.0), k=2)`（[#16477](https://github.com/numpy/numpy/issues/16477)/[#27783](https://github.com/numpy/numpy/issues/27783)）在第 1、2 次重复中出现，均为 NumPy 1.26.4 已知上游问题、2.x 已修复；第 2 次新增 `np.trunc(int64_array, out=int64_array)`，2.2.2 成功而 1.26.4 报 casting 错误，经核实为 NumPy 2.1 有意的 API 变更（PR [#26766](https://github.com/numpy/numpy/pull/26766)），不是 bug。
- 19 个 invalid tests（2/9/8）均为 a/b 两侧相同错误（15 个 `Singular matrix`、2 个 `Series must have maximum degree of at least 1.`、2 个 `array must not contain infs or NaNs`），不是跨版本差异；三次均无效差异 0。
- 记录：[triage/20261225-numpy-222-1264-default-delete-diagflat.md](triage/20261225-numpy-222-1264-default-delete-diagflat.md)、[triage/20261225-numpy-222-1264-default-trunc-int-out.md](triage/20261225-numpy-222-1264-default-trunc-int-out.md)；命令见报告 10.2.8 节。

### 默认 216 API 池 b900（单次）/ b1800 ×6 / b36000（10 小时单次）缩放（2026-12-27/28）

| 运行 | 运行 ID | 预算(s) | 墙钟(s) | 轮次 | 测试数 | 无效测试数 | 官方 API 清单覆盖 | raw candidates | 结果规模 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 默认池 b900（单次） | `ga_Qif3lo6w` | 900 | 958.70 | 14 | 254 | 5 | 196/214（91.6%） | 0 | 40.0 MiB / 3,059 文件 |
| 默认池 b1800（原始） | `ga_Wi0ZKd1G` | 1800 | 1809.25 | 41 | 713 | 54 | 202/214（94.4%） | 16 | 169 MiB / 8,797 文件 |
| 默认池 b1800 repeat2 | `ga_yuAT26EZ` | 1800 | 1848.18 | 36 | 628 | 56 | 203/214（94.9%） | 5 | 133.1 MiB / 7,690 文件 |
| 默认池 b1800 repeat3 | `ga_9p2KQA3v` | 1800 | 2168.30 | 28 | 492 | 36 | 202/214（94.4%） | 4 | 81.7 MiB / 6,011 文件 |
| 默认池 b1800 repeat4 | `ga_zz2MSh11` | 1800 | 1848.03 | 37 | 645 | 54 | 202/214（94.4%） | 7 | 111.6 MiB / 7,907 文件 |
| 默认池 b1800 repeat5 | `ga_cJNpzrbr` | 1800 | 1851.43 | 39 | 679 | 55 | 202/214（94.4%） | 12 | 149.8 MiB / 8,347 文件 |
| 默认池 b1800 repeat6 | `ga_5z7ShD1a` | 1800 | 1840.71 | 33 | 577 | 46 | 203/214（94.9%） | 7 | 118.1 MiB / 7,075 文件 |
| 默认池 b36000（10 小时） | `ga_D20FRsiD` | 36000 | 36031.78 | 599 | 10,199 | 1,871 | 203/214（94.9%） | 85 | 4,460.2 MiB / 126,857 文件 |

- b1800 6 次汇总（均值 ± 样本标准差）：测试数 622.33 ± 78.76（492–713）、墙钟 1894.32 ± 135.12 秒（1809.25–2168.30）、轮次 35.67 ± 4.63（28–41）、invalid 50.17 ± 7.81（36–56）、raw candidates 8.50 ± 4.59（4–16）、测试速率 0.33167 ± 0.05797 tests/s（CV 17.5%，范围 0.22691–0.39409）；合计 3,734 tests、301 invalid（292 两侧同错 + 9 异错）、51 raw candidates。repeat5 `statistics.csv` 记 679 tests，但磁盘实际 678 对结果（678 对均有 a/b `result.txt`；round 0 33 个、round 2 16 个、其余轮次各 17 个，与 679 差 1）；官方 `ga/base.py` 在检查空染色体前先 `test_count += 2`，可能计入未持久化/未执行的空语句染色体，具体被丢弃染色体未追踪，协议统计沿用 `statistics.csv` 并同时报告 678。
- b900 单次（2026-12-28 22:31:52–22:48:00 +08:00，状态日志 `results/default_api_b900_run_status.log`，exit=0，容器 `arraydiff-default-api_b900` 已 `--rm`）：`ga_Qif3lo6w`，`round=14, time=958.7, test_count=254, invalid_test_count=5`；结果对 `(1,1)=249, (0,0)=5`（无单侧错误），5 invalid 均为两侧相同错误（4 `Singular matrix` + 1 `Series must have maximum degree of at least 1.`），0 raw candidates，未生成 `reports/bugs/`；覆盖 196/214（91.6%），未覆盖 18 个名称（b1800 6 次未覆盖的 11 个外加 `arcsin`、`cross`、`dot`、`linalg.tensorinv`、`linalg.tensorsolve`、`mod`、`polynomial.polyutils.trimseq`），清单外仍为 `amax`/`amin`/`conjugate`/`less_equal`/`tri`/`unique`；测试速率 0.26494 tests/s。单次运行且 0 候选，仅作中间预算探索性对照，不计入 b1800 6 次或 37 次主统计。
- repeat2–6 于 2026-12-28 19:00:10–22:19:41（+08:00）顺序完成（repeat2–4：19:00:10–20:38:04；repeat5：21:17:59–21:48:59；repeat6：21:48:59–22:19:41），退出码均 0；状态日志 `results/default_api_b1800_repeats_run_status.log`，容器均 `--rm`，批次后 `docker ps -a` 为空。10 小时单次运行容器 `e49db7a7aa64`，2026-12-28 08:42:43–18:43:17（+08:00），退出码 0；结果对 `(1,1)/(0,0)/(1,0)/(0,1)=8283/1871/44/1`，候选类型 `shape` 39、`array_data` 1、`error_trigger` 45；invalid 1,871 中 1,705 两侧同错、166 异错（38 种错误对），均不计候选。
- b1800 6 次 51 条 raw candidates（原始 16 + repeat2 5 + repeat3 4 + repeat4 7 + repeat5 12 + repeat6 7）去重 5 类根因（新确认 bug 0）：`np.delete` 24（5/4/2/2/6/5，已知 #28824；repeat5 含下游 `ch_6hSpwO6P` `np.dstack` 维度差异、repeat6 5 条 `ch_QYcixDp5`/`ch_JT22LZoH`/`ch_ZPqQM0Ew`/`ch_Qf7TAMQf`/`ch_a38qH2NP`）、`np.diagflat` 16（7/1/2/1/4/1，已知 #16477/#27783；repeat5 4 条 `ch_P4spEQ1U`/`ch_46BZxY9Z`/`ch_c5Pa339W`/`ch_CCy63r2y`、repeat6 1 条 `ch_O6x3f8kJ`）、`np.trunc`/`np.ceil` 6（原始 4 = trunc 3 + ceil 1；repeat4 1 下游 `np.lcm`；repeat6 1 下游 `ch_mXkN46MT` `np.invert`；NumPy 2.1 PR #26766 有意 API 变更）、`np.linalg.solve` 4（repeat4 2 条 shape 差异 + repeat5 2 条 `ch_CA8Oxk1h`/`ch_jgV1v6VR`：2.2.2 返回 `(1,1)`、1.26.4 报 operand-1 not enough dimensions，NumPy 2.0 PR #25914 有意 API/广播变更）、`np.ldexp` 1（repeat4 `ch_fqEwHQuB`，0 维 `int64` + 1 维 `int64` 在 1.26.4 返回 `float16`、2.2.2/宿主 2.5.1 返回 `float64`，与 NEP 50 类型提升变更一致，设计差异非缺陷）。
- 85 条 10 小时 raw candidates 去重 5 类根因（新确认 bug 0）：`np.diagflat` 25（22 直接 shape + 3 下游，已知 #16477/#27783，2.x PR #27807 修复）、`np.delete` 16（13 直接 shape + 3 下游，已知 #28824）、`np.trunc` 12（9 直接 `out=int64` casting + 3 下游，PR #26766 有意变更）、`np.ceil` 2（PR #26766）、`np.linalg.solve` 30（22 `solve1` 单侧错误 + 4 `solve` 维度错误 + 4 shape，NumPy 2.0 PR #25914 有意 API/广播变更）。
- 缩放：b600 ×3 均值 288.0 tests、616.53s、16.0 rounds、1.67 raw candidates/次（0.4671 tests/s）；b900 单次 254 tests、958.70s、14 rounds、0 raw candidates、0.26494 tests/s；b1800 ×6 均值 622.33 tests、1894.32s、35.67 rounds、8.50 raw candidates/次（0.33167 ± 0.05797 tests/s）；b36000 0.28306 tests/s。b36000 相对原始 b1800 单次耗时 19.915×、测试数 14.304×、轮次 14.61×、速率 -28.2%；相对 b1800 6 次均值耗时 19.021×、测试数 16.388×、轮次 16.794×、速率 -14.7%；相对 b600 均值 -39.4%。b36000 速率位于 b1800 6 次范围内（b1800 方差较大，CV 17.5%），不宜把原始单次 -28.2% 或相对均值 -14.7% 解读为确定的长预算减速；raw candidate 率 b1800 6 次合计 1.366%、b900 单次 0%、b36000 0.833%，除 b900 单次 0 候选外均高度重复于已知根因，不作 bug 产出率或线性外推；b900 单次速率也落在 b1800 6 次范围内、低于 b600 均值，仅 1 次不足以判断长预算是否减速。
- 覆盖：官方清单 216 行/214 个名称；b1800 6 次分别覆盖 202/214、203/214、202/214、202/214、203/214、203/214（均值 202.50 ± 0.55，94.6% ± 0.26 个百分点），并集 203/214（94.9%）；10 小时单次覆盖 203/214（94.9%）。6 次均未覆盖的 11 个为 `bincount`、`corrcoef`、`divide`、`histogram`、`linalg.eig`、`linalg.svd`、`row_stack`、`sinc`、`split`、`swapaxes`、`tensordot`（`linalg.tensorinv` 在 repeat2、repeat5、repeat6 出现，3/6 次）；清单外名称每次均为 `amax`/`amin`/`conjugate`/`less_equal`/`tri`/`unique`。
- 记录：[triage/20261225-numpy-222-1264-default-delete-diagflat.md](triage/20261225-numpy-222-1264-default-delete-diagflat.md)、[triage/20261225-numpy-222-1264-default-trunc-int-out.md](triage/20261225-numpy-222-1264-default-trunc-int-out.md)、[triage/20261228-numpy-222-1264-default-solve-broadcast.md](triage/20261228-numpy-222-1264-default-solve-broadcast.md)、[triage/20261228-numpy-222-1264-default-ldexp-promotion.md](triage/20261228-numpy-222-1264-default-ldexp-promotion.md)；命令与结果见报告 4.6、5.6.1、10.2.8 节。b1800 6 次与 10 小时单次运行均为默认池单一框架对缩放验证，不计入 37 次主统计，也不是论文原 5 个框架对/5 个模型 10 小时全量复现；10 小时容器运行结束后已清理（结果与日志保留）。

### 机制消融与成本口径（2026-12-25，脱网）

在 FFT 16 API 子集上以 Docker `--network none` 完成 3 组 600 秒消融，每组 3 次独立重复（共 9 次，无 LLM API 调用，token 成本为 0）；首轮与 repeat2/repeat3 无固定种子，仅作方向性对照，详见报告 4.7、5.7 节。另已加入可选 `ARRAYDIFF_SEED` 支持并完成 5 种子 ×3 组共 15 次离线消融（见下）。

| 配置 | 运行 ID（首轮 / repeat2 / repeat3） | 轮次（均值±样本标准差） | 墙钟(s) | 测试数 | 无效测试数 | 候选 / 有效 / 无效（3 次合计） | API 覆盖 |
|---|---|---:|---:|---:|---:|---|---:|
| 基线（统一比较器 b600 ×5） | 见 5.5.1 | 9.80 ± 0.84 | 624.61 ± 22.63 | 182.60 ± 14.22 | 0 | 5 / 5 / 0 | 16/16 |
| `RANDOM`（`-a RANDOM`） | `ga_KydMYn26` / `ga_b0rO7Tt6` / `ga_Bo2TfmW7` | 16.67 ± 2.31 | 631.45 ± 1.43 | 299.33 ± 39.26 | 0 | 15 / 15 / 0 | 16/16 |
| `no_semantic`（`-e`） | `ga_Sv3Wyy03` / `ga_5iQ7LJYE` / `ga_5xOVSA8q` | 16.67 ± 2.31 | 615.40 ± 9.76 | 299.33 ± 39.26 | 43.33 ± 4.73 | 2 / 2 / 0 | 16/16 |
| `no_custom_fitness`（`-n`） | `ga_0S5z1h8s` / `ga_cR56BZ44` / `ga_3b9RR8AA` | 12.67 ± 4.93 | 629.81 ± 8.59 | 231.33 ± 83.86 | 0 | 4 / 4 / 0 | 16/16 |

- 三组 9 次运行产生的 21 条候选全部属于 `np.inf` 输入下的已知上游实现变更/环境差异（NumPy 2.0 PR #25536 C→C++ pocketfft/gufunc，非 bug；`RANDOM` 15、`no_semantic` 2、`no_custom_fitness` 4，均为有效候选），全部在隔离 NumPy 2.5.5 下与 2.2.2 一致、与 1.26.4 不一致，已补入 [triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md](triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md)（加上固定种子 5 种子 34 条后该记录共 65 条同类候选）。后续默认生成策略建议过滤或单独标记含 `np.inf`/`np.nan` 的输入。
- `no_semantic` 3 次 invalid 为 38/45/47（合计 130 个），全部为 a/b 两侧相同错误（66 个轴索引越界、27 个维度越界、28 个 FFT 数据点数为 0、3 个空 axes take、4 个 tuple index、2 个 list index）；首次运行因关闭语义后选到 0 维变量触发 hook `IndexError`，已为 FFT handler 增加低维/0 维防护后重跑，失败目录保留在 `results/ablation_no_semantic_b600_failed_ga_VaRmKNkl`。
- `no_custom_fitness` 3 次测试数范围 135–288，与基线重叠且方差大，不能据此判断 custom fitness 降低生成规模。
- 固定种子 5 种子消融（2026-12-25，seed `20261225`–`20261229` ×3 组共 15 次，未并入上表无种子 9 次均值；seed25 试点 3 次已包含在内，不重复计入）：`sitecustomize.py` 支持 `ARRAYDIFF_SEED` 并在导入前调用标准库 `random.seed`；脚本设置 `PYTHONHASHSEED=0` 并在目录名加 `_seed<seed>` 后缀。15 次均 600 秒、脱网、退出码 0、覆盖 16/16 API，合计 9316.38 秒、4218 个测试、204 个 invalid tests（均来自 `no_semantic`，两侧同错）、34 条同类 `np.inf` 候选。

| 配置 | 轮次（均值±样本标准差） | 墙钟(s) | 测试数 | invalid/次 | 候选/次（5 次合计） | API 覆盖 |
|---|---|---:|---:|---:|---|---:|
| `RANDOM` | 16.60 ± 2.07 | 619.69 ± 12.24 | 298.20 ± 35.25 | 0 | 4.00 ± 1.87（20） | 16/16 |
| `no_semantic` | 15.20 ± 2.05 | 621.46 ± 17.08 | 274.40 ± 34.84 | 40.80 ± 7.09（合计 204） | 0.60 ± 0.89（3） | 16/16 |
| `no_custom_fitness` | 15.00 ± 3.00 | 622.12 ± 17.84 | 271.00 ± 51.00 | 0 | 2.20 ± 1.64（11） | 16/16 |

- 34 条固定种子候选（seed25 5 条 + seed26–29 29 条）全部属于 `np.inf` 已知上游实现变更/环境差异；seed26–29 新增 29 条复核产物位于 `results/ablation_seed_triage_20261226_20261229/`（`review_summary.json`：29/29 在隔离 NumPy 2.5.5 下与 2.2.2 侧 shape/dtype、NaN/Inf 掩码及有限元素完全一致，与 1.26.4 不一致），seed25 5 条位于 `results/ablation_seed_triage_20261225/`。
- 配对性边界：同一种子三组第 0 轮测试 ID 两两交集为 0，但按内容 SHA-256 检查，每个种子下 `RANDOM` 与 `no_custom_fitness` 共享 16/33 个相同内容测试（ID 不同），`no_semantic` 与二者交集按 seed 为 0/0、2/2、0/0、2/2、1/1；墙钟截断还导致同种子内三组轮次差 1–3。固定种子只保证已完成轮次为严格前缀，不是严格 common random numbers 配对，仅作方向性证据。
- 成本口径：37 次有效运行（不含失败运行）共 23792.05 秒、9483 个测试、69 条候选（68 有效 / 1 无效）；前序 fuzzer 实验 LLM API 调用 0 次、token 0。另见 2026-12-25 LLM 最小试点：80 对、80/80 HTTP 成功、424,752 tokens；2026-12-26 8 条截断补跑 8 次、51,028 tokens（累计 475,780 tokens；按 10/30/50 元每百万约 4.76/14.27/23.79 元，以平台账单为准）。官方 `api_matcher.py` 标定另用单 API 3 次（4,719 tokens）、单模型 16 API 86 次（182,706 tokens）、5 模型 ×16 API 批量 5 个模型完整（410 次成功响应，其中 4 个完整模型 330 次、Moonshot 两阶段合并 80 次；成功响应 1,286,553 tokens），以及 2026-12-27 三轮定向重采样 149 次（462,342 tokens：run1 159,878、rep2 145,393、rep3 157,071；按 10/30/50 元每百万约 4.62/13.87/23.12 元，以平台账单为准）；含失败/重试与预检累计 1,521,751 tokens（按 10/30/50 元每百万约 15.22/45.65/76.09 元），连同单 API/单模型共 1,709,176 tokens；5 模型批次及全部定向重采样累计 1,984,093 tokens（约 19.84/59.52/99.20 元），官方 matcher 累计 2,171,518 tokens（约 21.72/65.15/108.58 元），不计入上述试点累计。

### LLM 需求迁移最小试点（2026-12-25）

在用户批准 80 次调用与费用预估后，用冻结的单提示词协议对 5 个国产 OpenAI 兼容模型 ×16 个 Octave API 执行每对 1 次调用（`temperature=1.0`、`max_tokens=4096`）；这不是官方多阶段 `api_matcher.py` 全流程，模型也不是论文原始 5 模型。详见报告 4.8、5.8 节与 [notes/llm-pilot-protocol.md](notes/llm-pilot-protocol.md)。2026-12-26 另用本地 Octave 7.3.0 校准镜像与离线 stub 完成官方 `api_matcher.py` 的单 API（`sin`）三阶段 dry-run（3 次本地 loopback 请求、0 次外部 LLM 调用），随后经批准以仅回环转发代理完成 `deepseek-flash` × `sin` 真实单 API 标定（3 次外部调用、4,719 tokens、0 重试，输出与官方参考一致）及 `deepseek-flash` ×16 API 单模型批量标定（86 次外部调用、182,706 tokens、0 重试；16/16 映射与官方参考一致、6/16 YAML 完全一致；按 10/30/50 元每百万约 1.83/5.48/9.14 元）；官方脚本的 `octave-cli`/`npy-matlab` 执行与比较链路已跑通；同日获批的 5 模型 ×16 API 批量完成 5 个模型：4 个完整模型（330 次请求、1,080,121 tokens、64/64 YAML、映射 64/64 一致、27/64 YAML 完全一致），`kimi-k3` 经 21 秒节流重跑与用户充值后补齐 `eye/inv/max/sin/trace` 5 个 API，两阶段合并 80 次成功响应、206,432 tokens、16/16 YAML、映射 16/16 一致、7/16 YAML 完全一致（`zeros.yaml` 不可解析待确认）；5 模型合计 410 次成功响应、1,286,553 tokens、80/80 YAML、映射 80/80 一致、34/80 YAML 完全一致。该镜像并非官方 Octave 10.1.0 环境，且为国产模型 `temperature=1.0` 单次采样，仍非论文原 5 模型全量复现。

| 模型 | schema 合法 | 映射正确（全 16） | 需求 P / R / F1 | type 准确率 | 成功响应 tokens | 平均延迟(s) |
|---|---:|---:|---|---:|---:|---:|
| `deepseek-flash` | 15/16 | 15/16 | 0.8824 / 0.8824 / 0.8824 | 15/15 | 74,969 | 195.893 |
| `qwen3.8-flash` | 16/16 | 16/16 | 0.8333 / 0.8824 / 0.8571 | 15/15 | 112,426 | 83.251 |
| `glm-5.3-flash` | 14/16 | 14/16 | 0.8824 / 0.8824 / 0.8824 | 14/15 | 78,661 | 64.189 |
| `doubao-seed-2-2-turbo-261215` | 15/16 | 15/16 | 0.9286 / 0.7647 / 0.8387 | 13/13 | 74,191 | 33.990 |
| `kimi-k3` | 12/16 | 12/16 | 0.6154 / 0.4706 / 0.5333 | 8/8 | 84,505 | 35.468 |

- 合计 80/80 HTTP 200；schema 合法 72/80、映射正确 72/80（schema 合法输出中 72/72）；成功响应 424,752 tokens（prompt 295,182 / completion 129,570，其中 reasoning 122,590）；按 10/30/50 元每百万混合单价约 4.25/12.74/21.24 元，以平台账单为准。
- 8/80 schema 非法均为 reasoning 耗尽 `max_tokens=4096` 的截断（`finish_reason=length`、空 content）：`deepseek` diag，`zhipu` diag/zeros，`ark` zeros，`moonshot` eye/max/mean/ones；协议规定不重试。Moonshot 初次 4 并发触发 12 个 API HTTP 429，失败记录保留在 `results/llm_pilot_20261225/raw_initial_429/`，单并发恢复后成功。
- **截断补跑（2026-12-26，独立目录、不替换主表）**：只对上述 8 对以 `max_tokens=8192`、`timeout=600`、`temperature=1.0`、单并发各重跑 1 次，8/8 HTTP 200、`stop`、schema 合法、映射正确，0 重试，总 51,028 tokens（prompt 29,287 / completion 21,741；reasoning 20,604），按 10/30/50 元每百万约 0.51/1.53/2.55 元。新输出 TP/FP/FN = 9/5/1，FP/FN 仍为参考边界族；替换这 8 条的事后敏感性为整体 P/R/F1 0.8065/0.8824/0.8427（schema 80/80），`deepseek`/`glm` 的 precision 反降。7/8 新采样 completion <4096（仅 `zhipu:zeros` 为 5,307），因此这是新随机采样而非原轨迹续写，不能作为预算因果效应或稳定截断率；详见报告 5.8.4 节与 [notes/llm-pilot-protocol.md](notes/llm-pilot-protocol.md)。
- 66 条 TP 需求描述人工抽查 66/66 语义一致；13 条 FP 全属参考标签边界族（`diag.k`、`reshape` 额外维度、`like`、`max.y`）。事后敏感度：若把 `mean.all` 排除出 17 条参考需求，五家 F1 变为 0.9091/0.8824/0.9091/0.8667/0.5517，主表保留冻结口径。
- 该试点本身不接 IRA-ACG/MOSA fuzzer、不产生 bug 结论，也不改变“新确认 bug 数为 0”；随后的 2 次 120 秒 handler 子集接回验证见下。

### 官方 `api_matcher.py` 单 API、单模型与 5 模型 ×16 API 标定（2026-12-26）

环境为本地校准镜像 Debian Octave 7.3.0（非官方 10.1.0），使用未修改官方 `/run/api_matcher.py`，模型为国产 OpenAI 兼容模型，每 API 单次采样（`temperature=1.0`）；不是论文原始 5 模型或 RQ1 全量复现。详见报告 5.8.5–5.8.6 节与 [notes/llm-followup-feasibility-and-cost.md](notes/llm-followup-feasibility-and-cost.md)。

| 模型 | 请求 / HTTP 200 | YAML | 映射一致 / YAML 完全一致 | 成功响应 tokens | 备注 |
|---|---:|---:|---:|---:|---|
| `deepseek-flash`（单模型 16 API） | 86 / 86 | 16/16 | 16/16 / 6/16 | 182,706 | 0 重试、0 拦截；另单 API `sin` 3 次/4,719 tokens |
| `deepseek-flash` | 87 / 87 | 16/16 | 16/16 / 6/16 | 219,367 | 5 模型批次首轮完整成功 |
| `qwen3.8-flash` | 81 / 81 | 16/16 | 16/16 / 7/16 | 305,118 | 重试批次完整成功 |
| `glm-5.3-flash` | 83 / 83 | 16/16 | 16/16 / 6/16 | 416,110 | 重试批次完整成功 |
| `doubao-seed-2-2-turbo-261215` | 79 / 79 | 16/16 | 16/16 / 8/16 | 139,526 | 重试批次完整成功 |
| `kimi-k3`（两阶段合并） | 190 条日志 / 80 次 200 | 16/16 | 16/16 / 7/16（`zeros.yaml` 不可解析） | 206,432 | 节流重跑 11/16 + 充值后补齐 5 个 API；合并输出见 `combined_output/` 与 `combined_manifest.json` |

- 5 模型批次首轮（`results/official_matcher_calib_20261226/real_5models_20261226/`）仅 DeepSeek 完整，DashScope 部分，Zhipu/Ark/Moonshot 全部 HTTP 502 失败（根因待确认，记录保留）；修复批量脚本逐 provider 校验并支持 `APIS` 子集/动态期望 YAML 数后重试（`real_5models_retry_20261226/`）完成 DashScope/Zhipu/Ark；Moonshot 经 21 秒节流重跑（`real_5models_rerun_moonshot_20261226/`）完成 11/16 后，用户充值并批准继续，在新目录 `real_5models_moonshot_fill_20261226/` 补齐 `eye/inv/max/sin/trace`（20 条记录中 19 次 HTTP 200 + 1 次 502 重试、42,682 tokens、5/5 YAML），两阶段合并为 16/16 YAML。
- 5 模型批次 5 个模型合计 410 次成功响应、80/80 YAML、映射 80/80 与官方参考一致、34/80 YAML 完全一致、成功响应 1,286,553 tokens；连同首轮失败/部分尝试与重试及 4 家预检（共 235,198 tokens），自 5 模型批次批准以来累计消耗 1,521,751 tokens（按 10/30/50 元每百万约 15.22/45.65/76.09 元，以平台账单为准；连同单 API/单模型共 1,709,176 tokens）。Moonshot 补跑前后查询余额均为 9.8709 元（可能账单延迟，实际扣费以平台为准）。
- 2026-12-27 定向重采样 n=4（`results/official_matcher_calib_20261226/targeted_4api_20261227/`、`..._rep2/`、`..._rep3/`）：沿用校准镜像与未修改官方 `/run/api_matcher.py`，`APIS=mean,diff,diag,reshape`、`PROVIDERS=deepseek,dashscope`、`MAX_REQUESTS=60`、`MAX_TOTAL_TOKENS=250000`。三次重采样分别 50/49/50 次请求，合计 149 次全部 HTTP 200/`stop`、0 拦截，159,878/145,393/157,071 tokens（合计 462,342；约 4.62/13.87/23.12 元），24/24 YAML 可解析且映射一致，`verified_exit_code=0`。离线字段对比逐次复现基线全部主要结构类别 3/8、4/8、3/8，严格同集合 2/8、3/8、3/8，均按预注册阈值倾向 H2（采样方差，n=4 探索性）；n=4 汇总（`scripts/aggregate_targeted_matcher_n4.py`，`results/.../targeted_4api_n4_analysis_20261227/`）中三次均严格同集合仅 `deepseek:mean`，三次均复现全部基线类别为 `deepseek:mean`/`deepseek:reshape`，24 个重采样观测复现全部 10/24、严格同集合 8/24；5 模型批次及全部定向重采样累计 1,984,093 tokens，官方 matcher 累计 2,171,518 tokens。详见报告 5.8.7 节与 `notes/matcher-targeted-experiment-design.md`。
- 安全：代理日志不含 key/Authorization；Moonshot 错误响应中的账户标识与 token 样字符串已脱敏，代理已对 HTTP `>=400` 响应体在记录/转发前统一脱敏，并通过本地伪造 429 自测。

#### 字段级离线分析（2026-12-27，无外部 LLM 调用）

使用 [scripts/analyze_official_matcher_fields.py](scripts/analyze_official_matcher_fields.py) 对现有 80 个 YAML 与官方 `deepseek-chat/exp_1` 参考做只读字段级对比，完整结果见报告 5.8.6 节与 `results/official_matcher_calib_20261226/field_level_analysis_20261227/`（gitignored）。

- 原始文本完全一致 34/80；原始 `corresponding_numpy_api` 一致 80/80；PyYAML 可解析 79/80（`moonshot:zeros` 因 `description` 未加引号冒号报 `ScannerError`，待确认）；解析后完全一致 34/79（可解析口径 43.04%；全部文件口径 42.5%）。
- 字段级（可解析分母 79）：`name`、`html_filename`、`parameters`、`corresponding_numpy_api` 均 79/79（100%）；`optional_parameters` presence 76/79、集合 57/79、顺序 55/79；顶层键集合 72/79；`optional_parameter_requirements` presence 73/79、列表完全一致 39/79、名称集合 66/79、名称顺序 62/79。
- 需求配对（按名称匹配）：参考 84、模型 82、匹配 73、缺失 11、多出 9；micro P/R/F1 = 0.890244/0.869048/0.879518；匹配需求 `type` 一致 71/73（97.26%，仅 `diff:k` 在 deepseek-flash/glm-5.3-flash 为 `static_range`，参考为 `dynamic_range`）；`description` 精确一致 30/73（41.1%），词面相似度均值 0.81013（仅措辞统计，非语义判定）。

| 模型 | 原始一致 | 可解析 | 解析后一致/可解析 | optional 集合 | 需求名称集合 | 需求 P/R/F1 | type 一致/匹配 | 描述精确一致/匹配 |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| `deepseek-flash` | 6/16 | 16/16 | 6/16 | 9/16 | 14/16 | 0.842105/0.941176/0.888889 | 15/16 | 7/16 |
| `qwen3.8-flash` | 7/16 | 16/16 | 7/16 | 13/16 | 12/16 | 0.777778/0.823529/0.8 | 14/14 | 7/14 |
| `glm-5.3-flash` | 6/16 | 16/16 | 6/16 | 10/16 | 15/16 | 1.0/0.941176/0.969697 | 15/16 | 5/16 |
| `doubao-seed-2-2-turbo-261215` | 8/16 | 16/16 | 8/16 | 14/16 | 14/16 | 1.0/0.823529/0.903226 | 14/14 | 5/14 |
| `kimi-k3` | 7/16 | 15/16 | 7/15 | 11/15 | 11/15 | 0.866667/0.8125/0.83871 | 13/13 | 6/13 |

- 主要差异集中在 `optional_parameters` 与需求结构：`mean` 5 个模型均缺 `all`，qwen3.8-flash/doubao 另缺 `vecdim`；`zeros`/`ones` 在 `like`/`class`/`var` 的集合或顺序不一致；`diag`/`reshape` 部分模型额外添加 `m`/`n`/`…` 或需求；`eye`/`max` 部分模型多出可选参数；`diff` 有 `k` 类型/缺失问题；`conv` 仅 glm-5.3-flash 描述不同。
- `sum` 与 `sort` 原始均 0/5 完全一致，但需求名称/类型均 10/10 一致，说明 34/80 原始完全一致率会低估结构一致性；差异主要来自描述措辞或 `sort` 需求顺序（deepseek-flash/glm-5.3-flash/doubao 为 `dim,mode`，参考 `mode,dim`）。

### LLM 试点 handler 子集接回验证（2026-12-25，脱网）

官方 fuzzer 运行时不读取 `library_data` YAML 或 requirement，可选参数语义硬编码在 handler 中。因此本次只把 spec 用于**精确筛选已有 handler** 并审计生成代码，不是从 LLM 需求自动重建 IRA-ACG，也不证明需求语义已进入运行时。详见报告 5.8.1 节与 [notes/llm-pilot-fuzzer-validation.md](notes/llm-pilot-fuzzer-validation.md)。

| Spec | 运行 ID | `statistics.csv` time(s) | 轮次 | 测试数 | invalid | 目标 API 覆盖 | 目标调用 | 意外 np 调用 | 候选 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `spec_reference.json` | `ga_259Ricc5` | 136.33 | 3 | 32 | 0 | 14/16 | 111 | 0 | 0 |
| `spec_llm_consensus.json` | `ga_259Ricc5` | 136.82 | 3 | 32 | 0 | 14/16 | 111 | 0 | 0 |

- 两次均为 `--network none`、`ARRAYDIFF_COMPARE_FIX=1`、`ARRAYDIFF_SEED=20261225`、`PYTHONHASHSEED=0`、`-b 120 -i 5 -m 8`；日志含 `input requirement aware: True`、`algorithm: MOSA`，无 LLM API 调用/费用。共同未覆盖 `np.convolve`、`np.linalg.inv`（handler 已加载，非被过滤）。
- 可观测可选参数映射（AST keyword 层）：`dim→axis`、`shape→mode`、`class→dtype`、`diff.k→n`、`diag.k→k`；参考/共识活跃 requirement 均 17 条、已映射 11 条、未映射 6 条（Octave 专有或 handler 不输出），present/absent 参考 58/22、共识 64/16，语法违规 0。该“0 违规”不表示已验证 Octave 语义。
- 两 spec 映射 16/16 相同、handler 池相同；需求层共识缺 `mean.all`、`diff.k`，新增 `diag.k`、`reshape.…`（均属试点 FP 边界族），0 conflict。同种子下 31/32 测试文件字节一致，唯一不同文件仅交换两个独立赋值语句顺序（原因待确认）。**新确认 bug 数仍为 0**，本次不计入 37 次主统计。

### 需求语义进入生成器小实验（2026-12-25，脱网）

在不修改官方 artifact/Docker 的前提下，`sitecustomize.py` 在 `ARRAYDIFF_REQUIREMENT_SEMANTICS=1` 时加载 `requirement_semantics.py`，按冻结 spec 在运行时内存 patch 现有 handler，将已映射 requirement 约束到参数采样（`dynamic_range` 从合法数组/形状相关范围采样，`static_range` 取固定合法集合，`none`/未映射保持官方默认）。这是预设有界操作化，不是官方 `api_matcher.py` 多阶段 RQ1 复现或通用 IRA-ACG 重建。详见报告 4.9、5.8.2 节与 [notes/requirement-semantics-experiment.md](notes/requirement-semantics-experiment.md)。

确定性探针（每个 handler 200 固定样本，`seed=20261225`）确认 patch 生效：`Sum/Mean/All/Max` 的 `axis`、`Convolve` 的 `mode`、`Diff` 的 `axis`/`n` 在 aware 模式下由 baseline 的 129–167/200 提升为 200/200 显式合法值；`Sort` 的 `axis` keyword 虽始终输出，但 baseline 值含 `-1`/`-2` 与字符串 `"None"`，aware 模式为 200/200 的 `0`/`1`；共识独有的 `Diag` `k` 由 192/200（含 `None`）变为 200/200 显式值（范围 `-4..4`）；创建 handler 的 `dtype` 保持 200/200 `int64`。

| Arm（seed 20261225 / 20261226） | 运行 ID | 轮次 | 测试数 | invalid | 目标 API 覆盖 | 目标调用 | 意外 np 调用 | 候选 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `baseline`（reference spec，语义=0） | `ga_259Ricc5` / `ga_8KZWuV7t` | 4 / 4 | 40 / 40 | 0 / 0 | 16/16 / 15/16 | 195 / 141 | 0 / 0 | 0 / 0 |
| `reference_aware`（reference spec，语义=1） | `ga_259Ricc5` / `ga_8KZWuV7t` | 3 / 4 | 32 / 40 | 0 / 0 | 10/16 / 12/16 | 63 / 125 | 0 / 0 | 0 / 0 |
| `consensus_aware`（consensus spec，语义=1） | `ga_259Ricc5` / `ga_8KZWuV7t` | 4 / 4 | 40 / 40 | 0 / 0 | 11/16 / 14/16 | 118 / 117 | 0 / 0 | 0 / 0 |

- 6 次均 `--network none`、`PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 120 -i 5 -m 8`，合计 232 tests、0 invalid、0 候选；两个 aware arm 日志含 `requirement semantics active from ...`，baseline 不含该行。
- AST 审计：已观测的 mapped requirement（`sum/mean/sort/all/max.dim`、`conv.shape`、`diff.k/dim`、`diag.k`、`zeros/ones/eye.class`）均显式出现、违规 0；`conv.shape` 在两个 aware arm 的 120 秒运行中因未调用 `np.convolve` 无 fuzzer 观察，由探针覆盖（200/200 显式，`full`/`same`/`valid` 均出现）。
- 边界：同种子各 arm 因随机数消耗不同不是严格配对；aware arm 覆盖与目标调用数低于 baseline，并受 `reference_aware` seed25 仅 3 轮 32 tests、未调用 `np.convolve` 等影响；2 个种子不足以推断检出效果，**不产生 bug 结论**，不计入 37 次主统计，0 次 LLM API 调用/0 token 成本，**新确认 bug 数仍为 0**。

### 需求语义固定轮次 ×10 种子对照（2026-12-25/26，脱网）

为消除 120 秒墙钟截断造成的轮次漂移，`sitecustomize.py` 新增可选 `ARRAYDIFF_MAX_ROUNDS`（完成固定轮次即停，`-b` 仍为安全上限；若时间预算先到则输出 warning）。Pilot（`baseline`、seed `20261225`、3 轮、`-b 300`）得到 `round=3, time=87.8, tests=32, invalid=0`，无 early-stop；随后 3 个 arm ×10 个种子（首批 `20261225`–`20261229`，2026-12-26 追加 `20261230`–`20270103`）×6 轮共 30 次，统一 `--network none`、`PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 600 -i 5 -m 8`。详见报告 5.8.3 节与 [notes/requirement-semantics-experiment.md](notes/requirement-semantics-experiment.md) 第五节。

| Arm（10 seeds） | 轮次 | `statistics.csv` time(s) | 测试数 | invalid/次（合计） | 覆盖/16 | 目标调用/次（合计） | 候选 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `baseline` | 6.00 ± 0.00 | 168.48 ± 48.60 | 56.00 ± 0.00 | 0.30 ± 0.48（3） | 15.70 ± 0.48 | 321.30 ± 59.69（3213） | 0 |
| `reference_aware` | 6.00 ± 0.00 | 148.44 ± 25.68 | 56.00 ± 0.00 | 0.50 ± 0.71（5） | 15.20 ± 1.32 | 256.00 ± 42.00（2560） | 0 |
| `consensus_aware` | 6.00 ± 0.00 | 159.38 ± 48.16 | 56.00 ± 0.00 | 0.40 ± 0.52（4） | 15.40 ± 0.97 | 278.10 ± 39.28（2781） | 0 |

- 30 次均退出码 0、完成 6 轮/56 tests、无 early-stop warning；`statistics.csv` time 合计 4762.96 秒（第一批 2556.30 + 追加 2206.66），合计 1680 tests、12 invalid、0 候选；12 个 invalid 均为 A/B 两侧同错 `Singular matrix`，不是跨版本差异。
- 首次审计将官方 `Empty` 创建类为 `out` 生成的 `np.empty` 误记为意外调用（第一批 8/15 runs，共 30 次）；已将该调用加入 `ALLOWED_NP_CALLS` 并只重审第一批 15 份审计（未重跑 fuzzer），追加批次直接使用修复后的审计；30 份审计的 `unexpected_np_calls` 全空。
- 10 seeds 聚合 AST 审计中所有已观测 mapped requirement 的 `violations=0`，但该口径是语法/取值类型合规（`dynamic` 接受负整数/`None`），不等于非负轴语义；baseline 值仍含 `sort.dim` 的 `None`/负轴、`diff.dim` 的 `-1`、`diff.k` 的 `0` 等，aware arm 值分布已收紧。
- 固定轮次消除了本轮墙钟轮次漂移，但同种子各 arm 的 RNG 消耗路径不同，仍非严格 CRN；aware arm 覆盖（15.20/15.40）与目标调用（256.00/278.10）仍低于 baseline（15.70/321.30），10 种子仍不足以推断检出效果，**不产生 bug 结论**；30 次/1680 tests 的 0 候选存在零事件下限效应（floor effect：候选运行率 95% 单侧精确二项上界约 9.50%，总测试量约为前序 9483 tests 的 17.7%），不能据此宣称需求语义消除差异；不计入 37 次主统计，0 次 LLM API 调用/0 token 成本，**新确认 bug 数仍为 0**。
- 追加批次首次启动时 Docker Desktop 未运行，15 次在 0–1 秒内失败且未产生结果；启动 Docker Desktop 后重跑成功。原 5 种子汇总备份在 `summary_5seeds.json` / `summary_5seeds.md`。

### 已知差异正对照基准（2026-12-27，脱网）

为给本项目的生成/筛选流程提供“已知可检出差异”的阳性对照，新增 `ARRAYDIFF_KNOWN_DIFF_SEMANTICS=1` 内存 patch（`known_diff_semantics.py`）与 `ARRAYDIFF_BENCH_TRACE_PATH` 候选事件追踪（`sitecustomize.py`），只比较官方 `baseline` 与构建的 `trigger_aware` 两个 arm，不沿用、也不虚构已有冻结 spec 的第三 arm。已知目标为 3 个已确认差异：`np.delete` 标量输入（#28824）、`np.diagflat` 标量输入（#16477/#27783）、`np.trunc` 整数输入配整数 `out`（NumPy 2.1 有意 API 变更 #26766）。两臂共用 API 子集 `Delete,DiagFlat,Trunc,Max,Sum,Mean,PTP,Take,Absolute`（另保留创建 handler，前缀匹配在两臂一致），不产生新 bug 结论。详见报告 5.9 节与 [notes/known-diff-positive-control.md](notes/known-diff-positive-control.md)。

确定性探针（每 handler 200 固定样本、seed `20261225`）：baseline 的 DiagFlat/Delete/Trunc 触发率为 16/200（0.08）、16/200（0.08）、1/200（0.01）；`trigger_aware` 三项均 200/200（1.00）。6 轮 pilot 中 `trigger_aware` 未命中 `diagflat`，故将两臂统一提高到 12 轮（104 tests）；12 轮 pilot 同种子 baseline 0 候选、`trigger_aware` 13 候选并覆盖全部 3 类。

完整矩阵为 2 arm ×5 seed（`20261225`–`20261229`）×12 轮，统一 `--network none`、`PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 600 -i 5 -m 8`，10 次均退出码 0、无 early-stop/error/traceback：

| Arm（5 seeds） | 候选事件均值 ± 标准差 [范围] | 目标类命中运行数 | 唯一目标类数 | 首次目标事件耗时(s) / test_count | `statistics.csv` time(s) |
|---|---|---:|---:|---|---:|
| `baseline` | 2.40 ± 1.52 [0–4]（合计 12） | 4/5（0.80） | 2（`delete`,`diagflat`） | 126.53 ± 69.43 / 64.00 ± 32.66 | 200.55 ± 23.18 |
| `trigger_aware` | 12.20 ± 3.42 [8–17]（合计 61） | 5/5（1.00） | 3（`delete`,`diagflat`,`trunc`） | 50.90 ± 17.18 / 28.80 ± 10.73 | 176.93 ± 3.25 |

- 按类看：`trunc` 为 `trigger_aware` 5/5（38 次事件）vs baseline 0/5（0 次）；`diagflat` 5/5（9 次）vs 4/5（6 次）；`delete` 3/5（14 次）vs baseline 4/5（6 次），`trigger_aware` 的 `delete` 命中率反而较低。
- baseline 的 12 条候选均来自 `Mean`/`Take`/`Max`/`PTP`/`Sum` 归约产生的标量自然进入标量触发路径；两臂全部候选在结构字段上匹配对应已知触发，未分类目标 API 事件与非目标事件均为 0。
- 边界：仅 5 个种子、单一 API 子集、CPU 离线，`trigger_aware` 是人为构建的阳性对照而非论文方法；该对照只说明追踪/分类管线能识别已知差异，不代表真实检出能力或新 bug，不计入 37 次主统计，0 次 LLM API 调用/0 token 成本，**新确认 bug 数仍为 0**。

## Triage 与上游状态

Triage 记录共 13 条，状态规则见 [triage/README.md](triage/README.md)：

- **已确认（9 条）**：`ifft2`/`irfft2` 忽略 `out` 参数，对应上游已有 issue [#30909](https://github.com/numpy/numpy/issues/30909)，已在 NumPy 2.5.0 中修复，未重复提交；默认池 `np.delete`/`np.diagflat` 标量输入差异对应 [#28824](https://github.com/numpy/numpy/issues/28824)、[#16477](https://github.com/numpy/numpy/issues/16477)/[#27783](https://github.com/numpy/numpy/issues/27783)，均为 1.26.4 已知上游问题且 2.x 已修复，未重复提交（b1800 ×6 合计补充 `np.delete` 24、`np.diagflat` 16 条）；默认池 `np.trunc` 整数输入配整数 `out` 的差异是 NumPy 2.1 有意的 API 变更（PR [#26766](https://github.com/numpy/numpy/pull/26766)），不是 bug，b1800 ×6 合计补充 6 条（trunc 5、ceil 1；repeat6 新增下游 `np.invert` 差异）、10 小时运行补充 `np.trunc` 12 条与 `np.ceil` 2 条同根因候选，未重复提交；默认池 `np.linalg.solve` b1800 ×6 4 条（repeat4 2 + repeat5 2）与 10 小时 30 条是 NumPy 2.0 起有意的 API/广播变更（`gh-25914` / PR [#25914](https://github.com/numpy/numpy/pull/25914)），不是 bug，未重复提交；默认池 `np.ldexp` 1 条（b1800 repeat4）是 NumPy 2.0 NEP 50 类型提升设计差异（1.26.4 `float16` vs 2.2.2/宿主 2.5.1 `float64`），非缺陷，未重复提交；`np.inf` 输入下跨版本 NaN/Inf 模式差异（triage 记录共 65 条同类候选）为已知上游实现变更/环境差异：NumPy 2.0 PR [#25536](https://github.com/numpy/numpy/pull/25536)（2024-01-19 合并）将 C `pocketfft.h` 替换为 C++ `pocketfft_hdronly.h` 并改用 gufunc，1.26.4 使用旧 `_pocketfft.c`/`_pocketfft_internal`、2.0.0+ 使用 C++ 实现；已实跑 2.2.2/2.2.6/2.5.1/2.5.5/2.6.0rc1 与 1.26.4 对比，未找到专门报告该非有限值模式的 NumPy issue，文档未保证 NaN/Inf 传播，无逐调用 NaN 传播追踪，非 bug；FFT `fftfreq`/`rfftfreq` 的 `device=` 与 12 个 FFT 例程的 `out=` 均为 NumPy 2.0 起有意的 API 新增（`gh-25233`/PR [#25233](https://github.com/numpy/numpy/pull/25233) 与 `gh-25536`/PR [#25536](https://github.com/numpy/numpy/pull/25536)；1.26.4 无这些参数），2.2.2、宿主 2.5.1、隔离 2.6.0 均接受且频率值/`out` 行为与文档一致，非 bug，未重复提交；空 `axes=()` N-D FFT 返回输入并忽略 `out`/抛 `IndexError` 为已知上游问题（#28890、#32973、#33654、#33840）：PR [#33654](https://github.com/numpy/numpy/pull/33654) 已合并 `main`（`9c81814d`）并经 #33840（`3af239aa`）回移植进入 NumPy 2.6.0，2.6.0 上 `fft2/ifft2/rfft2/fftn/ifftn/rfftn` 发 `DeprecationWarning` 但仍返回输入并忽略 `out`、`irfft2`/`irfftn` 改抛 `ValueError`，不重复提交。
- **已提交（1 条）**：`numpy/numpy#33824` 报告 FFT 函数在长度为 1 的未变换轴上接受错误形状的 `out` 并静默广播；截至 2026-12-30 复核状态为 `open`（Backlog）、无 labels/assignees/milestone、共 5 条评论：维护者 `ngoldbaum` 于 2026-12-24 评论“issue text appears to be AI-generated and there is no analysis about real-world impact”（未确认也未否认 bug）；2026-12-25 第三方用户 `yassinox-uz` 评论“Indeed, well spotted.”，同意维护者上述批评（非维护者确认）；2026-12-27T06:51:24Z 本项目已发布回复 [comment 8114234529](https://github.com/numpy/numpy/issues/33824#issuecomment-8114234529)；2026-12-27T13:01:49Z 维护者 `ngoldbaum` 新增反馈“Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户 `yassinox-uz` 回复同意该反馈（comment 8125763432，非技术确认），尚无新的技术结论或维护者确认。时间线中两个第三方 PR 均被关闭未合并：[#33826](https://github.com/numpy/numpy/pull/33826) 创建约 3 分 35 秒后因 NumPy AI policy 被关闭，[#33827](https://github.com/numpy/numpy/pull/33827) 于 2026-12-24T12:03:26Z 创建、14:20:23Z 被 `ngoldbaum` 以“issue 尚未有维护者评论”为由要求不要提交并关闭；两者均无技术 review 结论。2026-12-27 本地 24 用例影响探测（`scripts/fft_out_wrong_shape_impact_probe.py`）未观察到数值错误、输入被修改、哨兵残留或内存破坏，分类更新为“API 契约/形状校验问题（待上游确认）”，不再表述为“疑似真实 bug”，不宣称已确认新 bug。证据链：最小复现 `fft([[1,2,3]], out=(4,3))`；1.26.4 无 `out` 参数，2.2.2/2.5.1/2.5.5/2.6.0rc1 均复现，178 个固定用例中 2.5.5/2.6.0rc1 为 14/14 API、2.2.2 为 11/14；源码在 `_raw_fft` 仅校验被变换轴。SciPy 1.18.0 无 `out` 关键字，不能作为直接对照。
- **非缺陷（3 条）**：复数 `inf + finite*j` 场景下的比较器误报，分类为“无效输入或测试问题”；T11 定向 11-API 的 6 条 `linalg.svd`/`eig` 候选（seed20261227 4 条、seed20261225 2 条）为退化/重复奇异值基选择非唯一或特征值顺序差异（2.2.2/1.26.4 容器最小复现、2.5.1/2.6.0 复核重建/正交/残差 ≤ 约 `1e-15`，上游文档与 #12341、#29000 已解释，未提交）；T11 b1800 补跑 seed20261228/20261229 的 2 条 `linalg.eig` 候选（`ch_6p5qAr37`、`ch_G3zk4gNg`）为特征值顺序/重复零近零舍入差异（原始差 0.959/4.583，排序后差 0.0/1.776e-15，残差 ≤ 1.55e-15，2.6.0 排序后差 ≤ 5.55e-17，未提交）。
- **待确认（0 条）**：原 3 条 FFT 待确认记录（`out` 参数、`freq`/`device` 参数、空 `axes` 上游问题族）已于 2026-12-30 复核完毕并分别归入上述“已确认”条目；复核证据（宿主 NumPy 2.5.1、隔离 2.6.0、NumPy 2.0 release notes 与上游 main/v2.6.0 提交）见各 triage 记录。原 `np.inf` 输入下跨版本 NaN/Inf 模式差异（原始 repeat3、干净环境、L3+、无种子离线消融 9 次与固定种子 5 种子 15 次共 65 条同类候选）已于 2026-12-27 归因为已知上游实现变更/环境差异（PR #25536，非 bug），见“已确认”条目；后续默认生成建议仍过滤或单独标记非有限输入。

## 快速复现

以下命令假设仓库位于 `D:/paper reproduction/arraydiff-l3`，使用 Git Bash；其他路径请相应调整。官方镜像需已按报告 10.2.1 节加载。

加载镜像（若尚未加载）：

```bash
cd "D:/paper reproduction/arraydiff-l3/artifact/extracted/array_diff_artifact"
docker load --input arraydiff.tar
cd "D:/paper reproduction/arraydiff-l3"
```

运行一次 FFT 子集 b600 主实验（官方比较器）：

```bash
mkdir -p results/main_fft_subset_b600
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-main-fft-b600 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/main_fft_subset_b600,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 600 -i 6 -m 16 -r /target > results/main_fft_subset_b600_run.log 2>&1
```

运行开启比较器修复的重复实验，在命令中加入 `-e ARRAYDIFF_COMPARE_FIX=1`（完整命令见 [report/report.md](report/report.md) 第 10.2.2 节）。2026-12-27 起 hook 默认使用 `ARRAYDIFF_FFT_NONFINITE_MODE=mark`，对静态创建代码中直接含 `np.inf`/`np.nan` 的 FFT 输入在生成语句末尾追加 `# fft_nonfinite_input`；如需在生成时排除这些变量，加入 `-e ARRAYDIFF_FFT_NONFINITE_MODE=filter`，设为 `off` 可关闭；`filter` 模式下同时启用生成后静态审计（见 `scripts/arraydiff_subset_hook/fft_static_audit.py`），执行前若生成测试仍含静态直接非有限 FFT 输入（包括选变量后创建语句被后续变异改写的情况），则保留生成文件但跳过执行并在 `<run_dir>/fft_static_audit.jsonl` 记录违规。该策略没有回填到既有主实验/消融结果，也不改变 65 条 `np.inf` 归因记录。运行 L3+ 增强批次（约 83 分钟，含 4×b600 FFT、b1800 FFT 和 LinAlg b600 对照）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
bash scripts/run_l3plus_experiments.sh > results/l3plus_batch_stdout.log 2>&1
```

运行 3 组 600 秒离线机制消融首轮（约 32 分钟，Docker `--network none`；补 2 次重复命令见报告 10.2.9 节）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
bash scripts/run_ablation_experiments.sh
```

运行固定种子 5 种子 ×3 组（输出目录自动加 `_seed<seed>` 后缀；完整 15 次约 2.6 小时）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
for seed in 20261225 20261226 20261227 20261228 20261229; do
  ARRAYDIFF_SEED="$seed" bash scripts/run_ablation_experiments.sh random no_semantic no_custom_fitness
done
```

`out=` 契约探测、NumPy 2.5.5/2.6.0rc1 隔离安装、L3+、默认 216 API 池 b600/b1800（含 5 次重复）/b36000 对照（10.2.8 节）、离线消融（含固定种子 5 种子）、LLM 最小试点（10.2.10 节）、handler 子集接回验证（10.2.11 节）、需求语义进入生成器小实验（10.2.12 节）与固定轮次 ×10 种子对照（10.2.13 节）命令见报告 10.2.3–10.2.13 节；完整实验命令与输出摘要记录在 [notes/command-log.md](notes/command-log.md)。

LLM 最小试点（需先在用户级环境变量配置 5 家 API key；脚本 dry-run 不发起请求）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
/d/Python312/python.exe scripts/llm_pilot_migrate.py --dry-run
/d/Python312/python.exe scripts/llm_pilot_migrate.py --workers 4
```

若某 provider 出现 429，可仅补缺失项并降低并发：

```bash
/d/Python312/python.exe scripts/llm_pilot_migrate.py --providers moonshot --only-missing --workers 1
/d/Python312/python.exe scripts/llm_pilot_migrate.py --summarize-only
```

2026-12-26 的 8 条截断补跑已获批并执行完成（8 次调用，独立目录 `results/llm_pilot_rerun_8_8192_20261226/`）；`--pairs` 可用于精确选择补跑对，dry-run 与汇总命令如下（完整 8 条执行命令见报告 10.2.10 节与 [notes/command-log.md](notes/command-log.md)）：

```bash
/d/Python312/python.exe scripts/llm_pilot_migrate.py \
  --output-dir results/llm_pilot_rerun_8_8192_20261226 \
  --dry-run --max-tokens 8192 --timeout 600 --workers 1 \
  --pairs deepseek:diag zhipu:diag zhipu:zeros ark:zeros moonshot:eye moonshot:max moonshot:mean moonshot:ones
/d/Python312/python.exe scripts/llm_pilot_migrate.py \
  --output-dir results/llm_pilot_rerun_8_8192_20261226 --summarize-only
```

LLM 试点 handler 子集接回验证（离线，不调用 LLM API；先由冻结 raw 生成两 spec，再各跑一次 120 秒，完整 Docker 命令与审计命令见报告 10.2.11 节）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
/d/Python312/python.exe scripts/llm_pilot_to_fuzzer.py build
```

需求语义进入生成器小实验（离线，不调用 LLM API；3 个确定性探针 + 3 arm ×2 seed 共 6 次 120 秒运行 + AST 审计，完整 Docker/审计命令见报告 10.2.12 节和 [notes/requirement-semantics-experiment.md](notes/requirement-semantics-experiment.md)）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
/d/Python312/python.exe -m py_compile scripts/arraydiff_subset_hook/sitecustomize.py \
  scripts/arraydiff_subset_hook/requirement_semantics.py scripts/requirement_semantics_probe.py \
  scripts/analyze_requirement_semantics.py
```

需求语义固定轮次 ×10 种子对照（离线，不调用 LLM API；3 arm ×10 seed ×6 轮共 30 次，分两批各约 43/37 分钟；默认脚本只跑首批 5 种子，完整参数见报告 10.2.13 节）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
# 首批 5 种子（3 arm ×5 seed ×6 轮，15 次）
bash scripts/run_requirement_semantics_fixed_rounds.sh
# 追加 5 种子并聚合全部 30 次（复用首批结果）
ARRAYDIFF_FIXED_SEEDS="20261230 20261231 20270101 20270102 20270103" \
  bash scripts/run_requirement_semantics_fixed_rounds.sh
```

## 干净环境复现检查

2026-12-24 在全新容器和全新输出目录中运行了官方示例与 FFT 子集 b10 冒烟（不覆盖既有主实验结果）：

| 检查 | 参数 | 运行 ID | `statistics.csv` time | 测试数 | 无效测试数 | 候选差异 |
|---|---|---|---:|---:|---:|---:|
| 官方示例 | `-b 10 -i 5 -m 10` | `ga_5S5fa6zl` | 61.63 | 21 | 0 | 0 |
| FFT 子集冒烟 | `-b 10 -i 5 -m 10` | `ga_5AdkG5CK` | 52.42 | 21 | 0 | 2 |

两次运行退出码均为 0，21 个测试的两版本 `result.txt` 共 42 个全部为 `1`，无 error/traceback；FFT 运行生成 11 个 FFT API（b10 不代表 16 个全覆盖）。2 条候选差异均为 `np.fft.fft2(a47, norm='forward')`（`a47` 含 `np.inf`），与 [triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md](triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md) 中记录属于同类跨版本非有限值模式差异，2026-12-27 归因为已知上游实现变更/环境差异（PR #25536，非 bug），不视为新 bug。完整命令与输出见报告 4.4、10.2.6 节和 [notes/command-log.md](notes/command-log.md)。

2026-12-26 交付前脱网复检：在全新容器、全新输出目录 `results/clean_env_check_20261226/`、`--network none` 下复跑官方示例、FFT 子集 b10 与固定轮次 3 轮 pilot（`baseline`、seed `20261225`、`-b 300`），三次退出码均为 0，测试数 21/21/32、invalid 均 0，两版本 `result.txt` 全部为 `1`，无 error/traceback；三项均未生成候选差异（固定轮次 pilot 审计 `unexpected_np_calls` 为空、`candidate_bug_rows=0`），不改变既有 65 条环境差异统计。命令、日志与结果见 [notes/command-log.md](notes/command-log.md) 和报告 10.2.6 节。

## 相关文档

- 完整报告：[report/report.md](report/report.md)
- 实验汇总：[notes/fft-experiment-summary.md](notes/fft-experiment-summary.md)
- 命令日志：[notes/command-log.md](notes/command-log.md)
- LLM 最小试点协议：[notes/llm-pilot-protocol.md](notes/llm-pilot-protocol.md)
- LLM 试点 handler 子集接回验证：[notes/llm-pilot-fuzzer-validation.md](notes/llm-pilot-fuzzer-validation.md)
- 需求语义进入生成器小实验（含固定轮次 ×10 种子对照）：[notes/requirement-semantics-experiment.md](notes/requirement-semantics-experiment.md)
- 已知差异正对照基准（2026-12-27）：[notes/known-diff-positive-control.md](notes/known-diff-positive-control.md)
- 运行机制笔记：[notes/fuzzer-mechanics.md](notes/fuzzer-mechanics.md)
- Issue 草稿与状态：[notes/issue-draft-fft-out-wrong-shape-broadcast.md](notes/issue-draft-fft-out-wrong-shape-broadcast.md)
- 上游 issue：<https://github.com/numpy/numpy/issues/33824>
- 关联 PR（均已关闭未合并）：<https://github.com/numpy/numpy/pull/33826>、<https://github.com/numpy/numpy/pull/33827>
- 官方 artifact：<https://zenodo.org/records/19312972>
