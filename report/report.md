# ArrayDiff L3 复现与扩展报告

> 状态：定稿（2026-12-26；2026-12-27 增补 5.8.6 字段级分析、5.8.7 定向重采样及追加重复至 n=4、5.9 已知差异正对照基准、#25536 源码级归因更新与 #33824 本地影响分析与回复发布；2026-12-28 增补默认 216 API 池 b1800/b36000 缩放验证、5.6.1 节 10 小时单次运行结果、triage 总览/附录与 `np.linalg.solve` API 变更记录；其后追加 5 次 b1800 重复、汇总 6 次 b1800 方差与候选根因，并新增 `np.ldexp` 类型提升差异记录；2026-12-30 复核 3 条待确认 FFT triage 记录并同步状态：`device=`/`out=` 为 NumPy 2.0 有意 API 新增（非缺陷），空 `axes` 已知上游问题已随 PR #33654/#33840 进入 NumPy 2.6.0（弃用警告/`irfft*` ValueError），待确认归零；并同步 #33824 上游状态复查（open/Backlog、5 条评论，2026-12-27 维护者新增反馈要求不要复制 LLM 文本，尚无新的技术结论或维护者确认））
>
> 论文：*LLM-Assisted Input-Requirement-Aware Differential Testing of Array Programming Frameworks*，FSE 2026（PACMSE Vol. 3, pp. 3510–3533），DOI：<https://doi.org/10.1145/3808162>
>
> 作者：WangVitaminC；日期：2026-12-26（2026-12-27 增补 5.8.6 字段级分析、5.8.7 定向重采样及追加重复至 n=4、5.9 已知差异正对照基准、#25536 源码级归因更新与 #33824 本地影响分析与回复发布；2026-12-28 增补默认 216 API 池 b1800/b36000 缩放验证与 10 小时单次运行结果，并追加 5 次 b1800 重复汇总 6 次方差；2026-12-30 复核 3 条待确认 FFT triage 记录、同步状态并复查 #33824 上游状态）

## 0. 复现边界与复现矩阵

本项目的性质应准确表述为：**L3——ArrayDiff 测试引擎与差分测试流程的部分复现；L3+——FFT API 类别扩展、契约探测与上游问题核验；另附 LLM 需求迁移轻量最小试点、handler 子集接回验证、需求语义进入生成器小实验及其固定轮次 ×10 种子对照**。它不是论文全量复现：前序 37 次 fuzzer 实验未调用 LLM API；2026-12-25 另完成 5 个国产 OpenAI 兼容模型 × 16 个 Octave API 的单提示词需求迁移试点（80 对、424,752 tokens；2026-12-26 又对其中 8 条截断在 `max_tokens=8192` 下补跑 8 次，全部合法、51,028 tokens，见 5.8.4 节），随后将试点映射与共识输出转为 handler 子集 spec，完成 2 次 120 秒脱网小预算接回验证（无 LLM API 调用、0 候选），并完成 3 arm × 2 seed 共 6 次 120 秒脱网“需求语义进入生成器”小实验（内存 patch 预设有界规则，无 LLM API 调用、0 候选）；随后为消除墙钟截断导致的轮次漂移，新增可选 `ARRAYDIFF_MAX_ROUNDS`，完成 3 arm ×10 seed ×6 轮共 30 次脱网固定轮次对照（1680 tests、12 个两侧同错 invalid、0 候选、0 次 LLM API 调用；首批 5 种子 2026-12-25，追加 5 种子 2026-12-26）。上述 37 次 fuzzer 与 handler 实验均未调用 LLM API；2026-12-26 另完成官方 `api_matcher.py` 的 `deepseek-flash` 单 API（`sin`）、单模型 16 API 标定，以及 5 模型 ×16 API 批量（5 个模型完整：4 个完整模型 330 次请求、1,080,121 tokens、64/64 YAML、映射 64/64 与官方参考一致、YAML 完全一致 27/64；`kimi-k3` 经节流重跑与充值后补齐缺失 5 个 API，两阶段合并 80 次成功响应、206,432 tokens、16/16 YAML、映射 16/16 一致、YAML 完全一致 7/16；5 模型合计 80/80 YAML、映射 80/80 一致、YAML 完全一致 34/80、成功响应 1,286,553 tokens；`zeros.yaml` 仍不可解析待确认）；首轮 5 模型批次遇 502 故障后重试，全部批次累计消耗 1,521,751 tokens（含失败/重试与预检），连同此前单 API/单模型累计 1,709,176 tokens；2026-12-27 另经用户批准完成 2 模型 ×4 API 定向重采样 n=4（`deepseek-flash`/`qwen3.8-flash` × `mean/diff/diag/reshape`；既有基线 + 3 次重采样分别 50/49/50 次请求、159,878/145,393/157,071 tokens，合计 149 次请求、462,342 tokens、24/24 YAML 且映射一致、0 拦截；离线字段级逐次 3/8、4/8、3/8 复现基线全部主要结构类别，严格同集合 2/8、3/8、3/8，n=4 中仅 `deepseek:mean` 三次重采样均严格同集合，按预注册规则倾向 H2 采样方差，n=4 探索性），5 模型批次及全部定向重采样累计 1,984,093 tokens（其中定向重采样 462,342），连同单 API/单模型官方 `api_matcher.py` 累计 2,171,518 tokens。该标定仍不是论文原始 5 模型或 RQ1 全量复现，也未运行 5 个框架对、5 个原始模型和 10 小时预算下的完整实验。2026-12-28 另在默认 216 API 池、单一框架对、无 FFT 扩展下完成 6 次 b1800（原始 1 次 + 追加 5 次重复）与 1 次 36000 秒（10 小时）单次缩放运行（见 4.6/5.6.1 节），用于预算缩放与默认池覆盖验证，不是论文原 5 个框架对/5 个模型 10 小时全量复现，也不计入前序 37 次主统计。

结果口径（避免把候选数误读为 bug 数）：**37 次有效运行 → 9483 个测试 → 69 条候选差异（68 有效 / 1 无效）**：37 次统计内 63 条为 `np.inf` 输入下的跨版本 NaN/Inf 模式差异（triage 记录连同干净环境检查的 2 条共 65 条同类记录，2026-12-27 经源码级核对归因为 NumPy 2.0 PR #25536 的 C→C++ pocketfft/gufunc 重构，属已知上游实现变更/环境差异，非 bug），5 条为默认 216 API 池候选（4 条已知上游问题 + 1 条有意 API 变更），1 条为比较器误报。依次经有效/无效输入差异复核后，**本项目新确认 bug 数为 0**；`numpy/numpy#33824` 已提交但仍待上游确认（截至 2026-12-30 复核共 5 条评论（open/Backlog、无 labels/assignees/milestone、updated_at=2026-12-27T17:05:32Z）：2026-12-24 维护者 ngoldbaum 评论质疑 issue 文本疑似 AI 生成且缺少真实影响分析，2026-12-25 第三方用户 yassinox-uz 评论“Indeed, well spotted.”同意该批评（非维护者确认），2026-12-27T06:51:24Z 本项目已发布回复 [comment 8114234529](https://github.com/numpy/numpy/issues/33824#issuecomment-8114234529)，2026-12-27T13:01:49Z 维护者 ngoldbaum 新增反馈 “Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户 yassinox-uz 回复同意该反馈（comment 8125763432，非技术确认）；尚无新的技术结论或维护者确认；关联 PR #33826、#33827 均被关闭未合并，未确认也未否认）。2026-12-27 本地 24 用例影响探测未观察到接受错误形状 `out` 导致数值错误、越界写或内存破坏，分类更新为 API 契约/形状校验问题（待上游确认），不表述为“疑似真实 bug”，也不宣称已确认 bug。LLM 试点的 2 次接回验证、6 次需求语义 120 秒小实验及 30 次固定轮次 ×10 种子对照均独立于 37 次主统计，不改变上述数字与 bug 口径。2026-12-28 默认 216 API 池 b1800 6 次（原始 1 次 + 追加 5 次重复）独立统计：3,734 tests（其中 repeat5 `statistics.csv` 计 679、磁盘存储 678 对结果，差 1 为官方计数口径/待确认）、301 invalid（292 两侧同错、9 两侧不同错）、51 条 raw candidates（`np.delete` 24、`np.diagflat` 16、`np.trunc`/`np.ceil` 6、`np.linalg.solve` 4、`np.ldexp` 1），均为已知上游问题/有意 API 变更/设计差异，新确认 bug 0；10 小时单次运行独立统计：10,199 tests、1,871 invalid、85 条 raw candidates（去重 5 类根因：`np.diagflat` 25、`np.delete` 16、`np.trunc` 12、`np.ceil` 2、`np.linalg.solve` 30），均为已知上游问题/有意 API 变更，新确认 bug 0；2026-12-28 另完成默认池 b900 单次运行（`ga_Qif3lo6w`，`round=14, time=958.7, test_count=254, invalid_test_count=5`，5 invalid 均两侧同错：4 `Singular matrix` + 1 `Series must have maximum degree of at least 1.`，0 raw candidates，覆盖 196/214（91.6%），0.26494 tests/s），同样独立统计、新确认 bug 0，不改变 37 次统计。

### 0.1 一页速览与流程/漏斗图（2026-12-26）

| 模块 | 状态 | 关键数字 | 解释边界 |
|---|---|---|---|
| 官方 artifact / baseline | 已复现 | 2,771,009 个文件校验；3 组官方示例；NumPy-27902 核验 | 基线可加载/可运行，不等于全量复现 |
| 差分测试主统计 | 已复现并扩展 | 37 次有效运行、9483 tests、69 候选（68 有效/1 无效）、新确认 bug 0 | 63 条 `np.inf` 已知上游实现变更/环境差异（PR #25536 C→C++ pocketfft）+ 5 条默认池已知问题/API 变更 + 1 条比较器误报；记录共 65 条 `np.inf`（含干净环境 2 条） |
| 默认 216 API 池缩放验证（2026-12-28） | 已完成 b1800 ×6 + 单次 10 小时 + b900 单次 + b600 ×3 | b1800 ×6（1 原始 + 5 重复）：622.33 ± 78.76 tests、35.67 ± 4.63 rounds、50.17 ± 7.81 invalid、51 raw candidates（delete 24、diagflat 16、trunc/ceil 6、solve 4、ldexp 1）、并集覆盖 203/214（94.9%）；b900 单次 254 tests、14 rounds、5 invalid（均两侧同错）、0 raw candidates、覆盖 196/214（91.6%）、0.26494 tests/s；b36000 10,199 tests、599 rounds、1,871 invalid、85 raw candidates（5 类根因）、覆盖 203/214（94.9%） | 单一框架对、默认 216 API 池、无 FFT 扩展；b1800、b900 与 10 小时为独立缩放运行，不计入 37 次主统计；10 小时仍为单次运行，新确认 bug 0；repeat5 statistics 计 679、磁盘存储 678 对（官方计数口径/待确认）；非论文原 5 框架对/5 模型 10 小时全量复现 |
| FFT 扩展与契约探测 | 已扩展 | 16 个 FFT handler；178 个 `out=` 用例 × 3 版本；`#33824` 已提交 | `#33824` 为 API 契约/形状校验问题（待上游确认）；本地 24 用例影响探测未见数值错误/越界写；不宣称新 bug |
| LLM 最小试点 | 可行性试点 | 5 个国产模型 ×16 Octave API =80 对；424,752 tokens；schema 72/80；合法输出映射 72/72；8 条截断在 8192 下补跑 8/8 合法（51,028 tokens，新采样） | 单提示词单次采样，非官方多阶段 `api_matcher.py` 或论文原 5 模型；补跑不替换 4096 主口径 |
| LLM 官方 `api_matcher.py` 标定 | 单 API + 单模型 + 5/5 模型批量 + 定向重采样 n=4 | `deepseek-flash` ×`sin` 3 次/4,719 tokens；×16 API 86 次/182,706 tokens；5 模型 ×16 API 批量 5 个模型完整（4 个完整模型 330 次/1,080,121 tokens、64/64 YAML、映射 64/64 一致、27/64 完全一致；`kimi-k3` 两阶段合并 80 次成功响应/206,432 tokens、16/16 YAML、映射 16/16 一致、7/16 完全一致），合计 410 次成功响应、80/80 YAML、映射 80/80 一致、34/80 完全一致、1,286,553 tokens；2026-12-27 离线字段级分析（可解析 79/80）：基础字段 79/79、optional_parameters 集合 57/79、需求名称 F1 0.879518、type 一致 97.26%、描述精确一致 41.1%；定向重采样 n=4（基线 + 3 次，合计 149 次请求/462,342 tokens、24/24 YAML、映射 24/24 一致、0 拦截）：逐次 3/8、4/8、3/8 复现基线全部主要结构类别（严格同集合 2/8、3/8、3/8），三次均严格同集合仅 `deepseek:mean`（倾向 H2）；5 模型批次及全部定向重采样累计 1,984,093 tokens（连同单 API/单模型 2,171,518 tokens） | 国产模型非论文原 5 模型；Octave 7.3.0 非 10.1.0；`temperature=1.0` 单次采样；首轮 502 根因待确认；`zeros.yaml` 不可解析待确认；Moonshot 补跑前后余额均 9.8709 元（可能账单延迟）；字段级描述仅统计字面精确一致率，不作语义判定；定向重采样仅 2 模型 ×4 API、n=4 探索性，不改变主口径 |
| 需求语义固定轮次实验 | 机制/合规性 | 30 次 ×56 tests=1680 tests；0 候选；12 个两侧同错 invalid | 零事件下限效应明显（运行率 95% 单侧上界约 9.50%），不能推断检出效果 |
| 已知差异正对照基准 | 阳性对照管线验证 | 2 arm ×5 seed ×12 轮=10 次、各 104 tests/0 invalid；baseline 目标类命中 4/5、12 事件，`trigger_aware` 5/5、61 事件、3/3 类；`trunc` 5/5 vs 0/5；未分类 0 | 人为构建 `trigger_aware`，仅 5 种子单一 API 子集；不宣称新 bug，不计入 37 次主统计 |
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

- 漏斗的含义：69 条候选不能直接读作 69 个 bug；其中 63 条在本统计内属于同一类 `np.inf` 已知上游实现变更/环境差异（PR #25536 C→C++ pocketfft/gufunc，1.26.4 旧 C 实现 vs 2.0.0+ C++ 实现，非 bug），另有 5 条为已知上游问题或有意 API 变更、1 条为比较器误报。`#33824` 来自固定 `out=` 契约探测，不在这 69 条候选漏斗内，分类为 API 契约/形状校验问题（待上游确认），本地影响探测未见数值错误/越界写。另 2026-12-28 默认 216 API 池 6 次 b1800 合计产生 51 条 raw candidates（`np.delete` 24、`np.diagflat` 16、`np.trunc`/`np.ceil` 6、`np.linalg.solve` 4、`np.ldexp` 1），10 小时单次运行产生 85 条 raw candidates（去重 5 类根因），二者均属已知上游问题/API 变更/设计差异（见 5.6.1 节），不计入上述 69 条漏斗与新确认 bug 口径。

| 论文内容 | 当前状态 | 证据 | 缺口 |
|---|---|---|---|
| 官方 artifact / baseline | 已复现 | 2,771,009 个文件校验；Docker 镜像与 3 组官方示例；NumPy-27902 核验 | — |
| RQ1 LLM 需求迁移 | 未完整复现；已完成官方 `api_matcher.py` 单 API、单模型 16 API 与 5 模型 ×16 API 批量（5 个模型完整）标定，以及轻量最小试点、handler 子集接回验证、需求语义进入生成器小实验与固定轮次 ×10 种子对照 | 2026-12-25：5 个国产模型 × 16 个 Octave API（80 对）单提示词迁移，schema 合法 72/80、映射正确 72/80，人工抽查 66/66 条 TP 描述语义一致；另 2 次 120 秒脱网 handler 子集验证（64 tests、0 invalid、0 候选、14/16 API 覆盖）；另 3 arm × 2 seed 共 6 次 120 秒脱网需求语义小实验（232 tests、0 invalid、0 候选，规则为预设有界操作化）；另 3 arm ×10 seed ×6 轮共 30 次脱网固定轮次对照（1680 tests、12 invalid 均两侧同错、0 候选）；2026-12-26 官方 `api_matcher.py`：`deepseek-flash` × `sin` 4,719 tokens、×16 API 182,706 tokens；5 模型 ×16 API 批量 5 个模型均完成（4 个完整模型 330 次请求、1,080,121 tokens、64/64 YAML、映射 64/64 一致、27/64 YAML 完全一致；`kimi-k3` 两阶段合并 80 次成功响应、206,432 tokens、16/16 YAML、映射 16/16 一致、7/16 YAML 完全一致；合计 80/80 YAML、映射 80/80 一致、34/80 YAML 完全一致）；另 2026-12-26 对 8 条截断补跑 `max_tokens=8192`，8/8 合法、51,028 tokens（新采样，仅敏感性）；见 4.8、4.9、5.8、5.8.1–5.8.5 节 | 官方 `api_matcher.py` 仅覆盖 16 个 Octave API 的国产模型标定：5 个模型完整，仍未运行论文原 5 模型/全量 RQ1 与完整 5 框架对；`zeros.yaml` 不可解析待确认，首轮 502 根因待确认；官方 fuzzer 原流程不读取 requirement，接回验证只覆盖映射/筛选接线与合规性，需求语义实验只验证预设规则进入 handler 采样，固定轮次 10 种子仍非严格 CRN；8192 补跑仅 8 次新采样、非配对，不替换冻结 4096 主口径，不产生 bug 结论 |
| 5 个框架对 / 5 个模型 / 10 小时预算 | 部分/未复现 | 仅 NumPy 2.2.2 vs 1.26.4 单一 CPU 框架对；b100/b600/b1800；另完成默认 216 API 池 6 次 b1800（1 原始 + 5 重复）与单次 b36000（10 小时）缩放运行 | 无 CuPy/GPU、Octave、跨架构框架对及 5 模型；非论文原 5 个框架对/5 模型 10 小时全量复现 |
| 差分测试与 triage | 已复现并扩展 | 37 次有效运行、9483 个测试、13 条 triage 记录（含 2026-12-28 新增 `np.linalg.solve` API 变更记录与 `np.ldexp` 类型提升差异记录，以及 2026-12-30 新增 T11 线性代数 6 条 SVD/eig 退化基候选与 2 条 eig 顺序差异候选两条非缺陷记录）；另 T11 定向 11-API 离线 CPU 探索（b480/r4 5 种子、b1800 5 种子，0 新确认 bug）与 30 次需求语义固定轮次 ×10 种子对照（1680 tests、0 候选） | 消融每组 3 次无种子重复并完成 5 种子 ×3 组固定种子运行，但跨配置不是严格配对（同种子第 0 轮部分内容共享、RNG 路径不同、墙钟截断轮次不同），未与基线配对，统计支撑仍有限；固定轮次对照仅消除需求语义小实验的墙钟截断，同种子各 arm 仍非严格 CRN |
| 新 API 类别扩展 | 已扩展 | FFT 16 个 handler、178 个固定契约用例 | 仅系统扩展一个 API 类别；LinAlg 仅作对照 |
| 上游工作 | 有提交与核验 | 已提交 #33824（截至 2026-12-30 复核 open/Backlog、5 条评论：维护者质疑 AI 文本/影响分析、第三方同意该批评、2026-12-27 本项目已发布回复 comment 8114234529，2026-12-27T13:01:49Z 维护者 ngoldbaum 新增反馈“Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户回复同意该反馈（comment 8125763432，非技术确认），尚无新的技术结论或维护者确认；关联 PR #33826/#33827 均关闭未合并）；本地 24 用例影响探测未见数值错误/越界写，分类更新为 API 契约/形状校验问题（待上游确认）；核实 #30909/#30910、#28824、#16477/#27783、#26766、#25914（`np.linalg.solve` 2.0 有意 API/广播变更）；源码级归因 #25536（C→C++ pocketfft/gufunc，已知上游实现变更/环境差异，非 bug） | #33824 尚待维护者确认，不是已确认新 bug |

## 摘要

本报告完成 ArrayDiff（FSE 2026）L3 部分复现与 FFT 扩展，不是论文全量复现（边界见第 0 节）。校验 Zenodo v2 artifact、运行 3 组官方示例并核验 NumPy-27902；为 FFT 类别新增 16 个 handler，在 NumPy 2.2.2 vs 1.26.4 上完成 b100 1 次、b600 3 次主实验，并开展 L3+ 增强实验（统一比较器 b600 ×5、b1800 FFT、LinAlg b600 对照）。统一比较器 b600 ×5 均覆盖 16/16 API，测试数 182.60 ± 14.22，候选差异 5 条且全部为 `np.inf` 输入下的跨版本非有限值模式差异（已知上游实现变更/环境差异，PR #25536，非比较器误报）；b1800 生成 458 个测试、3 条同类候选；LinAlg 对照 0 候选、4 个 invalid tests 两版本均为 `Singular matrix`。178 个 `out=` 用例确认 #30909 已修复，并提交 numpy/numpy#33824（截至 2026-12-30 复核 open/Backlog、无 labels/assignees/milestone、5 条评论、updated_at=2026-12-27T17:05:32Z；维护者质疑 AI 生成文本/缺影响分析，第三方用户同意该批评，2026-12-27T06:51:24Z 本项目已发布回复 comment 8114234529，2026-12-27T13:01:49Z 维护者 ngoldbaum 新增反馈 “Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户 yassinox-uz 回复同意该反馈（comment 8125763432，非技术确认），尚无新的技术结论或维护者确认；关联 PR #33826/#33827 均关闭未合并，待确认；2026-12-27 本地 24 用例影响探测未观察到数值错误、越界写或内存破坏，分类更新为 API 契约/形状校验问题，不再表述为“疑似真实 bug”）。另完成 3 次默认 216 API 池 b600 重复对照：测试数 288.00 ± 29.44、轮次 16.00 ± 1.73、覆盖官方清单均值 201.0/214 个 API 名（93.9%，并集 203/214），候选差异 2/3/0 共 5 条（去重 3 类：`np.delete` #28824、`np.diagflat` #16477/#27783 为 1.26.4 已存在且 2.x 已修复的已知上游问题；`np.trunc` #26766 为 NumPy 2.1 有意的 API 变更），无无效差异，非新 bug。另在 `--network none` 脱网条件下完成 3 组 600 秒机制消融，每组 3 次独立重复（共 9 次）：`RANDOM` 测试数 299.33 ± 39.26、候选 15 条（5.00 ± 3.61/次，均为同一类 `np.inf` 环境差异）；关闭语义检查 `-e` 测试数 299.33 ± 39.26、invalid tests 43.33 ± 4.73/次（合计 130 个，均为两侧相同输入错误）、候选 2 条（同为该类环境差异）；关闭 custom fitness `-n` 测试数 231.33 ± 83.86、候选 4 条（1.33 ± 2.31/次，同为该类环境差异）。9 次运行均覆盖 16/16 API。另完成固定种子 5 种子（`20261225`–`20261229`）×3 组共 15 次 600 秒离线机制消融：`RANDOM` 测试数 298.20 ± 35.25、候选 20 条（4.00 ± 1.87/次），`no_semantic` 测试数 274.40 ± 34.84、invalid tests 40.80 ± 7.09/次（合计 204 个，均为两侧同错）、候选 3 条（0.60 ± 0.89/次），`no_custom_fitness` 测试数 271.00 ± 51.00、候选 11 条（2.20 ± 1.64/次）；15 次均覆盖 16/16 API，34 条候选全部为同类 `np.inf` 已知上游实现变更/环境差异（PR #25536）并在隔离 NumPy 2.5.5 下与 2.2.2 一致。该批次不是严格配对设计：每个种子下 `RANDOM` 与 `no_custom_fitness` 第 0 轮共享 16/33 个相同内容测试（ID 不同），且官方墙钟截断仍导致同种子内三组轮次差 1–3。前序 37 次 fuzzer 实验 LLM API 调用和 token 成本均为 0；另于同日完成 5 个国产 OpenAI 兼容模型 × 16 个 Octave API 的轻量单提示词需求迁移最小试点（80 对、单次采样、424,752 tokens）：80/80 HTTP 成功、schema 合法 72/80、映射正确 72/80（schema 合法中 72/72），五家模型需求 P/R/F1 分别为 deepseek-flash 0.8824/0.8824/0.8824、qwen3.8-flash 0.8333/0.8824/0.8571、glm-5.3-flash 0.8824/0.8824/0.8824、doubao-seed-2-2-turbo-261215 0.9286/0.7647/0.8387、kimi-k3 0.6154/0.4706/0.5333；8/80 因 reasoning 耗尽 `max_tokens=4096` 截断，13 个 FP 均为参考标签边界族，66 条 TP 描述人工抽查全部语义一致。该试点本身不产生 bug 结论；另将映射与共识输出转为 handler 子集 spec，完成 2 次 120 秒脱网小预算接回验证（共 64 tests、0 invalid、0 候选、14/16 API 覆盖，`np.convolve`/`np.linalg.inv` 未被调用）：两次映射 16/16 一致且 handler 池相同，同种子下 31/32 测试文件字节一致；因官方 fuzzer 不读取 requirement，该验证只证明筛选接线与 API 合规性，不是 LLM 需求提升 fuzzer 效果的因果证据，也不改变 37 次主统计与“新确认 bug 数 0”的口径。进一步完成 3 arm × 2 seed 共 6 次 120 秒脱网需求语义进入生成器小实验（内存 patch 预设有界规则）：232 tests、0 invalid、0 候选；确定性探针与 fuzzer 审计确认已观测 mapped requirement 显式参数率 100%，但 aware arm 覆盖 10–14/16、baseline 15–16/16，样本不足以推断检出效果。随后新增可选 `ARRAYDIFF_MAX_ROUNDS` 固定轮次 hook，并以 3 arm ×10 seed ×6 轮共 30 次脱网对照消除墙钟截断（首批 5 种子 2026-12-25，追加 5 种子 2026-12-26）：30 次均完成 6 轮/56 tests，合计 1680 tests、12 个 invalid（均为两侧同错 `Singular matrix`）、0 候选、0 意外 NumPy 调用；`statistics.csv` time 均值 baseline 168.48 ± 48.60、reference_aware 148.44 ± 25.68、consensus_aware 159.38 ± 48.16 秒，覆盖 15.70 ± 0.48 / 15.20 ± 1.32 / 15.40 ± 0.97（满分 16），目标调用 321.30 ± 59.69 / 256.00 ± 42.00 / 278.10 ± 39.28/次；固定轮次消除墙钟轮次漂移，但同种子各 arm 仍非严格 CRN，10 种子仍不足以推断检出效果，仍不改变 37 次主统计与 bug 口径。另完成 2 arm ×5 seed ×12 轮脱网已知差异正对照（10 次均 104 tests/0 invalid）：baseline 目标类命中 4/5、12 条事件（`delete`/`diagflat`），`trigger_aware` 5/5、61 条事件、覆盖 3 类（`trunc` 5/5 vs 0/5），未分类 0；该人为构建的阳性对照仅验证追踪/分类管线，不产生 bug 结论，也不改变 37 次主统计与 bug 口径。上述工作不是论文 RQ1 原 5 模型/官方多阶段流程的复现。2026-12-28 另在不启用 FFT 扩展的默认 216 API 池上完成 1 次 36000 秒（10 小时）缩放运行（`ga_D20FRsiD`，`round=599, time=36031.78, test_count=10199, invalid_test_count=1871`），结果对 `(1,1)/(0,0)/(1,0)/(0,1)=8283/1871/44/1`，产生 85 条 raw candidates（shape 39、array_data 1、error_trigger 45），去重归因为 5 类：`np.diagflat` 25、`np.delete` 16、`np.trunc` 12、`np.ceil` 2、`np.linalg.solve` 30；均为已知上游问题或有意 API 变更（`solve` 对应 NumPy 2.0 PR #25914；`trunc`/`ceil` 对应 PR #26766），新确认 bug 为 0；a-side 测试覆盖官方清单 203/214（94.9%）；另有 6 次 b1800 默认池运行（原始 1 次 + 追加 5 次重复；`ga_Wi0ZKd1G`/`ga_yuAT26EZ`/`ga_9p2KQA3v`/`ga_zz2MSh11`/`ga_cJNpzrbr`/`ga_5z7ShD1a`）：测试数 622.33 ± 78.76、轮次 35.67 ± 4.63、invalid 50.17 ± 7.81、raw candidates 51 条（`np.delete` 24、`np.diagflat` 16、`np.trunc`/`np.ceil` 6、`np.linalg.solve` 4、`np.ldexp` 1），并集覆盖官方清单 203/214（94.9%）；repeat5 `ga_cJNpzrbr` `statistics.csv` 计 679 tests、磁盘存储 678 对结果（差 1 为官方 `test_count += 2` 早于空染色体跳过所致、具体被丢弃染色体未追踪，待确认）。b36000 相对 6 次 b1800 均值耗时 19.021×、测试数 16.388×、轮次 16.794×，测试速率下降 14.7%（相对 b600 均值 -39.4%），相对原始 b1800 单次则 -28.2%；b36000 测试速率 0.28306 tests/s 位于 b1800 6 次范围 0.22691–0.39409 tests/s 内，b1800 测试速率 CV 约 17.5%，原单次速率对比受运行间方差影响，不宜过度解读为长预算减速。raw candidates 高度重复于已知根因。该 10 小时运行为默认 216 API 池、单一框架对的单次缩放验证，不是论文原 5 个框架对/5 个模型 10 小时全量复现，也不计入前序 37 次主统计。

## 1. 引言与目标

### 1.1 论文与官方 artifact 简述

数组编程（array programming, AP）框架（如 NumPy、CuPy、Octave）广泛应用于科学计算，其 API 设计相对稳定，使不同实现（例如不同版本或不同框架）之间的差分测试成为可能。论文指出两个主要障碍：一是 API 具有类型约束和输入语义需求，现有测试生成方法难以持续生成合法输入；二是单元测试通常逐个测试 API，而 AP 框架共享核心的 N 维数组（ndarray）结构，修改一个 API 可能改变数组属性并破坏后续 API 的正确性。为此，作者提出 ArrayDiff：（1）从 216 个 NumPy API 收集输入语义需求，利用 LLM 将需求迁移到其他框架（论文用 5 个开源权重模型将需求迁移到 249 个 Octave API）；（2）提出输入需求感知的 API 调用生成器 IRA-ACG，生成满足语义需求的 API 调用；（3）结合随机（RA）和遗传（GA）搜索迭代进化 API 调用序列，并包含 NaN 语句移除与测试最小化；（4）对生成的测试做差分执行和差异 triage。

论文在 5 个 AP 框架对（两组 CuPy/NumPy、NumPy 2.2.2 vs 1.26.4、NumPy AMD64 vs ARM64、Octave 10.2.0 vs 9.4.0）上以 10 小时预算评估 ArrayDiff 及其消融版本，并与 TitanFuzz、Ghostwriter 对比。论文摘要报告 ArrayDiff 各变体检出 **47 个有效输入差异**和 **39 个无效输入差异**，其中 **23 个被确认为 bug 或文档问题**；语义感知的 RA 变体表现最好，TitanFuzz 检出 26 个有效差异（3 个为 ArrayDiff 未检出）和 40 个无效差异（15 个未检出），Ghostwriter 仅检出 1 个差异。官方 artifact（Zenodo v2）包含原型代码、RQ1/RQ2 原始结果、差异汇总文档、论文 PDF 和预构建的 NumPy 2.2.2/1.26.4 Docker 镜像；压缩包未提供 CuPy、Octave 等框架的运行镜像，也未提供 LLM API 凭据（相关配置需通过环境变量提供）。本报告第 2 节核验了该 artifact 的完整性与最小可运行性。

### 1.2 本项目 L3 目标与范围

- 目标与性质：在官方 artifact 基础上，对 ArrayDiff 测试引擎与差分测试流程做**部分复现**，并扩展到论文未覆盖的 **FFT API 类别**（16 个 handler），完成差分执行、triage，并争取提交上游 issue/PR；不等价于论文全量复现（见第 0 节复现矩阵）。
- L3+ 增强目标：在原始主实验之外，使用统一比较器补齐 5 次 b600 重复、1 次 b1800 FFT 运行和 1 次 LinAlg b600 对照，并在默认 216 API 池上完成 3 次 b600 重复、6 次 b1800（1 原始 + 5 重复）及 b36000（10 小时单次）缩放验证，以提高重复次数、预算跨度和 API 类别对照的完整性。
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
- 本节未覆盖：论文 RQ1 的 5 个原始模型 API 映射完整重跑、RQ2 全量实验与 5 个框架对复现、CuPy/GPU 与 Octave/跨架构环境搭建、`-b 86400` 量级长时间运行。2026-12-25 另做的轻量 LLM 最小试点见 4.8、5.8 节，不改变本节边界。
- 复现中发现 artifact 文档的小不一致：README 称 RQ2 为 “four experimental testing pairs”，但实际列出并存在 5 项（含 `numpy_archs`）；`rq2/` 还包含 README 未提及的两个 `run_results_*` 目录。
- 详细记录见 `notes/artifact-readme-notes.md`、`notes/command-log.md` 与 `notes/fuzzer-mechanics.md`。

## 3. FFT API 扩展设计

### 3.1 选择 FFT 的理由

本项目选择 **NumPy FFT API 类别**作为 L3 扩展，原因如下：

1. **补足论文未覆盖的 API 类别**：论文从 216 个 NumPy API 收集需求，内容集中在数组创建、操作和基础数学运算；官方 artifact 的默认 handler 池也没有启用 FFT 家族：`code/chromosome/manipulation_array.py:3312` 虽定义了 `FFT` 类，但 `code/chromosome/base.py:709` 中 `FFT(avm)` 的注册被注释掉，代码中也未定义 `ifft`、`rfft`、`fftn`、`fftfreq` 等 handler。将 FFT 家族作为新的 API 类别，可以在不改动论文框架对（NumPy 2.2.2 vs 1.26.4）的情况下检验 ArrayDiff 的需求感知生成与差分执行流程能否迁移到新 API。
2. **只依赖 CPU NumPy 环境**：16 个 FFT API 均可直接在官方 Docker 镜像的两个 NumPy 环境中运行，不需要 GPU/CUDA、CuPy 或 Octave，也不必新增框架镜像或 LLM API 调用，适合在本地完成端到端实验与复核。
3. **参数与契约空间丰富**：FFT API 具有 `n`、`s`、`axes`、`norm`、`out`、`axis` 等参数，涉及实数/复数 dtype、奇数与偶数长度、空输入、`np.inf`/`np.nan` 非有限值、长度为 1 的轴和广播等边界。这些既有适合随机/搜索式测试探索的组合，也有随机测试难以稳定命中的 `out=` 形状、别名、只读和连续性契约，便于同时开展序列级差分测试和固定用例契约探测。
4. **与论文关注点相呼应**：论文 RQ3 指出 Inf/NaN 等特殊值处理和参数误用是有效差异及已确认 bug 的重要来源；FFT 的非有限值传播和 `out=` 参数契约正好提供了针对这些类型的低成本 triage 样本，也便于将候选差异核实到最新版本和已有上游 issue。

需要说明的是，FFT 是论文 216 个 API 之外的新类别，因此本报告按同一指标口径报告扩展结果（候选、有效、无效差异、耗时、API 覆盖），但不会把 FFT 子集的差异数量与论文全量结果直接比较。

### 3.2 扩展的 16 个 FFT handler

- 1D：`FftForward`、`FftInverse`、`FftRealForward`、`FftRealInverse`
- 2D：`Fft2Forward`、`Fft2Inverse`、`Fft2RealForward`、`Fft2RealInverse`
- N-D：`FftNForward`、`FftNInverse`、`FftNRealForward`、`FftNRealInverse`
- shift：`FftShift`、`FftInverseShift`
- freq：`FftFreq`、`FftRealFreq`

实现位置：`scripts/arraydiff_subset_hook/fft_handlers.py`；运行时通过 `ARRAYDIFF_ENABLE_FFT=1`、`ARRAYDIFF_API_SUBSET=Fft` 启用。

非有限输入策略（2026-12-27）：新增 `ARRAYDIFF_FFT_NONFINITE_MODE=off|mark|filter`，默认 `mark`。`mark` 对静态创建代码直接含 `np.inf`/`np.nan` 的 FFT 输入在生成语句末尾追加 `# fft_nonfinite_input`；`filter` 在 `semantic_filter` 中排除这些变量；`off` 保持原行为。检测基于创建代码文本（含 `CreateFixedMultipleArraysBase` 子数组解析），不识别运行时派生的非有限值（如 `log(0)`、除以零）。离线确定性探测 `scripts/fft_nonfinite_input_probe.py`（后扩展至 62 项，含生成后静态审计 11 项）通过；固定种子 20261227 的 mark/filter 各 1 轮 pilot 均生成 16 tests、0 invalid。2026-12-27 为 `filter` 增加生成后 AST 静态审计：在 `DifferentPythonRunner.run`/`run_batch` 执行前检查生成代码，若 FFT 调用输入为静态直接含 `np.inf`/`np.nan` 的变量（包括选变量后创建语句被后续变异改写），保留生成文件、跳过执行并写入 `<run_dir>/fft_static_audit.jsonl`；被跳过测试不计 invalid 但仍计入 `test_count`，且不产生候选。仍不识别运行时派生非有限值。2026-12-27 按 L3+ 统一比较器配置完成 1 次带审计的离线 filter b600 对照（`ga_3vq7W5hZ`，13 轮、237 tests、0 invalid、0 候选，审计跳过 2 个测试、执行 235 个测试并覆盖 16/16 API，详见 8.5 节）。该策略未回填既有 37 次运行统计与 65 条 triage 记录。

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
- 预算：主实验 b100 为 100 秒、b600 三次均为 600 秒；L3+ 批次另含 4 次 600 秒 FFT、1 次 1800 秒 FFT 和 1 次 600 秒 LinAlg 对照（见 4.5 节）
- 随机种子：主实验、L3+ 与无种子消融未传入随机种子参数；固定种子消融批次传入 `ARRAYDIFF_SEED`（seed `20261225`–`20261229`）并设置 `PYTHONHASHSEED=0`
- 比较器：主实验 b100、b600、b600 repeat2 使用官方比较器；b600 repeat3 及整个 L3+ 批次开启 `ARRAYDIFF_COMPARE_FIX=1`

### 4.2 指标口径

- **候选差异**：`reports/bugs/bugs.csv` 中的行数。
- **有效差异**：核实为两版本真实输出差异（包含已知上游实现变更/环境差异；`np.inf` 模式下已归因 PR #25536，非 bug），不等同于已确认 bug。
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
  - 2026-12-27 新增可选 `ARRAYDIFF_FFT_NONFINITE_MODE=off|mark|filter`（默认 `mark`；`filter` 同时启用生成后 AST 静态审计，跳过违规测试并写 JSONL 日志）；既有 37 次运行使用加入该策略前的 hook 且未设置该变量，统计口径不变；带审计的 filter 仅用于 1 次验证性 b600 对照与 1 轮 pilot，尚未重跑主批次或消融
- 四次主实验使用相同参数 `-i 6 -m 16 -r /target`，仅预算、输出目录、运行名称和比较器开关不同：

| 运行 | 输出目录 | 预算参数 | 比较器修复 | 日志 | 运行 ID |
|---|---|---:|---|---|---|
| b100 | `results/main_fft_subset_b100` | `-b 100` | 关闭 | `results/main_fft_subset_b100_run.log` | `ga_EUlA3o5t` |
| b600 | `results/main_fft_subset_b600` | `-b 600` | 关闭 | `results/main_fft_subset_b600_run.log` | `ga_Csvz9Isu` |
| b600 repeat2 | `results/main_fft_subset_b600_repeat2` | `-b 600` | 关闭 | `results/main_fft_subset_b600_repeat2_run.log` | `ga_C2a61p9L` |
| b600 repeat3 | `results/main_fft_subset_b600_repeat3` | `-b 600` | 开启 | `results/main_fft_subset_b600_repeat3_run.log` | `ga_u7dVPgSK` |

- 重复方式：b600 共独立运行 3 次（b600、repeat2、repeat3）；由于该批次未传入随机种子参数，三次运行并非固定种子重复，而是同一配置的独立重复采样，因此按样本标准差（`ddof=1`）报告波动。
- 结果保存：每次运行的日志写入 `results/*_run.log`，完整输出目录包含 `reports/statistics.csv`、生成的测试和 `reports/bugs/`（如有）；`results/` 已被 `.gitignore` 忽略，不进入 git。
- 探测与复核：`scripts/fft_param_diff_probe.py` 与 `scripts/fft_out_contract_probe.py` 使用固定输入、无随机种子；NumPy 2.5.5 与 2.6.0rc1 安装在宿主临时目录并通过 `ARRAYDIFF_PROBE_NUMPY_PATH` 注入，不修改宿主 NumPy 环境。
- 完整可执行命令见 [10.2 核心复现命令](#102-核心复现命令)；所有命令、输出摘要和文件路径记录在 `notes/command-log.md`。

### 4.4 干净环境复现检查

为确认复现流程不依赖既有输出目录，2026-12-24 在全新 Docker 容器、全新输出目录中运行了两项小预算检查。该检查不覆盖既有主实验结果，也不计入表 1 和 b600 重复统计。

| 检查 | 参数 | 运行 ID | `statistics.csv` time | 测试数 | 无效测试数 | 候选差异 |
|---|---|---|---:|---:|---:|---:|
| 官方示例 | `-b 10 -i 5 -m 10` | `ga_5S5fa6zl` | 61.63 | 21 | 0 | 0 |
| FFT 子集冒烟 | `-b 10 -i 5 -m 10` | `ga_5AdkG5CK` | 52.42 | 21 | 0 | 2 |

- 两次运行退出码均为 0，日志分别保存为 `results/clean_env_check_20261224/example_b10_run.log` 与 `results/clean_env_check_20261224/fft_b10_run.log`；21 个测试的两版本 `result.txt` 共 42 个全部为 `1`，无 error/traceback。官方示例未生成 `reports/bugs/`；FFT 冒烟日志含 `[arraydiff-hook] FFT extension enabled (16 handlers)`。
- FFT 冒烟生成的 API 为 `fft2, fftfreq, fftn, fftshift, ifftn, ifftshift, irfft2, irfftn, rfft, rfft2, rfftn`（11 个；b10 冒烟不代表 16 个 API 全覆盖）。
- FFT 冒烟的 2 条候选差异来自 `ch_33qOnnOD` 与 `ch_X9qn2tYF`，测试均为 `np.fft.fft2(a47, norm='forward')`，输入 `a47` 为形状 `(8, 5)`、含 `np.inf` 的 `float64` 数组。两版本输出 `a49` 形状均为 `(8, 5)`、dtype 均为 `complex128`；NumPy 2.2.2 侧 NaN 37 个 / Inf 11 个，NumPy 1.26.4 侧 NaN 39 个 / Inf 11 个；位置 `[3,0]` 为 `inf-infj` vs `nan-infj`，位置 `[5,0]` 为 `inf+infj` vs `nan+infj`，`np.allclose(..., rtol=1e-7, equal_nan=True)` 返回 `False`。该差异与 6.3 节属于同一类跨版本非有限值输出模式差异，不是比较器 `inf+finite*j` 误报；2026-12-27 源码级核对后归类为已知上游实现变更/环境差异（PR #25536 C→C++ pocketfft/gufunc，非 bug），不视为新 bug，也不提交上游 issue。记录已补充至 `triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`。
- 检查命令见 [10.2.6 干净环境复现检查](#1026-干净环境复现检查)，完整命令与输出摘要见 `notes/command-log.md`。

2026-12-26 交付前脱网复检：在不存在的新目录 `results/clean_env_check_20261226/` 下以全新容器、`--network none` 复跑三项检查（官方示例、FFT b10 及固定轮次 3 轮 pilot），不覆盖既有结果：

| 检查 | 参数 / 配置 | 运行 ID | `statistics.csv` time | 测试数 | 无效测试数 | 候选差异 |
|---|---|---|---:|---:|---:|---:|
| 官方示例 | `-b 10 -i 5 -m 10` | `ga_NvE3Vrck` | 151.57 | 21 | 0 | 0 |
| FFT 子集 b10 | `-b 10 -i 5 -m 10` | `ga_cj26H1K0` | 147.50 | 21 | 0 | 0 |
| 固定轮次 pilot（`baseline`，seed `20261225`，3 轮） | `-b 300 -i 5 -m 8` | `ga_259Ricc5` | 177.76 | 32 | 0 | 0 |

- 三次退出码均为 0，两版本 `result.txt` 共 42/42/64 个全部为 `1`，无 error/traceback；固定轮次 pilot 日志包含 `random seed set: 20261225`、`LLM spec loaded`、`fixed round limit enabled: 3`，无 early-stop warning；审计 `unexpected_np_calls` 为空、`candidate_bug_rows=0`。
- 本次 FFT b10 生成 8 个 FFT API（`fftfreq, fftn, fftshift, ifft, irfft, rfft, rfftfreq, rfftn`），未生成候选差异；官方示例与固定轮次 pilot 亦未生成 `reports/bugs/`。单次 b10/pilot 的 `time` 高于 2026-12-24 检查，因未做性能对照且运行条件/负载未控制，仅作流程可完成性证据，不用于性能比较。
- 复检产物位于 `results/clean_env_check_20261226/`，命令与日志见 `notes/command-log.md`；本次未产生新候选，附录 A 的 65 条已知上游实现变更/环境差异记录不变。

### 4.5 L3+ 增强实验批次

为回应小预算、少量重复和单一 API 类别覆盖的局限，2026-12-24 在原始主实验之外新增 L3+ 批次。该批次由 `scripts/run_l3plus_experiments.sh` 顺序执行，共 6 次运行，批次日志 `results/l3plus_batch.log` 记录开始 18:15:06、结束 19:37:51，耗时约 83 分钟，6 次退出码均为 0；新增输出约 264 MB（位于被 `.gitignore` 忽略的 `results/`）。

| 运行 | 输出目录 | 预算 | Hook / 比较器 | 日志 | 运行 ID |
|---|---|---:|---|---|---|
| b600 r2 | `results/l3plus_b600_fix_r2` | `-b 600` | FFT 子集 + 比较器修复 | `results/l3plus_b600_fix_r2_run.log` | `ga_16HhhKrg` |
| b600 r3 | `results/l3plus_b600_fix_r3` | `-b 600` | FFT 子集 + 比较器修复 | `results/l3plus_b600_fix_r3_run.log` | `ga_z2p7J1F1` |
| b600 r4 | `results/l3plus_b600_fix_r4` | `-b 600` | FFT 子集 + 比较器修复 | `results/l3plus_b600_fix_r4_run.log` | `ga_lYyWcn8j` |
| b600 r5 | `results/l3plus_b600_fix_r5` | `-b 600` | FFT 子集 + 比较器修复 | `results/l3plus_b600_fix_r5_run.log` | `ga_WtF1Wm0Y` |
| b1800 | `results/l3plus_b1800_fix` | `-b 1800` | FFT 子集 + 比较器修复 | `results/l3plus_b1800_fix_run.log` | `ga_11rVp35e` |
| LinAlg b600 | `results/l3plus_linalg_b600_fix` | `-b 600` | `ARRAYDIFF_API_SUBSET=LinAlg` + 比较器修复 | `results/l3plus_linalg_b600_fix_run.log` | `ga_iW406Z7s` |

- 统一比较器：6 次均设置 `ARRAYDIFF_COMPARE_FIX=1`；FFT 运行设置 `ARRAYDIFF_ENABLE_FFT=1`、`ARRAYDIFF_API_SUBSET=Fft`。LinAlg 对照不启用 FFT 扩展，使用官方已有的 LinAlg handler 子集，用于检查同一 hook/比较器下其他 API 类别是否可运行并产生差异。
- 与主实验合并统计时，统一比较器 b600 共 5 次：b600 repeat3（原始主实验已开启修复）+ L3+ 的 r2–r5；原始 b100、b600、repeat2 仍单独保留为官方比较器主实验（表 1）。
- 正式运行前做过一次 LinAlg b10 预检（`results/l3plus_linalg_b10_pilot/ga_1lCCpaXK`，21 个测试，1 个 `np.linalg.norm`，无候选），用于确认 `ARRAYDIFF_API_SUBSET=LinAlg` 过滤生效。
- 批次命令见 [10.2.7 L3+ 增强实验批次](#1027-l3-增强实验批次)，详细日志摘要见 `notes/command-log.md`。

### 4.6 默认 216 API 池对照（2026-12-25）

为核对官方默认 API 池的覆盖规模与检出情况，2026-12-25 追加 3 次默认池 b600 独立重复运行：不设置 `ARRAYDIFF_API_SUBSET`、不启用 `ARRAYDIFF_ENABLE_FFT`，仅设置 `PYTHONPATH=/hook` 与 `ARRAYDIFF_COMPARE_FIX=1` 以沿用同一比较器修复；其余参数与主实验一致（`-b 600 -i 6 -m 16`）。输出目录分别为 `results/default_api_b600`、`results/default_api_b600_repeat2`、`results/default_api_b600_repeat3`，运行 ID 分别为 `ga_DIFm0qg0`、`ga_FHJ6wJMe`、`ga_iT2e3Exi`，日志分别为 `results/default_api_b600_run.log`、`results/default_api_b600_repeat2_run.log`、`results/default_api_b600_repeat3_run.log`，命令见 10.2.8 节。

- 三次运行均使用镜像内官方 `library_data/numpy_functions.csv` 定义的 216 行（去重后 214 个名称）目标 API 清单，不涉及新增 handler；用于回答“默认池在 600 秒内能覆盖多少 API、会出现什么差异”，与 FFT 子集结果分开统计。

2026-12-27/28 在同一默认池配置下继续做预算缩放验证：共 6 次 b1800，包括原始 1 次（`results/default_api_b1800`，运行 `ga_Wi0ZKd1G`，`round=41, time=1809.25, test_count=713, invalid_test_count=54`，16 条 raw candidates，169 MiB / 8,797 文件）及 2026-12-28 顺序追加的 5 次重复（repeat2：`results/default_api_b1800_repeat2`，`ga_yuAT26EZ`，`round=36, time=1848.18, test_count=628, invalid_test_count=56`，5 条 raw candidates，133.1 MiB / 7,690 文件；repeat3：`results/default_api_b1800_repeat3`，`ga_9p2KQA3v`，`round=28, time=2168.30, test_count=492, invalid_test_count=36`，4 条 raw candidates，81.7 MiB / 6,011 文件；repeat4：`results/default_api_b1800_repeat4`，`ga_zz2MSh11`，`round=37, time=1848.03, test_count=645, invalid_test_count=54`，7 条 raw candidates，111.6 MiB / 7,907 文件；repeat5：`results/default_api_b1800_repeat5`，`ga_cJNpzrbr`，`round=39, time=1851.43, test_count=679, invalid_test_count=55`，12 条 raw candidates，149.8 MiB / 8,347 文件（磁盘实际 678 对结果，统计 679，差 1 见 5.6.1 节）；repeat6：`results/default_api_b1800_repeat6`，`ga_5z7ShD1a`，`round=33, time=1840.71, test_count=577, invalid_test_count=46`，7 条 raw candidates，118.1 MiB / 7,075 文件；repeat2–4 于 2026-12-28T19:00:10–20:38:04 +08:00、repeat5–6 于 2026-12-28T21:17:59–22:19:41 +08:00 完成，退出码均为 0）；2026-12-28 22:31:52–22:48:00 +08:00 另完成 1 次 b900（`results/default_api_b900`，运行 `ga_Qif3lo6w`，`round=14, time=958.7, test_count=254, invalid_test_count=5`，0 条 raw candidates，40.0 MiB / 3,059 文件，日志 `results/default_api_b900_run.log` 与 `results/default_api_b900_run_status.log`，退出码 0）；以及 1 次 b36000（10 小时；`results/default_api_b36000`，运行 `ga_D20FRsiD`，`round=599, time=36031.78, test_count=10199, invalid_test_count=1871`，85 条 raw candidates，4,460.2 MiB / 126,857 文件；容器 `e49db7a7aa64`，2026-12-28 08:42:43–18:43:17 +08:00，退出码 0）。所有运行均不设置 `ARRAYDIFF_API_SUBSET`/`ARRAYDIFF_ENABLE_FFT`，仅启用 `ARRAYDIFF_COMPARE_FIX=1`，日志分别为 `results/default_api_b1800_run.log`、`results/default_api_b1800_repeat{2,3,4,5,6}_run.log`、`results/default_api_b900_run.log`、`results/default_api_b36000_run.log`，重复批次状态见 `results/default_api_b1800_repeats_run_status.log`，命令见 10.2.8 节；统计与候选分析见 5.6.1 节。上述运行是默认池预算缩放验证，不计入前序 37 次主统计。

### 4.7 机制消融实验（2026-12-25）

为区分语义检查、搜索算法和 custom fitness 的作用，在 FFT 16 API 子集上完成 3 组 600 秒机制消融，每组 3 次独立重复（首轮 + repeat2 + repeat3，共 9 次）。Artifact 的 `__main__.py` 原生支持 `-a RANDOM`、`-e/--no_semantic`、`-n/--no_custom_fitness`，因此无需修改官方代码或调用 LLM API。三组均设置 `PYTHONPATH=/hook`、`ARRAYDIFF_ENABLE_FFT=1`、`ARRAYDIFF_API_SUBSET=Fft`、`ARRAYDIFF_COMPARE_FIX=1`，并额外加 Docker `--network none` 验证脱网可运行；基线为 5 次统一比较器 b600 FFT 运行（MOSA + 语义检查 + custom fitness）。

| 配置 | 额外参数 | 输出目录 | 日志 | 运行 ID（首轮 / repeat2 / repeat3） |
|---|---|---|---|---|
| RANDOM（关闭搜索式进化） | `-a RANDOM` | `results/ablation_random_b600`（重复加 `_repeat2`、`_repeat3`） | 同名 `_run.log` | `ga_KydMYn26` / `ga_b0rO7Tt6` / `ga_Bo2TfmW7` |
| no_semantic（关闭语义检查） | `-e` | `results/ablation_no_semantic_b600`（重复加 `_repeat2`、`_repeat3`） | 同名 `_run.log` | `ga_Sv3Wyy03` / `ga_5iQ7LJYE` / `ga_5xOVSA8q` |
| no_custom_fitness（关闭 custom fitness） | `-n` | `results/ablation_no_custom_fitness_b600`（重复加 `_repeat2`、`_repeat3`） | 同名 `_run.log` | `ga_0S5z1h8s` / `ga_cR56BZ44` / `ga_3b9RR8AA` |

- 批次脚本：`scripts/run_ablation_experiments.sh`，时间线 `results/ablation_batch.log`。支持 `_repeatN` 后缀 tag（如 `random_repeat2`），并支持可选 `ARRAYDIFF_SEED`（传入时同时设置 `PYTHONHASHSEED=0`，输出目录加 `_seed<seed>` 后缀）；9 次运行均退出码 0。
- 首次 `no_semantic` 运行（`results/ablation_no_semantic_b600_failed_ga_VaRmKNkl`，运行 134 秒后失败）在关闭语义约束后选到 0 维变量，FFT handler 的 `range(-ndim, ndim)` 为空导致 `IndexError: Cannot choose from an empty sequence`。已在 `scripts/arraydiff_subset_hook/fft_handlers.py` 为 1D/2D/N-D/real/shift handler 增加低维和 0 维防护后重跑；语义开启时这些分支不可达，因此不改变已有基线行为。
- 首轮与 repeat2/repeat3 共 9 次未传入固定种子，为独立采样；结果按均值 ± 样本标准差（`ddof=1`）报告，与基线 5 次样本不是配对设计，仍作为方向性证据，不用于显著性检验。

固定种子消融（2026-12-25 追加，5 种子 ×3 组）：`scripts/arraydiff_subset_hook/sitecustomize.py` 在导入测试代码前读取可选 `ARRAYDIFF_SEED` 并调用标准库 `random.seed`；`scripts/run_ablation_experiments.sh` 在设置 `ARRAYDIFF_SEED` 时同时传入 `PYTHONHASHSEED=0`，输出目录加 `_seed<seed>` 后缀。短预算冒烟（`-b 5 -i 4 -m 3 -n`，seed `20261225`）产出的 6 个测试 ID 与内容同可行性探针 `results/seed_probe_mosa_h0_a` 逐字节一致。使用 seed `20261225`、`20261226`、`20261227`、`20261228`、`20261229` 完成三组 600 秒运行，共 15 次，均退出码 0、`--network none`、日志各出现一次 `random seed set: <seed>`、均覆盖 16/16 API：

| 配置 | 5 次均值 ± 样本标准差（轮次 / 耗时 s / 测试数 / invalid 每 run / 候选每 run） | 候选合计 | API 覆盖 |
|---|---|---|---:|---:|
| `RANDOM` | 16.60 ± 2.07 / 619.69 ± 12.24 / 298.20 ± 35.25 / 0 / 4.00 ± 1.87 | 20 | 16/16 |
| `no_semantic` | 15.20 ± 2.05 / 621.46 ± 17.08 / 274.40 ± 34.84 / 40.80 ± 7.09 / 0.60 ± 0.89 | 3 | 16/16 |
| `no_custom_fitness` | 15.00 ± 3.00 / 622.12 ± 17.84 / 271.00 ± 51.00 / 0 / 2.20 ± 1.64 | 11 | 16/16 |

- 验证结论：同一种子在同一配置下可逐字节复现已完成轮次的测试（短预算冒烟/可行性探针）；但不同配置即使种子相同，三组第 0 轮测试 ID 两两交集为 0，按文件内容 SHA-256 检查每个种子下 `RANDOM` 与 `no_custom_fitness` 仍共享 16/33 个字节完全相同的测试（`no_semantic` 与二者交集按 seed 为 0/0、2/2、0/0、2/2、1/1），且官方墙钟预算仍会导致同一种子内三组轮次和测试数不同（同种子轮次差 1–3 轮）。因此固定种子只保证已完成轮次为严格前缀，不是严格 common random numbers 配对；该批次作为 5 种子方向性证据，不并入表 11 的 9 次无种子均值，也不做显著性检验。逐次明细见 5.7 节表 11b。

### 4.8 LLM 需求迁移最小试点设计（2026-12-25）

为在不改动官方 fuzzer、不产生 bug 结论的前提下初步观察国产模型的结构化需求迁移能力与调用成本，2026-12-25 在用户明确批准 80 次调用及费用预估后执行了一个冻结协议的轻量试点。协议与实现分别见 `notes/llm-pilot-protocol.md`、`scripts/llm_pilot_migrate.py`；完整原始记录与汇总输出在 `results/llm_pilot_20261225/`（gitignored）。

- **定位与边界**：试点是对论文 RQ1 需求迁移的**单提示词近似**，不是官方 `api_matcher.py` 的多阶段复现。官方脚本包含 API 匹配、代码等价证明、可选参数提取、需求迁移及逐项代码执行验证等多轮 LLM 调用；本试点仅用一次结构化 JSON 输出测量映射、需求抽取、schema 合法率和 token/延迟，不接 IRA-ACG/MOSA fuzzer，不产生新 bug 或差异结论。5 个模型均为国产 OpenAI 兼容模型扩展验证，**不是论文原始 5 个模型**（deepseek-chat/reasoner、llama-maverick、qwen3-14B/32B）。
- **模型与 API 矩阵**：5 个 provider × 16 个 Octave API = 80 个 `(provider, octave_api)` 对，每个对冻结为单次采样、`temperature=1.0`、`max_tokens=4096`、`stream=false`。Kimi `kimi-k3` 只接受 `temperature=1`。API key 仅从本机用户级环境变量读取，未写入脚本、日志、笔记或 git。

| provider | 模型 | 角色/说明 |
|---|---|---|
| DeepSeek | `deepseek-flash` | OpenAI 兼容接口扩展模型 |
| 阿里云百炼 | `qwen3.8-flash` | OpenAI 兼容接口扩展模型 |
| 智谱 | `glm-5.3-flash` | OpenAI 兼容接口扩展模型 |
| 火山方舟 | `doubao-seed-2-2-turbo-261215` | OpenAI 兼容接口扩展模型 |
| Moonshot | `kimi-k3` | OpenAI 兼容接口扩展模型；只接受 `temperature=1` |

- **冻结的 16 个 Octave API**：`sum`、`mean`、`sort`、`conv`、`zeros`、`ones`、`diag`、`reshape`、`transpose`、`all`、`diff`、`trace`、`max`、`eye`、`inv`、`sin`。参考 NumPy 映射为 `conv → convolve`、`inv → linalg.inv`，其余同名；参考需求覆盖 17 条取值受约束的可选参数（`sum.dim/type`、`mean.dim/vecdim/all/outtype/nanflag`、`sort.dim/mode`、`conv.shape`、`zeros.class`、`ones.class`、`all.dim`、`diff.k/dim`、`max.dim`、`eye.class`），由官方 Octave 文档与官方 RQ1 输出中跨模型一致项人工/规则冻结，不是新的人工标注研究。`description` 语义事后人工抽查，不纳入自动评分。
- **输入与输出**：输入为官方 Octave API YAML 原文 + 官方 `library_data` 中 215 个 NumPy API 候选（描述截断为 80 字符）。要求模型只输出一个严格 JSON 对象，包含 `octave_api`、`corresponding_numpy_api`（候选名或 `null`）、`parameters`、`optional_parameters`、`optional_parameter_requirements`（每项 `{name, type, description}`，`type ∈ {dynamic_range, static_range, none}` 且需覆盖全部可选参数）。解析顺序为直接 JSON → 去除 ```json 围栏 → 提取首尾大括号；网络错误/429/5xx 最多 3 次尝试（退避重试），格式错误或 `finish_reason=length` 不重试。
- **指标**：schema 合法率；映射准确率（分母 16，另报 schema 合法输出中的准确率）；需求 P/R/F1（只在 schema 合法输出上聚合，`TP` 定义为名称与 type 均与参考匹配，`recall = TP / 17`，schema 非法 API 的参考需求计入分母）；命中参考名称条目的 type 准确率；可选参数 requirement 覆盖率（描述性）；HTTP 成功数、重试次数、token 用量与延迟。费用以 API 返回 token 为事实数据，因未采集实时平台单价，只给出 token 总量与按保守混合单价折算的估算，以平台账单为准。
- **dry-run 估算与执行批准**：80 次请求；单提示词 14,992–16,591 字符（均值 15,637），按 3 字符/token 上界单次输入 ≤ 5,531 tokens；每家输入 ≤ 88,496、输出 ≤ 65,536 tokens，5 家合计上界 770,160 tokens；按 10/30/50 元每百万 token 混合单价估算上界约 7.7/23.1/38.5 元，预计实际明显低于 20 元；并发 4 预计 5–15 分钟。冻结标识：`catalog_sha256=600c24ecd25877642e2d2de457188b0ff8d74be2c2d6f957c10f525227826dd0`、`system_prompt_sha256=8336ee9f0340034317b0d27e2784c6e50234136738344b84129f96c07125086f`（`protocol.json`）。
- **下游 handler 子集接回验证设计（5.8.1 节）**：官方 fuzzer 运行时不读取 `library_data` YAML 或 requirement；需求语义硬编码在 `chromosome/manipulation_array.py`、`create_array.py` 的 handler 中。因此“接回 fuzzer”被界定为最小接线验证：由 80 条 raw 记录生成 `spec_reference.json`（参考映射 + 17 条参考需求）与 `spec_llm_consensus.json`（仅 schema 合法 provider 多数票映射与需求，保留票数/状态），在 `sitecustomize.py` 中按 spec 的 `handler_classes` **精确匹配**筛选 handler（保留 13 个创建 handler）；以固定种子 `20261225`、`PYTHONHASHSEED=0`、`--network none`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 120 -i 5 -m 8` 分别运行两轮，并审计 AST 级 API 覆盖、kwargs 使用、无效测试与候选差异。该设计不宣称自动重建 IRA-ACG，不修改官方 artifact/Docker，不调用 LLM API，不改变 37 次主统计与 bug 口径。
- **截断补跑设计（5.8.4 节，2026-12-26）**：经用户明确批准，仅针对原 80 对中 8 条 `max_tokens=4096` 截断的 `(provider, API)` 对，用独立输出目录 `results/llm_pilot_rerun_8_8192_20261226/`、脚本新增 `--pairs` 精确选择、单并发、`temperature=1.0`、`max_tokens=8192`、timeout 600 s 各补跑 1 次；不改写冻结目录，仅作预算敏感性。补跑提示词/系统提示词/目录哈希核对一致，仅 `max_tokens` 与操作 timeout 改变。`temperature=1.0` 下补跑是新采样而非原轨迹续写，因此不替换 4096 主口径、不作预算因果结论。

### 4.9 需求语义进入生成器的小实验设计（2026-12-25）

为检验冻结 spec 的 requirement 条目是否能实际约束官方 handler 的可选参数采样，2026-12-25 在只读分析并给出方案、用户确认后新增 `scripts/arraydiff_subset_hook/requirement_semantics.py`，由 `sitecustomize.py` 在 `ARRAYDIFF_REQUIREMENT_SEMANTICS=1` 时加载并读取 `ARRAYDIFF_LLM_SPEC_PATH`，在内存中 patch 现有 handler 方法；未修改官方 artifact/Docker 源码，未设置该开关时行为不变。完整协议、命令与结果见 `notes/requirement-semantics-experiment.md`，结果位于 `results/requirement_semantics/`（gitignored）。

- **规则定位**：规则在实现前按已展示方案确定为**预设有界操作化**，值域依据官方 RQ1 参考 YAML 描述与现有 handler 合法范围；不是官方多阶段 `api_matcher.py` 或通用 IRA-ACG 重建。
  - `dynamic_range`：参数显式出现，并从数组/形状相关合法范围采样。
  - `static_range`：参数显式出现并取固定合法集合。
  - `none`/缺失/未映射：保持官方默认采样。
- **映射规则**（仅对已冻结 16 个试点 API 的 handler）：`Sum`/`Mean`/`All`/`Max` + `dim`(dynamic) → 强制 `axis` 为 `0..ndim-1`（排除 `None`，0 维跳过；`inner_handle` 后重算 `out_shapes`/`out` metadata）；`Sort` + `dim`(dynamic) → `opts['axis']` 强制有效整数；`Convolve` + `shape`(static) → `opts['mode']` 强制 `"full"`/`"valid"`/`"same"`（排除 `None`）；`Diff` + `dim`(dynamic) → `opts['axis']` 强制有效整数，`Diff` + `k`(dynamic) → `opts['n']` 从 `range(0, max(1, shape[real_axis]*2))` 非空采样；共识额外 `Diag` + `k`(dynamic) → `self.k` 从 `range(-max(shape), max(shape)+1)` 非空采样；`Zeros`/`Ones`/`Eye` + `class`(static) 现有创建 handler 已始终输出 `dtype` 且限定 `Float64`/`Int64`，仅审计 `dtype_static`、不改采样；`sum.type`、`mean.vecdim/all/outtype/nanflag`、`sort.mode`、`reshape.…` 等保持未映射/默认。
- **受控验证设计**：
  1. 确定性 handler 采样探针 `scripts/requirement_semantics_probe.py`：在容器内固定 `Properties.TEST_LIBRARY="numpy"`、`SEMANTIC_CHECK=True`、`P_USE_OUT_VARIABLE=-1`，对 11 个映射 handler 各以 `seed+i`（`20261225+i`，`i=0..199`，共 200 样本）重设随机种子后构造并记录参数/值分布；二维 shape `(3,4)`/`(2,3)`，`Convolve` 使用一维 `(3,)`/`(4,)`。
  2. 端到端 3 arm ×2 seed：`baseline`（`spec_reference.json`，`ARRAYDIFF_REQUIREMENT_SEMANTICS=0`，仅 handler 筛选，与 5.8.1 同配置）、`reference_aware`（reference spec + 语义=1）、`consensus_aware`（consensus spec + 语义=1）；两个固定种子 `20261225`/`20261226`；均 `--network none`、`PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 120 -i 5 -m 8 -r /target`。每次运行后用 `scripts/llm_pilot_to_fuzzer.py audit` 做 AST 层 API/参数审计，再由 `scripts/analyze_requirement_semantics.py` 聚合。
- **固定轮次 ×10 种子设计（5.8.3 节）**：为消除 120 秒墙钟截断导致的轮次漂移，新增可选 `ARRAYDIFF_MAX_ROUNDS`：`sitecustomize.py` 读取正整数配置后仅 patch `ga.base.GA.is_end`，完成指定轮次即停；`-b` 保留为安全时间上限，若时间预算先于轮次达到则输出 `[arraydiff-hook] fixed round limit ... not reached; stopping at round ... due to time budget` 警告；未设置时行为不变。先运行 `baseline` seed `20261225`、3 轮、`-b 300` pilot（`ARRAYDIFF_FIXED_AUDIT=0`），再运行 3 arm ×10 seed（首批 `20261225`–`20261229`，2026-12-26 追加 `20261230`–`20270103`）×6 轮共 30 次，统一 `--network none`、`PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 600 -i 5 -m 8`；每轮均审计并由 `analyze_requirement_semantics.py` 汇总均值与样本标准差。首次审计发现官方 `Empty` 创建类为支持 `out` 的 handler 生成的 `np.empty` 被误记为意外调用，已将 `"np.empty"` 加入 `scripts/llm_pilot_to_fuzzer.py` 的审计 allowlist 并只重跑第一批 15 份审计（未重跑 fuzzer），追加批次使用修复后的审计；30 份审计均无意外 NumPy 调用。
- **边界**：同种子下各 arm 因随机数消耗不同不是严格配对；120 秒小样本只观察机制与合规性，不宣称检出提升或下降；固定轮次 ×10 种子对照消除了本轮墙钟轮次漂移，但同种子各 arm 的 RNG 消耗路径仍不同，10 个种子也不足以做显著性结论；不产生 bug 结论、0 次 LLM API 调用/0 token 成本，不计入 37 次有效运行统计，**新确认 bug 数仍为 0**。

## 5. 实验结果

### 5.1 主结果

表 1：b100 与三次 b600 主结果

| 运行 | 预算(s) | 墙钟耗时(s) | 完成轮次 | 测试数 | 含 FFT 测试数 | 覆盖 API 数 | 候选差异 | 有效差异 | 无效差异 | 备注 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| b100 (`ga_EUlA3o5t`) | 100 | 154.79 | 1 | 33 | 27 (81.8%) | 12/16 | 0 | 0 | 0 | 第 0 轮初始化已超预算，未进入演化 |
| b600 (`ga_Csvz9Isu`) | 600 | 605.20 | 8 | 152 | 146 (96.1%) | 16/16 | 0 | 0 | 0 | b600 第 1 次 |
| b600 repeat2 (`ga_C2a61p9L`) | 600 | 644.71 | 9 | 169 | 152 (89.9%) | 16/16 | 1 | 0 | 1 | 比较器对 `inf+finite*j` false positive |
| b600 repeat3 (`ga_u7dVPgSK`) | 600 | 641.06 | 11 | 203 | 183 (90.1%) | 16/16 | 1 | 1* | 0 | `np.inf` 输入下跨版本 FFT 输出差异，已知上游实现变更/环境差异（PR #25536，非 bug）；比较器修复已开启 |

\* repeat3 的 1 条有效差异是已核实的真实数组输出差异（NaN 模式在 2.2.x/2.5.5 与 1.26.4 间不同），2026-12-27 归因为已知上游实现变更/环境差异（PR #25536，非 bug），未提交 issue。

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
| 有效差异（含已知上游实现变更/环境差异） | 0, 0, 1 | — | — | 0–1 |
| 无效差异 | 0, 1, 0 | — | — | 0–1 |

- b600 三次合计 524 个测试，均覆盖全部 16 个 FFT API；总候选差异 2 条（有效 1 条，已知上游实现变更/环境差异，PR #25536，非 bug；无效 1 条）。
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

表 4 汇总论文、官方 artifact 差异文档与本项目实验的数量，便于区分不同口径。

| 来源 | 范围与预算 | 有效差异 | 无效差异 | 说明 |
|---|---|---:|---:|---|
| 论文 RQ2（摘要口径） | 5 个 AP 框架对，10 小时预算，5 次运行；ArrayDiff 各变体 | 47 | 39 | 摘要另报告其中 23 个被确认为 bug 或文档问题 |
| 官方 artifact 差异文档 | 5 个 AP 框架对，ArrayDiff/TitanFuzz/Ghostwriter 汇总 | 51 | 54 | 有效差异：24 仅 ArrayDiff、23 ArrayDiff 与 TitanFuzz 共同、3 仅 TitanFuzz、1 仅 Ghostwriter；无效差异：14 仅 ArrayDiff、15 仅 TitanFuzz、共同 25（按 RQ2 推得） |
| 官方示例（NumPy 2.2.2 vs 1.26.4） | 10/60/300 秒，各 1 次，默认 API 池 | 0 | 0 | 测试数 21/42/152；预算远小于论文实验 |
| 本项目 FFT 子集 b100 | 100 秒，1 次，16 个 FFT API | 0 | 0 | 33 个测试，覆盖 12/16 API |
| 本项目 FFT 子集 b600 | 600 秒，3 次独立重复，16 个 FFT API | 0/0/1\* | 0/1/0 | 测试数 152/169/203，三次均覆盖 16/16 API；有效差异 1\* 为已知上游实现变更/环境差异（`np.inf` 输入下跨版本 NaN 模式差异，PR #25536，非 bug） |
| 本项目 L3+ 统一比较器 b600 ×5 | 600 秒，5 次独立重复（含 repeat3），16 个 FFT API | 5\* | 0 | 测试数 169–203，均覆盖 16/16 API；5 条均为 `np.inf` 已知上游实现变更/环境差异（PR #25536，非 bug），无比较器误报 |
| 本项目 L3+ FFT b1800 | 1800 秒，1 次，16 个 FFT API | 3\* | 0 | 458 个测试，覆盖 16/16 API；3 条均为 `np.inf` 已知上游实现变更/环境差异（PR #25536，非 bug） |
| 本项目 L3+ LinAlg b600 对照 | 600 秒，1 次，8 个 `np.linalg` API | 0 | 0 | 186 个测试；`invalid_test_count=4`，两版本均 `Singular matrix`，非差异 |
| 本项目默认 216 API 池 b600 ×3（2026-12-25） | 600 秒，3 次独立重复，官方默认 API 池 | 2/3/0（共 5） | 0 | 测试数 271/322/271（288.00 ± 29.44）；官方清单去重 214 个名称覆盖 200/203/200 个（均值 93.9%，并集 203/214）；5 条候选去重 3 类：`np.delete` #28824、`np.diagflat` #16477/#27783（1.26.4 已知上游问题、2.x 已修复），`np.trunc` PR #26766（NumPy 2.1 有意 API 变更）；`invalid_test_count=2/9/8` 均双侧同错 |
| 本项目默认 216 API 池 b1800 ×6 / b36000（2026-12-27/28） | 1800 秒 6 次（1 原始 + 5 重复）；36000 秒（10 小时）1 次，官方默认 API 池 | 51 / 85（raw candidates） | 0 | b1800 ×6：3,734 tests（622.33 ± 78.76；repeat5 统计 679/磁盘 678，差 1 待确认）、214 rounds（35.67 ± 4.63）、301 invalid（292 同错 + 9 不同错）、测试速率 0.33167 ± 0.05797 tests/s（CV 17.5%）；51 raw = `np.delete` 24、`np.diagflat` 16、`np.trunc`/`np.ceil` 6、`np.linalg.solve` 4、`np.ldexp` 1，并集覆盖 203/214（94.9%）；b36000：10,199 tests、599 rounds、1,871 invalid（1,705 相同错误、166 不同错误）、覆盖 203/214（94.9%）；85 raw = `np.diagflat` 25、`np.delete` 16、`np.trunc` 12、`np.ceil` 2、`np.linalg.solve` 30，均为已知上游问题/API 变更/设计差异；b1800 与 10 小时单次运行不计入 37 次主统计 |
| 本项目 `out=` 契约探测 | 178 个固定用例 × 3 个 NumPy 版本 | — | — | flagged 用例数 60/36/36；属于补充契约探测，不计入差分执行候选统计 |

\* 带星号的有效差异均为已核实的真实数组输出差异（含已知上游实现变更/环境差异），不等同于已确认 bug；其中 repeat3、L3+ b600 ×5 的 5 条及 L3+ b1800 的 3 条均属同一类 `np.inf` 非有限值模式差异，不按独立 bug 计数；默认池 b1800 ×6 的 51 条与 b36000 的 85 条 raw candidates 均为已知根因（前者为 `np.delete` 24、`np.diagflat` 16、`np.trunc`/`np.ceil` 6、`np.linalg.solve` 4、`np.ldexp` 1，后者去重 5 类），并非独立 bug，亦不计入 37 次主统计。

口径与差异分析：

- **47/39 与 51/54 不是同一统计口径**。论文摘要/RQ2 的 47 个有效差异和 39 个无效差异是 ArrayDiff 各变体在 5 个框架对上的并集（跨变体、跨框架对去重）；artifact 的 `differences_with_valid_input.md` 则把基线的发现也纳入，因而 51 = 24（仅 ArrayDiff）+ 23（共同）+ 3（仅 TitanFuzz）+ 1（仅 Ghostwriter），其中 47 个来自 ArrayDiff。无效差异文档的 54 是 ArrayDiff 与 TitanFuzz 的并集；按论文 RQ2 的 54、15（仅 TitanFuzz）、14（仅 ArrayDiff）可推得共同 25 条。引用时必须注明来源，不能把 51/54 当作 ArrayDiff 单工具结果，也不能把 47/39 当作所有工具合计。
- **预算、API 范围和运行次数差异很大，不能直接比较检出能力**。论文使用 10 小时总预算、最多 216 个 NumPy API、5 个框架对，并报告 5 次运行统计；本项目主实验为 100/600 秒（L3+ 追加 1800 秒 FFT 与 LinAlg 600 秒对照；默认 216 API 池另做 6 次 1800 秒（1 原始 + 5 重复）与 1 次 36000 秒/10 小时单次缩放运行）、16 个 FFT API（默认池扩展至官方 216 API 清单）、单一框架对，且未固定随机种子。作为量级参考，论文表 4(c) 在 NumPy 2.2.2 vs 1.26.4 这一框架对上报告语义变体与 RA 的有效差异中位数为 6–7 条（GA 为 3、TitanFuzz 为 6、Ghostwriter 为 1），这是 10 小时全量 API 预算下的结果；本项目原始 b600 得到 0–1 条候选差异，L3+ 统一比较器 b600 每次 1 条、b1800 3 条，且均为同一类非有限值模式差异，与预算和范围相符，只能说明扩展流程可运行、各预算下可覆盖全部 16 个 API，不能据此判断 ArrayDiff 的差异检出率高低；默认池 6 次 b1800 合计 51 条 raw candidates、10 小时单次运行得到 85 条 raw candidates，但去重仅 5 类已知根因（b1800 另含 1 条 `np.ldexp` 设计差异），仍不能说明检出率。
- **差异性质与论文发现具有一致性**。论文 RQ3 将复核的 37 条差异分为 19 个已验证 bug、8 个 API 变更和 10 个误报，并指出 Inf/NaN 等特殊值处理复杂、容易触发差异；本项目在 FFT 子集中同样观察到跨版本非有限值差异和比较器对复无穷大的误报，且 `out=` 契约探测确认了已在 2.5.0 修复的 #30909、已知空 `axes` 问题族、2.6.0rc1 已修复的次要数值问题以及已提交的 #33824。搜索式测试更容易覆盖 API 序列，而固定契约探测更容易命中 `out=` 形状、广播等结构化边界，两类方法在 FFT 扩展中是互补的。
- **官方示例的 0 候选结果不代表失败**。三次官方示例预算只有 10–300 秒，远低于论文的 10 小时，且仅运行 3 次；它们的目的是验证 artifact 可加载、可执行及记录最小基线，而不是复现论文的差异检出数量。论文的 47/39/23 是 5 个框架对、长预算汇总的结果，本报告没有运行相应规模的 RQ2 全量实验，因此不对其做完整复现结论。
- **L3+ 提升了重复次数与预算跨度，但仍不改变量级结论**。5 次统一比较器 b600 均覆盖 16/16 FFT API，每次恰好出现 1 条 `np.inf` 非有限值模式候选；b1800 生成 458 个测试、3 条同类候选。该类差异在多次运行中重复出现，但属于同一类环境/实现差异，不能按 5+3 条独立 bug 计数；论文的全量差异数量仍远高于本项目的单一框架对子集实验。默认 216 API 池 6 次 b1800 合计得到 51 条 raw candidates（`np.delete` 24、`np.diagflat` 16、`np.trunc`/`np.ceil` 6、`np.linalg.solve` 4、`np.ldexp` 1），10 小时单次运行得到 85 条 raw candidates（去重 5 类已知根因），10 小时运行覆盖官方清单 203/214（94.9%）；b1800 ×6 并集也覆盖 203/214，但 51 条与 85 条均为已知上游问题/API 变更/设计差异，不是新 bug，也不改变“单一框架对、非论文 5 框架对全量复现”的边界。

### 5.5 L3+ 增强实验结果

#### 5.5.1 统一比较器 b600 ×5

表 5：统一开启 `ARRAYDIFF_COMPARE_FIX=1` 的 b600 ×5（含原始 repeat3 与 L3+ 新增 r2–r5）

| 运行 | 运行 ID | 墙钟耗时(s) | 完成轮次 | 测试数 | 含 FFT 测试数 | 覆盖 API 数 | 候选差异 | 有效差异 | 无效差异 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| repeat3 (`main_fft_subset_b600_repeat3`) | `ga_u7dVPgSK` | 641.06 | 11 | 203 | 183 (90.1%) | 16/16 | 1 | 1\* | 0 |
| b600 r2 (`l3plus_b600_fix_r2`) | `ga_16HhhKrg` | 607.90 | 10 | 186 | 175 (94.1%) | 16/16 | 1 | 1\* | 0 |
| b600 r3 (`l3plus_b600_fix_r3`) | `ga_z2p7J1F1` | 600.24 | 9 | 169 | 161 (95.3%) | 16/16 | 1 | 1\* | 0 |
| b600 r4 (`l3plus_b600_fix_r4`) | `ga_lYyWcn8j` | 654.26 | 10 | 186 | 175 (94.1%) | 16/16 | 1 | 1\* | 0 |
| b600 r5 (`l3plus_b600_fix_r5`) | `ga_WtF1Wm0Y` | 619.58 | 9 | 169 | 152 (89.9%) | 16/16 | 1 | 1\* | 0 |

表 6：统一比较器 b600 ×5 的统计汇总（样本标准差按 `ddof=1`）

| 指标 | 五次观测值 | 均值 ± 样本标准差 | 范围 |
|---|---|---:|---:|
| 完成轮次 | 11, 10, 9, 10, 9 | 9.80 ± 0.84 | 9–11 |
| 测试数 | 203, 186, 169, 186, 169 | 182.60 ± 14.22 | 169–203 |
| 墙钟耗时(s) | 641.06, 607.90, 600.24, 654.26, 619.58 | 624.61 ± 22.63 | 600.24–654.26 |
| 含 FFT 测试数 | 183, 175, 161, 175, 152 | 169.20 ± 12.46 | 152–183 |
| 覆盖 API 数 | 16, 16, 16, 16, 16 | 16.00 ± 0.00 | 16–16 |

- 5 次 b600 合计 913 个测试，均覆盖全部 16 个 FFT API；候选差异各 1 条，共 5 条，全部经复核为 `np.inf` 输入下的跨版本非有限值输出模式差异（有效差异；已知上游实现变更/环境差异，PR #25536，非 bug），无效差异 0 条。
- 与表 1 原始三次 b600（官方比较器）相比：统一比较器消除了 repeat2 的 `inf + finite*j` 误报；在 5 次统一口径运行中不再出现无效差异。`np.inf` 非有限值模式差异在 600 秒预算下可反复检出，但每次只出现 1 条同类候选。

#### 5.5.2 b1800 FFT 与 LinAlg b600 对照

表 7：L3+ 长预算 FFT 与非 FFT 类别对照

| 运行 | 运行 ID | 预算(s) | 墙钟耗时(s) | 完成轮次 | 测试数 | 无效测试数 | 覆盖 API / 含 FFT 测试数 | 候选差异 | 有效差异 | 无效差异 | 备注 |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|
| b1800 FFT (`l3plus_b1800_fix`) | `ga_11rVp35e` | 1800 | 1812.26 | 26 | 458 | 0 | 16/16；444 (96.9%) | 3 | 3\* | 0 | 3 条均为 `np.inf` 非有限值模式差异 |
| LinAlg b600 (`l3plus_linalg_b600_fix`) | `ga_iW406Z7s` | 600 | 656.10 | 10 | 186 | 4 | 8 个 `np.linalg` API；— | 0 | 0 | 0 | 4 个 invalid tests 两版本均为 `Singular matrix` |

- b1800 的 3 条候选为 `ch_5dt2pNrB`、`ch_UEMcYY26`、`ch_VcZkoE8x`，调用分别为 `fftn(a547, norm='forward')`、`fftn(a5219, norm='ortho', axes=(0, 1, 2, 3), s=(4, 3, 8, 8))`、`fft(a6056, norm='forward')`；输入均含 `np.inf`，复核细节见 6.3 节和 triage 记录。
- LinAlg b600 对照生成 8 个 `np.linalg` API：`det`、`inv`、`matrix_power`、`matrix_rank`、`norm`、`pinv`、`solve`、`tensorinv`；4 个无效测试（`6/ch_0ASSy532`、`6/ch_u73laHkh`、`8/ch_BnWD0sBf`、`9/ch_IGmu9C5U`）在 a/b 两侧均返回 `result.txt=0` 且报 `Singular matrix`，不是跨版本差异；未生成 `reports/bugs/`。该对照说明官方 LinAlg handler 子集可在相同 hook 与比较器下运行，但不属于本项目新增 API 扩展。

#### 5.5.3 L3+ 新增候选差异复核

L3+ 的 7 条新候选（r2–r5 各 1 条 + b1800 3 条）在 `results/l3plus_triage_20261224/` 中分别用 Docker 内 NumPy 2.2.2 与 1.26.4 重跑最小测试，再用宿主隔离的 NumPy 2.5.5 重跑：

表 8：L3+ 新增 7 条候选的输出差异摘要

| 运行 / 候选 | 调用 | 输入（shape，`np.inf` 数） | 输出（shape，dtype） | NaN 数 2.2.2 / 1.26.4 | Inf 数 2.2.2 / 1.26.4 | 2.5.5 复核 |
|---|---|---|---:|---:|---:|---|
| b600 r2 `ch_IICzp2aZ` | `np.fft.ifft(a309, norm='ortho')` | `a309` `(1, 8)`，1 | `a312` `(1, 8)` complex128 | 0 / 4 | 8 / 8 | 与 2.2.2 一致 |
| b600 r3 `ch_PPkjg02S` | `np.fft.rfft2(a450, s=(8, 2))` | `a450` `(5, 10, 1)`，4 | `a482` `(5, 8, 2)` complex128 | 0 / 8 | 64 / 64 | 与 2.2.2 一致 |
| b600 r4 `ch_59Vk6DYS` | `np.fft.ifft2(a27, norm='forward', s=(8, 4))` | `a27` `(7, 10)`，7 | `a130` `(8, 4)` complex128 | 26 / 30 | 18 / 18 | 与 2.2.2 一致 |
| b600 r5 `ch_LYHXmBKu` | `np.fft.irfftn(a129, axes=(0, 1), s=(8, 2))` | `a129` `(8, 1)`，1 | `a152` `(8, 2)` float64 | 0 / 8 | 8 / 8 | 与 2.2.2 一致 |
| b1800 `ch_5dt2pNrB` | `np.fft.fftn(a547, norm='forward')` | `a547` `(1, 8)`，1 | `a4593` `(1, 8)` complex128 | 0 / 4 | 8 / 8 | 与 2.2.2 一致 |
| b1800 `ch_UEMcYY26` | `np.fft.fftn(a5219, norm='ortho', axes=(0, 1, 2, 3), s=(4, 3, 8, 8))` | `a5219` `(2, 2, 3, 2)`，4 | `a5343` `(4, 3, 8, 8)` complex128 | 720 / 736 | 224 / 152 | 与 2.2.2 一致 |
| b1800 `ch_VcZkoE8x` | `np.fft.fft(a6056, norm='forward')` | `a6056` `(1, 8)`，2 | `a7701` `(1, 8)` complex128 | 3 / 5 | 7 / 5 | 与 2.2.2 一致 |

- 7 条候选在 2.2.2 与 1.26.4 两侧 `result.txt` 均为 `1`，输出 shape/dtype 相同；两侧均为有限值的元素 `max_abs_diff=0.0`；差异全部发生在 NaN/Inf 掩码位置。`ch_UEMcYY26`、`ch_VcZkoE8x` 还出现 Inf 掩码数量差异，但仍属于含 `np.inf` 输入的跨版本非有限值输出模式差异。
- 7 条在隔离 NumPy 2.5.5 下的输出在 `np.allclose(rtol=1e-7, equal_nan=True)` 下均与 2.2.2 侧一致、与 1.26.4 侧不一致；加上已复核的 repeat3，统一比较器下的 8 条 FFT 候选（5 条 b600 + 3 条 b1800）均归为同类已知上游实现变更/环境差异（PR #25536，非 bug）。

### 5.6 默认 216 API 池 b600 重复对照结果

表 9：默认 API 池 b600 三次重复（`results/default_api_b600`、`results/default_api_b600_repeat2`、`results/default_api_b600_repeat3`）

| 运行 | 运行 ID | 墙钟耗时(s) | 完成轮次 | 测试数 | 无效测试数 | 官方 API 清单覆盖 | 候选 / 有效 / 无效 |
|---|---|---:|---:|---:|---:|---:|---|
| 默认池 b600 | `ga_DIFm0qg0` | 613.0 | 15 | 271 | 2 | 200/214（93.5%） | 2 / 2 / 0 |
| 默认池 b600 repeat2 | `ga_FHJ6wJMe` | 629.62 | 18 | 322 | 9 | 203/214（94.9%） | 3 / 3 / 0 |
| 默认池 b600 repeat3 | `ga_iT2e3Exi` | 606.97 | 15 | 271 | 8 | 200/214（93.5%） | 0 / 0 / 0 |

表 10：默认 API 池 b600 三次重复汇总（样本标准差按 `ddof=1`）

| 指标 | 三次观测值 | 均值 ± 样本标准差 | 范围 |
|---|---|---:|---:|
| 完成轮次 | 15, 18, 15 | 16.00 ± 1.73 | 15–18 |
| 测试数 | 271, 322, 271 | 288.00 ± 29.44 | 271–322 |
| 墙钟耗时(s) | 613.0, 629.62, 606.97 | 616.53 ± 11.73 | 606.97–629.62 |
| 官方清单覆盖 API 数 | 200, 203, 200 | 201.00 ± 1.73（93.9% ± 0.81 个百分点） | 200–203（93.5%–94.9%） |
| 无效测试数 | 2, 9, 8 | 6.33 ± 3.79 | 2–9 |

- 三次合计 864 个测试；候选差异 5 条（2/3/0），有效差异 5 条、无效差异 0 条。5 条候选去重后为 3 类，且全部不含 `np.inf`、不依赖比较器差异：
  - 第 1 次 `10/ch_Lr5P6N5Z`（`np.diagflat(a1113, k=2)`）与第 2 次 `7/ch_mD3cOGzF`（`np.diagflat(a304, k=2)`）：`a1113`、`a304` 均为 `np.float64` 标量；2.2.2 返回 `(3, 3)` 矩阵，1.26.4 返回 0 维 `array(0.0)`。最小复现均为 `np.diagflat(np.float64(1.0), k=2)`（Python `float` 与 0 维 `ndarray` 两侧一致，仅 NumPy 标量触发）。
  - 第 1 次 `13/ch_c0twQOfH`（`np.delete(a1437, 0)`）与第 2 次 `4/ch_phzRn051`（`np.delete(a103, 0)`）：`a1437` 由 `np.ptp(...)` 得到 `np.float64` 标量，`a103` 由 `np.sqrt(np.prod(...))` 得到 `np.float64` 标量；2.2.2 返回形状 `(0,)` 的空数组，1.26.4 返回 0 维数组且值为未初始化内存（多次运行不同，如 `3.0356e-319`、`8.8284e-319`、`6.45e-319`）。最小复现均为 `np.delete(np.float64(0.0), 0)`（0 维 `ndarray` 两侧一致，仅 NumPy 标量触发）。
  - 第 2 次 `8/ch_B7nOYbS9`（`np.trunc(a695, out=a697)`）：`a695 = np.linspace(-12, -44, 12, dtype="int64")`，`a697 = np.empty((12), dtype="int64", order="F")`；2.2.2 成功写入 `[-12, -15, ..., -44]`（`int64`），1.26.4 抛 `Cannot cast ufunc 'trunc' output from dtype('float64') to dtype('int64') with casting rule 'same_kind'`。根因是 NumPy 2.1 为 `floor`/`ceil`/`trunc` 增加整数输入循环，`np.trunc(int64_array)` 在 1.26.4 返回 `float64`、在 2.2.2 返回 `int64`；`float64` 输入配 `int64` 输出在两侧仍同样报 casting 错误。
- `np.delete` 与 `np.diagflat` 均已检索到上游 issue 并在 2.x 修复：`np.delete` 为 [numpy/numpy#28824](https://github.com/numpy/numpy/issues/28824)（1.26.4 问题，维护者按 1.x 不再发布关闭为 not planned，2.2.2 已返回空数组）；`np.diagflat` 为 [numpy/numpy#16477](https://github.com/numpy/numpy/issues/16477) / [numpy/numpy#27783](https://github.com/numpy/numpy/issues/27783)，由 PR [#27807](https://github.com/numpy/numpy/pull/27807) 在 2.x 修复，未回溯 1.26.x。宿主 NumPy 2.5.1 上两例均与 2.2.2 一致（2.1.0 起行为正确）。因此记为“已确认（已知上游问题）”，不是本项目新发现，不重复提交。
- `np.trunc` 差异对应 [numpy/numpy#19464](https://github.com/numpy/numpy/issues/19464) 与 PR [numpy/numpy#26766](https://github.com/numpy/numpy/pull/26766)（2024-07-23 合并，进入 NumPy 2.1.0 发布说明），属于与 Array API 对齐的**有意 API 变更**，不是 bug；宿主 NumPy 2.5.1 与 2.2.2 一致。记录 `triage/20261225-numpy-222-1264-default-trunc-int-out.md`，分类为设计差异，不重复提交。
- API 覆盖：三次分别覆盖官方清单 200/214（93.5%）、203/214（94.9%）、200/214（93.5%），测试中出现的不同 NumPy API 名称分别为 206/209/206，每次均含 6 个清单外名称 `amax`、`amin`、`conjugate`、`less_equal`、`tri`、`unique`。三次并集覆盖 203/214（94.9%）；三次均未覆盖的 11 个名称为 `bincount`、`corrcoef`、`divide`、`histogram`、`linalg.eig`、`linalg.svd`、`row_stack`、`sinc`、`split`、`swapaxes`、`tensordot`；另有 `cross`、`linalg.tensorinv`、`linalg.tensorsolve`、`polynomial.polynomial.polycompanion` 仅在部分运行中出现。重复运行没有显著提高并集覆盖率，瓶颈是这 11 个 API 持续未被生成/选中。
- 无效测试：第 1 次 2 个（`10/ch_Q17SqkjE`、`10/ch_UMw6vXf9`，均 `Singular matrix`）；第 2 次 9 个（5 个 `Singular matrix`、2 个 `Series must have maximum degree of at least 1.`、2 个 `array must not contain infs or NaNs`）；第 3 次 8 个（均 `Singular matrix`）。全部为 a/b 两侧相同错误，不是跨版本差异。
- 与 FFT 子集不同，这些候选属于真实的行为/数值差异或 API 变更，不是比较器误报；但作为“新 bug”没有贡献，因为 `np.delete`/`np.diagflat` 已在 2.x 修复，`np.trunc` 是有意变更。三次重复显示 `np.delete`/`np.diagflat` 可重复检出（2/3 次），`np.trunc` 为第 2 次新增候选；测试数 271–322、轮次 15–18 仍有明显波动，说明 600 秒单次预算不适合比较检出率。

### 5.6.1 默认 216 API 池 b900（单次）、b1800 与 b36000（10 小时）缩放运行（2026-12-27/28）

为观察默认 216 API 池的预算缩放表现，在相同配置（不设 `ARRAYDIFF_API_SUBSET`、不启用 FFT 扩展、`ARRAYDIFF_COMPARE_FIX=1`、`-i 6 -m 16`）下完成 6 次 b1800（原始 1 次 + 2026-12-28 追加 5 次重复）、1 次 b900（2026-12-28 单次）与 1 次 b36000（10 小时单次）运行；这些运行独立于前序 37 次主统计，10 小时运行也不是论文原 5 个框架对/5 个模型的 10 小时全量复现。

表 10a：默认 216 API 池预算缩放运行

| 运行 | 运行 ID | 预算(s) | 墙钟耗时(s) | 完成轮次 | 测试数 | 无效测试数 | 官方 API 清单覆盖 | raw candidates | 结果规模 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 默认池 b900（单次） | `ga_Qif3lo6w` | 900 | 958.70 | 14 | 254 | 5 | 196/214（91.6%） | 0 | 40.0 MiB / 3,059 文件 |
| 默认池 b1800（原始） | `ga_Wi0ZKd1G` | 1800 | 1809.25 | 41 | 713 | 54 | 202/214（94.4%） | 16 | 169 MiB / 8,797 文件 |
| 默认池 b1800 repeat2 | `ga_yuAT26EZ` | 1800 | 1848.18 | 36 | 628 | 56 | 203/214（94.9%） | 5 | 133.1 MiB / 7,690 文件 |
| 默认池 b1800 repeat3 | `ga_9p2KQA3v` | 1800 | 2168.30 | 28 | 492 | 36 | 202/214（94.4%） | 4 | 81.7 MiB / 6,011 文件 |
| 默认池 b1800 repeat4 | `ga_zz2MSh11` | 1800 | 1848.03 | 37 | 645 | 54 | 202/214（94.4%） | 7 | 111.6 MiB / 7,907 文件 |
| 默认池 b1800 repeat5 | `ga_cJNpzrbr` | 1800 | 1851.43 | 39 | 679 | 55 | 202/214（94.4%） | 12 | 149.8 MiB / 8,347 文件 |
| 默认池 b1800 repeat6 | `ga_5z7ShD1a` | 1800 | 1840.71 | 33 | 577 | 46 | 203/214（94.9%） | 7 | 118.1 MiB / 7,075 文件 |
| 默认池 b36000（10 小时） | `ga_D20FRsiD` | 36000 | 36031.78 | 599 | 10199 | 1871 | 203/214（94.9%） | 85 | 4,460.2 MiB / 126,857 文件 |

表 10b：默认 216 API 池 b1800 6 次运行汇总（原始 1 次 + 5 次重复；样本标准差按 `ddof=1`）

| 指标 | 六次观测值 | 均值 ± 样本标准差 | 范围 |
|---|---|---|---:|
| 完成轮次 | 41, 36, 28, 37, 39, 33 | 35.67 ± 4.63 | 28–41 |
| 测试数 | 713, 628, 492, 645, 679, 577 | 622.33 ± 78.76 | 492–713 |
| 墙钟耗时(s) | 1809.25, 1848.18, 2168.30, 1848.03, 1851.43, 1840.71 | 1894.32 ± 135.12 | 1809.25–2168.30 |
| 测试速率(tests/s) | 0.39409, 0.33979, 0.22691, 0.34902, 0.36674, 0.31347 | 0.33167 ± 0.05797（CV 17.5%） | 0.22691–0.39409 |
| 无效测试数 | 54, 56, 36, 54, 55, 46 | 50.17 ± 7.81 | 36–56 |
| raw candidates | 16, 5, 4, 7, 12, 7 | 8.50 ± 4.59 | 4–16 |
| 官方清单覆盖 API 数 | 202, 203, 202, 202, 203, 203 | 202.50 ± 0.55（94.6% ± 0.26 个百分点） | 202–203（94.4%–94.9%） |

- b900 单次补充运行（2026-12-28 22:31:52–22:48:00 +08:00，状态日志 `results/default_api_b900_run_status.log`，exit=0，容器 `arraydiff-default-api_b900` 已 `--rm`）：`ga_Qif3lo6w`，`round=14, time=958.7, max_pop=16, budget=900, test_count=254, invalid_test_count=5`；结果对 `(1,1)=249, (0,0)=5`（共 254 tests，无单侧错误）；5 个 invalid 均为两侧相同错误（4 个 `Singular matrix`、1 个 `Series must have maximum degree of at least 1.`），未生成 `reports/bugs/`，raw candidates 0；a-side 覆盖 196/214（91.6%），未覆盖 18 个名称（b1800 6 次未覆盖的 11 个之外，另有 `arcsin`、`cross`、`dot`、`linalg.tensorinv`、`linalg.tensorsolve`、`mod`、`polynomial.polyutils.trimseq`），清单外名称仍为 `amax`、`amin`、`conjugate`、`less_equal`、`tri`、`unique`；测试速率 254/958.7=0.26494 tests/s。单次运行且 0 候选，仅作中间预算探索性对照，不计入 b1800 6 次或 37 次主统计。
- 运行时间线与状态：repeat2–4 于 2026-12-28 顺序执行，状态日志 `results/default_api_b1800_repeats_run_status.log` 记录：repeat2 START 2026-12-28T19:00:10+08:00、END 2026-12-28T19:31:04+08:00、exit=0；repeat3 START 19:31:04、END 20:07:14、exit=0；repeat4 START 20:07:14、END 20:38:04、exit=0；repeat5 START 2026-12-28T21:17:59+08:00、END 21:48:59+08:00、exit=0；repeat6 START 21:48:59+08:00、END 22:19:41+08:00、exit=0。容器均使用 `--rm`，批次结束后 `docker ps -a` 为空。
- b1800 6 次结果对：原始 713 tests 为 `(0,0)=54, (1,0)=3, (1,1)=656`；repeat2 628 tests 为 `(0,0)=56, (1,1)=572`；repeat3 492 tests 为 `(0,0)=36, (1,0)=1, (1,1)=455`；repeat4 645 tests 为 `(0,0)=54, (1,0)=1, (1,1)=590`；repeat5 `statistics.csv` 记 679 tests，磁盘保存 678 对结果 `(0,0)=55, (1,0)=3, (1,1)=620`；repeat6 577 tests 为 `(0,0)=46, (1,0)=1, (1,1)=530`。磁盘合计 3,733 对结果（`(1,1)=3423, (1,0)=9, (0,0)=301`），另有 1 个 statistics-counted test 未落盘，与 `statistics.csv` 合计 3,734 tests 一致。
- repeat5 计数差异（待确认/官方计数口径）：`statistics.csv` 的 `test_count=679`，但磁盘 `ch_*` 目录与 a/b 结果对共 678（678 对均有 `result.txt`；round 0 有 33 个、round 2 有 16 个、其余轮次各 17 个）。官方 `artifact/extracted/array_diff_artifact/code/ga/base.py` 在检查 `len(c1.statements.statements) != 0` / `c2` 前先执行 `self.test_count += 2`，可能把因空语句被丢弃、未持久化/未执行的染色体计入统计；这与差 1 一致，但未追踪到具体被丢弃染色体。协议统计沿用 `statistics.csv`，同时报告磁盘存储数 678。
- b1800 6 次 invalid 合计 301 个 = 292 个两侧同错 + 9 个两侧不同错（原始 54 = 52 同错 + 2 不同错；repeat2 56 = 54 同错 + 2 不同错；repeat3 36 = 36 同错 + 0 不同错；repeat4 54 = 51 同错 + 3 不同错；repeat5 55 = 54 同错 + 1 不同错；repeat6 46 = 45 同错 + 1 不同错）。同错 292 个以 `Singular matrix`（221）为主，另有 `Series must have maximum degree of at least 1.`（52）、`array must not contain infs or NaNs`（12）、`All-NaN slice encountered`（4）、negative integer powers（1）、lcm Float64/Int64（1）、float64→int64 safe cast（1；各次 Singular matrix 40/46/30/44/28/33、Series 4/5/5/5/23/10、infs/NaNs 4/2/1/0/3/2、All-NaN 3/0/0/1/0/0）。9 条两侧不同错包括 `Singular matrix || solve operand-1 not enough dimensions` ×2、`Series... || solve operand-1 not enough dimensions`、`Singular matrix || 0-dimensional array...`、`Singular matrix || trunc casting same_kind`、`Singular matrix || lcm Int64/Float64`、`Singular matrix || lcm Float64/Int64`、`to_begin dtype || Singular matrix`、`Series... || right_shift unsupported`；repeat5 1 条为 `Series... || solve operand-1 not enough dimensions`，repeat6 1 条为 `Singular matrix || trunc casting same_kind`。两侧均报错，不计入候选。
- b1800 6 次 raw candidates 合计 51 条（原始 16 + repeat2 5 + repeat3 4 + repeat4 7 + repeat5 12 + repeat6 7），去重为已知根因，新确认 bug 0：
  - `np.delete` 24 条（原始 5、repeat2 4、repeat3 2、repeat4 2、repeat5 6、repeat6 5）：直接 shape 差异为主，repeat3 含 1 条下游 `np.stack` 报错 `ch_33swfrO3`；repeat5 6 条为 5 条直接 shape 差异（`ch_0j43TeLi`、`ch_FtbISCjY`、`ch_93DayEQu`、`ch_KtwffhL6`、`ch_wh10XM3Z`）及 1 条下游 error_trigger `ch_6hSpwO6P`（`a595=np.log(np.dot(...))` 得 `np.float64(-inf)` 标量，`np.delete(a595,0)` 在 2.2.2 返回 `(0,)`、1.26.4 返回 0 维标量，下游 `np.dstack` 在 1.26.4 维度报错）；repeat6 5 条为 `ch_QYcixDp5`、`ch_JT22LZoH`、`ch_ZPqQM0Ew`、`ch_Qf7TAMQf`、`ch_a38qH2NP`（均 `np.delete(...,0)`）；对应已知上游 #28824。
  - `np.diagflat` 16 条（原始 7、repeat2 1、repeat3 2、repeat4 1、repeat5 4、repeat6 1）：repeat2 `ch_n6rPhMma`（`k=-1`）、repeat3 `ch_t5737cL1`/`ch_Ym3r6B28`、repeat4 `ch_N6OlYGvl`（`k=1`）、repeat5 `ch_P4spEQ1U`（`k=1`）/`ch_46BZxY9Z`（`k=-3`）/`ch_c5Pa339W`（`k=-1`）/`ch_CCy63r2y`（`k=1`）、repeat6 `ch_O6x3f8kJ`（`k=-2`）等；对应已知上游 #16477/#27783。
  - `np.trunc`/`np.ceil` 6 条（`np.trunc` 5 + `np.ceil` 1）：原始 4 = `np.trunc` 3 + `np.ceil` 1；repeat4 1 = `np.trunc` 下游 `np.lcm` `ch_7QlZw4Jq`；repeat6 1 = `np.trunc` 下游 `ch_mXkN46MT`（`a1647=np.diagonal(...)` int64、`a3635=np.trunc(a1647)` 在 2.2.2 为 int64、1.26.4 为 float64，下游 `a4579=np.invert(a3635)` 在 2.2.2 得 int64、1.26.4 报 TypeError）；repeat5 0；同属 NumPy 2.1 有意 API 变更 PR #26766；b36000 另有 14 条同类。
  - `np.linalg.solve` 4 条（repeat4 2 条、repeat5 2 条）：repeat4 `ch_BeSntXR5`、`ch_M5dNjTj7`（`(1,1,1)` vs `(1,1)` shape 差异）；repeat5 `ch_CA8Oxk1h`（`a51/a53=(1,1,1)`、`a3711=np.nancumsum(a290)` shape `(1,)`）与 `ch_jgV1v6VR`（`a51=(1,1,1)`、`a4376=np.linalg.matrix_rank(a53,tol=0.5)` shape `(1,)`），2.2.2 均返回 `(1,1)`、1.26.4 报 operand-1 not enough dimensions；repeat6 0；同属 NumPy 2.0 PR #25914；b36000 另有 30 条同类。
  - `np.ldexp` 1 条（repeat4 `ch_fqEwHQuB`；repeat5/6 无新增）：`np.ldexp` 对 0 维 `int64` + 1 维 `int64` 在 1.26.4 返回 `float16`、在 2.2.2/宿主 2.5.1 返回 `float64`，下游 `np.sin` 出现 `array_data` dtype 差异；与 NumPy 2.0 NEP 50 类型提升变更一致，归为设计差异、非缺陷，记录 `triage/20261228-numpy-222-1264-default-ldexp-promotion.md`。
- API 覆盖：6 次分别覆盖官方清单 202/214（94.4%）、203/214（94.9%）、202/214（94.4%）、202/214（94.4%）、203/214（94.9%）、203/214（94.9%），均值 202.50 ± 0.55（94.6% ± 0.26 个百分点，范围 202–203/94.4%–94.9%）；6 次并集 203/214（94.9%），与 10 小时单次相同。6 次均未覆盖的 11 个名称为 `bincount`、`corrcoef`、`divide`、`histogram`、`linalg.eig`、`linalg.svd`、`row_stack`、`sinc`、`split`、`swapaxes`、`tensordot`；`linalg.tensorinv` 在 repeat2、repeat5、repeat6 出现（3/6 次），原始/repeat3/repeat4 未出现。测试中出现的清单外名称每次均为 `amax`、`amin`、`conjugate`、`less_equal`、`tri`、`unique`。
- 预算缩放与方差：b600 3 次均值 288.00 tests、616.53 s、16.00 rounds、候选 1.67 条/次、测试速率 0.4671 tests/s；b900 单次 254 tests、958.70 s、14 rounds、0 raw candidates、测试速率 0.26494 tests/s；b1800 6 次均值 622.33 tests、1894.32 s、35.67 rounds、候选 8.50 条/次、测试速率 0.33167 ± 0.05797 tests/s（CV 17.5%，范围 0.22691–0.39409）；b36000 单次 10,199 tests、36,031.78 s、599 rounds、85 raw candidates、测试速率 0.28306 tests/s。b36000 相对原始 b1800 单次耗时 19.915×、测试数 14.304×、轮次 14.61×、速率 -28.2%；相对 6 次 b1800 均值耗时 19.021×、测试数 16.388×、轮次 16.794×、速率 -14.7%；相对 b600 均值速率 -39.4%。b36000 速率位于 b1800 6 次范围 0.22691–0.39409 tests/s 内，b1800 自身运行间方差较大（CV 17.5%），不能把原始单次 -28.2% 或相对均值 -14.7% 直接解读为确定的长预算减速；b900 单次速率 0.26494 tests/s 也落在 b1800 6 次范围内、低于 b600 均值，且仅 1 次、0 候选，不足以判断 900 秒是低产出波动还是稀疏采样。b1800 合计 raw candidate 率 51/3,734=1.366%（各次 2.244/0.796/0.813/1.085/1.767/1.213 条每 100 tests），b36000 为 85/10,199=0.833%，但都是已知根因重复。
- 缩放对比：b600 ×3 均值 288.0 tests、616.53s、16.0 rounds、1.67 raw candidates/次（0.4671 tests/s）；b900 单次 254 tests、958.70s、14 rounds、0 raw candidates（0.26494 tests/s）；b1800 ×6 均值 622.33 tests、1894.32s、35.67 rounds、8.50 raw candidates/次（0.33167 tests/s）；b36000 10,199 tests、36,031.78s、599 rounds、85 raw candidates（0.28306 tests/s）。b36000 相对 b1800 6 次均值耗时 19.021×、测试数 16.388×、轮次 16.794×，测试速率下降 14.7%（相对 b600 均值下降 39.4%）；按 6 次 b1800 均值速率线性预测约 11,952 tests，实际低 14.7%。raw candidate 率 b36000/b1800 6 次/b900/b600 分别为 0.833%/1.366%/0%/0.579%，但 51 条与 85 条均高度重复于上述已知根因，不能当作 bug 产出率或线性外推依据。
- Triage：`np.diagflat`/`np.delete` 补充至既有 `triage/20261225-numpy-222-1264-default-delete-diagflat.md`（b1800 6 次合计 `np.delete` 24 条、`np.diagflat` 16 条）；`np.trunc`/`np.ceil` 补充至 `triage/20261225-numpy-222-1264-default-trunc-int-out.md`（b1800 6 次合计 6 条）；`np.linalg.solve` 补充至 `triage/20261228-numpy-222-1264-default-solve-broadcast.md`（b1800 6 次合计 4 条）；`np.ldexp` 仍仅 repeat4 1 条。均未重复提交上游 issue。

- 10 小时运行时间线：容器 `e49db7a7aa64`，2026-12-28 08:42:43 至 18:43:17（+08:00），退出码 0；`statistics.csv` 为 `round=599, time=36031.78, max_pop=16, budget=36000, test_count=10199, invalid_test_count=1871`。
- 10,199 个测试中，a/b 结果对 `(1,1)=8283`、`(0,0)=1871`、`(1,0)=44`、`(0,1)=1`；45 个单侧错误测试对应 45 条 `error_trigger` 候选；候选类型合计 `shape` 39、`array_data` 1、`error_trigger` 45 = 85 条。
- invalid tests 共 1,871 个：1,705 个两侧为相同错误，166 个两侧错误不同（38 种错误对）；两侧均为错误，不计入候选。相同错误以 `Singular matrix`（1,147）、`Series must have maximum degree of at least 1.`（391）、`array must not contain infs or NaNs`（113）、`All-NaN slice encountered`（12）为主；不同错误常见为 `Singular matrix` 对 `solve1` 核心维度不匹配（60）、`Series must have maximum degree of at least 1.` 对 `solve1`（43）、`Singular matrix` 对 `trunc` casting（18）、`Singular matrix` 对 `solve` 维度不足（15）等。
- 85 条 raw candidates 去重归因为 5 类根因（新确认 bug 0）：
  - `np.diagflat` 25 条：22 条直接 shape 差异 + 3 条下游错误（`ch_ie6e9T2N` `np.nanmean` axis 1、`ch_XIWMHMA3` `np.std` axis 1、`ch_1k86JORA` `np.cross` axisa axis 1）；1.26.4 对标量返回 0 维，2.2.2 返回 `(2,2)`/`(3,3)`/`(4,4)`；对应已知上游 #16477/#27783，2.x PR #27807 已修复。
  - `np.delete` 16 条：13 条直接 shape 差异 + 3 条下游（`ch_IGHE2rU5` `np.diff`、`ch_7XOYZ84b` `np.matmul`、`ch_ZBehSPUN` `np.stack`）；1.26.4 对标量返回 0 维，2.2.2 返回空数组；对应已知上游 #28824。
  - `np.trunc` 12 条：9 条直接 `error_trigger`（`np.trunc(a, out=int_out)`，1.26.4 `float64→int64` casting 失败，含 float16 输入 `ch_TwxRijy9`；例 `ch_hm5S6hKM`）+ 3 条下游（`ch_KG44L531` `np.left_shift`、`ch_z85mgg6n` `np.packbits`、`ch_3OVvg558` `np.gcd`）；对应 NumPy 2.1 有意 API 变更 PR #26766。
  - `np.ceil` 2 条：`ch_IF5jSiG7` `array_data`（`np.remainder` 中 `np.ceil` 输出 2.2.2 int64 vs 1.26.4 float64）与 `ch_foTIlfZ2` `error_trigger`（`np.ediff1d` 的 `to_begin` dtype 在 1.26.4 可运行、2.2.2 报不兼容 dtype）；同属 PR #26766。
  - `np.linalg.solve` 30 条：22 条 `solve1` 单侧错误、4 条 `solve` 维度错误、4 条 shape 差异；全部直接调用 `np.linalg.solve`；对应 NumPy 2.0 起有意 API/广播变更（gh-25914 / PR #25914），代表候选 `ch_yxF2yE0X`、`ch_88eQMfjk`、`ch_n8n5AjuB`，已新增 triage 记录 `triage/20261228-numpy-222-1264-default-solve-broadcast.md`。
- 覆盖率：官方清单 216 行/214 个去重名称，a-side 测试中出现 209 个不同 NumPy API 名称（含 6 个清单外名称 `amax`、`amin`、`conjugate`、`less_equal`、`tri`、`unique`），覆盖清单 203/214（94.9%）；未覆盖 11 个名称与 b600 三次一致：`bincount`、`corrcoef`、`divide`、`histogram`、`linalg.eig`、`linalg.svd`、`row_stack`、`sinc`、`split`、`swapaxes`、`tensordot`。
- 缩放对比：b600 ×3 均值 288.0 tests、616.53s、16.0 rounds、1.67 raw candidates/次（0.4671 tests/s）；b1800 713 tests、1809.25s、41 rounds、16 raw candidates（0.3941 tests/s）；b36000 10,199 tests、36,031.78s、599 rounds、85 raw candidates（0.28306 tests/s）。b36000 相对 b1800 耗时 19.915×、测试数 14.304×、轮次 14.61×，测试速率下降 28.2%（相对 b600 均值下降 39.4%）；按 b1800 速率线性预测约 14,187 tests，实际低 28.1%。raw candidate 率 b36000/b1800/b600 分别为 0.833%/2.24%/0.579%，但 85 条高度重复于上述 5 类根因，不能当作 bug 产出率或线性外推依据。
- Triage：`np.diagflat`/`np.delete` 补充至既有 `triage/20261225-numpy-222-1264-default-delete-diagflat.md`；`np.trunc`/`np.ceil` 补充至 `triage/20261225-numpy-222-1264-default-trunc-int-out.md`；`np.linalg.solve` 新建 `triage/20261228-numpy-222-1264-default-solve-broadcast.md`。均未重复提交上游 issue。

### 5.7 机制消融与成本口径（2026-12-25）

表 11：FFT 16 API 子集 600 秒离线机制消融（每组 3 次独立重复，均 `--network none`；数值为均值 ± 样本标准差）

| 配置 | 完成轮次 | 墙钟耗时(s) | 测试数 | 无效测试数 | 候选 / 有效 / 无效（3 次合计；括号为每/次） | API 覆盖 | 说明 |
|---|---:|---:|---:|---:|---|---:|---|
| 基线（统一比较器 b600 ×5） | 9.80 ± 0.84 | 624.61 ± 22.63 | 182.60 ± 14.22 | 0 | 5 / 5 / 0（1.00 ± 0.00/次） | 16/16 | MOSA + 语义检查 + custom fitness |
| `RANDOM`（关闭搜索式进化） | 16.67 ± 2.31 | 631.45 ± 1.43 | 299.33 ± 39.26 | 0 | 15 / 15 / 0（5.00 ± 3.61/次） | 16/16 | 15 条均为 `np.inf` 已知上游实现变更/环境差异（PR #25536，非 bug）；范围 2–9 条/次 |
| `no_semantic`（关闭语义检查） | 16.67 ± 2.31 | 615.40 ± 9.76 | 299.33 ± 39.26 | 43.33 ± 4.73 | 2 / 2 / 0（0.67 ± 0.58/次） | 16/16 | 130 个 invalid 均为两侧同错；2 条候选为同类环境差异 |
| `no_custom_fitness`（关闭 custom fitness） | 12.67 ± 4.93 | 629.81 ± 8.59 | 231.33 ± 83.86 | 0 | 4 / 4 / 0（1.33 ± 2.31/次） | 16/16 | 4 条候选均为同类环境差异；范围 0–4 条/次 |

- **RANDOM**：3 次分别生成 322/254/322 个测试、完成 18/14/18 轮、耗时 630.06/631.38/632.91 秒，候选 4/2/9 条，共 15 条全部归入既有 `np.inf` 非有限值环境差异，未产生新的差异根因类别；15 条（首轮 4 条及重复 11 条）经最小测试重跑与隔离 NumPy 2.5.5 复核均与 2.2.2 一致、与 1.26.4 不一致。
- **no_semantic**：3 次分别生成 254/322/322 个测试、完成 14/18/18 轮、耗时 615.04/605.83/625.34 秒，invalid 38/45/47 个（约 11.8%–14.5%），候选 0/1/1 条（2 条均为同类 `np.inf` 环境差异）。130 个 invalid 全部为 a/b 两侧相同错误：66 个 `index -2 is out of bounds for axis 0 with size 1`、27 个 `axis -2 is out of bounds for array of dimension 1`、28 个 `Invalid number of FFT data points (0) specified.`、3 个 `cannot do a non-empty take from an empty axes.`、4 个 `tuple index out of range`、2 个 `list index out of range`；说明语义约束仍主要抑制非法输入，而不是直接提高差异数量。
- **no_custom_fitness**：3 次分别生成 135/288/271 个测试、完成 7/16/15 轮、耗时 638.99/628.47/621.96 秒，候选 0/4/0 条（4 条均为同类 `np.inf` 环境差异）。其测试数均值高于基线但方差大（135–288），与基线 5 次样本重叠，不能据此判断 custom fitness 降低了生成规模；仅能说明本次 3 次重复中 1 次命中 4 条同类候选。
- **解释边界**：三组各 3 次，首轮与 repeat2/repeat3 未传入固定随机种子，且与基线 5 次样本不是配对设计；仅作方向性消融，不做显著性结论。本轮新增 17 条候选复核产物位于 `results/ablation_triage_20261225/`，已补入环境差异 triage 记录。
表 11b：固定种子机制消融（5 种子 `20261225`–`20261229` ×3 组，共 15 次，均 `--network none`；数值为每组 5 次均值 ± 样本标准差）

| 配置 | 完成轮次 | 墙钟耗时(s) | 测试数 | 含 FFT 测试数 | 无效测试数 | 候选 / 有效 / 无效（5 次合计；括号为每/次） | API 覆盖 | 说明 |
|---|---:|---:|---:|---:|---:|---|---:|---|
| `RANDOM`（关闭搜索式进化） | 16.60 ± 2.07 | 619.69 ± 12.24 | 298.20 ± 35.25 | 279.00 ± 32.56 | 0 | 20 / 20 / 0（4.00 ± 1.87/次） | 16/16 | 20 条均为 `np.inf` 已知上游实现变更/环境差异（PR #25536，非 bug）；范围 2–7 条/次 |
| `no_semantic`（关闭语义检查） | 15.20 ± 2.05 | 621.46 ± 17.08 | 274.40 ± 34.84 | 260.80 ± 36.81 | 40.80 ± 7.09（合计 204） | 3 / 3 / 0（0.60 ± 0.89/次） | 16/16 | 204 个 invalid 均为两侧同错；3 条候选为同类环境差异 |
| `no_custom_fitness`（关闭 custom fitness） | 15.00 ± 3.00 | 622.12 ± 17.84 | 271.00 ± 51.00 | 250.40 ± 47.39 | 0 | 11 / 11 / 0（2.20 ± 1.64/次） | 16/16 | 11 条候选均为同类环境差异；范围 1–5 条/次 |

| seed | 配置 | 运行 ID | 轮次 | 墙钟耗时(s) | 测试数 | invalid | 候选 |
|---|---|---|---:|---:|---:|---:|---:|
| 20261225 | `RANDOM` | `ga_259Ricc5` | 19 | 621.43 | 339 | 0 | 3 |
| 20261225 | `no_semantic` | `ga_259Ricc5` | 17 | 611.51 | 305 | 45 | 1 |
| 20261225 | `no_custom_fitness` | `ga_259Ricc5` | 15 | 620.23 | 271 | 0 | 1 |
| 20261226 | `RANDOM` | `ga_8KZWuV7t` | 17 | 609.19 | 305 | 0 | 4 |
| 20261226 | `no_semantic` | `ga_8KZWuV7t` | 16 | 607.17 | 288 | 49 | 0 |
| 20261226 | `no_custom_fitness` | `ga_8KZWuV7t` | 18 | 617.62 | 322 | 0 | 2 |
| 20261227 | `RANDOM` | `ga_83WO8F8W` | 18 | 624.00 | 322 | 0 | 7 |
| 20261227 | `no_semantic` | `ga_83WO8F8W` | 17 | 636.13 | 305 | 43 | 0 |
| 20261227 | `no_custom_fitness` | `ga_83WO8F8W` | 18 | 606.25 | 322 | 0 | 5 |
| 20261228 | `RANDOM` | `ga_tB6zy3aQ` | 14 | 606.80 | 254 | 0 | 2 |
| 20261228 | `no_semantic` | `ga_tB6zy3aQ` | 13 | 608.89 | 237 | 32 | 0 |
| 20261228 | `no_custom_fitness` | `ga_tB6zy3aQ` | 12 | 613.90 | 220 | 0 | 2 |
| 20261229 | `RANDOM` | `ga_MV4pLd2E` | 15 | 637.05 | 271 | 0 | 4 |
| 20261229 | `no_semantic` | `ga_MV4pLd2E` | 13 | 643.60 | 237 | 35 | 2 |
| 20261229 | `no_custom_fitness` | `ga_MV4pLd2E` | 12 | 652.61 | 220 | 0 | 1 |

- **固定种子汇总**：15 次有效运行（含 seed `20261225` 试点 3 次，不重复计入）共 9316.38 秒、4218 个测试（其中含 FFT 测试 3951 个）、204 个 invalid tests、34 条候选（`RANDOM` 20、`no_semantic` 3、`no_custom_fitness` 11）；15 次均覆盖 16/16 API。方向与无种子 9 次消融一致（`RANDOM` 候选率最高、`no_semantic` 产生全部 invalid 且候选最少），但每组仅 5 个种子且不是严格配对，只作方向性描述。
- **候选复核**：34 条候选（seed25 5 条 + seed26–29 29 条）输入均含 `np.inf`，a/b 两侧 `result.txt=1`，输出 shape/dtype 相同，差异集中在 NaN/Inf 掩码（有限元素最大绝对差约 `7.11e-15`）。seed26–29 新增 29 条在宿主隔离 NumPy 2.5.5 下 29/29 退出码 0、`result.txt=1`，shape/dtype、NaN/Inf 掩码与有限元素均与 2.2.2 侧完全一致（`max_abs_diff=0.0`），与 1.26.4 侧存在差异（`results/ablation_seed_triage_20261226_20261229/review_summary.json`；seed25 5 条见 `results/ablation_seed_triage_20261225/`）。全部追加至环境差异 triage 记录，该记录同类候选总数 65。
- **无效测试**：204 个全部为 a/b 两侧相同错误，按原因合计 `index -2 is out of bounds for axis 0 with size 1` 123、`axis -2 is out of bounds for array of dimension 1` 40、`Invalid number of FFT data points (0) specified.` 31、`list index out of range` 3、`tuple index out of range` 2、`not enough values to unpack (expected 2, got 0)` 2、`axis -1 is out of bounds for array of dimension 0` 1、`axis -2 is out of bounds for array of dimension 0` 1、`cannot do a non-empty take from an empty axes.` 1。
- **配对性边界**：同一种子三组第 0 轮测试 ID 两两交集为 0，但按内容 SHA-256 检查，每个种子下 `RANDOM` 与 `no_custom_fitness` 共享 16/33 个字节完全相同的测试（ID 不同），`no_semantic` 与二者交集按 seed 为 0/0、2/2、0/0、2/2、1/1；同种子内三组轮次仍相差 1–3 轮（墙钟截断）。因此固定种子保证已完成轮次为严格前缀，但不是严格配对设计，不用于显著性结论。

表 12：fuzzer 实验成本与产出汇总口径（全部为本地 CPU + Docker；不含 5.8 节 LLM 最小试点）

| 实验批次 | 运行次数 | 预算/次 | 总墙钟耗时(s) | 测试总数 | 候选 / 有效 / 无效 | 独立根因类别 | invalid 说明 |
|---|---:|---:|---:|---:|---|---:|---|
| FFT b100 | 1 | 100s | 154.79 | 33 | 0 / 0 / 0 | 0 | 0 |
| FFT b600（官方比较器） | 1 | 600s | 605.20 | 152 | 0 / 0 / 0 | 0 | 0 |
| FFT b600 repeat2（官方比较器） | 1 | 600s | 644.71 | 169 | 1 / 0 / 1 | 0 | 1 个比较器误报（无效差异） |
| FFT 统一比较器 b600 ×5 | 5 | 600s | 3123.04 | 913 | 5 / 5 / 0 | 1（`np.inf` 已知上游实现变更/环境差异，PR #25536） | 0 |
| FFT b1800 | 1 | 1800s | 1812.26 | 458 | 3 / 3 / 0 | 1（同上） | 0 |
| LinAlg b600 对照 | 1 | 600s | 656.10 | 186 | 0 / 0 / 0 | 0 | 4 个，两侧均为 `Singular matrix` |
| 默认 216 API 池 b600 ×3 | 3 | 600s | 1849.59 | 864 | 5 / 5 / 0 | 3（`np.delete`、`np.diagflat`、`np.trunc`） | 0 无效差异（invalid tests 2/9/8 均为两侧同错） |
| 离线消融 `RANDOM` b600 ×3 | 3 | 600s | 1894.35 | 898 | 15 / 15 / 0 | 1（`np.inf` 已知上游实现变更/环境差异，PR #25536） | 0 |
| 离线消融 `no_semantic` b600 ×3 | 3 | 600s | 1846.21 | 898 | 2 / 2 / 0 | 1（同上） | 130 个，两侧同错 |
| 离线消融 `no_custom_fitness` b600 ×3 | 3 | 600s | 1889.42 | 694 | 4 / 4 / 0 | 1（同上） | 0 |
| 固定种子 5 种子 ×3 组 b600 ×15 | 15 | 600s | 9316.38 | 4218 | 34 / 34 / 0 | 1（`np.inf` 已知上游实现变更/环境差异，PR #25536） | 204 个，两侧同错（均为 `no_semantic`） |
| **合计（不含失败运行）** | **37** | — | **23792.05** | **9483** | **69 / 68 / 1** | — | — |
| fuzzer 实验 LLM API 调用 / token 成本 | — | — | — | — | 0 次调用 / 0 token | — | 本表 37 次 fuzzer 运行均未调用 LLM API |
| 另：LLM 需求迁移最小试点（5.8 节） | 80 对 | 单次采样 | — | — | 80/80 HTTP 成功；schema/映射 72/80 | — | 424,752 tokens（prompt 295,182 / completion 129,570）；试点本身不产生 bug 结论 |
| 另：LLM spec handler 子集接回验证（5.8.1 节） | 2 | 120s | 273.15 | 64 | 0 / 0 / 0 | 0 | 无 LLM API 调用；14/16 API 覆盖，不并入本表 37 次合计 |
| 另：需求语义固定轮次 3 arm ×10 seed ×6 轮（5.8.3 节） | 30 | 6 轮 / 600s 安全上限 | 4762.96 | 1680 | 0 / 0 / 0 | 0 | 12 个，两侧均为 `Singular matrix`；无 LLM API 调用；不并入本表 37 次合计 |

注：表 12 中“候选/有效/无效”沿用各运行报告口径；默认池与 `no_semantic` 的 `invalid_test_count` 为内部无效测试数，与“无效差异”不是同一指标。墙钟耗时来自各 `statistics.csv` 的 `time` 字段；离线消融因 `--network none` 与基线本地运行一致，不含网络/API 时间。另开展的 LLM 需求迁移最小试点独立于本表 37 次 fuzzer 运行，其 80 次成功响应 token 合计 424,752；接回验证的 2 次 120 秒脱网运行（64 tests、0 候选、无 LLM API 调用）、需求语义小实验的 6 次 120 秒脱网运行（232 tests、0 候选、无 LLM API 调用）以及固定轮次 ×10 种子 30 次脱网对照（1680 tests、12 个两侧同错 invalid、0 候选、无 LLM API 调用）也独立于 37 次合计，详见 5.8、5.8.1、5.8.2、5.8.3 节。

### 5.8 LLM 需求迁移最小试点结果（2026-12-25）

执行命令为 `/d/Python312/python.exe scripts/llm_pilot_migrate.py --workers 4`（失败恢复与汇总命令见 10.2.10 节）。最终 80 个 `(provider, API)` 对全部得到 HTTP 200 响应，汇总输出为 `results/llm_pilot_20261225/summary.json`、`summary.csv`、`runs.jsonl`、`description_review.txt` 与 `analysis_extras.json`。

表 13：LLM 最小试点逐模型结果（每模型 16 个 Octave API，单次采样；需求 P/R/F1 以 17 条参考需求为分母，schema 非法 API 的参考需求计入 FN）

| 模型 | HTTP 成功 | schema 合法 | 映射正确（全 16） | schema 合法中映射正确 | 需求 TP/FP/FN | 需求 P / R / F1 | type 准确率 | token（prompt / completion / total；reasoning） | 平均 / 最大延迟(s) | 最终记录 attempts |
|---|---:|---:|---:|---:|---|---|---:|---|---:|---:|
| `deepseek-flash` | 16/16 | 15/16 (93.75%) | 15/16 (93.75%) | 15/15 (100%) | 15/2/2 | 0.8824 / 0.8824 / 0.8824 | 15/15 (100%) | 57,737 / 17,232 / 74,969；15,755 | 195.893 / 214.678 | 16 |
| `qwen3.8-flash` | 16/16 | 16/16 (100%) | 16/16 (100%) | 16/16 (100%) | 15/3/2 | 0.8333 / 0.8824 / 0.8571 | 15/15 (100%) | 61,041 / 51,385 / 112,426；49,622 | 83.251 / 219.954 | 16 |
| `glm-5.3-flash` | 16/16 | 14/16 (87.5%) | 14/16 (87.5%) | 14/14 (100%) | 15/2/2 | 0.8824 / 0.8824 / 0.8824 | 14/15 (93.33%) | 56,430 / 22,231 / 78,661；20,757 | 64.189 / 115.327 | 16 |
| `doubao-seed-2-2-turbo-261215` | 16/16 | 15/16 (93.75%) | 15/16 (93.75%) | 15/15 (100%) | 13/1/4 | 0.9286 / 0.7647 / 0.8387 | 13/13 (100%) | 62,236 / 11,955 / 74,191；10,846 | 33.990 / 89.126 | 16 |
| `kimi-k3` | 16/16 | 12/16 (75%) | 12/16 (75%) | 12/12 (100%) | 8/5/9 | 0.6154 / 0.4706 / 0.5333 | 8/8 (100%) | 57,738 / 26,767 / 84,505；25,610 | 35.468 / 96.111 | 19 |
| **合计/汇总** | **80/80** | **72/80 (90%)** | **72/80 (90%)** | **72/72 (100%)** | — | — | — | **295,182 / 129,570 / 424,752；122,590** | — | 83（另含初次失败与恢复审计约 122 次 HTTP 尝试） |

表 13a：LLM 最小试点逐模型错误分类（离线汇总自 `runs.jsonl`；仅统计最终记录，初次 Moonshot 429 已恢复，不计入最终传输失败）

| 模型 | 最终 HTTP/传输失败 | JSON 语法错误 | schema 失败（全为 `length` 截断） | schema 合法但映射错 | 合法记录需求 FP | 合法记录需求 FN | type 分歧 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `deepseek-flash` | 0 | 0 | 1（`diag`） | 0 | 2 | 2 | 0 |
| `qwen3.8-flash` | 0 | 0 | 0 | 0 | 3 | 2 | 0 |
| `glm-5.3-flash` | 0 | 0 | 2（`diag`、`zeros`） | 0 | 2 | 1 | 1（`diff.k`） |
| `doubao-seed-2-2-turbo-261215` | 0 | 0 | 1（`zeros`） | 0 | 1 | 3 | 0 |
| `kimi-k3` | 0 | 0 | 4（`eye`、`max`、`mean`、`ones`） | 0 | 5 | 1 | 0 |
| **合计** | **0** | **0** | **8** | **0** | **13** | **9** | **1** |

- **错误分类的含义（截断与质量分离）**：8 个 schema 失败全部是 `finish_reason=length`、`content` 为空、`completion_tokens=4096` 的推理预算截断，不是 JSON 格式错误或映射幻觉；所有 72 条非空输出的映射均正确（72/72），因此 8 个映射失败全部与截断重合。13 个合法记录 FP 全部属于前述 4 类参考标签边界族；9 个合法记录 FN 分布在 `diff`（4）、`mean`（4）、`ones`（1）；1 个 type 分歧为 `glm` 的 `diff.k`（`static_range` vs 参考 `dynamic_range`）。若仅看截断后仍合法的记录（事后敏感性，**不替换**固定 `max_tokens=4096` 的主口径），五家 P/R/F1 为 `deepseek` 0.8824/0.8824/0.8824、`qwen3.8-flash` 0.8333/0.8824/0.8571、`glm-5.3-flash` 0.8824/0.9375/0.9091、`doubao` 0.9286/0.8125/0.8667、`kimi-k3` 0.6154/0.8889/0.7273；可见 `kimi-k3` 主表 recall 低主要受 4 个截断拉低（0.4706→0.8889），而 `glm`/`doubao` 的 recall 变化较小，但仍不能把小样本结果外推为稳定模型排序。

结果要点与审计：

- **HTTP 与解析可靠性**：80/80 最终 HTTP 200，0 个最终网络错误。72 个非空输出全部为直接 JSON（`parse_modes = direct:72, empty:8`），无 Markdown 围栏/提取模式，也无 JSON 语法错误；8 个 schema 非法记录均为 `finish_reason=length`、`content` 为空、`completion_tokens=4096`，`reasoning_content` 字符数 7,108–20,101，说明是 reasoning 耗尽 `max_tokens=4096` 预算而非 schema 理解或格式错误。具体为：`deepseek` 的 `diag`；`zhipu` 的 `diag`、`zeros`；`ark` 的 `zeros`；`moonshot` 的 `eye`、`max`、`mean`、`ones`。协议规定格式错误或 `finish_reason=length` 不重试，因此保留为截断失败。
- **429 与执行审计**：初次 4 并发批次共约 105 次 HTTP 尝试，其中 Moonshot 的 12 个 API 连续 3 次返回 HTTP 429（36 次 429 尝试）；失败原始记录保留在 `results/llm_pilot_20261225/raw_initial_429/moonshot__*.json`。随后以 `--providers moonshot --only-missing --workers 1` 单并发恢复 12 个 API，其中 11 个一次成功，`diff` 仍 429 后再次单并发重试成功（9.698 s，schema 合法）。按保留记录与恢复过程估计共约 122 次 HTTP 尝试（初次 105 + 恢复约 17）；429 响应不产生 token，表 13 token 仅统计成功响应。最终成功记录 attempts 合计 83（4 家各 16、Moonshot 19）。
- **映射**：schema 合法的 72 条输出中，`corresponding_numpy_api` 全部与冻结参考一致（72/72，含 `conv → convolve`、`inv → linalg.inv` 及同名映射）；schema 非法记录无有效映射输出，按 16 分母计入失败，故全分母映射正确为 72/80（90%）。
- **需求覆盖率**：在 schema 合法且 `optional_parameters` 非空的记录中，`optional_parameter_requirements` 对可选参数的覆盖率均为 1.0，未发现遗漏可选参数需求。
- **人工 description 抽查**：对全部 66 条命中参考名称的 TP 需求逐条核对 Octave 文档与参考标签，66/66 语义一致、0 个明确描述错误。存在 1 个类型分歧：`zhipu` 将 `diff.k` 判为 `static_range`，冻结参考为 `dynamic_range`，其描述 “non-negative integer, static constraint independent of input array's properties” 本身合理，但按冻结口径计为 type 错误（使 `zhipu` type 准确率为 14/15）。`conv.shape` 与 `mean.outtype` 的 artifact 文档候选值残缺，按要求从宽只核语义方向与是否虚构约束。该抽查不是独立人工标注研究。
- **FP 与参考标签边界**：13 条 FP 全部属于冻结参考的边界/歧义族，并非明显幻觉：`diag-extra` 5（`ark`/`dashscope` 的 `k`，`moonshot` 的 `k,m,n`）、`reshape-extra` 5（`dashscope`/`deepseek`/`zhipu` 的 `…`，`moonshot` 的 `n, …`）、`flag-like` 2（`dashscope` 的 `ones.like`、`deepseek` 的 `zeros.like`）、`max-y` 1（`zhipu` 的 `max.y`）。冻结协议只把取值受约束的 17 条可选参数计入需求评分，`diag.k`、`max.y`、`zeros/ones.like` 以及 `reshape` 的 `…`/`n` 不在参考中；这些模型预测多数描述本身合理，反映的是“何种取值约束应纳入需求”的标签边界，而非确定性错误。
- **参考敏感度（事后发现，不替换主口径）**：Octave 文档把 `mean` 的 `all` 描述为 `dim` 的取值（`all` 维度）而非独立可选参数；4 个有效 `mean` 输出均未把 `all` 列为独立需求，官方 4 个有效 RQ1 输出中也有 3 个如此。若将 `mean.all` 从参考需求中排除（参考从 17 降为 16），五家 P/R/F1 变为：`deepseek` 0.8824/0.9375/0.9091、`qwen3.8-flash` 0.8333/0.9375/0.8824、`glm-5.3-flash` 0.8824/0.9375/0.9091、`doubao` 0.9286/0.8125/0.8667、`kimi-k3` 0.6154/0.5000/0.5517。主表保留冻结的 17 条口径，敏感度结果见 `analysis_extras.json`，并在 8.2 节列为威胁。
- **token 与费用**：实际 token 合计 424,752（prompt 295,182 / completion 129,570；其中 reasoning 122,590，占 completion 的 94.6%），低于 dry-run 上界 770,160。按 10/30/50 元每百万 token 混合单价折算约 4.25/12.74/21.24 元；未采集平台实时单价，实际费用以各平台账单为准，预计明显低于 20 元。
- **后续动作可行性与成本（2026-12-26；动作 A、B 单 API 均已另行执行）**：详见 `notes/llm-followup-feasibility-and-cost.md`。仅重跑 8 条截断请求时，若 `max_tokens=8192`，8 次请求 prompt 合计 29,287 tokens、completion 上界 65,536 tokens，按 10/30/50 元每百万混合单价估算上界约 0.95/2.84/4.74 元；提高到 16,384 时约 1.60/4.81/8.02 元。官方 `api_matcher.py` 为多阶段调用（映射、代码等价证明、可选参数提取/参数需求映射与证明、未处理 API 非数组判定、共享签名）；2026-12-26 按官方 16 API 模板/YAML 与官方 `deepseek-chat` 参考输出静态细化：单模型首轮全成功约 77–90 次调用（16 API 基础 48 次 + 参数需求映射/证明 + 其余可选参数需求；16 API 基础 48 次 prompt 共 327,031 字符），5 个模型约 460–675 次（含 20%–50% 重试；理论上限约 1,155–1,350 次），脚本仍未设 `max_tokens`/timeout、只支持单一 `OpenAI()` 环境配置。2026-12-26 已新增 `scripts/octave_calib.Dockerfile` 构建本地校准镜像 `arraydiff-octave-calib:20261226`（基于原镜像安装 Debian Octave 7.3.0，非官方 `llm.Dockerfile` 的 Octave 10.1.0），并用 `scripts/octave_matcher_stub.py` 对未修改官方 `/run/api_matcher.py` 完成 `sin` 单 API 离线 dry-run：3 次本地 stub 请求、0 外部 LLM 调用，NumPy/Octave 实际执行与 `npy-matlab` 比较通过，输出 `sin.yaml` 与官方 `rq1/deepseek-chat/exp_1/sin.yaml` 一致。随后获批准通过仅回环转发代理 `scripts/openai_usage_proxy.py`（最多 3 次外部请求、日志不含 key）完成 `deepseek-flash` × `sin` 真实单 API 标定：3/3 HTTP 200、`finish_reason=stop`、0 重试，prompt 4,487 + completion 232 = 4,719 tokens（reasoning 125），按 10/30/50 元每百万混合单价约 0.05/0.14/0.24 元，输出与官方参考一致且 `run_path` 无残留。同日进一步获批准在同一校准镜像中对 16 个 API（`sum/mean/sort/conv/zeros/ones/diag/reshape/transpose/all/diff/trace/max/eye/inv/sin`）完成 `deepseek-flash` 单模型批量标定（代理 `--max-requests 270`）：实际 86 次外部请求（基础 48 + NumPy 参数需求映射 10 + 参数证明 5 + 其余 Octave 参数需求 23），0 次被上限拦截、86/86 HTTP 200、`finish_reason=stop`、0 重试；总 182,706 tokens（prompt 106,516 / completion 76,190，其中 reasoning 73,465），延迟合计 424.478 s（均值 4.936 s、最大 40.569 s），按 10/30/50 元每百万混合单价约 1.83/5.48/9.14 元；16 个 API 的 `corresponding_numpy_api` 全部与官方 `deepseek-chat` 参考一致（16/16），完整 YAML 一致 6/16（`conv/transpose/all/trace/inv/sin`），其余 10 个仅可选参数/需求列表不同；`run_path`、代理日志无异常，记录不含鉴权信息。动作 A 的 8 次补跑实际结果见 5.8.4 节；5 模型 ×16 API 批量已于同日获批准并执行（5 个模型完整：4 个完整模型 + Moonshot 两阶段补齐；合计 80/80 YAML、映射 80/80 一致、34/80 YAML 完全一致；累计 1,521,751 tokens），实际结果见 5.8.5 节。
- **解释边界**：`qwen3.8-flash` schema 与 recall 表现最好且成本最高（112,426 tokens、长推理）；`doubao` precision 最高但 recall 较低且延迟最短；`kimi-k3` 受 4 个 `max_tokens` 截断影响，schema 与需求 recall 最低；`deepseek` 平均延迟最高（约 196 s）。每个模型每个 API 仅 1 次采样、样本量小（16 API），不能据此宣称模型稳定性或排序的统计显著性；试点本身不产生 bug 结论，也不改变“新确认 bug 数为 0”的结论。下游 handler 子集接回验证见 5.8.1 节。

#### 5.8.1 接回 fuzzer 的小预算验证（2026-12-25，脱网）

为验证“LLM 迁移结果 → handler 子集 → 官方 fuzzer 生成 → 测试审计”的最小接线，按 4.8 节设计运行两轮，详见 `notes/llm-pilot-fuzzer-validation.md` 与 `scripts/llm_pilot_to_fuzzer.py`。Docker 冒烟确认真实 handler 池为 26 个（13 创建 + 13 目标操作），精确匹配未引入 `Sinh`/`Sind`/`SinC`/`SinPi` 等邻居。

表 13b：参考 spec 与 LLM 共识 spec 的 120 秒脱网小预算验证

| Spec | 运行 ID | `statistics.csv` time(s) | 轮次 | 测试数 | invalid | 目标 API 覆盖 | 目标 API 调用 | 意外 np 调用 | 候选差异 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `spec_reference.json` | `ga_259Ricc5` | 136.33 | 3 | 32 | 0 | 14/16 | 111 | 0 | 0 |
| `spec_llm_consensus.json` | `ga_259Ricc5` | 136.82 | 3 | 32 | 0 | 14/16 | 111 | 0 | 0 |

- **接线与合规性**：两轮均退出码 0、32/32 测试 a/b 两边 `result.txt=1`、无 error/traceback、无 `bugs.csv`（候选差异 0）；全部调用属于 16 个目标 API 或允许的创建/保存 API（`np.array`、`np.savez`、`np.full`、`np.empty`、`np.identity`、`np.tri`、`np.arange`、`np.linspace`、`np.logspace`、`np.atleast_*`），意外 `np.*` 调用为 0。120 秒预算下 14/16 个目标 API 被调用，`np.convolve` 与 `np.linalg.inv` 未被调用（两者 handler 已在 26 个池内，非被过滤）；覆盖次数（两轮相同）：`sin` 16、`eye` 14、`all` 12、`max` 12、`sort` 11、`transpose` 10、`ones` 8、`sum` 6、`diag` 6、`diff` 6、`zeros` 4、`trace` 3、`reshape` 2、`mean` 1。
- **可观测可选参数审计（仅 AST keyword 语法层，非语义验证）**：两轮各自 17 条活跃 requirement 中 11 条映射到现有 handler 实际输出参数，6 条为 Octave 专有或 handler 不输出；参考/共识 spec 的 mapped present/absent 分别为 58/22 与 64/16，语法违规均 0。已观测值：`sum.dim→axis` 6/6（0×4、1×2）、`sort.dim→axis` 11/11（1×6、0×3、-1×2）、`all.dim→axis` 11/12（0×9、1×2）、`max.dim→axis` 4/12（0×4）、`zeros/ones/eye.class→dtype` 4/4、8/8、14/14（int64/float64）；`mean.dim`（1 次调用）、`diff.dim`（6 次）均为默认省略；共识的 `diag.k` 6/6（k=4）。`conv.shape→mode` 因 API 未覆盖而无观察；`reshape.…` 等 6 条未映射。`absent` 仅表示采用 NumPy 默认值，不判为违规。
- **参考 spec 与共识 spec 的差异**：映射层 16/16 一致，handler 类集合一致，因而运行时 handler 池完全相同；需求层两者活跃数均为 17，但共识缺失 `mean.all` 与 `diff.k`（后者票数 none×4、static_range×1，归为无约束，参考为 dynamic_range），新增 `diag.k`（3/3 有效 provider）与 `reshape.…`（4/5），其余 15 条一致。官方 fuzzer 不读取 requirement，两次运行同种子下 31/32 个测试文件字节完全一致，唯一不同文件 `2/ch_BwHZC2mb/a/test_BwHZC2mb.py` 仅交换 `a8=np.eye` 与 `a9=np.full` 两个独立赋值语句顺序（API/常量相同，原因未进一步归因，标记待确认）。
- **解释边界**：本验证证明 LLM 输出→spec→精确 handler 筛选→离线 fuzzer→AST 审计链路可运行，且小预算生成代码未越出目标 API 池；但官方 fuzzer 不消费 requirement，两 spec 的 handler 池也相同，因此不能作为“LLM 需求迁移提升 fuzzer 缺陷发现”的因果证据。两轮合计 64 tests、0 候选、0 LLM API 调用，不计入 37 次主 fuzzer 统计，也不改变“新确认 bug 数为 0”。

#### 5.8.2 需求语义进入生成器的 3×2 离线小实验（2026-12-25，脱网）

按 4.9 节设计完成确定性探针与 3 arm ×2 seed 共 6 次 120 秒离线 fuzzer，详见 `notes/requirement-semantics-experiment.md`、`scripts/arraydiff_subset_hook/requirement_semantics.py`、`scripts/requirement_semantics_probe.py` 与 `scripts/analyze_requirement_semantics.py`。6 次均 `--network none`、退出码 0；日志含 `random seed set`、`LLM spec exact handler filter active`、`algorithm: MOSA`、`input requirement aware: True`；两个 aware arm 额外含 `requirement semantics active from ...`，baseline 不含该行。所有运行 `invalid_test_count=0`、`unexpected_np_calls` 为空、候选差异 0。

表 13c：确定性 handler 采样探针（每个 handler 200 个固定 `seed+i` 样本；`seed=20261225`；二维 `(3,4)`/`(2,3)`，`Convolve` 一维 `(3,)`/`(4,)`）

| handler / 参数 | baseline（无需求语义） | reference_aware | consensus_aware |
|---|---|---|---|
| `Sum`/`Mean`/`All`/`Max` `axis` | 显式 129/200（`None` 71、`0` 67、`1` 62） | 显式 200/200（`0` 105、`1` 95） | 显式 200/200（`0` 105、`1` 95） |
| `Sort` `axis`（keyword 总输出） | `"None"` 45、`-1` 43、`-2` 39、`0` 38、`1` 35 | `0` 94、`1` 106；无 `None` | `0` 94、`1` 106；无 `None` |
| `Convolve` `mode` | 显式 148/200（`full` 53、`None` 52、`same` 51、`valid` 44） | 显式 200/200（`full` 61、`same` 69、`valid` 70） | 同 reference（200/200） |
| `Diff` `axis` / `n` | `axis` 165/200（含 `None` 35）；`n` 167/200（含 `None` 33） | `axis` 200/200（`0` 93、`1` 107）；`n` 200/200（`0..7`） | `axis` 200/200；`n` 167/200（含 `None` 33，共识无 `diff.k`） |
| `Diag` `k` | 显式 192/200（含 `None` 8；范围含 `-10..9`/端点） | 同 baseline（参考无 `diag.k`） | 显式 200/200（`-4..4`；`0` 37、`2` 28、`-3` 25 等） |
| `Zeros`/`Ones`/`Eye` `dtype` | 200/200 显式 `int64` | 200/200 显式 `int64` | 200/200 显式 `int64` |

表 13d：6 次 120 秒脱网 fuzzer 运行级统计与映射需求 present/observations 审计（AST keyword 层；`—` 表示该 arm 的 spec 无该需求或无调用）

| arm / seed | run ID | time(s) | 轮次 | tests | invalid | 覆盖 | 目标调用 | 候选 | `mean.dim` | `max.dim` | `diff.dim` | `diff.k` | `diag.k` | `conv.shape` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline / 20261225 | `ga_259Ricc5` | 141.31 | 4 | 40 | 0 | 16/16 | 195 | 0 | 0/3 | 8/20 | 2/11 | 1/11 | — | 0/1 |
| baseline / 20261226 | `ga_8KZWuV7t` | 150.04 | 4 | 40 | 0 | 15/16 | 141 | 0 | 6/10 | 5/5 | 8/15 | 11/15 | — | 4/5 |
| reference_aware / 20261225 | `ga_259Ricc5` | 136.41 | 3 | 32 | 0 | 10/16 | 63 | 0 | 7/7 | 6/6 | 4/4 | 4/4 | — | — |
| reference_aware / 20261226 | `ga_8KZWuV7t` | 139.75 | 4 | 40 | 0 | 12/16 | 125 | 0 | 15/15 | 21/21 | 2/2 | 2/2 | — | — |
| consensus_aware / 20261225 | `ga_259Ricc5` | 146.89 | 4 | 40 | 0 | 11/16 | 118 | 0 | 8/8 | 8/8 | 10/10 | — | 1/1 | — |
| consensus_aware / 20261226 | `ga_8KZWuV7t` | 138.84 | 4 | 40 | 0 | 14/16 | 117 | 0 | 20/20 | 16/16 | 3/3 | — | 9/9 | — |

- **审计汇总（两 seed 合并）**：`sum.dim` baseline 18/19 → aware 12/12（reference/consensus）；`mean.dim` 6/13 → 22/22、28/28；`sort.dim` 21/21 → 12/12、13/13；`all.dim` 18/23 → reference 无调用（0/0）、consensus 6/6；`diff.dim` 10/26 → 6/6、13/13；`diff.k` 12/26 → reference 6/6、consensus 无此需求；`max.dim` 13/25 → 27/27、24/24；`diag.k` consensus 10/10（baseline/reference 无此需求）；`conv.shape` baseline 4/6，aware 两 arm 在 120 秒内均未调用 `np.convolve`（0 次观察，探针已验证）；`zeros`/`ones`/`eye` 的 `dtype` 在所有 arm 均 100% 显式。所有已观测 mapped requirement 的语法违规均为 0；baseline `sort.axis` keyword 虽总出现，但值含 `-1`/`-2`（探针含 `"None"` 45/200），aware 只取 `0..ndim-1` 整数。
- **机制与合规性**：探针确认每个已映射 handler 的采样行为按预定规则变化；fuzzer 审计在已调用 API 上确认 aware arm 显式参数率 100%、0 违规、0 意外 NumPy API、0 候选；`dtype_static` 创建 handler 采样保持不变，未激活的 `diag.k`/`diff.k` 行为与 spec 对应。
- **解释边界**：reference_aware 覆盖 10/16、12/16 与 consensus_aware 11/16、14/16 低于 baseline 16/16、15/16，目标 API 调用总数也较低（188/235 vs 336）；但 reference_aware seed25 为 3 轮 32 tests、其余为 4 轮 40 tests，aware 两 arm 均未调用 `np.convolve`，且 2 个种子远不足以估计方差或做配对比较；同配置的 baseline seed25（40 tests/4 轮）与 5.8.1 先前参考运行（32 tests/3 轮）也不同，进一步表明墙钟预算下运行级指标并非严格可复现。因此不能据此宣称需求语义提升或降低覆盖/检出，也没有候选差异可用于 bug 结论。
- **口径**：本次 6 次运行独立于前序 37 次有效运行（23792.05s / 9483 tests / 69 候选），不纳入表 12 的 37 次合计，不改变“新确认 bug 数 0”；0 次 LLM API 调用、0 token 成本。

#### 5.8.3 固定轮次 ×10 种子离线对照（2026-12-25/26，脱网）

为消除 5.8.2 中 120 秒墙钟截断造成的轮次/测试数漂移，按 4.9 节设计新增可选 `ARRAYDIFF_MAX_ROUNDS` hook（`sitecustomize.py` patch `ga.base.GA.is_end`；`-b` 仍为安全时间上限，若时间预算先到则输出 warning），先完成 `baseline` seed `20261225` 的 3 轮/`-b 300` pilot，再完成 3 arm ×10 seed（首批 `20261225`–`20261229`，2026-12-26 追加 `20261230`–`20270103`）×6 轮共 30 次脱网运行（`--network none`、`PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 600 -i 5 -m 8`）。pilot 的 `statistics.csv` 为 `round=3, time=87.8, budget=300, test_count=32, invalid_test_count=0`，日志含 `fixed round limit enabled: 3` 且无 early-stop warning，批次墙钟 98 秒。首批完整实验批次 `2026-12-25T22:39:04+08:00`–`2026-12-25T23:22:19+08:00`（墙钟约 2595 秒，`failed=0`）；追加批次首次启动因 Docker Desktop 未运行导致 15 次在 0–1 秒内失败（无结果产生），启动引擎后重跑 `2026-12-26T10:04:04+08:00`–`2026-12-26T10:41:24+08:00`（`failed=0`，追加 15 次 `statistics.csv` time 合计 2206.66 秒，批次墙钟约 2240 秒）。结果位于 `results/requirement_semantics/fixed_rounds/`，首批 5 种子汇总另备份为 `summary_5seeds.json`/`summary_5seeds.md`。详见 `notes/requirement-semantics-experiment.md` 第五节。

表 13e：固定轮次 ×10 种子需求语义实验的 arm 级汇总（均值 ± 样本标准差；`ddof=1`）

| arm | n | 轮次 | `statistics.csv` time(s) | 测试数 | invalid/次（合计） | 目标 API 覆盖/16 | 目标 API 调用/次（合计） | 候选/次（合计） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline` | 10 | 6.00 ± 0.00 | 168.48 ± 48.60 [124.55–287.20] | 56.00 ± 0.00 | 0.30 ± 0.48（3） | 15.70 ± 0.48 | 321.30 ± 59.69（3213） | 0（0） |
| `reference_aware` | 10 | 6.00 ± 0.00 | 148.44 ± 25.68 [116.81–180.14] | 56.00 ± 0.00 | 0.50 ± 0.71（5） | 15.20 ± 1.32 | 256.00 ± 42.00（2560） | 0（0） |
| `consensus_aware` | 10 | 6.00 ± 0.00 | 159.38 ± 48.16 [109.62–240.93] | 56.00 ± 0.00 | 0.40 ± 0.52（4） | 15.40 ± 0.97 | 278.10 ± 39.28（2781） | 0（0） |

表 13f：30 次固定轮次运行明细（`—` 表示无缺失目标 API）

| arm | seed | run ID | time(s) | 轮次 | tests | invalid | 覆盖 | 缺失目标 API | 目标调用 | 候选 |
|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|
| baseline | 20261225 | `ga_259Ricc5` | 162.76 | 6 | 56 | 1 | 16/16 | — | 446 | 0 |
| baseline | 20261226 | `ga_8KZWuV7t` | 174.37 | 6 | 56 | 0 | 16/16 | — | 301 | 0 |
| baseline | 20261227 | `ga_83WO8F8W` | 170.92 | 6 | 56 | 1 | 16/16 | — | 321 | 0 |
| baseline | 20261228 | `ga_tB6zy3aQ` | 163.56 | 6 | 56 | 0 | 15/16 | `np.linalg.inv` | 356 | 0 |
| baseline | 20261229 | `ga_MV4pLd2E` | 146.30 | 6 | 56 | 0 | 16/16 | — | 389 | 0 |
| baseline | 20261230 | `ga_QEENhbUw` | 202.05 | 6 | 56 | 0 | 16/16 | — | 301 | 0 |
| baseline | 20261231 | `ga_Vj6Z06P4` | 124.55 | 6 | 56 | 1 | 16/16 | — | 292 | 0 |
| baseline | 20270101 | `ga_YUVhySWp` | 287.20 | 6 | 56 | 0 | 15/16 | `np.linalg.inv` | 249 | 0 |
| baseline | 20270102 | `ga_g370DWk3` | 126.94 | 6 | 56 | 0 | 15/16 | `np.sin` | 268 | 0 |
| baseline | 20270103 | `ga_Rp2iDr25` | 126.11 | 6 | 56 | 0 | 16/16 | — | 290 | 0 |
| reference_aware | 20261225 | `ga_259Ricc5` | 175.20 | 6 | 56 | 1 | 16/16 | — | 222 | 0 |
| reference_aware | 20261226 | `ga_8KZWuV7t` | 180.14 | 6 | 56 | 0 | 12/16 | `np.convolve`、`np.all`、`np.trace`、`np.linalg.inv` | 217 | 0 |
| reference_aware | 20261227 | `ga_83WO8F8W` | 175.45 | 6 | 56 | 0 | 15/16 | `np.linalg.inv` | 210 | 0 |
| reference_aware | 20261228 | `ga_tB6zy3aQ` | 150.07 | 6 | 56 | 1 | 16/16 | — | 337 | 0 |
| reference_aware | 20261229 | `ga_MV4pLd2E` | 168.70 | 6 | 56 | 0 | 16/16 | — | 232 | 0 |
| reference_aware | 20261230 | `ga_QEENhbUw` | 123.81 | 6 | 56 | 0 | 15/16 | `np.linalg.inv` | 257 | 0 |
| reference_aware | 20261231 | `ga_Vj6Z06P4` | 150.87 | 6 | 56 | 1 | 16/16 | — | 253 | 0 |
| reference_aware | 20270101 | `ga_YUVhySWp` | 118.08 | 6 | 56 | 2 | 16/16 | — | 300 | 0 |
| reference_aware | 20270102 | `ga_g370DWk3` | 125.23 | 6 | 56 | 0 | 16/16 | — | 296 | 0 |
| reference_aware | 20270103 | `ga_Rp2iDr25` | 116.81 | 6 | 56 | 0 | 14/16 | `np.mean`、`np.linalg.inv` | 236 | 0 |
| consensus_aware | 20261225 | `ga_259Ricc5` | 175.20 | 6 | 56 | 1 | 16/16 | — | 227 | 0 |
| consensus_aware | 20261226 | `ga_8KZWuV7t` | 175.57 | 6 | 56 | 1 | 15/16 | `np.convolve` | 214 | 0 |
| consensus_aware | 20261227 | `ga_83WO8F8W` | 235.50 | 6 | 56 | 0 | 15/16 | `np.all` | 310 | 0 |
| consensus_aware | 20261228 | `ga_tB6zy3aQ` | 158.48 | 6 | 56 | 0 | 13/16 | `np.reshape`、`np.max`、`np.linalg.inv` | 244 | 0 |
| consensus_aware | 20261229 | `ga_MV4pLd2E` | 144.08 | 6 | 56 | 1 | 16/16 | — | 296 | 0 |
| consensus_aware | 20261230 | `ga_QEENhbUw` | 126.45 | 6 | 56 | 0 | 16/16 | — | 285 | 0 |
| consensus_aware | 20261231 | `ga_Vj6Z06P4` | 240.93 | 6 | 56 | 1 | 16/16 | — | 277 | 0 |
| consensus_aware | 20270101 | `ga_YUVhySWp` | 109.62 | 6 | 56 | 0 | 16/16 | — | 312 | 0 |
| consensus_aware | 20270102 | `ga_g370DWk3` | 115.03 | 6 | 56 | 0 | 16/16 | — | 337 | 0 |
| consensus_aware | 20270103 | `ga_Rp2iDr25` | 112.98 | 6 | 56 | 0 | 15/16 | `np.linalg.inv` | 279 | 0 |

表 13g：映射需求 present/observations 审计（10 个种子合计；AST keyword 层；`—` 表示 spec 无该需求或无观测）

| requirement | 映射参数 | baseline | reference_aware | consensus_aware |
|---|---|---:|---:|---:|
| `sum.dim` | `axis` | 163/220 | 169/175 | 165/174 |
| `mean.dim` | `axis` | 131/216 | 172/178 | 211/216 |
| `sort.dim` | `axis` | 173/173 | 160/160 | 157/157 |
| `conv.shape` | `mode` | 71/97 | 104/104 | 73/73 |
| `zeros.class` | `dtype` | 316/316 | 241/241 | 315/315 |
| `ones.class` | `dtype` | 283/283 | 317/317 | 304/304 |
| `all.dim` | `axis` | 97/157 | 101/102 | 102/119 |
| `diff.k` | `n` | 168/255 | 155/155 | —（共识无此需求） |
| `diff.dim` | `axis` | 173/255 | 155/155 | 181/181 |
| `max.dim` | `axis` | 163/246 | 186/198 | 127/128 |
| `eye.class` | `dtype` | 237/237 | 211/211 | 184/184 |
| `diag.k` | `k` | —（参考无此需求） | —（参考无此需求） | 217/217 |

结果与审计要点：

- **固定轮次生效**：30 次运行均退出码 0、完成 6 轮、每次 56 tests（合计 1680 tests），日志均含 `fixed round limit enabled: 6`，两个 aware arm 日志含 `requirement semantics active from ...`，baseline 不含；无任何 `stopping at round ... due to time budget` warning。`statistics.csv` time 合计 4762.96 秒（baseline 1684.76 / reference_aware 1484.36 / consensus_aware 1593.84；首批 2556.30 + 追加 2206.66），合计目标 API 调用 8554 次（3213 / 2560 / 2781），候选 0，重审后意外 NumPy 调用 0。
- **12 个 invalid tests**：baseline 3、reference_aware 5、consensus_aware 4；已检查的 invalid example 全部为 `a_error=b_error=<TRIGGER_ERROR>Singular matrix</TRIGGER_ERROR>`、`a_result=b_result=0`，即 A/B 两侧同错，不是跨版本差异、不是候选 bug。
- **审计 allowlist 修正**：首批 15 份审计首次发现 8/15 次运行共 30 次 `np.empty` 被记为 `unexpected_np_calls`（baseline 7、reference 5、consensus 18）。只读检查确认其来自官方 `Empty` 创建类（`artifact/extracted/array_diff_artifact/code/chromosome/create_array.py:368`、`base.py:1065-1067`）为支持 `out` 的 handler 生成缓冲区，属于审计 allowlist 漏列，不是需求语义破坏目标 API 池。已将 `"np.empty"` 加入 `scripts/llm_pilot_to_fuzzer.py` 的 `ALLOWED_NP_CALLS` 并只重跑第一批 15 份审计与聚合（未重跑 fuzzer）；追加批次直接使用修复后的审计。30 份审计 `unexpected_np_calls` 全空，原始运行与统计未变。
- **需求审计与值分布**：所有已观测 mapped requirement 的 `violations=0`，但该口径是 AST 语法/取值类型合规（`dynamic` 接受整数/负整数与 `None`），不等于满足 Octave 非负轴语义。baseline 仍出现缺省/负轴，例如 `sort.dim` 值 `0:50, 1:49, None:32, -1:24, -2:14, 2:4`、`diff.dim` 含 `-1:87`/`-2:7`/`-3:1`、`diff.k` 含 `0:60`、`conv.shape` present 71/97；aware arm 值分布收紧：reference 的 `sort.dim` 为 `0:125, 1:33, 2:2`、`conv.shape` 为 `same:51/valid:30/full:23`、`diff.dim` 为 `0:86, 1:45, 2:23, 4:1`；consensus 的 `sort.dim` 为 `0:101, 1:41, 2:11, 3:4`、`conv.shape` 为 `valid:32/full:26/same:15`、`diff.dim` 为 `0:96, 1:67, 2:13, 3:5`、`diag.k` 为 `0:60, 1:47, -2:23, -1:18, -3:15, 7:15, 9:12` 等（含负值，符合 `range(-max(shape), max(shape)+1)` 规则）。少数 absent 项来自 handler 对 0 维/空 shape 的设计跳过路径；完整分布见 `summary.md`。
- **解释边界**：固定轮次消除了本轮墙钟截断，30 次的轮次/测试数完全对齐；但同种子各 arm 因随机数消耗路径不同仍不是严格 common random numbers 配对。aware arm 覆盖均值 15.20/15.40 与目标调用 256.00/278.10 仍低于 baseline 15.70/321.30，且 `np.convolve` 等在部分 aware 运行中未被调用；10 个种子仍不足以估计方差或判定需求语义提升/降低检出，**不产生 bug 结论**。
- **零候选的下限效应与统计功效（floor effect）**：30 次运行合计 1680 tests 均为 0 候选，0/30 与 0/1680 不能证明需求语义“消除了候选差异”，也不能区分“无效果”和“低基率下样本不足”。按精确二项分布，候选运行率的 95% 单侧置信上界为 `1 - 0.05^(1/30) = 9.50%`（双侧 95% 上界约 11.57%）；按测试计，候选测试率的 95% 单侧上界为 `1 - 0.05^(1/1680) = 0.178%`（双侧约 0.219%）。作为参照，前序 37 次主统计为 69/9483 = 0.728% 候选/测试，但两者运行预算、handler 子集和筛选阶段不同，不能直接以此推断本轮应有若干候选。更直接地说：本轮总测试量（1680）约为前序 9483 的 17.7%，且事件观测为 0，实验对稀有候选差异的统计功效很低；12 个 invalid tests 为两侧同错，进一步说明“未产生候选”不等于“覆盖了更多有效行为”。因此本节只支持“固定轮次与规则接线可运行、语法合规”的机制结论，不支持检出效果的零效应结论。
- **口径与成本**：本次 30 次运行独立于前序 37 次有效运行（23792.05s / 9483 tests / 69 候选），不纳入表 12 的 37 次合计；0 次 LLM API 调用、0 token 成本；不改变“新确认 bug 数 0”与既有 triage 状态。

#### 5.8.4 8 条截断请求补跑（2026-12-26，`max_tokens=8192`，非主口径）

经用户明确批准，仅对 5.8 节原 80 对中 8 条因 `max_tokens=4096` 截断的 `(provider, API)` 对补跑 1 次，观察提高推理预算后能否得到合法 JSON。补跑使用 `scripts/llm_pilot_migrate.py` 新增的 `--pairs provider:api` 精确选择、`--max-tokens 8192 --timeout 600 --workers 1`，`temperature=1.0`、`max_attempts=3` 不变，写入独立目录 `results/llm_pilot_rerun_8_8192_20261226/`；原冻结目录 `results/llm_pilot_20261225/` 未改写。8 条提示词、系统提示词与 215 API 目录哈希均与冻结协议一致；仅 `max_tokens` 从 4096 提高到 8192，操作 timeout 从 240 s 提高到 600 s（避免原 214.7 s 的 `deepseek/diag` 被过短超时中断）。8 条 prompt 合计 29,287 tokens，与事前估算一致。

表 13h：8 条截断补跑逐条结果（每对 1 次新采样；需求 P/R/F1 为该对结果，`—` 表示该 API 无参考需求）

| (provider, API) | finish | 延迟(s) | prompt | completion | reasoning | total | schema / 映射 | 需求 TP/FP/FN | 需求 F1 |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| `deepseek/diag` | stop | 9.850 | 3,639 | 2,012 | 1,870 | 5,651 | 是 / 是 | 0/1/0 | — |
| `zhipu/diag` | stop | 49.347 | 3,569 | 3,299 | 3,115 | 6,868 | 是 / 是 | 0/3/0 | — |
| `zhipu/zeros` | stop | 82.471 | 3,485 | 5,307 | 5,193 | 8,792 | 是 / 是 | 1/0/0 | 1.0000 |
| `ark/zeros` | stop | 58.212 | 3,847 | 3,728 | 3,657 | 7,575 | 是 / 是 | 1/0/0 | 1.0000 |
| `moonshot/eye` | stop | 38.536 | 3,627 | 2,103 | 1,975 | 5,730 | 是 / 是 | 1/0/0 | 1.0000 |
| `moonshot/max` | stop | 19.446 | 3,695 | 1,123 | 1,009 | 4,818 | 是 / 是 | 1/0/0 | 1.0000 |
| `moonshot/mean` | stop | 17.554 | 3,838 | 997 | 776 | 4,835 | 是 / 是 | 4/0/1 | 0.8889 |
| `moonshot/ones` | stop | 81.549 | 3,587 | 3,172 | 3,009 | 6,759 | 是 / 是 | 1/1/0 | 0.6667 |
| **合计** | **8/8 stop** | **356.965**（均值 44.621，最大 82.471） | **29,287** | **21,741** | **20,604** | **51,028** | **8/8 / 8/8** | **9/5/1** | — |

- **调用完整性与成本**：恰好 8 次 API 请求，最终 attempts 合计 8、0 次网络重试、0 个错误；8/8 HTTP 200、`finish_reason=stop`、schema 合法、映射正确，均不再截断。总 token 51,028（completion 中 reasoning 20,604，占 94.8%）低于事前上界 94,823；按 10/30/50 元每百万混合单价约 0.51/1.53/2.55 元（事前上界 0.95/2.84/4.74 元），以平台账单为准。与冻结主试点 424,752 tokens 合计，实际累计 475,780 tokens（对应约 4.76/14.27/23.79 元）。
- **新采样性质（关键限制）**：`temperature=1.0` 下补跑是新随机采样，**不是对原截断响应的续写**。原 4096 记录全部恰好写满 4096 completion/reasoning tokens 并以 `length` 结束；补跑中 7/8 的 completion 小于 4096（997–3,728），只有 `zhipu/zeros` 为 5,307。因此补跑证明“提高上限后新采样均可完成且合法”，不能证明原截断轨迹只需略增预算即可完成，也不能把 8/8 合法当作 `max_tokens=4096` 截断率在重复采样下的稳定估计。
- **补跑需求质量**：8 条新输出合计 TP 9 / FP 5 / FN 1（微平均 P/R/F1 = 0.6429/0.9000/0.7500）。5 个 FP 为 `deepseek/diag` 的 `k`（1）、`zhipu/diag` 的 `k/m/n`（3）、`moonshot/ones` 的 `like`（1）；1 个 FN 为 `moonshot/mean` 缺 `all`。这些仍全属原参考标签边界族，无新的明显幻觉；schema 与映射均为 8/8 正确。
- **事后敏感性（仅作描述，不替换主口径）**：若将这 8 条新采样替换冻结 80 对中的截断记录，整体 schema/映射 72/80 → 80/80，需求 TP/FP/FN 66/13/19 → 75/18/10，微平均 P/R/F1 0.8354/0.7765/0.8049 → 0.8065/0.8824/0.8427。逐模型结果见表 13i；`deepseek` 与 `glm` 因新采样多出边界族 FP 而 precision 下降，说明 schema 合法率提高并不单调带来需求 F1 提高；由于新采样非原轨迹，这些数值不能解释为单纯提高预算的因果效应，表 13 的冻结主表与 token 统计保持 4096 口径。

表 13i：以 8192 新采样替换 8 条截断记录后的逐模型敏感性（不替换表 13 主口径）

| 模型 | schema 合法（原 → 替换） | 需求 TP/FP/FN（原 → 替换） | 需求 P / R / F1（原 → 替换） |
|---|---:|---|---|---|
| `deepseek-flash` | 15/16 → 16/16 | 15/2/2 → 15/3/2 | 0.8824/0.8824/0.8824 → 0.8333/0.8824/0.8571 |
| `qwen3.8-flash` | 16/16 → 16/16 | 15/3/2 → 15/3/2 | 0.8333/0.8824/0.8571（不变） |
| `glm-5.3-flash` | 14/16 → 16/16 | 15/2/2 → 16/5/1 | 0.8824/0.8824/0.8824 → 0.7619/0.9412/0.8421 |
| `doubao-seed-2-2-turbo-261215` | 15/16 → 16/16 | 13/1/4 → 14/1/3 | 0.9286/0.7647/0.8387 → 0.9333/0.8235/0.8750 |
| `kimi-k3` | 12/16 → 16/16 | 8/5/9 → 15/6/2 | 0.6154/0.4706/0.5333 → 0.7143/0.8824/0.7895 |
| **合计** | **72/80 → 80/80** | **66/13/19 → 75/18/10** | **0.8354/0.7765/0.8049 → 0.8065/0.8824/0.8427** |

- **产物与边界**：`results/llm_pilot_rerun_8_8192_20261226/` 下的 `protocol.json`、`raw/`（8 条）、`summary.json`、`summary.csv`、`runs.jsonl`、`run_*.log`、`summarize.log`；补跑不接 fuzzer、不改变 37 次主统计、不改变“新确认 bug 数 0”，该补跑批次本身 0 个其他 LLM API 调用（动作 B 单 API、单模型 16 API 与 5 模型 ×16 API 批量标定其后另行执行，见 5.8.5 节）。

#### 5.8.5 官方 `api_matcher.py` 5 模型 ×16 API 批量标定（2026-12-26，5 个模型完整）

经用户批准，新增 `scripts/run_official_matcher_5models.sh`，在本地校准镜像 `arraydiff-octave-calib:20261226`（Debian Octave 7.3.0，非官方 10.1.0）中对未修改官方 `/run/api_matcher.py` 运行固定 16 个 Octave API（`sum/mean/sort/conv/zeros/ones/diag/reshape/transpose/all/diff/trace/max/eye/inv/sin`），`temperature=1.0`，按 provider 串行调用 `deepseek-flash`、`qwen3.8-flash`、`glm-5.3-flash`、`doubao-seed-2-2-turbo-261215`、`kimi-k3`。每家使用独立输出目录、代理硬上限 `--max-requests 270` 与 2,000,000 tokens 全局预算门槛；API key 仅从主机环境变量映射为容器内 `OPENAI_API_KEY`，日志不含 key/Authorization。该批次是 16 API 的国产模型标定，不是论文原始 5 模型或 RQ1 全量复现。

执行历经首轮、4 家重试、Moonshot 节流重跑与缺失 5 个 API 补齐，失败/部分记录均保留未覆盖：

- **首轮 5 模型批次**（`results/official_matcher_calib_20261226/real_5models_20261226/`）：仅 DeepSeek 完整（87 次请求、219,367 tokens、16/16 YAML）；DashScope 部分（40 次 HTTP 200 + 171 次 502、162,793 tokens、7/16 YAML）；Zhipu、Ark、Moonshot 全部 HTTP 502 失败（各 270 次 502、18 次被上限拦截、0 tokens、0 YAML）。旧脚本未校验输出，官方 matcher 退出码仍为 0；随后修复 `scripts/run_official_matcher_5models.sh` 并扩展为支持 `APIS` 子集与动态期望 YAML 数：期望 YAML 数不足或拦截数非 0 时置 `verified_exit_code=5`，非 200 状态次数记录在日志中（允许已恢复的瞬时 502 不强制失败）。首轮 502 根因只能确认到容器/代理侧上游连接失败（`URLError`/`RemoteDisconnected`，具体原因待确认；首轮日志未保留详细原因），后续主机/容器连通性检查与 4 家预检均成功（预检 4 次 HTTP 200，共 579 tokens：DashScope 106 / Zhipu 56 / Ark 72 / Moonshot 345）。
- **重试 4 家**（`results/official_matcher_calib_20261226/real_5models_retry_20261226/`）：DashScope 81/81 HTTP 200/`stop`、305,118 tokens、16/16 YAML；Zhipu 83/83 200、416,110 tokens、16/16 YAML；Ark 79/79 200、139,526 tokens、16/16 YAML；三家均 0 重试、0 拦截、`verified_exit_code=0`。Moonshot 因组织/用户 RPM 限制 3 次/分钟出现 237 次 HTTP 429（另 33 次 200），71,826 tokens、8/16 YAML，脚本正确返回 `verified_exit_code=5`。
- **Moonshot 节流重跑**（`results/official_matcher_calib_20261226/real_5models_rerun_moonshot_20261226/`，`MIN_INTERVAL=21`、`MAX_TOTAL_TOKENS=600000`）：170 条日志记录中 61 次 HTTP 200/`stop`、26 次 502、83 次 429（2026-12-26 12:39 UTC 起响应为低余额/账户暂停），0 拦截、163,750 tokens，仅 11/16 YAML（缺 `eye/inv/max/sin/trace`），`host_exit_code=0`、`matcher_exit_code=0`、`verified_exit_code=5`。节流已消除 RPM 429，但余额不足/暂停导致当时无法补齐；该轮 11/16 作为合并第一阶段保留。
- **Moonshot 补齐缺失 5 个 API**（`results/official_matcher_calib_20261226/real_5models_moonshot_fill_20261226/`）：用户确认充值后批准继续；以 `APIS=eye,inv,max,sin,trace`、`PROVIDERS=moonshot`、`MIN_INTERVAL=21`、`MAX_REQUESTS=45`、`MAX_TOTAL_TOKENS=150000` 在新目录运行官方未修改 `/run/api_matcher.py`。实际 20 条日志记录：19 次 HTTP 200/`stop`、1 次 HTTP 502（官方脚本重试后恢复）、0 次 429、0 次被上限拦截；成功响应 42,682 tokens（prompt 28,563 / completion 14,119 / reasoning 13,262；缓存命中 12,544）；成功请求延迟合计 319.779 s、均值 16.830 s、最大 80.432 s；请求时间 14:20:43–14:29:21 UTC。生成 5/5 YAML（`eye/inv/max/sin/trace`），`octave_api_not_handle.csv` 与 `octave_api_non_array.csv` 仅表头，`host_exit_code=0`、`matcher_exit_code=0`、`verified_exit_code=0`；5 个映射均与官方参考一致（5/5），其中 4 个 YAML 完全一致（`inv/max/sin/trace`），`eye.yaml` 仅可选参数需求描述措辞不同。运行前查询 Moonshot 余额 9.8709 元，补跑后查询仍为 9.8709 元（可能账单延迟，实际扣费以平台为准）。
- **Moonshot 合并结果**（`.../real_5models_moonshot_fill_20261226/moonshot/combined_output/`，附 `combined_manifest.json`）：合并两阶段共 16/16 YAML（11 个来自节流重跑、5 个来自补齐）；合并日志 190 条中 80 次 HTTP 200/`stop`、27 次 HTTP 502、83 次 HTTP 429、0 次被上限拦截；成功响应 206,432 tokens（prompt 107,715 / completion 98,717 / reasoning 95,304；缓存命中 37,120）；成功请求延迟合计 2,491.393 s、均值 31.142 s、最大 307.850 s。映射 16/16 与官方参考一致；YAML 完全一致 7/16（`conv/transpose/all/trace/max/inv/sin`）；`zeros.yaml` 仍因 `description` 含未加引号冒号而无法被 PyYAML 解析（原始映射文本匹配官方 `zeros`，待确认，不宣称 bug）；除该文件外 15 个可解析文件中 7 个完全一致。合并目录不修改两阶段原始输出与日志。

表 13j：5 模型 ×16 API 标定结果汇总（5 个模型完整；token 与延迟仅统计 HTTP 200 成功响应）

| 模型 | 请求 / HTTP 200 | YAML | 映射与官方参考一致 | YAML 完全一致 | prompt / completion / reasoning / total tokens | 延迟合计 / 均值 / 最大 (s) |
|---|---:|---:|---:|---:|---|---:|
| `deepseek-flash` | 87 / 87 | 16/16 | 16/16 | 6/16 | 108,611 / 110,756 / 107,771 / 219,367 | 603.678 / 6.939 / 54.282 |
| `qwen3.8-flash` | 81 / 81 | 16/16 | 16/16 | 7/16 | 110,147 / 194,971 / 192,014 / 305,118 | 2,361.669 / 29.156 / 283.097 |
| `glm-5.3-flash` | 83 / 83 | 16/16 | 16/16 | 6/16 | 104,914 / 311,196 / 307,638 / 416,110 | 4,778.885 / 57.577 / 537.533 |
| `doubao-seed-2-2-turbo-261215` | 79 / 79 | 16/16 | 16/16 | 8/16 | 113,312 / 26,214 / 23,500 / 139,526 | 527.546 / 6.678 / 48.016 |
| `kimi-k3`（两阶段合并） | 190 条日志 / 80 次 200 | 16/16 | 16/16 | 7/16（`zeros.yaml` 不可解析） | 107,715 / 98,717 / 95,304 / 206,432 | 2,491.393 / 31.142 / 307.850 |
| **5 模型合计** | **520 条日志 / 410 次 200** | **80/80** | **80/80** | **34/80** | **544,699 / 741,854 / 726,227 / 1,286,553** | **10,763.171 / — / —** |

- **完整性与一致性**：5 个模型共 410 次 HTTP 200/`stop`（4 个单阶段完整模型 330/330 无重试；Moonshot 两阶段合并 80 次 200，含 1 次可恢复 502 重试以及早期 502/429 记录），80/80 YAML 生成，`corresponding_numpy_api` 80/80 与官方 `deepseek-chat` 参考一致；`octave_api_not_handle.csv` 在各模型输出中均仅表头（Moonshot 合并视图同），`run_path` 无残留。逐模型 YAML 完全一致为 6/16、7/16、6/16、8/16、7/16（合计 34/80）；两两完整 YAML 完全一致数 5–7/16（DeepSeek–DashScope 6、DeepSeek–Zhipu 6、DeepSeek–Ark 6、DeepSeek–Moonshot 6、DashScope–Zhipu 5、DashScope–Ark 7、DashScope–Moonshot 7、Zhipu–Ark 7、Zhipu–Moonshot 5、Ark–Moonshot 7），差异集中在可选参数/需求列表而非 API 映射。
- **Moonshot 结果与合并**：节流重跑（11/16，61 次 200/163,750 tokens）与补齐批次（5/16，19 次 200 + 1 次 502 重试/42,682 tokens）合并为 16/16 YAML；合并日志 190 条中 80 次 HTTP 200/`stop`、27 次 502、83 次 429，成功响应 206,432 tokens、延迟合计 2,491.393 s。16 个映射均与官方参考一致（16/16），YAML 完全一致 7/16（`conv/transpose/all/trace/max/inv/sin`）；`zeros.yaml` 的 `description` 含未加引号的 `: ` 导致 PyYAML `ScannerError`，其原始 `corresponding_numpy_api` 文本仍匹配官方 `zeros`，是否为官方导出格式问题待确认（不宣称 bug），除该文件外 15 个可解析文件中 7 个完全一致。`combined_manifest.json` 记录逐文件来源、阶段与 SHA-256，原始两阶段目录未改写。
- **token 与费用口径**：5 个模型成功响应 1,286,553 tokens（4 个完整模型 1,080,121 + Moonshot 两阶段 206,432，其中补齐批次 42,682），按 10/30/50 元每百万混合单价约 12.87/38.60/64.33 元。首轮失败/部分尝试与重试的无效或重跑用量为首轮 DashScope 162,793 + 重试 Moonshot 71,826 + 预检 579 = 235,198 tokens；自 5 模型批次批准以来累计消耗 **1,521,751 tokens**（约 15.22/45.65/76.09 元，以平台账单为准）。连同此前单 API 与单模型 16 API 标定（4,719 + 182,706 = 187,425 tokens），官方 `api_matcher.py` 真实调用累计 1,709,176 tokens（约 17.09/51.28/85.46 元）。
- **安全与脱敏**：代理日志仅记录请求元数据、usage、响应摘要与错误预览，不含 key/Authorization；Moonshot 429/错误响应中的账户标识与 token 样字符串已对 JSONL 脱敏，期间 `matcher.log` 曾原样落入上游错误体，已就地脱敏并扫描确认无残留。`scripts/openai_usage_proxy.py` 已增加 `--min-interval` 节流（实际用于 Moonshot 21 秒）与对 HTTP `>=400` 响应体在记录/转发前统一 `redact_secrets()`，并通过本地伪造 429 的离线自测。新增补齐目录扫描 36 个文件无敏感模式命中，5 个环境变量值出现 0 次，20 行请求 JSONL 全部可解析为 JSON；运行前后余额均查询为 9.8709 元（可能账单延迟，实际扣费以平台为准）。
- **边界**：首轮 502 根因待确认；`zeros.yaml` 不可解析待确认，不宣称 bug。Moonshot 两阶段补齐后 5 个模型均完成 16/16 API，但结果仍为国产模型、Debian Octave 7.3.0（非官方 10.1.0）、`temperature=1.0` 每 API 单次采样，不能与论文 RQ1 指标直接比较；所有结果目录 gitignored。

#### 5.8.6 官方 `api_matcher.py` 输出字段级分析（2026-12-27，离线只读）

为区分“原始文本完全一致”与“结构字段一致”，新增 `scripts/analyze_official_matcher_fields.py`，仅离线读取上述 5 模型 ×16 API 的 80 个已有 YAML 与官方参考目录 `artifact/extracted/array_diff_artifact/rq1/deepseek-chat/exp_1`，使用 `yaml.safe_load` 对比；无网络/LLM API 调用，不修改模型输出或 artifact。产物写入 gitignored 的 `results/official_matcher_calib_20261226/field_level_analysis_20261227/`（`field_level_report.md`、`field_level_summary.json`、`field_level_records.json`、`field_level_per_model.csv`、`field_level_per_api.csv`）。

分析口径：`raw_exact` 为原始文本精确比较；`parsed_exact` 为 YAML 解析后字典完全相等；字段级分母为可解析的 79 个文件。`optional_parameters_set` 忽略列表顺序，`optional_parameters_order` 保留顺序；需求名称分别按集合与顺序统计；`type` 与 `description` 仅在按名称匹配的需求上比较；`description` 词面相似度使用标准库 `difflib.SequenceMatcher`，仅描述措辞差异，不作语义正确性判定。

表 13k：官方 `api_matcher.py` 输出字段级一致率（2026-12-27 离线重算）

| 指标 | 结果 | 说明 |
|---|---:|---|
| 原始文本完全一致 | 34/80（42.5%） | 全部 80 个 YAML |
| 原始文本 `corresponding_numpy_api` 一致 | 80/80（100%） | 含不可解析的 `moonshot:zeros`（按原始文本行） |
| PyYAML 可解析 | 79/80（98.75%） | 仅 `moonshot:zeros` 报 `ScannerError: mapping values are not allowed here` |
| 解析后字典完全一致 | 34/79（43.04%） | 全部文件口径 34/80（42.5%） |
| `name` / `html_filename` / `parameters` / `corresponding_numpy_api` | 均 79/79（100%） | 字段级分母为可解析文件 |
| `optional_parameters` presence / 集合 / 顺序 | 76 / 57 / 55（分母 79） | 集合一致比顺序一致多 2 条（doubao `zeros`/`ones` 仅顺序不同） |
| 顶层键集合 | 72/79（91.14%） | 3 个 `reshape` 加 `optional_parameters`、3 个 `diag` 加需求、1 个 `diff` 缺需求键 |
| `optional_parameter_requirements` presence / 列表完全一致 / 名称集合 / 名称顺序 | 73 / 39 / 66 / 62（分母 79） | 名称集合忽略顺序；名称顺序保留列表顺序 |
| 需求名称配对累计 | 参考 84 / 模型 82 / 匹配 73 / 缺失 11 / 多出 9；P/R/F1 = 0.890244/0.869048/0.879518 | 按需求名称 micro 统计 |
| 匹配需求 `type` 一致 | 71/73（97.26%） | 仅 `diff:k` 在 deepseek-flash/glm-5.3-flash 为 `static_range`，参考为 `dynamic_range` |
| 匹配需求 `description` 精确一致 / 空白规范化后一致 / 词面相似度均值 | 30/73（41.1%）/ 30/73 / 0.81013 | 词面相似度仅作措辞参考，非语义判定 |

表 13l：字段级指标逐模型结果（分母为各自可解析文件数）

| 模型 | 原始一致 | 可解析 | 解析后一致/可解析 | optional 集合 | 需求名称集合 | 需求顺序 | 需求列表 | 需求 P/R/F1 | type 一致/匹配 | 描述精确一致/匹配 | 词面相似度均值 |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| `deepseek-flash` | 6/16 | 16/16 | 6/16 | 9/16 | 14/16 | 13/16 | 8/16 | 0.842105/0.941176/0.888889 | 15/16 | 7/16 | 0.827218 |
| `qwen3.8-flash` | 7/16 | 16/16 | 7/16 | 13/16 | 12/16 | 12/16 | 7/16 | 0.777778/0.823529/0.8 | 14/14 | 7/14 | 0.836154 |
| `glm-5.3-flash` | 6/16 | 16/16 | 6/16 | 10/16 | 15/16 | 13/16 | 8/16 | 1.0/0.941176/0.969697 | 15/16 | 5/16 | 0.764581 |
| `doubao-seed-2-2-turbo-261215` | 8/16 | 16/16 | 8/16 | 14/16 | 14/16 | 13/16 | 9/16 | 1.0/0.823529/0.903226 | 14/14 | 5/14 | 0.797081 |
| `kimi-k3` | 7/16 | 15/16 | 7/15 | 11/15 | 11/15 | 11/15 | 7/15 | 0.866667/0.8125/0.83871 | 13/13 | 6/13 | 0.831184 |

- **结构字段稳定**：可解析文件中 `name`、`html_filename`、`parameters`、`corresponding_numpy_api` 均 79/79（100%）；原始文本映射 80/80（含不可解析的 `moonshot:zeros`）。
- **原始完全一致率会低估结构一致性**：`sum` 与 `sort` 原始均 0/5 完全一致，但需求名称/类型均 10/10 一致；`sum` 差异仅为描述措辞（描述精确 5/10），`sort` 差异为 deepseek-flash/glm-5.3-flash/doubao 三个模型需求顺序 `dim,mode`（参考 `mode,dim`）及描述措辞（描述精确 5/10）。
- **主要缺项/多项**：`mean` 5 个模型均缺需求/可选参数 `all`，qwen3.8-flash/doubao 另缺 `vecdim`（缺失合计 7）；`zeros`/`ones` 主要在 `like`/`class`/`var` 的可选参数集合或顺序不一致（doubao 仅顺序颠倒，qwen3.8-flash 集合与参考一致）；`diag`/`reshape` 部分模型额外加入 `m`/`n`/`…` 或需求；`eye`/`max` 部分模型多出可选参数；`diff` 除 `k` 类型不一致（deepseek-flash/glm-5.3-flash）外，qwen3.8-flash/doubao 缺 `k`、kimi-k3 缺整段需求；`conv` 仅 glm-5.3-flash 描述不同。
- **描述与解析边界**：匹配需求上 `description` 精确一致 30/73（41.1%），词面相似度均值 0.81013；不能据此宣称语义等价。`moonshot:zeros` 因 `description` 未加引号冒号导致 `ScannerError`，原始映射文本仍匹配官方 `zeros`，原因待确认，不宣称 bug。以上仍为国产模型、Debian Octave 7.3.0（非官方 10.1.0）、`temperature=1.0` 单样本结果。
- **定向重采样已执行至 n=4（2026-12-27，经用户批准）**：按 `notes/matcher-targeted-experiment-design.md` 对 `deepseek-flash`/`qwen3.8-flash` × `mean/diff/diag/reshape` 8 个组合先做一次同流程重采样，随后追加两次重复（三次分别 50/49/50 次请求、159,878/145,393/157,071 tokens，合计 149 次请求、462,342 tokens、24/24 YAML、映射 24/24 一致、0 拦截）；离线字段级逐次 3/8、4/8、3/8 复现基线全部主要结构类别，严格同集合 2/8、3/8、3/8，n=4 中仅 `deepseek:mean` 三次重采样均严格同集合，按预注册规则倾向 H2（采样方差）。结果见 5.8.7 节；未修改官方 prompt/脚本/Octave 环境与既有 80 输出主口径，不产生新 bug 结论。

### 5.8.7 官方 `api_matcher.py` 字段级差异定向重采样（2026-12-27，经用户批准执行；n=4）

为区分 5.8.6 的字段差异是系统性问题（H1）还是 `temperature=1.0` 下采样方差（H2），按 `notes/matcher-targeted-experiment-design.md` 对 `deepseek-flash`/`qwen3.8-flash` × `mean/diff/diag/reshape` 共 8 个模型×API 组合执行一次同流程重采样（run1）。沿用本地校准镜像 `arraydiff-octave-calib:20261226`（Debian Octave 7.3.0，非官方 10.1.0）、未修改官方 `/run/api_matcher.py` 与 `temperature=1.0`；使用新目录 `results/official_matcher_calib_20261226/targeted_4api_20261227/`，既有基线输出与 80 输出主口径未改写。脚本 `scripts/run_official_matcher_5models.sh` 以 `APIS=mean,diff,diag,reshape`、`PROVIDERS=deepseek,dashscope`、`MAX_REQUESTS=60`（每 provider）、`MAX_TOTAL_TOKENS=250000`（provider 间检查门槛）按 provider 串行执行，未触发上限、429/502/鉴权失败或 `verified_exit_code != 0`。

随后用户明确指示“再跑两次，凑到 n=4”，同日批准追加两次同流程同上限重复（rep2、rep3；事前按约 32 万 tokens、3.20/9.60/15.98 元估计），分别写入 `.../targeted_4api_20261227_rep2/` 与 `..._rep3/`；两次串行运行、仍不改既有基线。rep2 于 04:25:01–04:38:20 UTC 运行，实际 49 次请求、145,393 tokens（DeepSeek 26 次/61,799，DashScope 23 次/83,594）；rep3 于 04:38:20–04:53:18 UTC 运行，实际 50 次请求、157,071 tokens（DeepSeek 27 次/67,310，DashScope 23 次/89,761）。两次均全部 HTTP 200/`stop`、0 非 200/0 拦截、8/8 YAML 可解析且映射一致、两 provider `verified_exit_code=0`、`BATCH_DONE overall_status=0`。

表 13m：定向重采样执行与预算汇总

| provider | model | 请求 / HTTP 200 / `stop` | 非 200 / 拦截 | prompt / completion / reasoning / total tokens | 成功延迟合计 / 均值 / 最大 (s) | YAML / 可解析 / 映射一致 | `verified_exit_code` |
|---|---|---:|---:|---|---:|---:|---:|
| `deepseek` | `deepseek-flash` | 26 / 26 / 26 | 0 / 0 | 30,849 / 30,541 / 29,706 / 61,390 | 133.675 / 5.141 / 18.725 | 4 / 4 / 4 | 0 |
| `dashscope` | `qwen3.8-flash` | 24 / 24 / 24 | 0 / 0 | 31,559 / 66,929 / 66,070 / 98,488 | 798.546 / 33.273 / 116.393 | 4 / 4 / 4 | 0 |
| **合计** | — | **50 / 50 / 50** | **0 / 0** | **62,408 / 97,470 / 95,776 / 159,878** | **932.221 / — / —** | **8 / 8 / 8** | 两 provider 均 0 |

- 两 provider 的 `host_exit_code=0`、`matcher_exit_code=0`、`verified_exit_code=0`；`batch.log` 记录 `BATCH_DONE overall_status=0 cumulative_tokens=159878`，未触发 25 万 tokens 门槛（159,878 ≤ 250,000），0 次被 `MAX_REQUESTS` 拦截；成功请求时间 2026-12-27 03:55:38–03:57:51 UTC（DeepSeek）与 03:57:57–04:10:51 UTC（DashScope），两个 `octave_api_*.csv` 均仅表头。
- 实际 159,878 tokens（略低于事前约 16–25 万估算），按 10/30/50 元每百万混合单价约 **1.60 / 4.80 / 7.99 元**（以平台账单为准）。追加两次实际合计 302,464 tokens（rep2 145,393、rep3 157,071；按 10/30/50 元每百万约 **3.02 / 9.07 / 15.12 元**），略低于事前约 32 万估算；三次定向重采样合计 149 次请求、462,342 tokens（约 4.62/13.87/23.12 元）；5 模型批次及全部定向重采样累计 1,984,093 tokens（约 19.84/59.52/99.20 元），连同单 API/单模型官方 `api_matcher.py` 真实调用累计 2,171,518 tokens（约 21.72/65.15/108.58 元）。
- 离线字段分析使用新增 `scripts/analyze_targeted_matcher_resampling.py`（只读、无网络/LLM 调用；复用既有字段级对比逻辑），将每个新 YAML 同时与官方参考及该模型既有基线比较，输出到 `targeted_4api_20261227/field_level_analysis/` 的 `targeted_field_summary.json`、`targeted_field_records.json`、`targeted_field_per_combo.csv` 与该节报告。`main_categories` 只统计结构性类别（`optional_parameters` 缺失/多出/顺序、`optional_parameter_requirements` 缺失/多出/顺序/`type` 不匹配、presence 或标量字段不匹配），`description` 措辞差异不计入主要结构类别。

表 13n：定向重采样逐组合字段级判定

| 模型 | API | 基线主要结构类别 | 新采样主要结构类别 | 复现全部 / 同集合 | 判定 |
|---|---|---|---|---|---|
| `deepseek-flash` | `mean` | `optional_missing:all`, `req_missing:all`, `req_order_changed` | 同左 | 是 / 是 | 稳定同集合 |
| `deepseek-flash` | `diff` | `req_type_mismatch:k` | `req_type_mismatch:k`, `req_order_changed` | 是 / 否 | `k` 类型差异稳定复现，另新增需求顺序差异（`dim,k` vs `k,dim`） |
| `deepseek-flash` | `diag` | `optional_extra:m,n`, `req_extra:k,m,n`, `requirements_presence_changed` | `optional_extra:m,n`, `req_extra:n`, `requirements_presence_changed` | 否 / 否 | 部分改变：`req_extra:k,m` 消失，仍多可选参数 `m/n` 与需求 `n` |
| `deepseek-flash` | `reshape` | `optional_extra:m,n,…`, `optional_presence_changed` | 同左 | 是 / 是 | 稳定同集合 |
| `qwen3.8-flash` | `mean` | `optional_missing:all,vecdim`, `req_missing:all,vecdim`, `req_order_changed` | `optional_missing:all`, `req_missing:all`, `req_order_changed` | 否 / 否 | `vecdim` 缺失消失（新采样补回），仍缺 `all` 且需求顺序不同 |
| `qwen3.8-flash` | `diff` | `req_missing:k` | `req_type_mismatch:k` | 否 / 否 | 缺 `k` 消失但变为 `k` 类型 `static_range` 不匹配（改变类别） |
| `qwen3.8-flash` | `diag` | `optional_extra:m,n`, `req_extra:k`, `requirements_presence_changed` | `req_extra:k`, `requirements_presence_changed` | 否 / 否 | 可选参数 `m,n` 多出消失，仍多需求 `k` |
| `qwen3.8-flash` | `reshape` | `optional_extra:m,n,...`, `optional_presence_changed`, `req_extra:n,m,...`, `requirements_presence_changed` | `optional_extra:m,n,…`, `optional_presence_changed`, `req_extra:…`, `requirements_presence_changed` | 否 / 否 | 多出需求 `n,m` 消失；省略号从 ASCII `...` 变为 Unicode `…` |

- **首轮（run1）预注册规则结果**：8 个组合中仅 **3/8** 复现基线全部主要结构类别（`deepseek-flash` 的 `mean`/`diff`/`reshape`，`qwen3.8-flash` 0/4），严格类别集合相同仅 **2/8**（`deepseek-flash` 的 `mean`/`reshape`）；未达到 ≥6/8 的 H1 阈值，倾向支持 **H2（采样方差，需更多重复或多次采样汇总）**。分模型：DeepSeek 3/4 复现全部、2/4 同集合；DashScope 0/4、0/4。
- **run1 解释边界**：类别按字段名/值精确比较，Unicode `…` 与 ASCII `...` 记为不同名称；即使把两种省略号视为同一变体，`qwen3.8-flash:reshape` 仍丢失需求 `n,m`，且 `deepseek:diag`、`qwen:mean/diff/diag` 的主要类别也发生改变，复现全部类别仍不足 6/8，H2 倾向不变。原始文本完全一致 0/8、解析后字典完全一致 0/8（符合设计预期，且设计未设该成功线）；`description` 措辞差异仅作统计，不作语义判定。

表 13o：追加两次定向重采样（rep2、rep3）执行与预算汇总

| 样本 | provider | model | 请求 / HTTP 200 / `stop` | 非 200 / 拦截 | prompt / completion / reasoning / total tokens | 成功延迟合计 / 均值 / 最大 (s) | YAML / 可解析 / 映射一致 |
|---|---|---|---:|---:|---|---:|---:|
| rep2 | `deepseek` | `deepseek-flash` | 26 / 26 / 26 | 0 / 0 | 30,849 / 30,950 / 30,096 / 61,799 | 144.362 / 5.552 / 36.295 | 4 / 4 / 4 |
| rep2 | `dashscope` | `qwen3.8-flash` | 23 / 23 / 23 | 0 / 0 | 30,776 / 52,818 / 51,921 / 83,594 | 637.536 / 27.719 / 193.407 | 4 / 4 / 4 |
| **rep2 合计** | — | — | **49 / 49 / 49** | **0 / 0** | **61,625 / 83,768 / 82,017 / 145,393** | **781.898 / — / —** | **8 / 8 / 8** |
| rep3 | `deepseek` | `deepseek-flash` | 27 / 27 / 27 | 0 / 0 | 32,507 / 34,803 / 33,898 / 67,310 | 152.018 / 5.630 / 40.589 | 4 / 4 / 4 |
| rep3 | `dashscope` | `qwen3.8-flash` | 23 / 23 / 23 | 0 / 0 | 30,776 / 58,985 / 58,117 / 89,761 | 732.800 / 31.861 / 135.644 | 4 / 4 / 4 |
| **rep3 合计** | — | — | **50 / 50 / 50** | **0 / 0** | **63,283 / 93,788 / 92,015 / 157,071** | **884.818 / — / —** | **8 / 8 / 8** |
| **追加两次合计** | — | — | **99 / 99 / 99** | **0 / 0** | **124,908 / 177,556 / 174,032 / 302,464** | **1,666.716 / — / —** | **16 / 16 / 16** |

- **追加两次运行有效性**：rep2/rep3 的 `host_exit_code`、`matcher_exit_code`、`verified_exit_code` 均为 0；成功请求时间 2026-12-27 04:25:06–04:27:22 UTC（rep2 DeepSeek）与 04:27:37–04:37:19 UTC（rep2 DashScope）、04:38:22–04:40:55 UTC（rep3 DeepSeek）与 04:41:01–04:52:10 UTC（rep3 DashScope）；各批 `octave_api_*.csv` 均仅表头。

- **n=4 离线汇总**：在既有单批分析器分别分析 rep2/rep3 后，新增只读汇总脚本 `scripts/aggregate_targeted_matcher_n4.py`（无网络/LLM 调用），读取基线及三次重采样的 `targeted_field_records.json`，将每个组合合并为基线 + run1 + rep2 + rep3 共 4 次观测（8 组合共 32 个组合×观测；24 个重采样观测），输出到 `results/official_matcher_calib_20261226/targeted_4api_n4_analysis_20261227/` 的 `targeted_n4_summary.json`、`targeted_n4_per_combo.csv`、`targeted_n4_sample_categories.csv`、`targeted_n4_per_category.csv` 与 `targeted_n4_report.md`。

表 13p：定向重采样 n=4 逐组合稳定性汇总

| 模型 | API | 基线类别数 | run1 / rep2 / rep3 类别数 | 复现全部基线（次数） | 严格同集合（次数） | n=4 稳定性摘要 |
|---|---|---:|---|---:|---:|---|
| `deepseek-flash` | `mean` | 3 | 3 / 3 / 3 | 3/3 | 3/3 | 三次均严格同集合，n=4 唯一集合不变组合 |
| `deepseek-flash` | `diff` | 1 | 2 / 1 / 1 | 1/3 | 0/3 | 基线 `k` 类型差异仅 run1 出现；rep2/rep3 为缺 `k`，类别不稳定 |
| `deepseek-flash` | `diag` | 6 | 4 / 4 / 4 | 0/3 | 0/3 | 三次均保留 `m/n` 多出与 presence 变化；新增需求在 `k`/`n` 间变化，未复现完整基线 |
| `deepseek-flash` | `reshape` | 4 | 4 / 6 / 4 | 3/3 | 2/3 | 基线类别三次均复现；rep2 额外多出需求 `…` 与 presence 变化 |
| `qwen3.8-flash` | `mean` | 5 | 3 / 5 / 4 | 1/3 | 1/3 | 仅 rep2 严格同集合；全集合缺 `all` 持续，`vecdim` 缺失 2/3、顺序变化 2/3 |
| `qwen3.8-flash` | `diff` | 1 | 1 / 1 / 1 | 2/3 | 2/3 | rep2/rep3 缺 `k`；run1 为 `k` 类型不匹配 |
| `qwen3.8-flash` | `diag` | 4 | 2 / 2 / 2 | 0/3 | 0/3 | 三次重采样彼此一致（`req_extra:k` + presence 变化），但均缺基线多出的可选 `m/n`，0/3 复现完整基线 |
| `qwen3.8-flash` | `reshape` | 8 | 6 / 8 / 7 | 0/3 | 0/3 | 三次均未复现完整基线；需求 `m/n` 与省略号变体在重采样间变化，0/3 严格同集合 |

- **逐次预注册判定**：rep2 4/8 复现基线全部主要结构类别、3/8 严格同集合；rep3 3/8、3/8；三次重采样独立按预注册 ≥6/8 阈值判定均未达到 H1 阈值，标签均为 `H2_sampling_variance_or_more_repeats_needed`。24 个重采样组合×观测中，复现基线全部主要类别 **10/24**、严格同集合 **8/24**。
- **n=4 稳定性归纳**：三次重采样均严格同集合仅 `deepseek:mean`（**1/8**）；三次均复现基线全部类别为 `deepseek:mean`、`deepseek:reshape`（**2/8**）；部分复现（1–2/3）为 `deepseek:diff`、`dashscope:mean`、`dashscope:diff`（3/8）；三次均未复现全部基线类别为 `deepseek:diag`、`dashscope:diag`、`dashscope:reshape`（3/8）。三次重采样类别集合彼此完全相同仅 `deepseek:mean`、`dashscope:diag`（2/8），n=4 全部观测中 7/8 组合类别集合发生变化。分模型 12 个重采样观测：DeepSeek 复现全部 7/12、严格同集合 5/12；DashScope 3/12、3/12。
- **省略号归一化敏感性**：将 Unicode `…` 与 ASCII `...` 视为同一名称后，24 个重采样观测中复现全部 11/24、严格同集合 9/24；逐次复现全部为 run1 3/8、rep2 5/8、rep3 3/8；三次均严格同集合仍仅 `deepseek:mean`。没有样本达到 ≥6/8 阈值，H2 倾向不变。
- **解释边界与安全检查**：n=4 仍仅覆盖 2 个国产模型 ×4 API，每组合共 4 次观测，是探索性重复采样证据，不作显著性结论、不估计稳定方差，不修改既有 5 模型 ×16 API 主口径，也不产生新 bug 结论。三次重采样均 8/8 YAML 生成且可解析、映射 8/8 与官方参考一致、0 次被上限拦截、各 provider `verified_exit_code=0`；对 rep2/rep3 各 31 个文件与 n=4 汇总目录扫描，JSONL 26+23 与 27+23 行全部合法且均为 HTTP 200/`blocked=0`、无鉴权类字段，敏感鉴权前缀/头字段模式 0 命中，`DEEPSEEK_API_KEY` 与 `DASHSCOPE_API_KEY` 环境变量值出现 0 次（`key_env` 仅作为变量名元数据）；既有主口径、官方 artifact、官方参考与基线输出 mtime 未变。

### 5.9 已知差异正对照基准（2026-12-27，脱网、无 LLM API 调用）

为给生成/筛选与候选追踪管线提供阳性对照，新增 `scripts/arraydiff_subset_hook/known_diff_semantics.py`（`ARRAYDIFF_KNOWN_DIFF_SEMANTICS=1` 时在运行时内存 patch `DiagFlat`/`Delete`/`Trunc` handler）、`sitecustomize.py` 中的 `ARRAYDIFF_BENCH_TRACE_PATH` 候选事件 JSONL 追踪、确定性探针 `scripts/known_diff_probe.py`、离线批次 `scripts/run_known_diff_positive_control.sh` 与结构分类汇总 `scripts/analyze_known_diff_positive_control.py`。基准只比较官方未修改的 `baseline` 与人为构建的 `trigger_aware` 两个 arm；既有冻结 `reference_aware`/`consensus_aware` spec 仅覆盖 16 个 Octave 试点 API 且不含这三个 API 的映射，因此未沿用也未虚构第三 arm。已知目标为 3 个已确认的 NumPy 2.2.2 vs 1.26.4 差异：`np.delete` 标量输入（#28824）、`np.diagflat` 标量输入（#16477/#27783）、`np.trunc` 整数输入配整数 `out`（NumPy 2.1 有意 API 变更 #26766）。两臂共用 API 子集 `Delete,DiagFlat,Trunc,Max,Sum,Mean,PTP,Take,Absolute`（另保留创建 handler；前缀匹配额外拉入的 `Maximum`/`SumSQ` 等名称在两臂一致），不产生新 bug 结论。

`trigger_aware` 的语义规则是：`DiagFlat`/`Delete` 若当前未选中标量，则在满足 `accept_dtypes` 的候选中优先选择由 manipulation 创建（`creation.o` 非 `CreateArrayBase`）的 0-D NumPy 标量，并重设 `Delete` 的 `params=[0]`、移除未设置的 `axis` 后刷新 `out_shapes`/`out_dtype`；`Trunc` 若未同时满足整数输入与整数 `out`，则重选整型变量并把 `out` 设为同形状整型 `ArrayType`。候选追踪在 `GA.write_one_bug_to_report` 写入 `bugs.csv` 前追加 JSONL，记录 `chosen_shapes`、`chosen_dtype`、`chosen_creation_is_create_array`、`params`/`axis`/`k`、`out_present`/`out_dtype`/`out_shapes` 等结构字段；分析器按结构规则而非仅按报告文本分类：`delete` 要求类 `Delete`、标量非 `CreateArrayBase`、`params=[0]` 且 `axis=None`；`diagflat` 要求类 `DiagFlat`、标量非 `CreateArrayBase`；`trunc` 要求类 `Trunc`、输入/`out` 均为 `Int64` 且两者形状一致。

确定性 handler 探针（每 handler 200 固定样本、seed `20261225`、`PYTHONHASHSEED=0`、`--network none`）：`baseline` 的 DiagFlat/Delete/Trunc 触发率为 16/200（0.08）、16/200（0.08）、1/200（0.01）；`trigger_aware` 三项均 200/200（1.00）。首次 pilot（seed `20261225`、6 轮/56 tests）中 `trigger_aware` 仅命中 `delete`、`trunc` 两类（2 条候选），判断 `diagflat` 需要 manipulation 创建的标量先进入种群，故将两臂统一提高到 12 轮（104 tests）；12 轮 pilot 同种子 `baseline` 0 候选，`trigger_aware` 13 候选并覆盖全部 3 类（首次 `trunc` 24 tests、`delete` 48 tests、`diagflat` 64 tests）。

完整矩阵为 2 arm ×5 seed（`20261225`–`20261229`）×12 轮，统一 `--network none`、`PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 600 -i 5 -m 8`，10 次运行均退出码 0、完成 12 轮/104 tests/0 invalid、无 early-stop/error/traceback，每 arm 合计 520 tests；`statistics.csv` time 合计 `baseline` 1002.77 s、`trigger_aware` 884.64 s。两臂全部候选事件均为目标 API 已知类，未分类目标 API 事件与非目标事件均为 0。

表 13q：已知差异正对照两臂汇总（5 seeds）

| Arm | 候选事件（均值 ± 标准差 [范围]，合计） | 命中目标类的运行数 | 唯一目标类数 | 首次目标事件 elapsed(s) / test_count | `statistics.csv` time(s) |
|---|---:|---:|---:|---|---:|
| `baseline` | 2.40 ± 1.52 [0–4]，12 | 4/5（0.80） | 2（`delete`,`diagflat`） | 126.53 ± 69.43 / 64.00 ± 32.66 | 200.55 ± 23.18 |
| `trigger_aware` | 12.20 ± 3.42 [8–17]，61 | 5/5（1.00） | 3（`delete`,`diagflat`,`trunc`） | 50.90 ± 17.18 / 28.80 ± 10.73 | 176.93 ± 3.25 |

表 13r：已知差异正对照按目标类检出（首次指标仅在命中该类的运行上统计）

| 已知类 | Arm | 命中运行数 | 事件数 | 首次 elapsed(s)（均值 ± 标准差 [范围]） | 首次 test_count（均值 ± 标准差 [范围]） |
|---|---|---:|---:|---|---|
| `delete` | `baseline` | 4/5 | 6 | 140.44 ± 72.33 [38.15–205.19] | 72.00 ± 36.37 [24–104] |
| `delete` | `trigger_aware` | 3/5 | 14 | 79.42 ± 36.80 [44.87–118.12] | 45.33 ± 20.13 [24–64] |
| `diagflat` | `baseline` | 4/5 | 6 | 156.05 ± 36.73 [116.73–205.06] | 82.00 ± 21.04 [64–104] |
| `diagflat` | `trigger_aware` | 5/5 | 9 | 100.91 ± 32.97 [65.94–152.79] | 59.20 ± 20.86 [32–88] |
| `trunc` | `baseline` | 0/5 | 0 | - | - |
| `trunc` | `trigger_aware` | 5/5 | 38 | 55.84 ± 22.11 [38.32–92.83] | 32.00 ± 13.86 [24–56] |

- **管线可识别已知差异**：`baseline` 的 12 条候选全部来自 `Mean`/`Take`/`Max`/`PTP`/`Sum` 归约产生的标量自然进入标量触发路径，命中 `delete` 与 `diagflat` 两类（各 4/5 次运行）；`trigger_aware` 在 5/5 次运行中均命中目标类，`trunc` 为 5/5（38 次事件）vs `baseline` 0/5，`diagflat` 为 5/5 vs 4/5，且两类首次触发时间/测试数更早或更少。`trigger_aware` 有 3/5 次运行同时覆盖全部 3 类（seed 20261225/20261228/20261229），`baseline` 为 0/5。
- **必须保留的反向结果**：`trigger_aware` 的 `delete` 命中运行数为 3/5（14 次事件），低于 `baseline` 的 4/5（6 次事件）；`delete` 的事件数更多但跨运行覆盖率更低，不能把该阳性对照解读为每个已知类都单调提升。
- **边界**：仅 5 个种子、单一 API 子集、CPU 离线；`trigger_aware` 是人为构建的阳性对照，不是论文方法，只验证本项目的 handler patch、候选追踪与结构分类管线能够识别/提升已知触发，不能推断对未知差异的真实检出能力；该基准独立于 37 次主统计，不产生新 bug 结论，0 次 LLM API 调用/0 token 成本，**新确认 bug 数仍为 0**。详细记录、命令和逐运行输出见 `notes/known-diff-positive-control.md` 与 gitignored 的 `results/known_diff_positive_control/`。

### 5.10 T11 定向 11-API 探索性验证（2026-12-29/30）

针对默认 216 API 池 6 次 b1800 均未覆盖的 11 个 API（`bincount`、`corrcoef`、`divide`、`histogram`、`linalg.eig`、`linalg.svd`、`row_stack`、`sinc`、`split`、`swapaxes`、`tensordot`），新增可选 targeted hook：`scripts/arraydiff_subset_hook/targeted_handlers.py`（11 个 `T11*` handler）与 `sitecustomize.py` 中 `ARRAYDIFF_ENABLE_TARGETED11=1` 开关（默认未开启时行为不变），新增确定性探针 `scripts/targeted11_probe.py`。官方 artifact 未修改。后续修复两项 handler 问题：`T11SinC` 不再生成官方 `np.sinc` 不接受的 `out=` 参数；`T11BinCount` 增加静态非负过滤、`chosen_input_valid()` 及仅在 T11 下启用的变异后置校验（回退使已满足约束的输入变为负值的变异）。b480/r4 pilot 与固定种子回归、b1800 5 种子均为 `--network none` 离线 CPU 运行（NumPy 2.2.2 vs 1.26.4、`ARRAYDIFF_COMPARE_FIX=1`、0 LLM/GPU 调用），不计入既有 37 次主统计，新确认 bug 仍为 0。

T11BinCount 后置校验修复后的 b480/r4 固定 5 种子（20261225–20261229）合计 320 tests、0 候选、0 单侧错误，结果对 `(1,1)/(0,0)=317/3`；3 条 invalid 均两侧同错（1 `eig` + 2 `histogram`），0 条 `bincount` 负输入错误、0 条 `sinc out`；墙钟耗时 255.32 ± 11.01 秒，含目标 API 测试 261/320（52.2 ± 4.44），目标 API 调用 737 次（147.4 ± 27.03），覆盖 10–11/11（并集 11/11）。汇总见 gitignored 的 `results/targeted11_pilot_b480_r4_postmutationfix5_summary.json`。

T11 b1800 长预算 5 个固定种子（`-b 1800 -i 6 -m 12`，不设 `ARRAYDIFF_MAX_ROUNDS`）结果如下：

| seed | 运行 ID | 轮次 | 墙钟耗时(s) | 测试数 | invalid | `(1,1)` | 含目标 API 测试 | 目标调用 | 覆盖 | raw candidates |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20261225 | `ga_259Ricc5` | 31 | 1820.48 | 415 | 16 | 399 | 365 | 6,755 | 11/11 | 2 |
| 20261226 | `ga_8KZWuV7t` | 26 | 1890.77 | 350 | 41 | 309 | 326 | 39,448 | 11/11 | 0 |
| 20261227 | `ga_83WO8F8W` | 32 | 1830.40 | 428 | 20 | 408 | 390 | 7,972 | 11/11 | 4 |
| 20261228 | `ga_tB6zy3aQ` | 23 | 1813.62 | 311 | 34 | 277 | 277 | 21,544 | 11/11 | 1 |
| 20261229 | `ga_MV4pLd2E` | 36 | 1865.31 | 480 | 32 | 448 | 430 | 10,255 | 11/11 | 1 |

5 次合计 1,984 tests、`(1,1)/(0,0)=1,841/143`，143 条 invalid 全部两侧同错（120 `histogram` + 13 `eig` 非有限 + 9 `svd` 不收敛 + 1 条 `bincount` 负输入两侧同报 `'list' argument must have no negative elements`；最后一条为 seed20261228 `12/ch_zxykRv4t`，双方均为 `(0,0)` 同错，不是单侧/bincount 缺陷），0 单侧错误；8 条 raw candidates（seed20261225 2、seed20261226 0、seed20261227 4、seed20261228 1、seed20261229 1）。5 次均值±样本标准差：测试 396.80 ± 66.67、墙钟 1844.12 ± 32.80 秒、轮次 29.60 ± 5.13、invalid 28.60 ± 10.33、raw candidates 1.60 ± 1.52、含目标 API 测试 357.60 ± 58.82（1788/1984，90.2 ± 2.01%）、目标调用 17,194.80 ± 13,750.73（合计 85,974）、测试速率 0.21514 ± 0.03571 tests/s（CV 16.6%），每次覆盖均 11/11；全部 5 次均无 `sinc(..., out=...)` 调用，seed20261228/29 日志 revert 均为 0。seed20261225–20261229 的前 4 轮均与各自 b480/r4 后置校验运行 64/64 路径代码完全一致（新补 seed20261228/29 同样 64/64）。

8 条 raw candidates 均为 `array_data`：5 条 `linalg.svd`（3 条直接 `svd`、2 条 `svd` 链路含 `corrcoef`/`divide`）与 3 条 `linalg.eig`（其中 1 条经 `svd`→`swapaxes`、1 条经 `corrcoef`）。2026-12-30 经容器 NumPy 2.2.2/1.26.4 最小复现、退化/重奇异值基选择及特征值顺序诊断、宿主 2.5.1 与隔离 2.6.0 复核及上游 issue 检索，全部归为“非缺陷”：前 6 条（seed20261225/27）为退化/重奇异值下的非唯一奇异向量基或特征值顺序差异（重建/正交/特征方程残差 ≤ 约 `1e-15`，2.6.0 仍为等价基选择），后 2 条（seed20261228/29 `ch_6p5qAr37`、`ch_G3zk4gNg`）为 `eig` 特征值顺序/重复零特征值近零舍入差异（原始差 0.959/4.583，排序后多重集差 0.0/1.776e-15，残差 ≤ 1.55e-15，2.6.0 排序后差 ≤ 5.55e-17）。详见 6.5–6.6 节与两份 triage 记录；探针脚本为 `scripts/t11_linalg_degenerate_probe.py` 与 `scripts/t11_eig_order_probe.py`，输出位于 gitignored 的 `results/triage_t11_linalg_degenerate_probe/` 与 `results/triage_t11_eig_order_probe/`。

## 6. 差异 Triage

### 6.1 Triage 总览

| 记录 | 状态 | 分类 | 是否提交上游 |
|---|---|---|---|
| `ifft2`/`irfft2`/`hfft` 忽略 `out` | 已确认 | 真实 bug（上游 #30909，2.5.0 起修复） | 否（已修复） |
| FFT `freq`/`device` 参数差异 | 已确认 | 设计差异（NumPy 2.0 起 Array API 兼容 `device=` 关键字，非缺陷；`gh-25233` / PR #25233；2.5.1/2.6.0 与 2.2.2 一致） | 否（有意 API 变更） |
| FFT `out` 参数差异 | 已确认 | 设计差异（NumPy 2.0 起全部 FFT 例程新增 `out=`，非缺陷；`gh-25536` / PR #25536；2.5.1/2.6.0 上 12/12 API 正确写入 `out`） | 否（有意 API 变更） |
| `fftn` `inf+finite*j` 比较器误报 | 非缺陷 | 无效输入或测试问题 | 否 |
| `np.inf` 输入下跨版本 NaN/Inf 模式差异 | 已确认 | 已知上游实现变更/环境差异（NumPy 2.0 PR #25536 C→C++ pocketfft/gufunc；1.26.4 旧 C 实现 vs 2.0.0+ C++ 实现；文档未保证 NaN/Inf 传播；非 bug） | 否（记录包含原始 repeat3、干净环境、L3+、离线消融 9 次与固定种子 5 种子 15 次共 65 条同类候选） |
| 空 `axes=()` 下返回输入/忽略 `out`/`IndexError` | 已确认 | 真实 bug（已知上游问题；PR #33654 已合并并经 #33840 回移植进入 2.6.0：6 个 complex/`rfft*` API 发 `DeprecationWarning` 仍返回输入并忽略 `out`，`irfft2`/`irfftn` 改抛 `ValueError`） | 否（#28890、#32973、#33654、#33840；不重复提交） |
| 错误形状 `out` 在 size-1 未变换轴上被广播接受 | 已提交 | API 契约/形状校验问题（待上游确认；2026-12-27 本地影响分析未观察到数值错误、越界写或内存破坏；截至 2026-12-30 上游 5 条评论：维护者质疑 AI 文本/缺影响分析，第三方用户同意该批评，2026-12-27 本项目已发布回复 comment 8114234529，2026-12-27T13:01:49Z 维护者 ngoldbaum 新增反馈“Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户回复同意该反馈（comment 8125763432，非技术确认），尚无新的技术结论或维护者确认） | 是：numpy/numpy#33824（open/Backlog；关联 PR #33826/#33827 均关闭未合并） |
| 默认 216 API 池 `np.delete`/`np.diagflat` 标量输入差异（b1800 ×6 共 40 条：delete 24、diagflat 16） | 已确认 | 真实 bug（已知上游问题，2.x 已修复） | 否（已有 #28824、#16477/#27783） |
| 默认 216 API 池 `np.trunc` 整数输入配整数 `out` 差异（b1800 ×6 6 条 = trunc 5 + ceil 1；10 小时 14 条） | 已确认 | 设计差异（NumPy 2.1 有意的 API 变更，非 bug；`np.trunc` 与 `np.ceil` 同属 PR #26766） | 否（已有 PR #26766） |
| 默认 216 API 池 `np.linalg.solve` b 维数与广播差异（b1800 ×6 4 条 = repeat4 2 + repeat5 2；10 小时 30 条） | 已确认 | 设计差异（NumPy 2.0 起有意 API/广播变更，非 bug） | 否（已有 gh-25914 / PR #25914） |
| 默认 216 API 池 `np.ldexp` 0 维/1 维整数类型提升差异（b1800 repeat4 1 条） | 已确认 | 设计差异（NumPy 2.0 NEP 50 类型提升变更，非缺陷；1.26.4 `float16` vs 2.2.2/2.5.1 `float64`） | 否（检索到 #29182 但输入形态不同；未提交） |
| T11 定向 11-API 线性代数 6 条候选（3 条 `linalg.svd`、2 条 `linalg.svd` 链路含 `corrcoef`/`divide`、1 条 `linalg.eig`） | 非缺陷 | 设计差异/数值算法差异（SVD 退化/重复奇异值下的非唯一基选择、`eig` 特征值顺序差异；重建/正交/残差 ≤ 约 `1e-15`，2.6.0 仍为等价基选择） | 否（数学非唯一性；既有文档与 issue #12341 已解释，#29000 解释 `eig` dtype；不提交） |
| T11 定向 11-API 增补 2 条 `linalg.eig` 候选（`ch_6p5qAr37` 经 `corrcoef`、`ch_G3zk4gNg` 直接 `tri(5,k=3)`） | 非缺陷 | 设计差异/数值算法差异（`eig` 特征值无固定顺序、重复/近零特征值舍入；原始差 0.959/4.583，排序后差 0.0/1.776e-15，残差 ≤ 1.55e-15） | 否（文档明确特征值不保证有序；#29000 解释 `eig` dtype；不提交） |

当前共 13 条记录（已确认 9、已提交 1、非缺陷 3、待确认 0），记录位于 `triage/`，状态规则见 `triage/README.md`。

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
- 源码级归因（2026-12-27）：PR `numpy/numpy#25536`（2024-01-19 合并，merge commit `539dafa3fbd823bfb490f6355ac2d76d16eddc23`，内部提交 `a62b581d1407ec213d593ccb7a9ee34ff91e158b`）将 C `pocketfft.h` 替换为 C++ `pocketfft_hdronly.h` 并改用 gufunc/`out` 参数；1.26.4 使用旧 `_pocketfft.c`/`_pocketfft_internal`，2.2.2 使用 `_pocketfft_umath`/`pfu.fft`，NumPy 2.0–2.5.5 共享 pocketfft submodule commit `33ae5dc94c9cdc7f1c78346504a85de87cadaa12`。最小复现已实跑 2.2.2/2.2.6/2.5.1/2.5.5/2.6.0rc1（与 2.x 模式一致）及 1.26.4（不同）；未找到专门报告该非有限值模式的 NumPy issue，文档未保证 NaN/Inf 传播。因此 65 条同类候选统一归类为“**已确认（已知上游实现变更/环境差异，非 bug）**”，不写成逐调用 NaN 传播追踪结论。
- 提交判断：输入含 `np.inf` 时 FFT 结果在数学上未定义，NumPy 文档未承诺 NaN/Inf 传播模式，维护者可能视为实现细节。因此分类保持“已知上游实现变更/环境差异（非 bug）”，不宣称新 bug，不提交 issue。后续策略：默认生成或筛选可禁用输入中的 `np.inf`/`np.nan`（或在测试元数据中标记非有限输入并单独统计），避免同一实现细节差异反复占据候选；若研究目标包含非有限值语义，则单列该维度并保留原始记录。记录：`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`。
- 干净环境补充：4.4 节 FFT b10 冒烟中，`np.fft.fft2(a47, norm='forward')`（`a47` 含 `np.inf`、形状 `(8, 5)`）也出现同类跨版本非有限值模式差异：2.2.2 侧 NaN 37 个 / Inf 11 个，1.26.4 侧 NaN 39 个 / Inf 11 个，位置 `[3,0]` 与 `[5,0]` 为 `inf±infj` vs `nan±infj`。已补充至同一 triage 记录，2026-12-27 归因为已知上游实现变更/环境差异（PR #25536，非 bug）。
- L3+ 补充：r2–r5 与 b1800 新增 7 条候选（`ch_IICzp2aZ`、`ch_PPkjg02S`、`ch_59Vk6DYS`、`ch_LYHXmBKu`、`ch_5dt2pNrB`、`ch_UEMcYY26`、`ch_VcZkoE8x`），涉及 `ifft`、`rfft2`、`ifft2`、`irfftn`、`fftn`、`fft`，输入均含 `np.inf`。在 Docker 内分别用 NumPy 2.2.2/1.26.4 重跑最小测试均可复现；输出 shape/dtype 相同，两侧均有限的元素 `max_abs_diff=0.0`，差异集中在 NaN/Inf 掩码位置（其中 `ch_UEMcYY26`、`ch_VcZkoE8x` 还伴随 Inf 掩码数量差）。宿主隔离 NumPy 2.5.5 下 7 条输出均与 2.2.2 一致、与 1.26.4 不一致。加上 repeat3 与干净环境 2 条，同一 triage 记录中共有 10 条同类候选（统一比较器 FFT 运行 8 条：5 条 b600 + 3 条 b1800）。2026-12-25 的 3 组消融 9 次运行共产生 21 条同类候选（`RANDOM` 15 条、`no_semantic` 2 条、`no_custom_fitness` 4 条），其中首轮 4 条与重复 6 次新增 17 条均经最小测试重跑及隔离 NumPy 2.5.5 复核，与 2.2.2 一致、与 1.26.4 不一致（17 条新增候选的 2.5.5 输出与 2.2.2 侧逐元素一致，差异仅在 NaN/Inf 掩码）。固定种子 5 种子（seed `20261225`–`20261229`）×3 组共 15 次运行合计新增 34 条同类候选（`RANDOM` 20、`no_semantic` 3、`no_custom_fitness` 11）：其中 seed `20261225` 3 次运行 5 条（`RANDOM` 3、`no_semantic` 1、`no_custom_fitness` 1，复核产物 `results/ablation_seed_triage_20261225/`）；seed `20261226`–`20261229` 12 次运行新增 29 条（`RANDOM` 17、`no_semantic` 2、`no_custom_fitness` 10，复核产物 `results/ablation_seed_triage_20261226_20261229/`，`review_summary.json` 记录 29/29 在隔离 NumPy 2.5.5 下 shape/dtype、NaN/Inf 掩码及有限元素均与 2.2.2 侧完全一致、与 1.26.4 不一致）。全部 34 条输入均含 `np.inf`，差异集中在 NaN/Inf 掩码；目前该记录共 65 条同类候选（原始 repeat3 1 + 干净环境 2 + L3+ 7 + 离线消融 21 + 固定种子 34）。2026-12-27 源码级核对后全部归类为“已确认（已知上游实现变更/环境差异，非 bug）”（PR #25536），不宣称新 bug、不提交上游 issue；详细表格见 5.5.3、5.7 节及 triage 记录补充章节。

### 6.4 系统化 `out=` 契约探测发现

- 固定 probe 覆盖 14 个支持 `out=` 的 FFT API，每个版本 178 个用例，分别在 NumPy 2.2.2、2.5.5、2.6.0rc1 上运行；机械 flagged 用例数分别为 60、36、36。主要结论如下：

1. **#30909 已修复确认（`ifft2`/`irfft2`/`hfft` 忽略 `out`）**：2.2.2 接受 `out=` 但实际忽略，返回新数组且不修改 `out`；2.5.5 上 14/14 个 API 的基础有效 `out` 用例均返回 `out`、共享内存且数值与不传 `out` 一致。上游 issue `#30909` 由 PR `#30910` 修复，首次进入 2.5.0rc1，首个稳定版为 2.5.0。记录：`triage/20261224-numpy-222-ifft2-irfft2-out-ignored.md`（状态：已确认）。
2. **空 `axes=()` 已知上游问题（2026-12-30 复核）**：2.2.2 与 2.5.5（及宿主 2.5.1）行为一致，`fft2/ifft2/fftn/ifftn` 返回输入本身并忽略 `out`；`rfft2/rfftn` 抛 `IndexError: list index out of range`；`irfft2/irfftn` 抛 `IndexError: tuple/list index out of range`。上游 `#28890`（closed，由 PR `#32973` 解决）、`#32973`（merged 到 `main`，2026-11-16，晚于 2.5.5 发布）；`#33654` 已合并 `main`（提交 `9c81814d`，2026-12-24），并由 PR `#33840`（回移植 `3af239aa`，合并 `847be6b8`）进入 `v2.6.0`（tag `58ae5844`，2026-12-28）。2026-12-30 隔离 NumPy 2.6.0 实测（178 用例）：`fft2/ifft2/rfft2/fftn/ifftn/rfftn` 在三种空 `axes` 用例发 `DeprecationWarning: N-D transforms with no axes to transform are deprecated and will raise a ValueError in a future version of NumPy. (Deprecated NumPy 2.6)`，仍 `returned_is_input=True`、`returned_is_out=False`、返回 dtype `float64`、带 `out` 时 `out_changed=False`；`irfft2/irfftn` 改抛 `ValueError: N-D transforms need at least one axis to transform.`；PR 最终 diff 未实现标题所称 copy/`out` 支持。宿主 2.5.1 与 2.2.2/2.5.5 旧行为一致。记录：`triage/20261224-numpy-222-255-fft-empty-axes-out.md`（状态：已确认，已知上游问题，不重复提交）。
3. **已提交的候选 API 契约/形状校验问题（#33824，待上游确认）**：当未变换轴输入长度为 1 时，错误形状的 `out` 会被 ufunc 广播接受并写入错误形状。例如 `x` 形状 `(1, 3)`、`out` 形状 `(4, 3)`、`np.fft.fft(x, axis=-1, out=out)` 返回 `out` 且 `out.shape == (4, 3)`，无 `ValueError`。2.5.5 与 2.6.0rc1 均 14/14 API 复现，2.2.2 为 11/14（另 3 个受 #30909 忽略 `out` 影响）。源码原因是 `_raw_fft` 仅检查 `len(shape) != a.ndim or shape[axis] != n_out`，其余轴交给 ufunc 广播；`main` commit `65f89ed8`（2026-12-23）仍保持该逻辑。2026-12-27 新增 `scripts/fft_out_wrong_shape_impact_probe.py` 做 24 用例本地影响探测（结果 `results/fft_out_contract/wrong_shape_impact_{222,251,255,260rc1}.json`）：2.2.2 接受 11 条/忽略 `out` 3 条，2.5.1/2.5.5/2.6.0rc1 均接受 14 条，所有接受用例与广播基线精确一致（`max_abs_diff=0.0`）、数值不一致 0、输入被修改 0、哨兵残留 0（2.2.2 的 3 个 #30909 用例外）；未观察到数值错误、越界写或内存破坏（共享内存别名用例结果正确但输入被覆盖）。已记录 `triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`（状态：已提交，分类：API 契约/形状校验问题，待上游确认），上游 issue 为 [numpy/numpy#33824](https://github.com/numpy/numpy/issues/33824)（截至 2026-12-30 复核 open/Backlog、无 labels/assignees/milestone、5 条评论、updated_at=2026-12-27T17:05:32Z：含 2026-12-27T06:51:24Z 本项目回复，以及 2026-12-27T13:01:49Z 维护者 ngoldbaum 新增反馈“Don't copy/paste from an LLM. Use your own words.”（comment 8120933396）和 2026-12-27T17:05:32Z 第三方用户回复同意该反馈（comment 8125763432，非技术确认），尚无新的技术结论或维护者确认；关联 PR #33826/#33827 均被关闭未合并）。
4. **同源次要数值错误（2.6.0rc1 已修复）**：多轴 `s` 且输入存在长度为 1 的未变换轴时，`out` 形状匹配期望但数值与不传 `out` 不同（如 `x` 形状 `(1, 3)`、`s=(4, 5), axes=(0, 1)`、`fftn`，`max_abs_diff=18.0`）。2.2.2/2.5.1/2.5.5 受影响（2026-12-27 影响探测复核 `nontrivial_s_size1_axis_out_control` 分别为 18.0/18.0/18.0），`irfft2/irfftn` 正确；2.6.0rc1 实跑 `max_abs_diff == 0.0`，确认 PR `#32973` 已修复该路径；该数值错误与 #33824 主错误形状广播路径分开记录。
- 其他观察：非连续步长 2 的 `out` 在 2.5.5 全部正常；只读 `out` 在 2.5.5 全部抛 `ValueError`，2.2.2 的 #30909 三个函数因忽略 `out` 而接受；别名 `out=x` 在 2.5.5 的 6 个 complex 输入函数原地正常；实数输出函数接受 complex128 `out` 属于 safe cast，窄 dtype 转换产生精度损失，未作为缺陷提交。

### 6.5 T11 定向 11-API 线性代数候选 triage（2026-12-30）

- 来源：T11 b1800 新增两个固定种子（seed20261227 `ga_83WO8F8W` 4 条、seed20261225 `ga_259Ricc5` 2 条），共 6 条 `array_data` 候选；原始最小测试两侧均 `result.txt=1`、无 `error.txt`。记录：`triage/20261230-numpy-222-1264-t11-svd-eig-degenerate-basis.md`（状态：**非缺陷**）。
- 最小复现与诊断：在 Docker 镜像内分别用 NumPy 2.2.2 与 1.26.4 重跑 6 条最小 NumPy 片段，使用 `scripts/t11_linalg_degenerate_probe.py` 检查奇异值、秩阈值 `s > s[0]*1e-12`、重数分组（四舍五入 `1e-10`）、重建误差 `U[:, :k] @ diag(S[:k]) @ Vh[:k, :] - A`、正交误差及 `eig` 残差 `A @ v - v*w` 与排序后特征值多重集：
  - `ch_Cg5VWAYN`（`ones((6,5))` SVD 的 U）：秩 1、4 个零奇异值，差异来自零空间正交基选择，最大绝对差 1.414；
  - `ch_Di8D0m96`（`tri(5,k=3)` SVD 的 Vh）：秩 2、3 个零奇异值，零空间基不同，差 1.600；
  - `ch_KP1U8M4B`（行向量 SVD Vh→`swapaxes(1,1)`→`eig`）：原始特征值顺序不同导致差 2.0，排序后多重集差 ≤ `5.55e-16`，特征方程残差 ≤ `6.66e-16`；
  - `ch_5A69dIEo`（`tri(8,k=6)` SVD 的 U）：秩 2、6 个零奇异值，零空间基不同，差 1.304；
  - `ch_bCeqCm6u`（`ones((1,7))` 连续两次 SVD 的 Vh）：第二次输入 7 重奇异值约 1 的正交矩阵，整个正交基非唯一，差 1.174；
  - `ch_pW8SvQ0y`（`ones((1,7))` SVD Vh→`corrcoef`→`divide`→SVD 的 U）：中间量跨版本差 `2.03e-17`，在 5 重奇异值约 1 处放大为不同 U 基，差 1.252。
- 最新版本与上游核实：PyPI 最新 NumPy 为 2.6.0；宿主 2.5.1 与隔离安装的 2.6.0 上 SVD 仍给出不同但等价的基（差约 1.19–1.73，重建误差 ≤ `1.32e-15`、正交误差 ≤ `7.77e-16`），`eig` 在 2.5.1/2.6.0 返回 `complex128`（虚部为 0，与 `numpy/numpy#29000` 的 API 变更一致，排序后差 ≤ `6.66e-16`、残差 ≤ `3.33e-16`）；`numpy.linalg.eig` 文档明确特征值不保证有序、重复特征值按重数返回，`numpy/numpy#12341`（closed completed，2018-11-06）已解释退化/重复奇异值下 SVD 基不唯一。未发现匹配的开放上游缺陷，6 条均判定为数学非唯一性/数值算法差异，**不提交上游 issue，不宣称新 bug**。
- 复现与边界：2.2.2 和 1.26.4 的探针重复运行输出逐字节一致（`numpy_222_repeat2.json`/`numpy_1264_repeat2.json`）；探针与结果（`results/triage_t11_linalg_degenerate_probe/`，gitignored）仅验证最小 NumPy 片段，不替代原 T11 fuzzer 运行；6 条均不计为已确认 bug，新确认 bug 仍为 0。

### 6.6 T11 b1800 增补 2 条 `eig` 顺序候选 triage（2026-12-30）

- 来源：T11 b1800 补跑 seed20261228 `ga_tB6zy3aQ` 的 `19/ch_6p5qAr37` 与 seed20261229 `ga_MV4pLd2E` 的 `9/ch_G3zk4gNg`，共 2 条 `array_data` 候选；原始测试两侧均 `result.txt=1`、无 `error.txt`。记录：`triage/20261230-numpy-222-1264-t11-eig-order.md`（状态：**非缺陷**）。
- 最小复现与诊断：在 Docker 镜像内分别用 NumPy 2.2.2 与 1.26.4 重跑 2 条最小 NumPy 片段（`scripts/t11_eig_order_probe.py`），检查排序后的特征值多重集、特征方程残差 `A @ v - v*w`、虚部与秩：
  - `ch_6p5qAr37`（2×5 整数矩阵→`np.corrcoef`→`np.linalg.eig` 特征值）：相关矩阵跨版本仅差 `1.11e-16`，两特征值 `{0.520335887043434, 1.479664112956566}` 顺序互换导致原始差 `0.9593282259131319`，排序后差 `0.0`，残差 ≤ `2.22e-16`；
  - `ch_G3zk4gNg`（`np.tri(5,k=3)`→`np.linalg.eig` 特征值）：秩 2、3 重零特征值 + 2 个非零特征值，原始差 `4.582575694955839`，重复零/近零舍入与顺序不同，排序后差 `1.776e-15`，残差 ≤ `1.55e-15`。
- 最新版本与上游核实：宿主 2.5.1 与隔离安装的 2.6.0 上 `eig` 返回 `complex128`（虚部为 0，与 `numpy/numpy#29000` 的 dtype 变更一致），残差 ≤ `3.89e-16`；`ch_6p5qAr37` 排序后差 `0.0`，`ch_G3zk4gNg` 排序后差 ≤ `5.55e-17`。`numpy.linalg.eig` 文档明确特征值不保证有序、重复特征值按重数返回，因此顺序差异和重复零附近的近零舍入均为合法行为，2 条均判定为**非缺陷**，**不提交上游 issue，不宣称新 bug**。
- 复现与边界：2.2.2 和 1.26.4 的探针重复运行输出逐字节一致（`numpy_222_repeat2.json`/`numpy_1264_repeat2.json`）；探针与结果（`results/triage_t11_eig_order_probe/`，gitignored）仅验证最小 NumPy 片段，不替代原 T11 fuzzer 运行；2 条均不计为已确认 bug，新确认 bug 仍为 0。

## 7. 案例研究

### 7.1 上游 issue numpy/numpy#33824（主要案例）

- 标题：`BUG: fft functions silently accept wrong-shaped out arrays when an untransformed axis has length 1`
- 链接：<https://github.com/numpy/numpy/issues/33824>
- 提交时间：2026-12-24；当前状态（2026-12-30 复核）：open/Backlog，labels/assignees/milestone 为空，comments 5、updated_at 2026-12-27T17:05:32Z（2026-12-24 维护者 ngoldbaum 评论质疑 AI 生成文本且缺少真实影响分析；2026-12-25 第三方用户 yassinox-uz 同意维护者上述批评，非维护者确认；2026-12-27T06:51:24Z 本项目已发布回复 [comment 8114234529](https://github.com/numpy/numpy/issues/33824#issuecomment-8114234529)；2026-12-27T13:01:49Z 维护者 ngoldbaum 新增反馈 “Don't copy/paste from an LLM. Use your own words.”（comment 8120933396）；2026-12-27T17:05:32Z 第三方用户 yassinox-uz 回复同意该反馈（comment 8125763432，非技术确认）；尚无新的技术结论或维护者确认）
- 来源：178 个固定 `out=` 契约用例中的 `wrong_shape_broadcastable`（1D API）和 `restricted_axes_broadcastable_wrong_shape`（2D/ND API）。

最小复现（输入、实际行为与期望行为）：

```python
import numpy as np
x = np.array([[1., 2., 3.]])                    # shape (1, 3)
out = np.full((4, 3), -1.0, dtype=np.complex128) # 期望输出 shape 是 (1, 3)
r = np.fft.fft(x, axis=-1, out=out)
print(np.__version__, r is out, r.shape)
```

- 输入：`x` 形状 `(1, 3)`，沿 `axis=-1` 变换，不传 `out` 时结果形状为 `(1, 3)`；`out` 形状 `(4, 3)`，被变换轴长度正确，但未变换的第 0 轴长度为 4（输入为 1）。
- 实际行为：`r is out` 为 True，`r.shape == (4, 3)`，无 `ValueError`，4 行均为 `fft(x)` 的广播副本。
- 期望行为：按 `np.fft` docstring 的 “appropriate shape” 契约抛出 `ValueError: output array has wrong shape.`；同版本 `wrong_shape_axis`、`wrong_shape_other_axis` 用例均会报错，说明错误形状被静默广播接受是内部不一致行为。

版本矩阵与对照：

| 版本 / 实现 | `out` 支持 | 主复现行为 | 178 用例中错误形状被广播接受 | 备注 |
|---|---|---|---|---|
| NumPy 1.26.4（Docker `py_310_numpy_1264`） | 无 | `TypeError: fft() got an unexpected keyword argument 'out'` | 不适用 | `out` 参数尚未引入 |
| NumPy 2.2.2（Docker `py_310_numpy_222`） | 有 | 返回 `out`，`shape=(4,3)`，无异常 | 11/14 API | 另 3 个 API 因 #30909 忽略 `out` |
| NumPy 2.5.1（宿主） | 有 | 返回 `out`，`shape=(4,3)`，无异常 | 未跑全量，仅主复现 | 作为宿主环境补充复核 |
| NumPy 2.5.5（隔离安装） | 有 | 返回 `out`，`shape=(4,3)`，无异常 | 14/14 API | 当前稳定版仍复现 |
| NumPy 2.6.0rc1（隔离安装） | 有 | 返回 `out`，`shape=(4,3)`，无异常 | 14/14 API | 预发布版仍复现 |
| `main` commit `65f89ed8`（2026-12-23，只读源码） | 有 | `_raw_fft` 形状检查未变化 | 未运行 | 等待上游判断 |
| SciPy 1.18.0（宿主） | 无 | `TypeError: fft() got an unexpected keyword argument 'out'` | 不适用 | 不能作为 `out` 契约对照；仅说明 `out` 是 NumPy 扩展接口 |

- 源码定位：NumPy 2.5.5 `numpy/fft/_pocketfft.py` 的 `_raw_fft`（约 58–101 行）对非空 `out` 仅检查 `len(shape) != a.ndim or shape[axis] != n_out`，未检查其他轴长度是否等于结果形状；随后直接调用 `ufunc(a, fct, axes=[(axis,), (), (axis,)], out=out)`，未变换轴输入长度为 1 时 ufunc 广播规则允许错误形状被接受并重复写入同一结果。
- 版本边界：`out` 参数自 NumPy 2.x 引入，因此 1.26.4 不能运行该复现；在已测的 2.2.2、2.5.1、2.5.5、2.6.0rc1 上主复现均存在。未做 `git bisect` 定位首次引入 commit；2.6.0rc1 上同源的 `nontrivial_s_size1_axis_out` 数值错误已由 PR #32973 修复，但 `_raw_fft` 的错误形状广播路径仍未修复。
- 上游状态：`open`，等待维护者确认；截至 2026-12-30 复核为 open/Backlog、无 labels/assignees/milestone、comments 5（含 2026-12-27T06:51:24Z 本项目回复，2026-12-27T13:01:49Z 维护者 ngoldbaum 新增反馈“Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户回复同意该反馈（comment 8125763432，非技术确认），尚无新的技术结论或维护者确认），关联 PR #33826/#33827 均已关闭未合并；2026-12-27 本地影响探测后分类更新为“API 契约/形状校验问题（待上游确认）”，不再表述为“疑似真实 bug”，不表述为“已确认新 bug”。
- 后续维护者反馈与处理结果（截至 2026-12-30 复核）：发布前复核 issue 为 `open`、无 labels、`comments=2`、`updated_at=2026-12-25T11:29:01Z`；2026-12-27T06:51:24Z 已按用户指示发布本项目回复（[comment 8114234529](https://github.com/numpy/numpy/issues/33824#issuecomment-8114234529)，正文与本地修订稿逐字一致，含 AI 辅助披露句）；发布后当时复核 `open`、无 labels、`comments=3`、`updated_at=2026-12-27T06:51:24Z`、`locked=false`；2026-12-30 复查为 `OPEN`/`Backlog`、无 labels/assignees/milestone、`comments=5`、`updated_at=2026-12-27T17:05:32Z`、`locked=false`：2026-12-27T13:01:49Z 维护者 `ngoldbaum` 新增反馈 “Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户 `yassinox-uz` 回复同意该反馈（comment 8125763432，非技术确认）；尚无新的技术结论或维护者确认。NumPy maintainer `ngoldbaum` 于 `2026-12-24T14:21:52Z` 评论：“The issue text appears to be AI-generated and there is no analysis about real-world impact.” 因此上游既未确认也未否认该 bug，但对该 issue 的表述方式和影响分析提出质疑。同日关联 PR [numpy/numpy#33826](https://github.com/numpy/numpy/pull/33826)（“BUG: Validate full output shape in numpy.fft”，作者 `ege-arhan`）于 `11:56:00Z` 创建，正文写明 `Fixes #33824`；AI Disclosure 说明补丁和测试由 Codex 生成、尚未经人工审核。GitHub bot 于 `11:56:14Z` 添加 label `00 - Bug`，numpy member `jorenham` 于 `11:59:35Z` 评论引用 “They have not yet been reviewed by a human” 并提示阅读 [NumPy AI policy](https://numpy.org/devdocs/dev/ai_policy.html)，随即关闭该 PR（created → closed 约 3 分 35 秒，state=CLOSED，未合并，无技术 review 结论）。2026-12-25T11:27:50Z 第三方用户 `yassinox-uz` 评论 “Indeed, well spotted.”，同意维护者上述批评，但不是维护者确认，也不是对 issue 技术主张的支持。时间线中另有第三方 PR [numpy/numpy#33827](https://github.com/numpy/numpy/pull/33827)（“BUG: fft: check the full shape of the out argument”，作者 `FaazAbidi`），于 2026-12-24T12:03:26Z 创建、14:20:23Z 关闭（未合并），关闭前 `ngoldbaum` 评论 “Please don’t open PRs for issues that have not yet had a maintainer comment on them”；同样无技术 review 结论。上述两个 PR 均未关闭 issue，因此本项目保持“已提交、待上游确认”的状态（2026-12-27 本地影响分析后将分类更新为“API 契约/形状校验问题（待上游确认）”，不再表述为“疑似真实 bug”，不宣称已确认新 bug；2026-12-27 发布前只读复查 GitHub issue HTML 确认状态未变：open、无 labels、comments=2、updated_at=2026-12-25T11:29:01Z；随后按用户明确指示发布回复，发布后复核见上）。本次发布后不再主动发布其他 AI 生成内容或重复提交 AI 生成 PR；仅在维护者要求时，再由人工撰写并核对真实影响说明回应；若长期无回复或被明确否认，将本条归类为设计差异/上游不处理并在报告中注明。相关记录已同步至 `notes/issue-draft-fft-out-wrong-shape-broadcast.md` 与 triage 记录。
- 本地影响分析（2026-12-27）：新增确定性 24 用例探针 `scripts/fft_out_wrong_shape_impact_probe.py`（`ARRAYDIFF_PROBE_NUMPY_PATH` 可注入隔离 NumPy），结果保存在 `results/fft_out_contract/wrong_shape_impact_{222,251,255,260rc1}.json`（gitignored）。14 个 `wrong_shape_broadcastable` 主用例（每个支持 `out=` 的 FFT API 一条）在 2.2.2 接受 11 条、忽略 `out` 3 条（#30909 路径），2.5.1/2.5.5/2.6.0rc1 均接受 14 条；所有接受用例与广播基线精确一致（`max_abs_diff=0.0`），数值不一致 0、输入被修改 0、哨兵残留 0（2.2.2 的 3 个 #30909 用例外）。其余用例中，float32/complex64/complex128 dtype 变体、多轴广播 `(1,1,3)`→`(2,4,3)`、非连续视图均与基线精确一致；只读 `out` 抛错；错误被变换轴/不可广播未变换轴按预期抛错；共享内存别名 `alias_base[:1]`→`out=alias_base` 结果正确但输入被覆盖（`input_changed=True`，属于别名风险而非形状广播数值错误）。独立对照 `nontrivial_s_size1_axis_out_control`（`x (1,3)`、`s=(4,5)`、`axes=(0,1)`、out `(4,5)`）在 2.2.2/2.5.1/2.5.5 的 `max_abs_diff` 均为 18.0、2.6.0rc1 为 0.0，是已由 PR #32973 修复的另一条路径。结论：主错误形状广播路径在当前探测范围内是 API 契约/形状校验问题，未观察到数值错误、越界写或内存破坏；是否属设计行为待上游判断。
- 可复用契约用例集：`scripts/fft_out_contract_probe.py` 覆盖 14 个支持 `out=` 的 FFT API、178 个固定用例、18 类用例（`basic_valid`、`wrong_shape_axis`、`wrong_shape_other_axis`、`wrong_shape_broadcastable`、`restricted_axes_broadcastable_wrong_shape`、`n_changed_valid`、`n_changed_wrong_shape`、`wrong_dtype_kind`、`narrower_dtype`、`noncontiguous_out`、`readonly_out`、`alias_input`、`empty_axes_no_out`、`empty_axes_with_out`、`empty_axes_s_empty_with_out`、`nontrivial_s_out`、`nontrivial_s_single_axis_out`、`nontrivial_s_size1_axis_out`），分别检查形状、dtype、轴、`out` 使用/别名、只读/非连续及异常语义。

### 7.2 跨版本 `np.inf` 输入下的 FFT 输出差异

- 场景：repeat3 中 `np.fft.fft(a157, norm="forward")` 的输入 `a157` 含 5 个 `np.inf`，两版本输出在 NaN 模式上不同（2.2.2 的 NaN 数为 6，1.26.4 为 10；Inf 总数均为 22）。
- 最小复现：`np.fft.fft([0, 0, 0, 0, 0, 0, np.inf, 0])`。NumPy 2.2.2/2.2.6/2.5.1/2.5.5 输出有限/零实部 + ±inf 虚部；NumPy 1.26.4 输出 `nan` 实部 + ±inf 虚部。该差异对 `norm=None/forward/backward/ortho` 均存在。
- 版本核实与源码级归因（2026-12-27）：隔离安装的 NumPy 2.5.5 与 2.2.2 结果逐元素一致（`equal_nan=True`），与 1.26.4 仍有 4 个实部位置差异；最小复现已实跑 2.2.2/2.2.6/2.5.1/2.5.5/2.6.0rc1（均与 2.x 模式一致）与 1.26.4（不同）。PR `numpy/numpy#25536`（2024-01-19 合并，merge commit `539dafa3fbd823bfb490f6355ac2d76d16eddc23`，内部提交 `a62b581d1407ec213d593ccb7a9ee34ff91e158b`）把 C `pocketfft.h` 替换为 C++ `pocketfft_hdronly.h` 并改用 gufunc/`out`；1.26.4 使用旧 `_pocketfft.c`/`_pocketfft_internal`，2.2.2 使用 `_pocketfft_umath`，2.0–2.5.5 共享 pocketfft submodule commit `33ae5dc94c9cdc7f1c78346504a85de87cadaa12`。未找到专门报告该非有限值模式的 NumPy issue，文档未保证 NaN/Inf 传播，也未做逐调用 NaN 传播追踪；统一标记为“已确认（已知上游实现变更/环境差异，非 bug）”。
- 为何不作为 bug 提交：输入含 `np.inf` 时 FFT 结果数学上未定义，文档未承诺 NaN/Inf 传播模式，上游可能将其视为实现细节；因此本项目将其记录为“跨版本真实输出差异 / 已知上游实现变更/环境差异（非 bug）”，作为有效差异保留，不提交 issue。后续生成/筛选策略见 6.3 节：默认过滤或单独标记含 `np.inf`/`np.nan` 的输入，避免同类环境差异反复产生候选。记录：`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`。
- 干净环境补充：4.4 节 FFT b10 冒烟中 `np.fft.fft2` 对含 `np.inf` 输入也出现同类跨版本非有限值模式差异（2 条候选），已记录到同一 triage 记录，2026-12-27 归类为已知上游实现变更/环境差异（PR #25536，非 bug）。
- L3+ 补充：新增 7 条候选覆盖 `ifft`、`rfft2`、`ifft2`、`irfftn`、`fftn`、`fft` 等 6 个 API/入口；在 2.2.2 与 1.26.4 间均复现，且 2.5.5 输出与 2.2.2 一致。该批次使同类候选扩展到统一比较器下 8 条（5 条 b600 + 3 条 b1800），但它们是同一类跨版本实现差异（已归因 PR #25536，非 bug），不作为多个独立 bug 计数，也不改变“不作为 bug issue 提交”的判断。

### 7.3 比较器非有限值误报与修复

- 官方比较器使用 `np.allclose(a, b, rtol=1e-7, equal_nan=True)`（`artifact/extracted/array_diff_artifact/code/chromosome/runner.py:612`）。对于复数 `inf + finite*j`，NumPy 2.2.x 会因实部 `inf - inf` 产生 NaN 而判为不接近，即使两个版本 Inf 位置一致且有限值误差远小于容差；NumPy 1.26.4 对同一对数组判为接近。这导致 repeat2 产生一条比较器误报（见 6.2 节）。
- 项目新增可选修复：设置 `ARRAYDIFF_COMPARE_FIX=1` 时，hook 将 `chromosome.runner` 使用的 `np` 替换为 `NumpyProxy`，由 `non_finite_allclose` 分别处理 shape、NaN 掩码、Inf 掩码/符号以及实部/虚部的有限值容差比较。实现文件：`scripts/arraydiff_subset_hook/array_compare.py`、`scripts/arraydiff_subset_hook/sitecustomize.py`；验证脚本：`scripts/arraydiff_compare_probe.py`。
- 验证结果：
  - 比较器 probe 对 repeat2 的 `ch_11VNJCsU`：开关关闭时原 `np.allclose` 返回 `False`；开关开启时输出 `[arraydiff-hook] non-finite array comparison fix enabled`，实际 `a374` 数组比较返回 `True`，修复了误报。
  - 短 pilot（`-b 20 -i 6 -m 4`，开启修复）生成 8 个测试，两版本结果一致，无错误、无候选差异。
  - repeat3 主实验开启修复后仍检出了 `ch_kX5u4nQU` 的真实跨版本输出差异（见 6.3 节），说明修复只消除复无穷大误报，没有掩盖真实差异。
- 对统计的影响：b100、b600、repeat2 保持官方比较器行为（默认关闭修复），repeat2 的 1 条候选差异判为无效；repeat3 开启修复后候选差异 1 条、有效差异 1 条（跨版本 NaN 模式差异，已知上游实现变更/环境差异，PR #25536，非 bug）。默认关闭修复以保持官方基线可复现。记录：`triage/20261224-numpy-222-1264-fftn-inf-allclose-false-positive.md`。

## 8. 讨论

### 8.1 与论文工作的关系

本扩展复用了官方 artifact 的 Docker 环境、测试执行器、差分比较器、结果目录和统计方式，在此之上新增 FFT handler 与可选的比较器修复；框架对沿用论文表 3 中的 NumPy 2.2.2 vs NumPy 1.26.4。需要明确的是，本项目没有运行官方多阶段 LLM 需求迁移流程；FFT handler 中的类型与形状约束仍是手工编写的。2026-12-25 另做的轻量单提示词试点只观察 5 个国产模型对 16 个 Octave API 的映射与需求输出，不是论文 RQ1 或 LLM 迁移效果的完整复现；随后 5.8.1 的 2 次 120 秒验证只把 spec 用于精确筛选官方 handler 并审计生成代码，官方 fuzzer 运行时不读取 requirement，因此也不构成 LLM 需求迁移效果的因果验证；5.8.2/5.8.3 的内存 patch 与固定轮次小实验进一步把预设有界需求语义接入 handler 参数采样，但只验证机制与局部合规性，且规则由人工按参考描述预操作化，不是官方 RQ1 自动迁移。因此本扩展验证的是论文框架的执行、搜索式生成、差分测试和 triage 流程能否适配新的 API 类别。

与论文工作相比：

- **补充范围**：论文的 216 个 NumPy API 主题集中在创建、操作和基础数学运算，官方默认 handler 池没有系统性的 FFT 家族；本项目加入 16 个 FFT handler，覆盖 1D/2D/N-D 正逆变换、实数变换、shift 和 freq，并在 600 秒内稳定覆盖全部 16 个 API，说明 ArrayDiff 的测试序列框架可以承载新 API 类别。
- **结果量级**：论文在 5 个框架对、10 小时预算和 5 次运行下报告 47 个有效差异、39 个无效差异，其中 23 个被确认为 bug 或文档问题。本项目是 100/600/1800 秒、单一框架对、16 个 API 的 FFT 子集：原始 b600 三次得到候选差异 0/1/1（有效差异 1\* 条，已知上游实现变更/环境差异，PR #25536，无效差异 1 条）；L3+ 统一比较器 b600 ×5 得到 5 条同类已知上游实现变更/环境差异候选，b1800 得到 3 条同类候选，LinAlg 对照 0 候选；离线机制消融（每组 3 次）中 RANDOM 得到 15 条同类候选、`no_semantic` 得到 130 个两侧同错的 invalid tests 与 2 条同类候选、`no_custom_fitness` 得到 4 条同类候选。结果仍不能与论文直接比较检出能力，主要说明扩展流程端到端可运行、多预算下可稳定覆盖全部 API，并能复现同类非有限值差异。
- **差异类型**：论文 RQ3 将有效差异归因于程序 bug、API 变更和平台/数值误差，并特别指出 Inf/NaN 等特殊值处理和参数误用容易触发差异；同时其复核的 37 条差异中有 10 条为误报。FFT 扩展中的 1 条跨版本 NaN 模式差异、1 条比较器复无穷大误报，以及系统化 `out=` 探测发现的 #30909（参数被忽略）、空 `axes` 问题族和 #33824（错误形状 `out` 被广播接受，本地影响探测未见数值错误/越界写，分类为 API 契约/形状校验问题待上游确认），与论文观察到的类型相吻合，同时补充了参数契约/广播边界这一角度。
- **方法互补**：论文的搜索式测试擅长生成多 API 调用序列，但随机生成难以稳定命中精确的 `out=` 形状、dtype、别名或长度为 1 的未变换轴组合；本项目用 178 个固定用例的契约探测补足了这部分覆盖，并据此发现/核实了上游问题。该探测是手工设计的补充手段，不替代论文的自动测试生成。
- **LLM 最小试点定位**：5.8 节的 80 对单提示词试点补充了国产模型在结构化需求迁移上的初步工程信号（schema 72/80、schema 合法输出映射 72/72、需求 P/R/F1 0.53–0.88 及约 42.5 万 tokens 成本），但它不是论文 RQ1 的 5 模型多阶段结果，不能与论文 RQ1 指标直接比较，也不影响 fuzzer 的 69 条候选与“新确认 bug 数 0”的口径。5.8.1 的 2 次 120 秒 handler 子集接回验证（64 tests、0 invalid、0 候选、14/16 API 覆盖）只验证了 spec→精确 handler 筛选→离线 fuzzer→审计链路与 API 合规性；因官方 fuzzer 不读取 requirement 且参考/共识 spec 的 handler 池相同，它不是 LLM 需求提升 fuzzer 效果的因果证据。5.8.2 进一步以内存 patch 将预设有界需求语义接入 handler 参数采样（3 arm ×2 seed 共 6 次 120 秒脱网运行），验证了已观测 mapped requirement 的显式参数率与 0 语法违规，但样本量与非严格配对不足以推断覆盖或检出效果。5.8.3 以新增 `ARRAYDIFF_MAX_ROUNDS` 完成 3 arm ×10 seed ×6 轮共 30 次固定轮次脱网对照（1680 tests、12 个两侧同错 invalid、0 候选），消除了本轮墙钟截断导致的轮次漂移；但同种子各 arm 的 RNG 消耗路径仍不同，aware arm 覆盖（15.20/15.40）与目标调用（256.00/278.10）仍低于 baseline（15.70/321.30），10 个种子不足以做显著性结论，因此同样只作机制与合规性证据，不构成因果结论。2026-12-26 的官方 `api_matcher.py` 单 API、单模型 16 API 与 5 模型 ×16 API 批量（5 个模型完整，合计 80/80 YAML、映射 80/80 一致、34/80 YAML 完全一致）标定进一步验证了官方多阶段流程的工程可行性，但环境为 Debian Octave 7.3.0（非 10.1.0）、模型为国产模型、每 API 单次采样，模型间 YAML 完全一致 6–8/16 显示可选参数/需求表述仍有模型间差异；`kimi-k3` 两阶段合并 7/16、`zeros.yaml` 不可解析待确认，也不与论文 RQ1 指标直接比较。2026-12-27 的 2 模型 ×4 API 定向重采样及追加两次重复至 n=4（三次重采样合计 149 次请求、462,342 tokens，24/24 YAML、映射 24/24 一致）逐次仅 3/8、4/8、3/8 复现基线全部主要结构类别，严格同集合 2/8、3/8、3/8，按预注册规则均倾向 H2（采样方差）；n=4 中仅 `deepseek:mean` 三次重采样均严格同集合，说明单次采样字段差异不宜直接当作稳定模型差异，且不改变主口径。

### 8.2 局限与威胁

- **范围局限**：只覆盖 NumPy 2.2.2 vs 1.26.4 单一 CPU 框架对和 16 个 FFT API；LinAlg b600 仅作为现有官方 handler 的 1 次对照，默认 216 API 池完成 3 次 b600 重复对照、6 次 b1800（1 原始 + 5 重复）及 1 次 b36000（10 小时单次）缩放运行（b600 覆盖均值 201.0/214、并集 203/214；b1800 覆盖均值 202.50/214、6 次合计 51 条 raw candidates，去重为 `np.delete`/`np.diagflat` 已知上游问题、`np.trunc`/`np.ceil` 与 `np.linalg.solve` 有意 API 变更、`np.ldexp` 类型提升设计差异；b36000 覆盖 203/214，10,199 tests、1,871 invalid、85 条 raw candidates，去重 5 类根因），不是完整的新类别实验，也没有复现论文的 CuPy/GPU、Octave 或跨架构框架对以及论文原 5 个框架对/5 个模型 10 小时预算下 216 个 NumPy API 的全量实验；因此结果不能直接外推到其他框架、其他 API 类别或论文的总体差异数量。
- **预算与重复次数有限**：主实验为 100 秒 1 次和 600 秒 3 次；L3+ 追加 4 次 600 秒 FFT、1 次 1800 秒 FFT 和 1 次 600 秒 LinAlg 对照，默认 216 API 池追加 3 次 600 秒重复、6 次 b1800 及 1 次 b36000（10 小时）单次缩放运行（缩放运行不计入 37 次，b1800 测试数 492–713、测试速率 CV 17.5%、repeat5 统计 679/磁盘 678），另有 3 组各 3 次共 9 次 600 秒无种子离线机制消融与 5 个种子（`20261225`–`20261229`）×3 组共 15 次固定种子消融，合计 37 次有效实验性 ArrayDiff 运行（不含默认池 b1800/b36000 缩放运行），但仍远小于论文的 10 小时预算和 5 个框架对；默认池 10 小时仅有单次无重复运行，且只覆盖单一框架对。600 秒下完整轮次/测试数仍因无固定种子或墙钟预算截断而波动（统一比较器 b600 为 9–11 轮、169–203 个测试，默认池 b600 为 15–18 轮、271–322 个测试，无种子消融三组为 7–18 轮、135–322 个测试，固定种子消融为 12–19 轮、220–339 个测试），FFT 候选差异高度集中在同一类 `np.inf` 非有限值模式，默认池 b600 候选去重仅 3 类、b1800 去重 5 类根因，无法据此估计稳定的差异检出率，也不足以做显著性检验。另开展的 30 次需求语义固定轮次 ×10 种子对照（6 轮/56 tests，合计 1680 tests）独立于 37 次统计，虽消除了墙钟轮次漂移，但每个 arm 仅 10 个种子且同种子非严格配对，同样不足以做显著性推断。
- **消融设计仍有限**：无种子消融每组各 3 次，固定种子消融完成 5 个种子 ×3 组共 15 次；但无种子 9 次未与基线配对，固定种子 5 种子跨配置也不是严格 common random numbers 配对（同种子第 0 轮部分测试内容共享、三组 RNG 消耗路径不同，墙钟截断导致同种子轮次差 1–3），因此仍无法得出稳定因果结论；`no_custom_fitness` 无种子 3 次测试数方差大（135–288）、固定种子 5 次为 220–322，均与基线重叠；`no_semantic` 关闭后首次因 handler 低维防护缺失而失败，修复后虽成功运行，但修复本身只覆盖 FFT 子集；此外，FFT handler 为手写，2026-12-25 的 LLM 最小试点仅覆盖单提示词迁移；随后的 2×120 秒 handler 子集接回验证只按 spec 精确筛选 handler 并审计生成代码，官方 fuzzer 不读取 requirement 且两 spec handler 池相同，因此仍无法消融 LLM 需求语义对生成/差异检出的影响。5.8.2 的 6 次需求语义小实验与 5.8.3 的 30 次固定轮次对照验证了规则进入 handler 采样，但规则是预设有界操作化，且 aware arm 与 baseline 并非严格 common random numbers 配对（同种子 RNG 消耗路径不同），10 个种子不足以区分随机波动与规则效应。
- **固定随机种子/固定轮次支持已补齐但非严格配对**：原始首轮、repeat2/repeat3 及 L3+ 等运行未传入固定随机种子，是独立重复采样；2026-12-25 已在只读 hook 与消融脚本中加入可选 `ARRAYDIFF_SEED` 并完成 5 个种子（`20261225`–`20261229`）×3 组共 15 次验证。同一种子只保证已完成的随机流可重放，墙钟预算检查发生在轮次之间仍会造成轮次/测试数截断差异；同日另加入可选 `ARRAYDIFF_MAX_ROUNDS`，并在需求语义实验 3 arm ×10 seed ×6 轮中使 30 次运行均对齐到 6 轮/56 tests（无 early-stop warning），但该 hook 未回填到既有消融/主实验批次，且同种子各 arm 的随机数消耗路径不同，仍不是严格 common random numbers 配对；同种子三组第 0 轮测试 ID 无交集，但按内容哈希 `RANDOM` 与 `no_custom_fitness` 仍共享 16/33 个相同测试，跨配置不保证独立或相同初始种群。
- **生成器与契约探测的覆盖有限**：FFT handler 限制输入数组大小不超过 128，主要使用 `int64`、`float64` 和 `complex128` 等简单 dtype，搜索式生成未必能命中所有 `n/s/axes/norm/out` 组合；178 个固定用例的 `out=` 探测是手工设计的，不是穷尽所有形状、步长、别名、只读、dtype 转换或异常类型的全覆盖，可能遗漏其他契约问题。
- **比较器与指标口径**：默认仍使用官方 `np.allclose(..., rtol=1e-7, equal_nan=True)`，其复数非有限值行为会在 NumPy 2.2.x 上产生误报；本项目新增的 `ARRAYDIFF_COMPARE_FIX=1` 修复在 b600 repeat3、整个 L3+ 批次（r2–r5、b1800、LinAlg b600）与默认 216 API 池 3 次运行及 6 次 b1800/b36000 缩放运行开启，原始 b100/b600/repeat2 保持官方基线，该修复尚未被上游采纳或验证；“有效差异”包含已知上游实现变更/环境差异（`np.inf` 模式已归因 PR #25536），不等于已确认 bug。
- **65 条 `np.inf` 候选的归因边界**：全部 65 条候选的输入均含 `np.inf`，输出 shape/dtype 相同、有限元素一致，差异只在 NaN/Inf 掩码位置或数量；隔离 NumPy 2.5.5 复核与 2.2.2 一致、与 1.26.4 不一致。2026-12-27 源码级核对确认版本边界为 NumPy 2.0 PR #25536 的 C→C++ pocketfft/gufunc 重构：1.26.4 使用旧 `_pocketfft.c`/`_pocketfft_internal`，2.0.0+（2.0–2.5.5 共享 submodule commit `33ae5dc...`）使用 C++ `pocketfft_hdronly.h`/gufunc；最小复现已实跑 2.2.2/2.2.6/2.5.1/2.5.5/2.6.0rc1 与 1.26.4 对比。未找到专门报告该非有限值模式的 NumPy issue，文档未保证 NaN/Inf 传播，也未做逐调用 NaN 传播追踪；统一记为“已确认（已知上游实现变更/环境差异，非 bug）”，不能等同于已确认 bug。后续默认生成策略应过滤或单独标记含 `np.inf`/`np.nan` 的输入，以免重复候选挤占有效差异统计；项目 hook 已于 2026-12-27 实现 `ARRAYDIFF_FFT_NONFINITE_MODE=off|mark|filter`（默认 `mark`，可选 `filter`，并在 `filter` 模式下启用生成后 AST 静态审计跳过仍含静态非有限 FFT 输入的生成测试），但为保持历史口径未回填既有 37 次统计与 65 条记录。
- **未复现全量 RQ1/RQ2**：未重新运行论文原始 5 个 LLM 模型，也未运行 5 个框架对的完整实验；2026-12-26 已跑通官方多阶段 `api_matcher.py`，但仅覆盖 16 个 Octave API 的国产模型：`deepseek-flash` 单 API/单模型 16 API，以及 5 模型 ×16 API 批量（5 个模型完整：4 个完整模型 64/64 YAML、Moonshot 两阶段合并 16/16 YAML；合计 80/80 YAML、映射 80/80 一致、34/80 完全一致；`zeros.yaml` 不可解析待确认）；使用 Debian Octave 7.3.0 非官方 10.1.0、`temperature=1.0` 每 API 单次采样，首轮 502 根因待确认，`zeros.yaml` 不可解析待确认；2026-12-27 经批准的 2 模型 ×4 API 定向重采样及追加两次重复至 n=4（三次重采样合计 149 次请求、462,342 tokens，24/24 YAML、映射 24/24 一致）逐次仅 3/8、4/8、3/8 复现基线全部主要结构类别，严格同集合 2/8、3/8、3/8，按预注册规则均倾向 H2（采样方差）；n=4 中仅 `deepseek:mean` 三次重采样均严格同集合、7/8 组合类别集合发生变化，仍为探索性重复采样证据且不改变既有 80 输出主口径。2026-12-25 的 80 对单提示词试点、2026-12-26 的 8 条截断补跑及官方 `api_matcher.py` 标定均只评估国产模型的映射/需求与成本，不产生 bug 结论，也不能支持论文全量数字的复现结论。artifact 完整性校验和官方示例只能支持“可加载、可运行、最小基线”的结论。默认 216 API 池 6 次 b1800（1 原始 + 5 重复）与 b36000（10 小时）单次运行已完成，但仅单一框架对、默认池，b36000 仍为单次无重复，不等于论文原 5 个框架对/5 个模型 10 小时全量复现。
- **LLM 最小试点的额外威胁**：每个模型 × API 仅 1 次采样、共 16 个 API，模型排序无统计显著性；8/80 记录因 reasoning 耗尽 `max_tokens=4096` 截断，协议规定不重试；2026-12-26 对 8 条截断在 `max_tokens=8192` 下各补跑 1 次后 8/8 schema 合法、映射正确，但 `temperature=1.0` 下这是新随机采样而非原截断轨迹续写，且 7/8 新采样 completion 小于 4096（仅 `zhipu:zeros` 为 5,307），因此不能推断原轨迹只需略增预算、也不能把 8/8 合法当作重复采样下的稳定截断率；补跑 8 条新增 5 FP/1 FN（仍属参考标签边界族），替换后的敏感性不单调改善 F1，且仅作描述、不替换冻结 4096 主口径（见 5.8.4 节）；冻结参考标签存在边界（`diag.k`、`max.y`、`zeros/ones.like`、`reshape` 额外维度是否计为需求）且事后发现 `mean.all` 可能更适合视为 `dim` 取值，13 个 FP 与五家 recall 都受该口径影响（敏感性见 5.8 节）；`description` 抽查由本报告作者完成，不是独立人工标注；费用仅按 token 与假设混合单价估算，未采集平台实时账单（冻结主试点 424,752 tokens + 补跑 51,028 tokens = 475,780 tokens，对应按 10/30/50 元每百万约 4.76/14.27/23.79 元）；初次 Moonshot 4 并发触发 429 并以单并发恢复，说明结果受服务端限流与推理预算影响，不宜外推为稳定吞吐。官方 `api_matcher.py` 于 2026-12-26 完成 `deepseek-flash` × `sin` 单 API、×16 API 单模型及 5 模型 ×16 API 批量（5 个模型均完整，每 API 单次采样 `temperature=1.0`）：4 个完整模型 330 次请求、1,080,121 tokens、64/64 YAML、映射 64/64 一致、27/64 YAML 完全一致；`kimi-k3` 经 21 秒节流重跑与缺失 5 个 API 补齐后两阶段合并 80 次 HTTP 200、206,432 tokens、16/16 YAML、映射 16/16 一致、7/16 YAML 完全一致（`zeros.yaml` 不可解析待确认）；5 模型合计 410 次成功响应、1,286,553 tokens、80/80 YAML、映射 80/80 一致、34/80 YAML 完全一致；含失败/重试与预检累计 1,521,751 tokens（约 15.22/45.65/76.09 元，以平台账单为准），连同此前单 API 与单模型 16 API 共 1,709,176 tokens。首轮 502 根因待确认；Moonshot 补跑前后余额均 9.8709 元（可能账单延迟，实际扣费以平台为准）；每 API 仅单次采样且为国产模型/Octave 7.3.0，不能据此估计模型间差异、稳定调用成本或论文 RQ1 全量指标；2026-12-27 的 2 模型 ×4 API 定向重采样及追加两次重复至 n=4（三次重采样合计 149 次请求、462,342 tokens，24/24 YAML、映射 24/24 一致）逐次仅 3/8、4/8、3/8 复现基线全部主要结构类别，严格同集合 2/8、3/8、3/8，按预注册规则均倾向 H2（采样方差）；n=4 中仅 `deepseek:mean` 三次重采样均严格同集合、7/8 组合类别集合发生变化，但每组合仅 4 次观测，仍不足以估计稳定方差或作显著性结论。5.8.1 的接回验证仅 2 次 120 秒运行，同种子下两 spec handler 池相同，14/16 API 覆盖（`np.convolve`、`np.linalg.inv` 未覆盖），且只做 AST 语法层参数审计，不能证明需求语义满足或缺陷检出提升。5.8.2 的需求语义小实验只覆盖冻结 16 API 的 11 个 mapped handler 与 3 组 ×2 种子 120 秒运行，规则是依据参考描述预操作化的有界集合（不是官方 RQ1 自动迁移），同种子各 arm 因 RNG 消耗不同不是严格配对；aware arm 的 `np.convolve` 在两 seed 均未调用、覆盖与目标调用数低于 baseline，且 2 个种子不足以区分随机波动与规则效应；已观测 mapped requirement 的 0 违规只表示 keyword 语法/取值域合规，不代表 Octave 语义满足或缺陷检出提升。5.8.3 的固定轮次 ×10 种子对照进一步将轮次对齐到 6 轮/56 tests，但 30 次运行出现 12 个两侧同错 `Singular matrix` invalid tests（不构成候选差异），aware arm 覆盖（15.20/15.40）与目标调用（256.00/278.10）仍低于 baseline（15.70/321.30），目标 API 覆盖 12–16/16 与 baseline 15–16/16，10 个种子仍不足以区分随机波动与规则效应；且 30 次/1680 tests 的 0 候选存在明显零事件下限（floor effect，候选运行率 95% 单侧上界约 9.50%），总测试量约为前序 9483 tests 的 17.7%，不能据此宣称需求语义消除差异；首次审计的 `np.empty` 误报也说明审计 allowlist 需随官方创建类路径维护，本报告在加入官方 `Empty` 路径后重审了首批 15 份结果、追加 15 份直接使用修复后审计。
- **上游状态未定**：#33824 截至 2026-12-30 复核仍为 open/Backlog，无 labels/assignees/milestone、5 条评论：2026-12-24 维护者 `ngoldbaum` 评论质疑 issue 文本疑似 AI 生成且缺少真实影响分析，2026-12-25 第三方用户 `yassinox-uz` 评论“Indeed, well spotted.”，同意维护者上述批评（非维护者确认），2026-12-27T06:51:24Z 本项目已发布回复 [comment 8114234529](https://github.com/numpy/numpy/issues/33824#issuecomment-8114234529)（2026-12-27T13:01:49Z 维护者 `ngoldbaum` 新增反馈 “Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户 `yassinox-uz` 回复同意该反馈（comment 8125763432，非技术确认）；尚无新的技术结论或维护者确认）；既未确认也未否认 bug，因此不能宣称“已确认新 bug”。2026-12-27 本地 24 用例影响探测未观察到数值错误、越界写或内存破坏，分类更新为 API 契约/形状校验问题（待上游确认），不再表述为“疑似真实 bug”；发布前复核 open、无 labels、comments=2、updated_at=2026-12-25T11:29:01Z，发布后复核 open、无 labels、comments=3、updated_at=2026-12-27T06:51:24Z。关联 PR #33826、#33827 均由第三方提交，已关闭未合并（#33826 创建约 3 分 35 秒后因 NumPy AI policy 被关闭；#33827 被 `ngoldbaum` 以 issue 尚未有维护者评论为由要求不要提交），均无技术 review 结论。#30909 的确认和空 `axes` 问题族的判断基于截至 2026-12-26 的上游版本与 issue 状态，未来版本变化可能使状态过期。

### 8.3 改进方向

- **固定随机种子并继续增加重复与预算梯度**：L3+ 已将 FFT 的统一比较器重复增加到 5 次 600 秒并补充 1 次 1800 秒；2026-12-25 已加入可选 `ARRAYDIFF_SEED` 与 `ARRAYDIFF_MAX_ROUNDS`，并在需求语义固定轮次 ×10 种子对照中验证了轮次对齐。2026-12-27/28 已在默认 216 API 池完成 6 次 b1800（1 原始 + 5 重复）与 b36000（10 小时）单次缩放，b1800 测试速率 CV 17.5%、b36000 仍为单次无重复；后续可在不改官方基线的前提下增加只读 hook 记录随机来源/测试生成种子，进一步增加包括 10 小时重复在内的多预算梯度与重复次数，报告样本方差和置信区间，并保留每次运行的完整测试目录以支持回放和去重分析。
- **扩大并配对机制消融**：已从每组 3 次无种子重复扩展到 5 种子 ×3 组共 15 次固定种子运行；已新增固定轮数 hook 并在 5.8.3 需求语义实验中应用。后续可在消融/主实验中进一步改用固定轮数或 common random numbers（共享初始种群/随机数流），并把种子数增加到 10 个以上、保留无种子对照，以报告均值和置信区间；当前无种子 130 个与固定种子 204 个 `no_semantic` invalid tests 已统一分类且均为两侧同错，后续可进一步结合 handler 分支分析其来源。
- **扩大并校准 LLM 需求迁移试点**：在获得 API 凭据与预算批准后，下一步应运行官方多阶段 `api_matcher.py`（而不是继续扩展单提示词近似），在论文原始 5 个模型上复现 RQ1，并单独报告国产扩展模型结果；同时扩大 Octave API 样本、对每个 API 做多次采样、分别报告 `max_tokens=4096` 与更高预算下的截断率和 token 用量，并对 `mean.all`、`diag.k`、`max.y`、`like`、`reshape` 额外维度等参考标签边界做人工裁定/双人标注。5.8.4 已完成 8 条截断请求的 `max_tokens=8192` 单次补跑（新采样全部合法），但每个 API 多次采样与成对预算对照仍缺，不能据单次补跑估计稳定截断率。2026-12-26 已通过本地校准镜像完成 `octave-cli`/`npy-matlab` 离线 dry-run（`sin` 三阶段、3 次本地 stub 请求、0 外部 LLM 调用；Debian Octave 7.3.0 非官方 10.1.0），并于同日完成 `deepseek-flash` × `sin` 真实单 API 标定（3 次外部调用、4,719 tokens、0 重试，输出与官方参考一致）及 `deepseek-flash` ×16 API 单模型批量标定（86 次外部调用、182,706 tokens、0 重试，16/16 映射与官方参考一致、6/16 YAML 完全一致，按 10/30/50 元每百万约 1.83/5.48/9.14 元）；同日获批完成 5 模型 ×16 API 批量（5 个模型完整）：4 个完整模型（`deepseek-flash`、`qwen3.8-flash`、`glm-5.3-flash`、`doubao-seed-2-2-turbo-261215`；330 次请求、1,080,121 tokens、64/64 YAML、映射 64/64 一致、27/64 YAML 完全一致）；`kimi-k3` 经 21 秒节流重跑与用户充值后补跑缺失的 `eye/inv/max/sin/trace` 5 个 API，两阶段合并 80 次成功响应、206,432 tokens、16/16 YAML、映射 16/16 一致、7/16 YAML 完全一致（`zeros.yaml` 不可解析待确认）；5 模型合计 410 次成功响应、1,286,553 tokens、80/80 YAML、映射 80/80 一致、34/80 YAML 完全一致。官方脚本无 `max_tokens`/timeout 且只读取单一 `OpenAI()` 环境配置；后续可在预算批准后对论文原 5 模型做多次采样和全量 RQ1；详细用量与费用估算（自 5 模型批次批准以来累计 1,521,751 tokens，按 10/30/50 元每百万约 15.22/45.65/76.09 元；连同单 API/单模型共 1,709,176 tokens）见 `notes/llm-followup-feasibility-and-cost.md`。2026-12-27 经批准完成 2 模型 ×4 API 定向重采样并追加两次重复至 n=4（三次重采样合计 149 次请求、462,342 tokens，24/24 YAML、映射 24/24 一致），字段级逐次仅 3/8、4/8、3/8 复现基线全部主要结构类别，严格同集合 2/8、3/8、3/8，均倾向 H2（采样方差）；n=4 中仅 `deepseek:mean` 三次重采样均严格同集合、7/8 组合类别集合发生变化，后续若需区分稳定模型/prompt 差异，应进一步增加重复次数或对多次采样汇总，而非据单次样本调整 prompt。5.8.1 已完成 handler 子集接线的 2×120 秒冒烟；5.8.2 已用内存 patch 将预设有界需求语义显式接入 handler 参数采样，并完成 3×2 小实验；5.8.3 已用固定轮次完成 3×10 种子对照，消除了墙钟轮次漂移，但同种子各 arm 仍非严格配对；后续若做效果对照，需扩展规则覆盖、采用严格配对或 common random numbers、增加种子数与预算，并明确它只是迁移质量的下游检验，不替代 RQ1 指标。
- **扩展到更多 API 类别与框架对**：在 CPU 环境先扩展到 `linalg`、多项式、随机数等论文未系统覆盖或具有复杂输入需求的类别；如硬件和预算允许，再评估 CuPy/GPU 或 Octave 框架对，但需先确认显卡、CUDA 镜像和额外实验成本。
- **加强 FFT 生成器与契约探测**：在 handler 中增加更多合法 dtype、广播形状、非有限值和参数组合；将固定探测扩展为参数化矩阵（`n/s/axes/norm/out`、别名、非连续 stride、只读、dtype cast、空 `axes`、轴长度 1 等），并把探测结果与搜索式测试结果按 API 和差异类型关联。默认搜索运行建议过滤或标记含 `np.inf`/`np.nan` 的输入，将非有限值语义作为独立可选维度评估；项目 hook 已于 2026-12-27 实现 `ARRAYDIFF_FFT_NONFINITE_MODE=off|mark|filter`（默认 `mark`，`filter` 可排除静态直接非有限输入并叠加生成后 AST 静态审计，跳过生成后仍含静态非有限 FFT 输入的测试并写 JSONL 日志；仅检测静态创建代码，不识别运行时派生非有限值），已完成 1 次带审计的 b600 验证性对照（13 轮、237 tests、2 个跳过、0 invalid、0 候选、16/16 API），尚未用于重跑主批次；65 条 `np.inf` 差异已于 2026-12-27 归因为 PR #25536 的 C→C++ pocketfft/gufunc 重构，若后续需要逐调用 NaN 传播追踪可再对 C++ pocketfft 做更细粒度定位。
- **改进比较器并推动上游修复**：为本项目已验证的复数非有限值误报补充最小回归测试和更完整的比较器验证，评估其在不同 NumPy 版本上的行为；若上游接受，可提出仅针对非有限值比较语义的测试或文档建议。
- **跟进 #33824 并准备修复 PR**：监控 issue 的标签、评论和维护者反馈；2026-12-27 已按用户指示发布回复（comment 8114234529）并等待维护者回应；本地 24 用例影响探测已完成（`scripts/fft_out_wrong_shape_impact_probe.py`），未观察到数值错误/越界写，当前保持 API 契约/形状校验问题（待上游确认）；若获得确认，补充最小复现矩阵和回归测试，针对 `_raw_fft` 的 `out` 形状校验（包括长度 1 未变换轴和广播路径）准备候选补丁与 PR；后续 PR 需由人工撰写并遵守 NumPy AI policy，避免重演第三方 AI PR #33826/#33827 被关闭的情况；若维护者认为属于设计行为，则将 triage 分类更新为设计差异并在报告中注明。
- **完善长期可复现性**：将更多运行参数、环境版本和比较器开关写入统一实验清单，在干净环境按 10.2 节命令重跑核心流程，并把结果目录（不入 git）与仓库中的总结按日期版本化对应。

### 8.4 FFT 非有限输入 filter 策略 b600 对照（2026-12-27）

- **配置**：单次离线（`--network none`）FFT b600，对齐 L3+ 统一比较器 b600 ×5：`-e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_FFT_NONFINITE_MODE=filter`、`-b 600 -i 6 -m 16`；输出 `results/fft_nonfinite_filter_b600/`，日志 `results/fft_nonfinite_filter_b600_run.log`（gitignored）。该次为策略验证性对照，不计入既有 37 次主统计/消融。
- **结果**：退出码 0，日志确认 policy `filter`；`ga_kCzmZQ0c/reports/statistics.csv` 为 `round=12, time=615.25, max_pop=16, budget=600, test_count=220, invalid_test_count=0`；a/b 各 220 tests，440 个 `result.txt` 全为 `1`，0 error/traceback，0 候选差异。202/220 个测试含 FFT 调用（91.8%），覆盖 16/16 API（共 4732 次调用）。与 L3+ 统一比较器 b600 ×5 基线（轮次 9.80±0.84、测试 182.60±14.22、候选 5/5）相比，本次单次 0 候选方向一致，但仅 n=1 无种子，不能作显著性/因果结论。
- **边界发现**：静态审计 220 个 a-side 测试发现 1 个测试（`5/ch_f2dcRDiY`）仍含 2 个静态直接非有限 FFT 调用：`a41 = np.full((9, 1), np.inf, dtype="float64")` 被 `fftn(a41)` 与 `rfft(a41)` 使用；其余 168 个含 `np.inf` 字面量的测试中相关数组未作为 FFT 输入，0 个含 `np.nan`。filter 仅在 FFT handler 选择输入变量时过滤，后续变异可将已选数组的创建语句改写为含 `np.inf` 的 `Full`（与 `ChangeOperator.mutate_array_create_once` 路径一致，具体变异轨迹未逐日志记录）；该测试两侧结果一致、未产生候选。因此单靠选变量时过滤的 `filter` 并非全量保证；后续已为 `filter` 增加生成后 AST 静态审计（2026-12-27，见 3.2 节与 `notes/fuzzer-mechanics.md` 6.16）：在 runner 执行前审计生成代码，违规测试保留生成文件但不执行、写 JSONL 日志、不计 invalid 且不产生候选；对既有 b600 结果只读重审准确命中该测试 a/b 两侧共 4 处（每侧 2 个 FFT 调用），新 62 项探测与 runner 集成探针通过，1 轮离线 pilot 16 tests、0 invalid、0 跳过。加入审计后的完整 b600/对照已完成 1 次（见 8.5 节），本条上述 220 tests/0 候选仍为未启用生成后审计时的历史统计，也不计入既有 37 次统计。

### 8.5 FFT filter 生成后静态审计 b600 对照（2026-12-27）

- **配置**：单次离线（`--network none`）FFT b600，配置对齐 8.4 节与 L3+ 统一比较器 b600 ×5：`-e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_FFT_NONFINITE_MODE=filter`、`-b 600 -i 6 -m 16`；输出 `results/fft_static_audit_filter_b600/`（46MB，gitignored），日志 `results/fft_static_audit_filter_b600_run.log`。该次为策略验证性对照，不计入既有 37 次主统计/消融。
- **结果**：退出码 0；日志确认 `FFT non-finite input policy: filter` 与 `FFT post-generation static audit enabled`，无 error/traceback；`ga_3vq7W5hZ/reports/statistics.csv` 为 `round=13, time=628.43, max_pop=16, budget=600, test_count=237, invalid_test_count=0`，墙钟约 629.8s。a/b 各生成 237 个测试文件（共 474 个）；审计跳过 2 个测试（每个测试的 a/b 两侧均不执行，a/b 各缺 2 个 `result.txt`），执行 235 个测试，470 个 `result.txt` 全为 `1`，0 候选（无 `reports/bugs/`）。执行的 235 个 a-side 测试中 222 个含 FFT 调用（94.5%），覆盖 16/16 API，共 5580 次 FFT 调用（含被跳过测试则 224/237、5713 次）。
- **审计跳过记录**：共 2 条 JSONL 事件、2 个违规，均保留生成文件但未执行：第 10 轮 `10/ch_dHD9otAP/a/test_dHD9otAP.py:25` 的 `np.fft.ifft2(a130, norm='backward', s=(4, 7))`（`a130` 第 11 行 `np.array([[... np.inf ...]])`）；第 11 轮 `11/ch_gjRgP9fn/a/test_gjRgP9fn.py:41` 的 `np.fft.irfft2(a156, s=(6, 2))`（`a156` 第 36 行 `np.full((5, 6, 1), np.inf, dtype="float64", order="F")`）。对应事件写入 `<round>/fft_static_audit.jsonl`，stderr 输出 skipped 日志；独立对最终结果重审 `results/fft_static_audit_filter_b600_reaudit.json` 仅命中这 2 个测试的 a/b 共 4 个文件、4 处违规，未发现其他静态直接非有限 FFT 输入。
- **比较与边界**：与未启用生成后审计的 filter b600（12 轮、220 tests、0 候选、1 个漏网测试）及 L3+ 统一比较器 b600 ×5（轮次 9.80±0.84、测试 182.60±14.22、候选 5/5）相比方向一致；但均为单次无种子验证性运行，不能作显著性/因果结论。审计只识别静态直接 `np.inf`/`np.nan` 输入，不识别运行时派生非有限值；被跳过测试仍计入 `test_count` 但不计入 invalid 或候选。完整命令与检查见 `notes/command-log.md`。

## 9. 结论

本项目完成了 L3 及 L3+ 的既定目标：在官方 artifact 上核验了文件完整性（2,771,009 个文件与清单匹配，54 个代码文件中 53 个与镜像一致）、Docker 镜像加载、三次官方示例（21/42/152 个测试，候选差异均为 0）和典型差异 NumPy-27902；随后为论文未覆盖的 FFT API 类别新增 16 个 handler 和可选的比较器非有限值修复，在 NumPy 2.2.2 vs 1.26.4 框架对上完成 b100 与三次 b600 主实验，并完成 L3+ 批次（统一比较器 b600 ×5、b1800 FFT、LinAlg b600 对照），最后用 178 个固定用例在三版 NumPy 上系统探测 `out=` 契约，并完成 65 条 `np.inf` 差异的源码级归因（PR #25536）与 #33824 本地影响分析；另在默认 216 API 池完成 6 次 b1800（1 原始 + 5 重复）与 b36000（10 小时单次）缩放验证。

主要定量结果是：b100 生成 33 个测试、覆盖 12/16 个 API、候选差异 0；原始三次 b600 分别生成 152/169/203 个测试，均覆盖 16/16 个 API，候选差异为 0/1/1（有效差异 0/0/1*，其中 1* 为 `np.inf` 输入下已知上游实现变更/环境差异（PR #25536，非 bug）；无效差异 0/1/0，为比较器对复无穷大的误报）。L3+ 的统一比较器 b600 ×5 均覆盖 16/16 API，测试数 182.60 ± 14.22、轮次 9.80 ± 0.84、墙钟耗时 624.61 ± 22.63 秒，候选/有效/无效为 5/5/0，且 5 条均为同类已知上游实现变更/环境差异（PR #25536，非 bug）；b1800 生成 458 个测试、444 个含 FFT 测试、覆盖 16/16 API，候选/有效/无效为 3/3/0；LinAlg b600 对照生成 186 个测试、8 个 `np.linalg` API、0 候选，4 个 invalid tests 两版本均为 `Singular matrix`。新增 7 条候选经最小测试重跑与 NumPy 2.5.5 复核，均与 2.2.2 一致、与 1.26.4 不同。系统化探测确认 #30909（`ifft2`/`irfft2`/`hfft` 忽略 `out`）已在 NumPy 2.5.0 中修复，空 `axes` 行为属于已知上游问题族（PR #33654 已合并并经 #33840 回移植进入 2.6.0：6 个 complex/`rfft*` API 发弃用警告仍返回输入并忽略 `out`、`irfft2`/`irfftn` 改抛 `ValueError`），2.6.0rc1 已修复多轴 `s` 的次要数值问题，并提交了候选 API 契约/形状校验问题 #33824。另于 2026-12-25 完成 3 次默认 216 API 池 b600 重复对照：测试数 271/322/271（288.00 ± 29.44）、轮次 15/18/15（16.00 ± 1.73）、墙钟耗时 613.0/629.62/606.97 秒（616.53 ± 11.73）、覆盖官方清单 200/203/200 个 API 名（均值 201.0/214，93.9%；并集 203/214，94.9%）、候选差异 2/3/0 共 5 条（去重 3 类：`np.delete` #28824、`np.diagflat` #16477/#27783 为 1.26.4 已知上游问题且在 2.x 已修复；`np.trunc` 为 NumPy 2.1 有意的 API 变更 PR #26766），无无效差异。同日在 `--network none` 脱网条件下完成 3 组 600 秒机制消融，每组 3 次共 9 次：`RANDOM` 测试数 299.33 ± 39.26、候选 15 条（均为同一类 `np.inf` 环境差异）；关闭语义检查 `-e` 测试数 299.33 ± 39.26、invalid tests 43.33 ± 4.73/次（合计 130 个，均为两侧同错）、候选 2 条（同类环境差异）；关闭 custom fitness `-n` 测试数 231.33 ± 83.86、候选 4 条（同类环境差异）；9 次均覆盖 16/16 API。另于同日加入可选固定种子支持（`ARRAYDIFF_SEED`）并完成 5 个种子（`20261225`–`20261229`）×3 组共 15 次固定种子离线消融（含此前 seed `20261225` 试点 3 次，不重复计入）：`RANDOM` 测试数 298.20 ± 35.25、候选 20 条（4.00 ± 1.87/次）；`no_semantic` 测试数 274.40 ± 34.84、invalid tests 40.80 ± 7.09/次（合计 204 个，均为两侧同错）、候选 3 条（0.60 ± 0.89/次）；`no_custom_fitness` 测试数 271.00 ± 51.00、候选 11 条（2.20 ± 1.64/次）；15 次均覆盖 16/16 API，34 条候选均为同类 `np.inf` 已知上游实现变更/环境差异（PR #25536，非 bug）并在隔离 NumPy 2.5.5 下与 2.2.2 一致。该批次不是严格配对设计：同种子 `RANDOM` 与 `no_custom_fitness` 第 0 轮共享 16/33 个相同内容测试（ID 不同），且墙钟截断导致同种子轮次差 1–3。前序 37 次 fuzzer 运行 LLM API 调用和 token 成本为 0，合计 23792.05 秒、9483 个测试、69 条候选（68 有效 / 1 无效）。另于 2026-12-25 完成 LLM 需求迁移最小试点：5 个国产模型 × 16 个 Octave API 共 80 对单提示词单次调用，80/80 HTTP 成功，schema 合法与映射正确均为 72/80（schema 合法中映射 72/72），五家需求 P/R/F1 分别为 deepseek-flash 0.8824/0.8824/0.8824、qwen3.8-flash 0.8333/0.8824/0.8571、glm-5.3-flash 0.8824/0.8824/0.8824、doubao-seed-2-2-turbo-261215 0.9286/0.7647/0.8387、kimi-k3 0.6154/0.4706/0.5333；8/80 因 reasoning 耗尽 `max_tokens=4096` 截断，66/66 条 TP 描述人工抽查语义一致，13 个 FP 均属参考标签边界族；成功响应共 424,752 tokens（按 10/30/50 元每百万混合单价约 4.25/12.74/21.24 元，以平台账单为准）。该试点本身不产生 bug 结论，也不是论文原始 5 模型/官方多阶段 RQ1 全流程的复现；随后在脱网条件下完成 2 次 120 秒 handler 子集接回验证（`-b 120 -i 5 -m 8`，固定种子 `20261225`）：两次均退出码 0、32 个测试、0 invalid、0 候选，目标 API 覆盖 14/16（`np.convolve`、`np.linalg.inv` 未调用），无意外 NumPy API 调用；参考/共识 spec 映射 16/16 相同、handler 池相同，可观测参数审计未发现语法违规，但因官方 fuzzer 不读取 requirement 且两 spec handler 池相同，不能作为 LLM 需求提升检出能力的因果证据，也不改变 37 次统计与“新确认 bug 数 0”口径。同日另完成需求语义进入生成器的 3 arm ×2 seed 共 6 次 120 秒脱网小实验（232 tests、0 invalid、0 候选；探针每个映射 handler 200 固定样本）：探针确认 `axis`/`mode`/`n`/`k` 的显式合法采样与 `dtype` 不变，fuzzer 审计确认已观测 mapped requirement 显式参数率 100%、0 语法违规；aware arm 覆盖 10–14/16、baseline 15–16/16 且非严格配对，不能推断检出效果。2026-12-25/26 还以新增 `ARRAYDIFF_MAX_ROUNDS` 完成 3 arm ×10 seed ×6 轮共 30 次固定轮次脱网对照（全部 6 轮/56 tests，合计 1680 tests、12 个两侧同错 `Singular matrix` invalid、0 候选；`statistics.csv` time 均值 baseline 168.48 ± 48.60、reference_aware 148.44 ± 25.68、consensus_aware 159.38 ± 48.16 秒；覆盖 15.70 ± 0.48 / 15.20 ± 1.32 / 15.40 ± 0.97，目标调用 321.30 ± 59.69 / 256.00 ± 42.00 / 278.10 ± 39.28/次）；固定轮次消除了本轮墙钟截断，但同种子各 arm 仍非严格 CRN，10 种子不足以推断检出效果，也不改变 37 次统计、triage 状态与“新确认 bug 数 0”的口径。2026-12-26 另完成官方 `api_matcher.py` 的 `deepseek-flash` 单 API（`sin`，4,719 tokens）、单模型 16 API（86 次、182,706 tokens），以及 5 模型 ×16 API 批量（5 个模型完整：4 个完整模型 330 次请求、1,080,121 tokens、64/64 YAML、映射 64/64 与官方参考一致、27/64 YAML 完全一致；`kimi-k3` 经 21 秒节流重跑与用户充值后补齐 `eye/inv/max/sin/trace` 5 个 API，两阶段合并 80 次成功响应、206,432 tokens、16/16 YAML、映射 16/16 一致、7/16 YAML 完全一致；5 模型合计 80/80 YAML、映射 80/80 一致、34/80 YAML 完全一致、成功响应 1,286,553 tokens；`zeros.yaml` 不可解析待确认）；首轮 502 故障后重试，全部批次累计 1,521,751 tokens（含失败/重试与预检，按 10/30/50 元每百万约 15.22/45.65/76.09 元；连同单 API/单模型共 1,709,176 tokens）。2026-12-27 另经用户批准完成 2 模型 ×4 API 定向重采样并追加两次重复至 n=4（`deepseek-flash`/`qwen3.8-flash` × `mean/diff/diag/reshape`）：三次重采样分别为 50/49/50 次请求、159,878/145,393/157,071 tokens，合计 149 次请求全部 HTTP 200/`stop`、0 拦截、24/24 YAML、映射 24/24 一致、462,342 tokens（按 10/30/50 元每百万约 4.62/13.87/23.12 元）；离线字段级逐次仅 3/8、4/8、3/8 复现基线全部主要结构类别，严格同集合 2/8、3/8、3/8，按预注册规则均倾向 H2（采样方差）；n=4 中仅 `deepseek:mean` 三次重采样均严格同集合、7/8 组合类别集合发生变化；5 模型批次及全部定向重采样累计 1,984,093 tokens，连同单 API/单模型官方 `api_matcher.py` 累计 2,171,518 tokens。该标定仍非论文原 5 模型或 Octave 10.1.0、每 API 单次采样，不改变 37 次统计、triage 状态与“新确认 bug 数 0”的口径。2026-12-28 另在默认 216 API 池完成 6 次 b1800（原始 1 次 + 追加 5 次重复；`ga_Wi0ZKd1G`/`ga_yuAT26EZ`/`ga_9p2KQA3v`/`ga_zz2MSh11`/`ga_cJNpzrbr`/`ga_5z7ShD1a`）：713/628/492/645/679/577 tests（622.33 ± 78.76；repeat5 统计 679、磁盘存储 678 对结果，差 1 为官方计数口径/待确认）、41/36/28/37/39/33 rounds（35.67 ± 4.63）、1809.25/1848.18/2168.30/1848.03/1851.43/1840.71 s（1894.32 ± 135.12）、301 invalid（292 同错 + 9 不同错）、测试速率 0.33167 ± 0.05797 tests/s（CV 17.5%）；合计 51 条 raw candidates（`np.delete` 24、`np.diagflat` 16、`np.trunc`/`np.ceil` 6、`np.linalg.solve` 4、`np.ldexp` 1），并集覆盖官方清单 203/214（94.9%）；以及 1 次 b36000（10 小时）单次缩放运行（`ga_D20FRsiD`：round=599、time=36031.78s、10,199 tests、1,871 invalid；a/b 结果对 8283/1871/44/1；85 条 raw candidates = shape 39 + array_data 1 + error_trigger 45，去重 5 类：`np.diagflat` 25、`np.delete` 16、`np.trunc` 12、`np.ceil` 2、`np.linalg.solve` 30；覆盖官方清单 203/214，94.9%）。b36000 相对原始 b1800 单次测试数 14.304×、耗时 19.915×、测试速率 -28.2%，相对 6 次 b1800 均值测试数 16.388×、耗时 19.021×、轮次 16.794×、速率 -14.7%；b36000 速率 0.28306 tests/s 位于 b1800 6 次范围 0.22691–0.39409 内，b1800 速率 CV 17.5%，原单次下调不宜过度解读为长预算减速；所有候选均为已知上游问题/API 变更/设计差异，新确认 bug 仍为 0，且 b1800/b36000 运行不计入 37 次主统计、不是论文原 5 框架对/5 模型 10 小时全量复现。另于 2026-12-29/30 完成 T11 定向 11-API 离线 CPU 探索（b480/r4 修复后 5 种子 320 tests + b1800 5 种子 1,984 tests，合计 2,304 tests，0 新确认 bug；T11 b1800 8 条 raw candidates 均为线性代数非唯一基/顺序差异、非缺陷），亦不计入 37 次主统计。

Triage 共形成 13 条记录：9 条已确认（上游 #30909 已修复；默认池 `np.delete`/`np.diagflat` 对应 #28824、#16477/#27783，均为已知上游问题、2.x 已修复，b1800 ×6 共 40 条，未重复提交；默认池 `np.trunc` 对应 NumPy 2.1 有意的 API 变更 PR #26766，不是 bug，未重复提交，默认池 `np.ceil` 同属该变更，b1800 ×6 合计 6 条、10 小时合计 14 条相关候选；默认池 `np.linalg.solve` 对应 NumPy 2.0 起有意的 API/广播变更 gh-25914 / PR #25914，b1800 ×6 4 条、10 小时 30 条，非 bug，未重复提交；默认池 `np.ldexp` 0 维 `int64` + 1 维 `int64` 类型提升差异（b1800 repeat4 1 条：1.26.4 `float16` vs 2.2.2/2.5.1 `float64`）与 NumPy 2.0 NEP 50 类型提升变更一致，归为设计差异/非缺陷，未提交；`np.inf` 输入下跨版本 NaN/Inf 模式差异为已知上游实现变更/环境差异：NumPy 2.0 PR #25536 将 C `pocketfft.h` 替换为 C++ `pocketfft_hdronly.h` 并改用 gufunc，1.26.4 使用旧 C 实现、2.0.0+ 使用 C++ 实现，非 bug；FFT `fftfreq`/`rfftfreq` 的 `device=` 与 12 个 FFT 例程的 `out=` 均为 NumPy 2.0 起有意的 API 新增（`gh-25233`/PR #25233 与 `gh-25536`/PR #25536），2.2.2/2.5.1/2.6.0 一致，1.26.4 无这些参数，非 bug；空 `axes=()` 已知上游问题（#28890、#32973、#33654、#33840）已由 PR #33654 合并并经 #33840 回移植进入 2.6.0：6 个 complex/`rfft*` API 发 `DeprecationWarning` 仍返回输入并忽略 `out`，`irfft2`/`irfftn` 改抛 `ValueError`，非本项目新确认 bug，不重复提交）、1 条已提交待上游确认（#33824，截至 2026-12-30 复核 open/Backlog；5 条评论：维护者评论质疑文本疑似 AI 生成且缺少真实影响分析，第三方用户同意该批评，2026-12-27T06:51:24Z 本项目已发布回复 comment 8114234529，2026-12-27T13:01:49Z 维护者 ngoldbaum 新增反馈“Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户回复同意该反馈（comment 8125763432，非技术确认），尚无新的技术结论或维护者确认；关联 PR #33826/#33827 均关闭未合并，未确认也未否认；2026-12-27 本地 24 用例影响探测未观察到数值错误、越界写或内存破坏，分类为 API 契约/形状校验问题）、3 条非缺陷（比较器误报；2026-12-30 T11 定向 11-API 的 6 条 `linalg.svd`/`eig` 非唯一基或特征值顺序差异，以及 b1800 补跑 seed20261228/29 的 2 条 `eig` 特征值顺序/近零舍入差异，均已核对残差、排序谱与 2.6.0）。已知上游实现变更/环境差异记录（已确认，非 bug）现包含 65 条同类候选（原始 repeat3 1 条、干净环境 2 条、L3+ 新增 7 条、无种子离线消融 9 次 21 条、固定种子 5 种子 15 次 34 条；其中统一比较器 FFT 运行 8 条），不按独立 bug 计数。本报告没有复现论文 47/39/23 的全量数字，也没有宣称发现或确认新 bug；#33824 的最终分类仍待上游维护者判断。LLM 最小试点与其后的 handler 子集接回验证（64 tests、0 invalid、0 候选、14/16 API）、需求语义 6 次 120 秒小实验（232 tests、0 invalid、0 候选）、固定轮次 30 次对照（1680 tests、12 个两侧同错 invalid、0 候选）及官方 `api_matcher.py` 标定（5 个模型完整：80/80 YAML、映射 80/80 一致、34/80 YAML 完全一致；`zeros.yaml` 不可解析待确认；定向重采样三次共 149 次/462,342 tokens、24/24 YAML、映射 24/24 一致、逐次 3/8、4/8、3/8 复现基线全部主要结构类别，倾向 H2，n=4 中仅 `deepseek:mean` 三次严格同集合）均不产生 bug 结论，故不改变上述 triage 状态与“新确认 bug 数 0”的口径。总体而言，FFT 扩展验证了 ArrayDiff 流程适配新 API 类别的可行性，并提供了可复现的定量基线、triage 记录和上游 issue 交付物。

## 10. 交付物与复现指南

### 10.1 仓库结构

| 路径 | 内容 |
|---|---|
| `scripts/arraydiff_subset_hook/` | FFT handler、比较器修复、固定种子/固定轮次支持、需求语义 patch 与已知差异 trigger-aware patch/候选追踪（`sitecustomize.py`、`requirement_semantics.py`、`known_diff_semantics.py`） |
| `scripts/run_l3plus_experiments.sh` | L3+ 批次脚本（4×b600 FFT、b1800 FFT、LinAlg b600 对照） |
| `scripts/run_ablation_experiments.sh` | 离线机制消融脚本（`RANDOM`、`no_semantic`、`no_custom_fitness`，均 `--network none`；支持可选 `ARRAYDIFF_SEED`） |
| `scripts/fft_out_contract_probe.py` | 178 用例 FFT `out=` 契约探测 |
| `scripts/fft_out_wrong_shape_impact_probe.py` | 24 用例 FFT 错误形状 `out` 数值影响探测（2026-12-27） |
| `scripts/fft_nonfinite_input_probe.py` | FFT 非有限输入策略及生成后静态审计 62 项确定性探测（2026-12-27） |
| `scripts/fft_static_audit_probe.py` | `filter` 生成后静态审计 runner 集成探针（2026-12-27） |
| `scripts/fft_param_diff_probe.py` | FFT 参数差异探测 |
| `scripts/llm_pilot_migrate.py` | LLM 需求迁移最小试点脚本（单提示词结构化迁移、dry-run、原始记录与汇总；API key 仅从环境变量读取） |
| `scripts/llm_pilot_to_fuzzer.py` | 将冻结试点输出转为 handler 选择 spec（参考/共识），并提供离线 AST 审计（allowlist 含官方 `Empty` 的 `np.empty`）与两轮对比汇总 |
| `scripts/arraydiff_subset_hook/requirement_semantics.py` | 需求语义规则解析与 handler 内存 patch（仅在 `ARRAYDIFF_REQUIREMENT_SEMANTICS=1` 时加载） |
| `scripts/requirement_semantics_probe.py` | 需求语义确定性 handler 采样探针（11 个映射 handler × 200 固定样本） |
| `scripts/run_requirement_semantics_fixed_rounds.sh` | 固定轮次 ×3 arm ×10 seed 脱网批次脚本（支持环境变量覆盖、追加种子、逐运行审计与聚合） |
| `scripts/analyze_requirement_semantics.py` | 聚合需求语义审计 JSON（含 arm 均值/样本标准差汇总） |
| `scripts/known_diff_probe.py` | 已知差异 handler 确定性采样探针（每 handler 200 样本） |
| `scripts/run_known_diff_positive_control.sh` | 已知差异正对照离线批次脚本（`baseline` vs `trigger_aware`，5 种子 ×12 轮、探针与自动汇总） |
| `scripts/analyze_known_diff_positive_control.py` | 按结构字段分类已知触发并汇总两臂指标（无网络调用） |
| `scripts/analyze_targeted_matcher_resampling.py` | 定向重采样单批 2 模型 ×4 API 字段级离线分析（与官方参考和既有基线对比，执行 H1/H2 预注册判定，无网络调用） |
| `scripts/aggregate_targeted_matcher_n4.py` | 合并基线 + 三次定向重采样为 n=4 的逐组合稳定性、类别频次与省略号归一化敏感性离线汇总（无网络调用） |
| `notes/` | 实验记录、命令日志、机制笔记、issue 草稿、LLM 试点协议（`notes/llm-pilot-protocol.md`）、接回验证记录（`notes/llm-pilot-fuzzer-validation.md`）、需求语义实验记录（`notes/requirement-semantics-experiment.md`）、已知差异正对照记录（`notes/known-diff-positive-control.md`）与官方 matcher 定向重采样设计/成本记录（`notes/matcher-targeted-experiment-design.md`、`notes/llm-followup-feasibility-and-cost.md`） |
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

24 用例错误形状 `out` 数值影响探测（2026-12-27；Docker 内 2.2.2 与宿主 2.5.1/隔离 2.5.5/2.6.0rc1）：

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  arraydiff-numpy-222-1264:latest -c \
  '/opt/conda/envs/py_310_numpy_222/bin/python /scripts/fft_out_wrong_shape_impact_probe.py' \
  > results/fft_out_contract/wrong_shape_impact_222.json
/d/Python312/python.exe -I scripts/fft_out_wrong_shape_impact_probe.py \
  > results/fft_out_contract/wrong_shape_impact_251.json
ARRAYDIFF_PROBE_NUMPY_PATH="C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255" \
  /d/Python312/python.exe -I scripts/fft_out_wrong_shape_impact_probe.py \
  > results/fft_out_contract/wrong_shape_impact_255.json
ARRAYDIFF_PROBE_NUMPY_PATH="C:/Users/Len/AppData/Local/Temp/arraydiff-numpy260rc1" \
  /d/Python312/python.exe -I scripts/fft_out_wrong_shape_impact_probe.py \
  > results/fft_out_contract/wrong_shape_impact_260rc1.json
```

#### 10.2.5 结果检查

- 主实验：查看各输出目录下的 `reports/statistics.csv` 与 `reports/bugs/bugs.csv`（如有）；日志位于 `results/main_fft_subset_*_run.log`。
- L3+ 增强实验：查看 `results/l3plus_b600_fix_r{2,3,4,5}`、`results/l3plus_b1800_fix`、`results/l3plus_linalg_b600_fix` 下的 `reports/statistics.csv` 与 `reports/bugs/bugs.csv`（如有）；日志位于 `results/l3plus_*_run.log`，批次时间线位于 `results/l3plus_batch.log`；候选最小测试复核产物位于 `results/l3plus_triage_20261224/`。
- 契约探测：检查 `results/fft_out_contract/numpy_222.json`、`numpy_255.json`、`numpy_260rc1.json` 中的 `case_count` 与 `flagged_cases`；影响探测检查 `results/fft_out_contract/wrong_shape_impact_{222,251,255,260rc1}.json` 中的 `summary.main_broadcast_accepted_count`、`main_broadcast_accepted_exact_match_count`、`main_broadcast_accepted_numeric_mismatch_count`、`main_broadcast_input_changed_count`、`main_broadcast_sentinel_left_count` 与 `cases` 明细（2.2.2 另有 `main_broadcast_out_ignored_count=3`）。
- 干净环境检查：查看 `results/clean_env_check_20261224/example_b10/ga_5S5fa6zl/reports/statistics.csv`、`results/clean_env_check_20261224/fft_b10/ga_5AdkG5CK/reports/statistics.csv` 及 `.../fft_b10/ga_5AdkG5CK/reports/bugs/bugs.csv`；2026-12-26 脱网复检查看 `results/clean_env_check_20261226/example_b10/ga_NvE3Vrck/reports/statistics.csv`、`results/clean_env_check_20261226/fft_b10/ga_cj26H1K0/reports/statistics.csv`、`results/clean_env_check_20261226/fixed_rounds_pilot/runs/baseline_20261225/ga_259Ricc5/reports/statistics.csv` 与 `results/clean_env_check_20261226/fixed_rounds_pilot/audit_baseline_20261225.json`。
- 完整命令、输出和路径说明见 `notes/command-log.md`；相关机制说明见 `notes/fuzzer-mechanics.md`。

#### 10.2.6 干净环境复现检查

2026-12-24 在全新容器和全新输出目录中运行官方示例和 FFT 子集冒烟（不覆盖主实验结果）：

```bash
mkdir -p results/clean_env_check_20261224/example_b10
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-clean-example-b10 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/clean_env_check_20261224/example_b10',target=/target,type=bind \
  arraydiff-numpy-222-1264 -b 10 -i 5 -m 10 -r /target \
  > results/clean_env_check_20261224/example_b10_run.log 2>&1

mkdir -p results/clean_env_check_20261224/fft_b10
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-clean-fft-b10 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook',target=/hook,type=bind,readonly \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/clean_env_check_20261224/fft_b10',target=/target,type=bind \
  arraydiff-numpy-222-1264 -b 10 -i 5 -m 10 -r /target \
  > results/clean_env_check_20261224/fft_b10_run.log 2>&1
```

本次运行结果：两次退出码均为 0；`statistics.csv` 中 `test_count=21`、`invalid_test_count=0`；FFT 运行日志含 `[arraydiff-hook] FFT extension enabled (16 handlers)`，生成 11 个 FFT API；`reports/bugs/` 含 2 条与 `np.inf` 输入相关的非有限值模式候选（见 4.4 节，2026-12-27 归因为已知上游实现变更/环境差异，PR #25536，非 bug）。

2026-12-26 交付前脱网复检（`--network none`，全新容器与目录 `results/clean_env_check_20261226/`；固定轮次 pilot 输出到独立目录并复用只读 spec）：

```bash
mkdir -p results/clean_env_check_20261226/example_b10
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-clean-20261226-example-b10 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/clean_env_check_20261226/example_b10',target=/target,type=bind \
  arraydiff-numpy-222-1264 -b 10 -i 5 -m 10 -r /target \
  > results/clean_env_check_20261226/example_b10_run.log 2>&1

mkdir -p results/clean_env_check_20261226/fft_b10
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-clean-20261226-fft-b10 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook',target=/hook,type=bind,readonly \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/clean_env_check_20261226/fft_b10',target=/target,type=bind \
  arraydiff-numpy-222-1264 -b 10 -i 5 -m 10 -r /target \
  > results/clean_env_check_20261226/fft_b10_run.log 2>&1

ARRAYDIFF_FIXED_OUT_DIR=results/clean_env_check_20261226/fixed_rounds_pilot \
ARRAYDIFF_FIXED_MASTER_LOG=results/clean_env_check_20261226/fixed_rounds_pilot/batch.log \
ARRAYDIFF_FIXED_SEEDS=20261225 ARRAYDIFF_FIXED_ARMS=baseline \
ARRAYDIFF_FIXED_MAX_ROUNDS=3 ARRAYDIFF_FIXED_BUDGET=300 \
ARRAYDIFF_FIXED_AUDIT=0 bash scripts/run_requirement_semantics_fixed_rounds.sh

/d/Python312/python.exe scripts/llm_pilot_to_fuzzer.py audit \
  --run-dir results/clean_env_check_20261226/fixed_rounds_pilot/runs/baseline_20261225 \
  --spec results/llm_pilot_to_fuzzer/specs/spec_reference.json \
  --output results/clean_env_check_20261226/fixed_rounds_pilot/audit_baseline_20261225.json \
  > results/clean_env_check_20261226/fixed_rounds_pilot/audit_baseline_20261225.log 2>&1
```

复检结果：三项退出码均为 0；官方示例 `ga_NvE3Vrck`（21 tests，`time=151.57`）、FFT b10 `ga_cj26H1K0`（21 tests，`time=147.5`，8 个 FFT API）和固定轮次 pilot `ga_259Ricc5`（3 轮、32 tests，`time=177.76`）的 `invalid_test_count` 均为 0，两版本 `result.txt` 42/42/64 个全部为 `1`，无 error/traceback，均未生成 `reports/bugs/`；固定轮次 pilot 审计 `unexpected_np_calls` 为空、`candidate_bug_rows=0`。本次 `time` 高于 2026-12-24 检查，因未做性能对照且运行条件/负载未控制，仅作流程可完成性证据，不用于性能比较。

#### 10.2.7 L3+ 增强实验批次

在仓库根目录顺序运行 L3+ 批次脚本（预计约 83 分钟、新增约 264 MB；脚本内部对 FFT 运行设置 `ARRAYDIFF_ENABLE_FFT=1`、`ARRAYDIFF_API_SUBSET=Fft`、`ARRAYDIFF_COMPARE_FIX=1`，对 LinAlg 只设置 `ARRAYDIFF_API_SUBSET=LinAlg` 与 `ARRAYDIFF_COMPARE_FIX=1`）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
bash scripts/run_l3plus_experiments.sh > results/l3plus_batch_stdout.log 2>&1
```

脚本会依次生成 `results/l3plus_b600_fix_r2`–`r5`、`results/l3plus_b1800_fix`、`results/l3plus_linalg_b600_fix`；如只复现 LinAlg 对照，可单独运行：

```bash
mkdir -p results/l3plus_linalg_b600_fix
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-l3plus-linalg-b600 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_API_SUBSET=LinAlg -e ARRAYDIFF_COMPARE_FIX=1 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/l3plus_linalg_b600_fix,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 600 -i 6 -m 16 -r /target \
  > results/l3plus_linalg_b600_fix_run.log 2>&1
```

批次结果与 7 条新增候选的复核记录见 4.5、5.5、6.3 节和 `notes/command-log.md`；候选重跑产物 `results/l3plus_triage_20261224/` 由各最小测试在 2.2.2、1.26.4 与隔离 2.5.5 下分别生成。

#### 10.2.8 默认 216 API 池 b600/b1800 重复对照与 b36000 缩放（2026-12-25/27–28）

```bash
cd "D:/paper reproduction/arraydiff-l3"
for tag in default_api_b600 default_api_b600_repeat2 default_api_b600_repeat3; do
  mkdir -p "results/$tag"
  MSYS_NO_PATHCONV=1 docker run --rm --name "arraydiff-${tag}" \
    -e PYTHONPATH=/hook -e ARRAYDIFF_COMPARE_FIX=1 \
    --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
    --mount "src=D:/paper reproduction/arraydiff-l3/results/$tag,target=/target,type=bind" \
    arraydiff-numpy-222-1264 -b 600 -i 6 -m 16 -r /target \
    > "results/${tag}_run.log" 2>&1
done
```

三次运行结果：退出码均为 0；`statistics.csv` 分别为 `round=15, time=613.0, test_count=271, invalid_test_count=2`（`ga_DIFm0qg0`）、`round=18, time=629.62, test_count=322, invalid_test_count=9`（`ga_FHJ6wJMe`）、`round=15, time=606.97, test_count=271, invalid_test_count=8`（`ga_iT2e3Exi`）；`reports/bugs/bugs.csv` 候选分别为 2 条（`ch_Lr5P6N5Z`、`ch_c0twQOfH`）、3 条（`ch_phzRn051`、`ch_mD3cOGzF`、`ch_B7nOYbS9`）、0 条（无 `reports/bugs/`），详见 4.6、5.6 节与 `triage/20261225-numpy-222-1264-default-delete-diagflat.md`、`triage/20261225-numpy-222-1264-default-trunc-int-out.md`；API 覆盖对照清单由镜像内 `library_data/numpy_functions.csv` 提取至 `results/default_api_b600/official_numpy_functions_216.txt`。

预算缩放运行沿用同一默认池配置，仅替换预算与输出目录（等价命令）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
for spec in "b1800:1800" "b36000:36000"; do
  tag="${spec%%:*}"; budget="${spec##*:}"
  mkdir -p "results/default_api_${tag}"
  MSYS_NO_PATHCONV=1 docker run --rm --name "arraydiff-default-api_${tag}" \
    -e PYTHONPATH=/hook -e ARRAYDIFF_COMPARE_FIX=1 \
    --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
    --mount "src=D:/paper reproduction/arraydiff-l3/results/default_api_${tag},target=/target,type=bind" \
    arraydiff-numpy-222-1264 -b "$budget" -i 6 -m 16 -r /target \
    > "results/default_api_${tag}_run.log" 2>&1
done
```

追加 3 次 b1800 重复沿用同一命令，按顺序逐个运行（等价命令；状态日志另记录 START/END/exit）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
for tag in default_api_b1800_repeat2 default_api_b1800_repeat3 default_api_b1800_repeat4; do
  mkdir -p "results/$tag"
  echo "START $tag $(date --iso-8601=seconds)" >> results/default_api_b1800_repeats_run_status.log
  MSYS_NO_PATHCONV=1 docker run --rm --name "arraydiff-${tag}" \
    -e PYTHONPATH=/hook -e ARRAYDIFF_COMPARE_FIX=1 \
    --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
    --mount "src=D:/paper reproduction/arraydiff-l3/results/$tag,target=/target,type=bind" \
    arraydiff-numpy-222-1264 -b 1800 -i 6 -m 16 -r /target \
    > "results/${tag}_run.log" 2>&1
  code=$?
  echo "END $tag $(date --iso-8601=seconds) exit=$code" >> results/default_api_b1800_repeats_run_status.log
done
```

2026-12-28 22:31–22:48 另按相同配置单次运行 b900（`--rm`，状态日志记录 START/END/exit）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/default_api_b900
echo "START default_api_b900 $(date --iso-8601=seconds)" >> results/default_api_b900_run_status.log
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-default-api_b900 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_COMPARE_FIX=1 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/default_api_b900,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 900 -i 6 -m 16 -r /target \
  > results/default_api_b900_run.log 2>&1
code=$?
echo "END default_api_b900 $(date --iso-8601=seconds) exit=$code" >> results/default_api_b900_run_status.log
```

缩放与重复运行结果：退出码均为 0；b1800 原始 1 次为 `ga_Wi0ZKd1G`（`round=41, time=1809.25, test_count=713, invalid_test_count=54`，16 条 raw candidates，169 MiB / 8,797 文件），repeat2–6 依次为 `ga_yuAT26EZ`（`round=36, time=1848.18, test_count=628, invalid_test_count=56`，5 条 raw candidates，133.1 MiB / 7,690 文件）、`ga_9p2KQA3v`（`round=28, time=2168.30, test_count=492, invalid_test_count=36`，4 条 raw candidates，81.7 MiB / 6,011 文件）、`ga_zz2MSh11`（`round=37, time=1848.03, test_count=645, invalid_test_count=54`，7 条 raw candidates，111.6 MiB / 7,907 文件）、`ga_cJNpzrbr`（`round=39, time=1851.43, test_count=679, invalid_test_count=55`，12 条 raw candidates，149.8 MiB / 8,347 文件；统计 679/磁盘 678 对结果）、`ga_5z7ShD1a`（`round=33, time=1840.71, test_count=577, invalid_test_count=46`，7 条 raw candidates，118.1 MiB / 7,075 文件；repeat2–4 于 2026-12-28T19:00:10–20:38:04 +08:00、repeat5–6 于 2026-12-28T21:17:59–22:19:41 +08:00 顺序完成）；b900 单次为 `ga_Qif3lo6w`（`round=14, time=958.7, test_count=254, invalid_test_count=5`，0 条 raw candidates，40.0 MiB / 3,059 文件；状态日志 `results/default_api_b900_run_status.log` 记 START 2026-12-28T22:31:52+08:00、END 2026-12-28T22:48:00+08:00、exit=0）；b36000 为 `ga_D20FRsiD`（`round=599, time=36031.78, test_count=10199, invalid_test_count=1871`，85 条 raw candidates，4,460.2 MiB / 126,857 文件；容器 `e49db7a7aa64`，2026-12-28 08:42:43–18:43:17 +08:00）。详见 4.6、5.6.1 节与 `triage/20261228-numpy-222-1264-default-solve-broadcast.md`、`triage/20261228-numpy-222-1264-default-ldexp-promotion.md`；10 小时容器运行结束后已按用户指示清理（结果与日志保留），repeat2–6 使用 `--rm`，批次后 `docker ps -a` 为空。

#### 10.2.9 机制消融实验（2026-12-25，脱网）

```bash
cd "D:/paper reproduction/arraydiff-l3"
bash scripts/run_ablation_experiments.sh
# 已完成的首轮之外再补 2 次重复（每组共 3 次）：
bash scripts/run_ablation_experiments.sh \
  random_repeat2 random_repeat3 \
  no_semantic_repeat2 no_semantic_repeat3 \
  no_custom_fitness_repeat2 no_custom_fitness_repeat3
# 固定种子 5 种子 ×3 组（输出目录加 _seed<seed> 后缀）：
for seed in 20261225 20261226 20261227 20261228 20261229; do
  ARRAYDIFF_SEED="$seed" bash scripts/run_ablation_experiments.sh random no_semantic no_custom_fitness
done
```

脚本默认顺序运行 `random`、`no_semantic`、`no_custom_fitness` 三组（传入 tag 可只跑指定组，`_repeatN` 后缀自动映射到 `results/ablation_<base>_b600_repeatN`；设置 `ARRAYDIFF_SEED=<seed>` 时同时传入 `PYTHONHASHSEED=0` 并在目录名加 `_seed<seed>` 后缀），每组 600 秒、`--network none`，批次时间线追加到 `results/ablation_batch.log`。9 次无种子结果：`RANDOM` `ga_KydMYn26`（18 轮、630.06s、322 tests、0 invalid、4 候选）、`ga_b0rO7Tt6`（14、631.38、254、0、2）、`ga_Bo2TfmW7`（18、632.91、322、0、9）；`no_semantic` `ga_Sv3Wyy03`（14、615.04、254、38 invalid、0 候选）、`ga_5iQ7LJYE`（18、605.83、322、45、1）、`ga_5xOVSA8q`（18、625.34、322、47、1）；`no_custom_fitness` `ga_0S5z1h8s`（7、638.99、135、0、0）、`ga_cR56BZ44`（16、628.47、288、0、4）、`ga_3b9RR8AA`（15、621.96、271、0、0）。固定种子 15 次结果（seed `20261225` 导入 3 次，seed `20261226`–`20261229` 为 12 次补跑，seed26–29 批次 15:11:16–17:16:16）：15 次均退出码 0、覆盖 16/16 API、日志各含一次 `random seed set: <seed>`，合计 9316.38s、4218 tests、204 invalid、34 条候选（`RANDOM` 20、`no_semantic` 3、`no_custom_fitness` 11）；逐次轮次/耗时/测试/invalid/候选见 5.7 节表 11b。候选复核产物：无种子首轮 `RANDOM` 4 条位于 `results/ablation_random_triage_20261225/`，重复 6 次新增 17 条位于 `results/ablation_triage_20261225/`；固定种子 seed25 5 条位于 `results/ablation_seed_triage_20261225/`，seed26–29 新增 29 条位于 `results/ablation_seed_triage_20261226_20261229/`（含 `review_summary.json`）；全部归入已知上游实现变更/环境差异 triage 记录（合计 65 条，PR #25536，非 bug）。汇总见 4.7、5.7 节。

#### 10.2.10 LLM 需求迁移最小试点（2026-12-25）

```bash
cd "D:/paper reproduction/arraydiff-l3"
# 仅校验依赖/输入目录并估算 token 与费用上界，不发起 API 请求：
/d/Python312/python.exe scripts/llm_pilot_migrate.py --dry-run
# 正式 5 家 × 16 API（用户已明确批准 80 次调用与费用预估；API key 仅从用户环境变量读取）：
/d/Python312/python.exe scripts/llm_pilot_migrate.py --workers 4 > results/llm_pilot_20261225/run.log 2>&1
# 初次 4 并发批次中 Moonshot 12 个 API 返回 HTTP 429，保留 raw_initial_429/ 后单并发补跑：
/d/Python312/python.exe scripts/llm_pilot_migrate.py --providers moonshot --only-missing --workers 1 > results/llm_pilot_20261225/run_moonshot_retry.log 2>&1
# 若 diff 仍 429，再次仅补缺失项：
/d/Python312/python.exe scripts/llm_pilot_migrate.py --providers moonshot --only-missing --workers 1 > results/llm_pilot_20261225/run_moonshot_diff_retry.log 2>&1
# 从已落盘的 raw/*.json 重建 summary（不重新调用 API）：
/d/Python312/python.exe scripts/llm_pilot_migrate.py --summarize-only > results/llm_pilot_20261225/summarize.log 2>&1
```

脚本默认读取 `results/llm_pilot_ref/library_data`（从镜像 `/run/library_data` 复制，gitignored），输出到 `results/llm_pilot_20261225/`。冻结协议见 `notes/llm-pilot-protocol.md`；试点的 5 个环境变量仅需在用户级环境中设置（变量名见 `scripts/llm_pilot_migrate.py` 的 `PROVIDERS`），不要把明文 key 写入仓库或命令日志。最终结果：80/80 HTTP 200、schema/映射 72/80（schema 合法中 72/72）、成功响应 token 424,752，详见 5.8 节。

2026-12-26 经用户批准，仅对 8 条截断在独立目录补跑 `max_tokens=8192`（原冻结目录保持不变；8 次调用，无其他 LLM API 调用）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
# 先 dry-run 核对选对数量、token 上界并写 protocol.json：
/d/Python312/python.exe scripts/llm_pilot_migrate.py \
  --output-dir results/llm_pilot_rerun_8_8192_20261226 \
  --dry-run --max-tokens 8192 --timeout 600 --workers 1 \
  --pairs deepseek:diag zhipu:diag zhipu:zeros ark:zeros \
    moonshot:eye moonshot:max moonshot:mean moonshot:ones
# 批准后单并发分批执行（日志按 provider/pair 分别保存；示例为 deepseek:diag）：
/d/Python312/python.exe scripts/llm_pilot_migrate.py \
  --output-dir results/llm_pilot_rerun_8_8192_20261226 \
  --max-tokens 8192 --timeout 600 --workers 1 \
  --pairs deepseek:diag \
  > results/llm_pilot_rerun_8_8192_20261226/run_deepseek.log 2>&1
# 从已落盘 raw/*.json 重建 summary（不调用 API）：
/d/Python312/python.exe scripts/llm_pilot_migrate.py \
  --output-dir results/llm_pilot_rerun_8_8192_20261226 --summarize-only \
  > results/llm_pilot_rerun_8_8192_20261226/summarize.log 2>&1
```

`--pairs` 可用重复参数或单次多值按 provider 串行/分组调用；完整 8 条实际命令与结果见 `notes/command-log.md` 与 5.8.4 节。

#### 10.2.11 LLM 试点 handler 子集接回验证（2026-12-25，脱网）

```bash
cd "D:/paper reproduction/arraydiff-l3"
# 语法检查并由冻结 raw 记录生成两个 spec（不调用 LLM API）
/d/Python312/python.exe -m py_compile scripts/llm_pilot_to_fuzzer.py scripts/arraydiff_subset_hook/sitecustomize.py
/d/Python312/python.exe scripts/llm_pilot_to_fuzzer.py build

# 两轮 120 秒离线 fuzzer（参考 spec / LLM 共识 spec；仅筛选 handler）
mkdir -p results/llm_pilot_to_fuzzer/run_reference results/llm_pilot_to_fuzzer/run_llm_consensus
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-llm-spec-reference \
  -e PYTHONPATH=/hook -e ARRAYDIFF_LLM_SPEC_PATH=/spec/spec_reference.json \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_SEED=20261225 -e PYTHONHASHSEED=0 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/specs,target=/spec,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/run_reference,target=/target,type=bind' \
  arraydiff-numpy-222-1264:latest -b 120 -i 5 -m 8 -r /target \
  > results/llm_pilot_to_fuzzer/run_reference.log 2>&1

MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-llm-spec-consensus \
  -e PYTHONPATH=/hook -e ARRAYDIFF_LLM_SPEC_PATH=/spec/spec_llm_consensus.json \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_SEED=20261225 -e PYTHONHASHSEED=0 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/specs,target=/spec,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/run_llm_consensus,target=/target,type=bind' \
  arraydiff-numpy-222-1264:latest -b 120 -i 5 -m 8 -r /target \
  > results/llm_pilot_to_fuzzer/run_llm_consensus.log 2>&1

# AST 审计与两轮对比汇总
/d/Python312/python.exe scripts/llm_pilot_to_fuzzer.py audit \
  --run-dir results/llm_pilot_to_fuzzer/run_reference \
  --spec results/llm_pilot_to_fuzzer/specs/spec_reference.json \
  --output results/llm_pilot_to_fuzzer/audit_reference.json
/d/Python312/python.exe scripts/llm_pilot_to_fuzzer.py audit \
  --run-dir results/llm_pilot_to_fuzzer/run_llm_consensus \
  --spec results/llm_pilot_to_fuzzer/specs/spec_llm_consensus.json \
  --output results/llm_pilot_to_fuzzer/audit_llm_consensus.json
/d/Python312/python.exe scripts/llm_pilot_to_fuzzer.py summarize \
  --reference-audit results/llm_pilot_to_fuzzer/audit_reference.json \
  --consensus-audit results/llm_pilot_to_fuzzer/audit_llm_consensus.json
```

两次运行均退出码 0（time 136.33/136.82 s、3 轮、32 tests、0 invalid、0 候选、14/16 API、111 次目标 API 调用、0 意外 NumPy 调用）；`ARRAYDIFF_LLM_SPEC_PATH` 未设置时 hook 行为不变。官方 fuzzer 运行时不读取 requirement，本次只验证接线与 API/参数语法合规性，不产生 bug 结论，也不计入 37 次主统计；详见 5.8.1 节与 `notes/llm-pilot-fuzzer-validation.md`。

#### 10.2.12 需求语义进入生成器小实验（2026-12-25，脱网）

```bash
cd "D:/paper reproduction/arraydiff-l3"
/d/Python312/python.exe -m py_compile scripts/arraydiff_subset_hook/sitecustomize.py \
  scripts/arraydiff_subset_hook/requirement_semantics.py scripts/requirement_semantics_probe.py \
  scripts/analyze_requirement_semantics.py
mkdir -p results/requirement_semantics/probes results/requirement_semantics/runs results/requirement_semantics/audits

# 确定性探针（完整 3 条命令见 notes/requirement-semantics-experiment.md；baseline 不设
# ARRAYDIFF_REQUIREMENT_SEMANTICS，reference/consensus 设为 1 并分别使用两个 spec）；
# 两条 aware 探针示例：
for pair in "reference spec_reference.json" "consensus spec_llm_consensus.json"; do
  set -- $pair; arm=$1; spec=$2
  MSYS_NO_PATHCONV=1 docker run --rm --network none --name "arraydiff-req-probe-$arm" --entrypoint python3 \
    -e PYTHONPATH=/hook -e ARRAYDIFF_LLM_SPEC_PATH="/spec/$spec" \
    -e ARRAYDIFF_REQUIREMENT_SEMANTICS=1 -e PYTHONHASHSEED=0 \
    --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
    --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/probe_scripts,type=bind,readonly' \
    --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/specs,target=/spec,type=bind,readonly' \
    --mount 'src=D:/paper reproduction/arraydiff-l3/results/requirement_semantics/probes,target=/target,type=bind' \
    arraydiff-numpy-222-1264:latest -u /probe_scripts/requirement_semantics_probe.py \
    --output "/target/probe_${arm}_aware.json" --samples 200 --seed 20261225
done

# 3 arm × 2 seed 的 120 秒离线 fuzzer（串行，--network none）
for seed in 20261225 20261226; do
  for arm in baseline reference_aware consensus_aware; do
    case "$arm" in
      baseline) spec=spec_reference.json; sem=0 ;;
      reference_aware) spec=spec_reference.json; sem=1 ;;
      consensus_aware) spec=spec_llm_consensus.json; sem=1 ;;
    esac
    out="results/requirement_semantics/runs/${arm}_${seed}"
    mkdir -p "$out"
    MSYS_NO_PATHCONV=1 docker run --rm --network none --name "arraydiff-req-${arm}-${seed}" \
      -e PYTHONPATH=/hook -e ARRAYDIFF_LLM_SPEC_PATH="/spec/$spec" \
      -e ARRAYDIFF_REQUIREMENT_SEMANTICS="$sem" \
      -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_SEED="$seed" -e PYTHONHASHSEED=0 \
      --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
      --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/specs,target=/spec,type=bind,readonly' \
      --mount "src=D:/paper reproduction/arraydiff-l3/results/requirement_semantics/runs/${arm}_${seed},target=/target,type=bind" \
      arraydiff-numpy-222-1264:latest -b 120 -i 5 -m 8 -r /target \
      > "results/requirement_semantics/runs/${arm}_${seed}.log" 2>&1
  done
done

# 逐运行 AST 审计与 6 份结果聚合
for seed in 20261225 20261226; do
  for arm in baseline reference_aware consensus_aware; do
    case "$arm" in
      baseline|reference_aware) spec=spec_reference.json ;;
      consensus_aware) spec=spec_llm_consensus.json ;;
    esac
    /d/Python312/python.exe scripts/llm_pilot_to_fuzzer.py audit \
      --run-dir "results/requirement_semantics/runs/${arm}_${seed}" \
      --spec "results/llm_pilot_to_fuzzer/specs/$spec" \
      --output "results/requirement_semantics/audits/${arm}_${seed}.json" \
      > "results/requirement_semantics/audits/${arm}_${seed}.log" 2>&1
  done
done
/d/Python312/python.exe scripts/analyze_requirement_semantics.py \
  --audits-dir results/requirement_semantics/audits \
  --output-dir results/requirement_semantics \
  > results/requirement_semantics/summarize.log 2>&1
```

6 次 fuzzer 均退出码 0（232 tests、0 invalid、0 候选、6 次均无意外 NumPy 调用）；探针与审计结果见 5.8.2 节与 `notes/requirement-semantics-experiment.md`。`ARRAYDIFF_REQUIREMENT_SEMANTICS` 未设置/为 0 时行为不变；本次不调用 LLM API、不计入 37 次主统计、不产生 bug 结论。

#### 10.2.13 需求语义固定轮次 ×10 种子对照（2026-12-25/26，脱网）

```bash
cd "D:/paper reproduction/arraydiff-l3"
/d/Python312/python.exe -m py_compile scripts/arraydiff_subset_hook/sitecustomize.py \
  scripts/arraydiff_subset_hook/requirement_semantics.py scripts/requirement_semantics_probe.py \
  scripts/analyze_requirement_semantics.py scripts/llm_pilot_to_fuzzer.py
bash -n scripts/run_requirement_semantics_fixed_rounds.sh

# Pilot：3 轮，300s 安全上限，不审计
ARRAYDIFF_FIXED_OUT_DIR=results/requirement_semantics/fixed_rounds_pilot \
ARRAYDIFF_FIXED_MASTER_LOG=results/requirement_semantics/fixed_rounds_pilot/batch.log \
ARRAYDIFF_FIXED_SEEDS=20261225 ARRAYDIFF_FIXED_ARMS=baseline \
ARRAYDIFF_FIXED_MAX_ROUNDS=3 ARRAYDIFF_FIXED_BUDGET=300 \
ARRAYDIFF_FIXED_AUDIT=0 bash scripts/run_requirement_semantics_fixed_rounds.sh

# 首批 Full matrix：3 arm ×5 seed ×6 轮，-b 600 安全上限，脚本内逐运行审计与聚合
bash scripts/run_requirement_semantics_fixed_rounds.sh

# 首次审计发现官方 Empty 的 np.empty 被误列；将其加入 ALLOWED_NP_CALLS 后只重跑审计与聚合
for seed in 20261225 20261226 20261227 20261228 20261229; do
  for arm in baseline reference_aware consensus_aware; do
    if [ "$arm" = "consensus_aware" ]; then spec=spec_llm_consensus.json; else spec=spec_reference.json; fi
    /d/Python312/python.exe scripts/llm_pilot_to_fuzzer.py audit \
      --run-dir "results/requirement_semantics/fixed_rounds/runs/${arm}_${seed}" \
      --spec "results/llm_pilot_to_fuzzer/specs/$spec" \
      --output "results/requirement_semantics/fixed_rounds/audits/${arm}_${seed}.json" \
      > "results/requirement_semantics/fixed_rounds/audits/${arm}_${seed}.log" 2>&1
  done
done
/d/Python312/python.exe scripts/analyze_requirement_semantics.py \
  --audits-dir results/requirement_semantics/fixed_rounds/audits \
  --output-dir results/requirement_semantics/fixed_rounds

# 备份 5 种子汇总后追加 5 个种子；脚本只跑指定新种子并聚合全部 30 份审计
cp results/requirement_semantics/fixed_rounds/summary.json results/requirement_semantics/fixed_rounds/summary_5seeds.json
cp results/requirement_semantics/fixed_rounds/summary.md results/requirement_semantics/fixed_rounds/summary_5seeds.md
ARRAYDIFF_FIXED_SEEDS="20261230 20261231 20270101 20270102 20270103" \
  bash scripts/run_requirement_semantics_fixed_rounds.sh
```

Pilot 结果：`round=3, time=87.8, test_count=32, invalid_test_count=0`（`-b 300`，日志 `fixed round limit enabled: 3`，无 early-stop warning）。首批 Full matrix：15 次均退出码 0、完成 6 轮/56 tests，`statistics.csv` time 合计 2556.30 秒（批次墙钟约 2595 秒）。追加批次首次启动因 Docker Desktop 未运行而 15 次在 0–1 秒内失败（无结果产生）；启动引擎后重跑 15/15 成功（`2026-12-26T10:04:04+08:00`–`10:41:24+08:00`，`failed=0`，追加 time 合计 2206.66 秒，墙钟约 2240 秒）。合并后 30 次均完成 6 轮/56 tests，`statistics.csv` time 合计 4762.96 秒，1680 tests、12 个两侧同错 `Singular matrix` invalid、0 候选、30 份审计均 0 意外 NumPy 调用；arm 汇总见 5.8.3 节表 13e–13g。`ARRAYDIFF_MAX_ROUNDS` 未设置时 hook 行为不变；本次不调用 LLM API，不计入 37 次主统计，不产生 bug 结论。完整命令与输出记录见 `notes/command-log.md`。

### 10.3 结果文件索引

| 文件 | 说明 |
|---|---|
| `results/fft_out_contract/numpy_222.json` | NumPy 2.2.2 的 178 用例探测结果 |
| `results/fft_out_contract/numpy_255.json` | NumPy 2.5.5 的 178 用例探测结果 |
| `results/fft_out_contract/numpy_260rc1.json` | NumPy 2.6.0rc1 的 178 用例探测结果 |
| `results/triage_t11_linalg_degenerate_probe/` | T11 6 条线性代数候选在 Docker NumPy 2.2.2/1.26.4 与宿主 2.5.1/2.6.0 下的探针输出（6.5 节；gitignored） |
| `results/triage_t11_eig_order_probe/` | T11 增补 2 条 `eig` 顺序/近零舍入候选在 Docker NumPy 2.2.2/1.26.4 与宿主 2.5.1/2.6.0 下的探针输出（6.6 节；gitignored） |
| `results/main_fft_subset_b100_run.log` | b100 主实验日志 |
| `results/main_fft_subset_b600_run.log` | b600 第 1 次日志 |
| `results/main_fft_subset_b600_repeat2_run.log` | b600 第 2 次日志 |
| `results/main_fft_subset_b600_repeat3_run.log` | b600 第 3 次日志 |
| `results/clean_env_check_20261224/example_b10_run.log` | 干净环境官方示例日志（4.4 节） |
| `results/clean_env_check_20261224/fft_b10_run.log` | 干净环境 FFT 子集冒烟日志（4.4 节） |
| `results/clean_env_check_20261226/example_b10_run.log` | 2026-12-26 脱网干净环境复检官方示例日志（4.4 节） |
| `results/clean_env_check_20261226/fft_b10_run.log` | 2026-12-26 脱网干净环境复检 FFT b10 日志（4.4 节） |
| `results/clean_env_check_20261226/fixed_rounds_pilot/` | 2026-12-26 脱网固定轮次 3 轮 pilot 输出、日志与审计（4.4、10.2.6 节） |
| `results/l3plus_batch.log` | L3+ 批次时间线与各运行状态（4.5 节） |
| `results/l3plus_b600_fix_r2_run.log`–`r5_run.log` | L3+ 4 次 b600 FFT 日志 |
| `results/l3plus_b1800_fix_run.log` | L3+ b1800 FFT 日志 |
| `results/l3plus_linalg_b600_fix_run.log` | L3+ LinAlg b600 对照日志 |
| `results/l3plus_linalg_b10_pilot_run.log` | LinAlg b10 预检日志 |
| `results/l3plus_triage_20261224/` | L3+ 7 条候选在 2.2.2/1.26.4/2.5.5 下的最小测试复核产物 |
| `results/default_api_b600_run.log` | 默认 216 API 池 b600 第 1 次日志（5.6 节） |
| `results/default_api_b600_repeat2_run.log` | 默认 216 API 池 b600 repeat2 日志（5.6 节） |
| `results/default_api_b600_repeat3_run.log` | 默认 216 API 池 b600 repeat3 日志（5.6 节） |
| `results/default_api_b600/official_numpy_functions_216.txt` | 从镜像提取的官方 216 行 API 清单（去重 214 个名称） |
| `results/default_api_b1800_run.log` | 默认 216 API 池 b1800 原始缩放运行日志（5.6.1 节） |
| `results/default_api_b1800/ga_Wi0ZKd1G/` | 默认池 b1800 原始运行的 `reports/statistics.csv`、`reports/bugs/bugs.csv`（16 条 raw candidates）及最小测试目录（gitignored） |
| `results/default_api_b1800_repeat2_run.log` | 默认 216 API 池 b1800 repeat2 日志（5.6.1 节） |
| `results/default_api_b1800_repeat2/ga_yuAT26EZ/` | 默认池 b1800 repeat2 的 `reports/statistics.csv`、`reports/bugs/bugs.csv`（5 条 raw candidates）及最小测试目录（gitignored） |
| `results/default_api_b1800_repeat3_run.log` | 默认 216 API 池 b1800 repeat3 日志（5.6.1 节） |
| `results/default_api_b1800_repeat3/ga_9p2KQA3v/` | 默认池 b1800 repeat3 的 `reports/statistics.csv`、`reports/bugs/bugs.csv`（4 条 raw candidates）及最小测试目录（gitignored） |
| `results/default_api_b1800_repeat4_run.log` | 默认 216 API 池 b1800 repeat4 日志（5.6.1 节） |
| `results/default_api_b1800_repeat4/ga_zz2MSh11/` | 默认池 b1800 repeat4 的 `reports/statistics.csv`、`reports/bugs/bugs.csv`（7 条 raw candidates）及最小测试目录（gitignored） |
| `results/default_api_b1800_repeats_run_status.log` | 默认池 b1800 追加 5 次重复的顺序执行 START/END/exit 状态（5.6.1 节） |
| `results/default_api_b900_run.log` | 默认 216 API 池 b900 单次运行日志（5.6.1 节） |
| `results/default_api_b900_run_status.log` | 默认池 b900 单次 START/END/exit 状态（5.6.1 节） |
| `results/default_api_b900/ga_Qif3lo6w/` | 默认池 b900 单次的 `reports/statistics.csv`（0 候选，无 `reports/bugs/`；gitignored） |
| `results/default_api_b36000_run.log` | 默认 216 API 池 b36000（10 小时）单次运行日志（5.6.1 节） |
| `results/default_api_b36000/ga_D20FRsiD/` | 默认池 10 小时的 `reports/statistics.csv`、`reports/bugs/bugs.csv`（85 条 raw candidates）及 85 个最小测试目录（gitignored） |
| `results/ablation_batch.log` | 离线机制消融（无种子 9 次与固定种子 15 次）批次时间线与各运行状态（4.7 节） |
| `results/ablation_*_b600_run.log` | 离线机制消融首轮 3 组日志（5.7 节） |
| `results/ablation_*_b600_repeat2_run.log`、`_repeat3_run.log` | 离线机制消融 6 次重复日志（5.7 节） |
| `results/ablation_random_triage_20261225/` | 首轮 `RANDOM` 4 条候选在 2.2.2/1.26.4/2.5.5 下的最小测试复核产物 |
| `results/ablation_triage_20261225/` | 重复 6 次新增 17 条候选在隔离 NumPy 2.5.5 下的最小测试复核产物 |
| `results/ablation_*_b600_seed<seed>_run.log` | 固定种子 5 种子 ×3 组共 15 次日志（5.7 节） |
| `results/ablation_seed_triage_20261225/` | 固定种子 seed25 5 条候选在隔离 NumPy 2.5.5 下的最小测试复核产物 |
| `results/ablation_seed_triage_20261226_20261229/` | 固定种子 seed26–29 新增 29 条候选的 a/b/c255 复核产物与 `review_summary.json` |
| `results/ablation_no_semantic_b600_failed_ga_VaRmKNkl/` | 首次 `no_semantic` 失败运行的保留目录（见 4.7 节） |
| `results/llm_pilot_ref/api_matcher.py` | 从官方镜像复制的 RQ1 参考脚本（gitignored） |
| `results/llm_pilot_ref/library_data/` | 从官方镜像复制的 `library_data`（gitignored） |
| `results/llm_pilot_20261225/protocol.json` | 冻结协议、哈希与 dry-run 估算（5.8 节） |
| `results/llm_pilot_20261225/raw/` | 80 个最终 `(provider, API)` 原始响应与解析/评分记录（gitignored） |
| `results/llm_pilot_20261225/raw_initial_429/` | 初次 4 并发批次 Moonshot 12 个 HTTP 429 失败记录（保留审计，不覆盖） |
| `results/llm_pilot_20261225/summary.json`、`summary.csv`、`runs.jsonl` | 5 家模型汇总指标与逐条结果（5.8 节表 13） |
| `results/llm_pilot_20261225/description_review.txt` | 66 条 TP 需求描述人工抽查表 |
| `results/llm_pilot_20261225/analysis_extras.json` | FP 分类、`mean.all` 参考敏感度、截断记录、执行审计与人工 review 摘要 |
| `results/llm_pilot_20261225/run*.log`、`summarize.log` | 初次批量、Moonshot 单并发恢复与汇总日志（不含 API key） |
| `results/llm_pilot_rerun_8_8192_20261226/protocol.json`、`raw/`、`summary.json`、`summary.csv`、`runs.jsonl` | 2026-12-26 8 条截断补跑（`max_tokens=8192`，新采样，不替换主口径；5.8.4 节） |
| `results/llm_pilot_rerun_8_8192_20261226/run*.log`、`summarize.log` | 8 条补跑逐对日志与汇总日志（不含 API key） |
| `scripts/octave_calib.Dockerfile`、`scripts/octave_matcher_stub.py`、`scripts/openai_usage_proxy.py`、`scripts/run_official_matcher_5models.sh` | Octave 7.3.0 本地校准镜像定义、官方 `api_matcher.py` 离线 stub、仅回环用量转发代理（请求上限/`--min-interval` 节流/错误体脱敏，不记录 key/Authorization）与 5 模型 ×16 API 批量脚本 |
| `scripts/analyze_official_matcher_fields.py` | 5 模型 ×16 API 官方 matcher 输出字段级离线分析（对比官方参考 YAML，生成 JSON/CSV/Markdown，无网络调用） |
| `scripts/analyze_targeted_matcher_resampling.py` | 定向重采样单批 2 模型 ×4 API 字段级离线分析（与官方参考和既有基线对比，执行 H1/H2 预注册判定，无网络调用） |
| `scripts/aggregate_targeted_matcher_n4.py` | 合并基线 + 三次定向重采样为 n=4 的逐组合稳定性、类别频次与省略号归一化敏感性离线汇总（无网络调用） |
| `notes/matcher-targeted-experiment-design.md` | 官方 matcher 字段级差异定向重采样实验设计与执行结果：2 模型 ×4 API、预算门槛、run1 与追加两次重复至 n=4 的执行/验证汇总及 H2 倾向（已执行） |
| `results/official_matcher_calib_20261226/` | 2026-12-26 官方 `api_matcher.py` 单 API 离线 stub dry-run 产物（`sin`，3 次本地请求、0 外部 LLM 调用；gitignored） |
| `results/official_matcher_calib_20261226/real_sin/` | 2026-12-26 `deepseek-flash` × `sin` 真实单 API 标定产物（3 次外部请求、4,719 tokens、输出与官方参考一致；gitignored，不含 API key） |
| `results/official_matcher_calib_20261226/real_16api/` | 2026-12-26 `deepseek-flash` ×16 API 单模型批量标定产物（86 次外部请求、182,706 tokens、0 重试；16/16 映射一致、6/16 YAML 完全一致；gitignored，不含 API key） |
| `results/official_matcher_calib_20261226/real_5models_20261226/` | 2026-12-26 首轮 5 模型 ×16 API 批量：DeepSeek 完整、DashScope 部分、其余 3 家 HTTP 502 失败记录（保留不覆盖；gitignored） |
| `results/official_matcher_calib_20261226/real_5models_retry_20261226/` | 2026-12-26 重试 4 家：DashScope/Zhipu/Ark 完整（16/16 YAML），Moonshot RPM 429 失败；含 `preflight.json`（4 家预检共 579 tokens）；gitignored |
| `results/official_matcher_calib_20261226/real_5models_rerun_moonshot_20261226/` | 2026-12-26 Moonshot 21 秒节流重跑：11/16 YAML、61 次 200/163,750 tokens，作为合并第一阶段保留；含脱敏日志（gitignored） |
| `results/official_matcher_calib_20261226/real_5models_moonshot_fill_20261226/` | 2026-12-26 Moonshot 充值后补齐 `eye/inv/max/sin/trace` 5 个 API：19 次 HTTP 200 + 1 次 502 重试、42,682 tokens、5/5 YAML、映射 5/5 一致、4/5 YAML 完全一致；含 `combined_output/`（两阶段合并 16/16 YAML）与 `combined_manifest.json`（gitignored，不含 API key） |
| `results/official_matcher_calib_20261226/field_level_analysis_20261227/` | 2026-12-27 字段级离线分析产物：`field_level_summary.json`、`field_level_records.json`、`field_level_per_model.csv`、`field_level_per_api.csv`、`field_level_report.md`（gitignored） |
| `results/official_matcher_calib_20261226/targeted_4api_20261227/` | 2026-12-27 经批准的定向重采样首轮（run1）产物：`deepseek/`、`dashscope/`、`batch.log`（50 次请求、159,878 tokens、8/8 YAML、0 拦截；gitignored，不含 API key）；`field_level_analysis/` 含 `targeted_field_summary.json`、`targeted_field_records.json`、`targeted_field_per_combo.csv`、`targeted_field_report.md` |
| `results/official_matcher_calib_20261226/targeted_4api_20261227_rep2/` | 2026-12-27 经批准追加的第二次定向重采样（rep2）产物：`deepseek/`、`dashscope/`、`batch.log`（49 次请求、145,393 tokens、8/8 YAML、0 拦截；gitignored，不含 API key）；含 `field_level_analysis/` 四个字段级分析文件 |
| `results/official_matcher_calib_20261226/targeted_4api_20261227_rep3/` | 2026-12-27 经批准追加的第三次定向重采样（rep3）产物：`deepseek/`、`dashscope/`、`batch.log`（50 次请求、157,071 tokens、8/8 YAML、0 拦截；gitignored，不含 API key）；含 `field_level_analysis/` 四个字段级分析文件 |
| `results/official_matcher_calib_20261226/targeted_4api_n4_analysis_20261227/` | 2026-12-27 基线 + 三次定向重采样 n=4 离线汇总（无网络调用）：`targeted_n4_summary.json`、`targeted_n4_per_combo.csv`、`targeted_n4_sample_categories.csv`、`targeted_n4_per_category.csv`、`targeted_n4_report.md`（gitignored） |
| `results/llm_pilot_to_fuzzer/specs/` | 参考 spec、LLM 共识 spec 与构建审计（5.8.1 节） |
| `results/llm_pilot_to_fuzzer/run_reference/`、`run_llm_consensus/` | 两次 120 秒脱网 fuzzer 输出（各 `ga_259Ricc5`、32 个测试） |
| `results/llm_pilot_to_fuzzer/run_reference.log`、`run_llm_consensus.log` | 两次接回运行日志（含 seed/spec/compare fix 提示） |
| `results/llm_pilot_to_fuzzer/audit_reference.json`、`audit_llm_consensus.json`、`comparison.json` | AST 审计与两轮对比汇总 |
| `results/llm_pilot_to_fuzzer/audit_*.log`、`summarize.log` | 审计与汇总日志 |
| `results/requirement_semantics/probes/` | 3 份确定性 handler 采样探针 JSON 与日志（5.8.2 节） |
| `results/requirement_semantics/runs/` | 3 arm ×2 seed 共 6 次 120 秒脱网 fuzzer 输出与日志（5.8.2 节） |
| `results/requirement_semantics/audits/` | 6 份 AST 审计 JSON 与日志（5.8.2 节） |
| `results/requirement_semantics/summary.json`、`summary.md`、`summarize.log` | 旧 6 次需求语义实验聚合结果（5.8.2 节） |
| `results/requirement_semantics/fixed_rounds_pilot/` | 固定轮次 pilot 输出与 `batch.log`（5.8.3 节；`audits/` 为空） |
| `results/requirement_semantics/fixed_rounds/runs/` | 3 arm ×10 seed 共 30 次固定轮次 fuzzer 输出与运行日志（5.8.3 节） |
| `results/requirement_semantics/fixed_rounds/audits/` | 30 份 AST 审计 JSON 与日志（首批 15 份为 `np.empty` allowlist 修正后重审，追加 15 份直接使用修复后审计） |
| `results/requirement_semantics/fixed_rounds/summary.json`、`summary.md`、`summarize.log` | 30 次固定轮次实验聚合结果（含 arm 均值/样本标准差） |
| `results/requirement_semantics/fixed_rounds/summary_5seeds.json`、`summary_5seeds.md` | 首批 5 种子 15 次实验汇总备份（追加前保存） |
| `results/requirement_semantics/fixed_rounds/batch.log`、`reaudit.log` | 批次时间线/状态与 allowlist 修正后首批 15 份重审记录 |
| `results/known_diff_positive_control/` | 已知差异正对照：`probes/`、`pilot/`、`pilot_12r/`、`runs/`、`batch.log`、`summary.json`、`summary.md`（5.9 节；gitignored） |

## 附录

### 附录 A：完整 triage 记录清单

记录目录与状态规则见 [triage/README.md](../triage/README.md)，记录模板见 [triage/template.md](../triage/template.md)。共 13 条记录：

| 记录 | 状态 | 分类 | 上游状态与备注 |
|---|---|---|---|
| [20261224-numpy-222-ifft2-irfft2-out-ignored.md](../triage/20261224-numpy-222-ifft2-irfft2-out-ignored.md) | 已确认 | 真实 bug | 上游 [numpy/numpy#30909](https://github.com/numpy/numpy/issues/30909)，由 PR #30910 修复，首次进入 2.5.0rc1，稳定版 2.5.0 起；未重复提交 |
| [20261224-numpy-222-1264-fft-out-parameter.md](../triage/20261224-numpy-222-1264-fft-out-parameter.md) | 已确认 | 设计差异（NumPy 2.0 起有意 API 新增 `out=`，非缺陷） | NumPy 2.0 release notes（`gh-25536` / PR #25536）与 docstring `versionadded:: 2.0.0`；2.2.2、宿主 2.5.1、隔离 2.6.0 接受，1.26.4 无该参数；2.5.1/2.6.0 上 12/12 API 正确写入 `out`；未提交 |
| [20261224-numpy-222-1264-fft-freq-device-parameter.md](../triage/20261224-numpy-222-1264-fft-freq-device-parameter.md) | 已确认 | 设计差异（NumPy 2.0 起 Array API 兼容 `device=`，非缺陷） | docstring `.. versionadded:: 2.0.0` / `device="cpu"` only；PR #25233（`gh-25233`）与 Array API PR #506；2.2.2、宿主 2.5.1、隔离 2.6.0 返回相同频率数组，1.26.4 无该参数；未提交 |
| [20261224-numpy-222-1264-fftn-inf-allclose-false-positive.md](../triage/20261224-numpy-222-1264-fftn-inf-allclose-false-positive.md) | 非缺陷 | 无效输入或测试问题 | 官方比较器对复数 `inf + finite*j` 的误报，不是 FFT 功能缺陷；未提交 |
| [20261224-numpy-222-1264-fft-inf-nan-pattern.md](../triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md) | 已确认 | 已知上游实现变更/环境差异（非 bug） | NumPy 2.0 PR #25536 将 C `pocketfft.h` 替换为 C++ `pocketfft_hdronly.h` 并改用 gufunc；1.26.4 旧 C 实现 vs 2.0.0+ C++ 实现，2.2.2/2.2.6/2.5.1/2.5.5/2.6.0rc1 已实跑对比，无针对性上游 issue；含原始 repeat3 1 条、干净环境 2 条、L3+ 7 条、无种子离线消融 21 条与固定种子 5 种子 15 次 34 条，共 65 条同类候选；未提交上游 issue |
| [20261224-numpy-222-255-fft-empty-axes-out.md](../triage/20261224-numpy-222-255-fft-empty-axes-out.md) | 已确认 | 真实 bug（已知上游问题；2.6.0 起弃用警告/`ValueError`） | 关联 #28890、#32973、#33654、#33840；#33654 merge `9c81814d`（`main`）经 #33840 `3af239aa` 回移植进入 `v2.6.0`（tag `58ae5844`，2026-12-28）；2.6.0 实测 6 个 complex/`rfft*` API 发 `DeprecationWarning` 仍返回输入并忽略 `out`，`irfft2`/`irfftn` 改抛 `ValueError`；最终 diff 未实现 copy/`out` 写入；不重复提交 |
| [20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md](../triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md) | 已提交 | API 契约/形状校验问题（待上游确认；本地影响探测未见数值错误/越界写） | 已提交 [numpy/numpy#33824](https://github.com/numpy/numpy/issues/33824)；截至 2026-12-30 复核 open/Backlog，无 labels/assignees/milestone、5 条评论（维护者质疑 AI 生成且缺影响分析，第三方用户同意该批评，2026-12-27T06:51:24Z 本项目已发布回复 comment 8114234529，2026-12-27T13:01:49Z 维护者 ngoldbaum 新增反馈“Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户回复同意该反馈（comment 8125763432，非技术确认），尚无新的技术结论或维护者确认）；关联 PR [#33826](https://github.com/numpy/numpy/pull/33826)（因 AI policy 关闭）与 [#33827](https://github.com/numpy/numpy/pull/33827)（因尚无维护者评论而关闭）均未合并；2026-12-27 本地 24 用例影响探测未观察到数值错误/输入被修改/哨兵残留/内存破坏，不再表述为“疑似真实 bug” |
| [20261225-numpy-222-1264-default-delete-diagflat.md](../triage/20261225-numpy-222-1264-default-delete-diagflat.md) | 已确认 | 真实 bug（已知上游问题，2.x 已修复） | 默认 216 API 池 b600 第 1、2 次重复的 `np.delete`/`np.diagflat` 候选：`np.delete` [numpy/numpy#28824](https://github.com/numpy/numpy/issues/28824)（1.26.4 未初始化内存，2.2.2 已修复，维护者 not planned）；`np.diagflat` [numpy/numpy#16477](https://github.com/numpy/numpy/issues/16477) / [#27783](https://github.com/numpy/numpy/issues/27783)（PR #27807 在 2.x 修复，未回溯 1.26.x）；b1800 6 次合计补充 `np.delete` 24 条、`np.diagflat` 16 条，10 小时运行复核补充 `np.diagflat` 25 条、`np.delete` 16 条同类候选；均未重复提交 |
| [20261225-numpy-222-1264-default-trunc-int-out.md](../triage/20261225-numpy-222-1264-default-trunc-int-out.md) | 已确认 | 设计差异（NumPy 2.1 有意的 API 变更，非 bug） | 默认 216 API 池 b600 repeat2 的 `np.trunc` 整数输入配整数 `out` 差异：1.26.4 报 casting 错误，2.2.2 成功；上游 PR [#26766](https://github.com/numpy/numpy/pull/26766) 进入 2.1.0；b1800 6 次补充 6 条（`np.trunc` 5、`np.ceil` 1；repeat6 新增 `ch_mXkN46MT` 下游 `np.invert` 差异），10 小时运行补充 `np.trunc` 12 条与 `np.ceil` 2 条同类候选；未提交 |
| [20261228-numpy-222-1264-default-solve-broadcast.md](../triage/20261228-numpy-222-1264-default-solve-broadcast.md) | 已确认 | 设计差异（NumPy 2.0 起有意 API/广播变更，非 bug） | 默认 216 API 池 10 小时运行 30 条 `np.linalg.solve` 候选（22 条 `solve1` 单侧错误、4 条 `solve` 维度错误、4 条 shape 差异），b1800 repeat4 补充 2 条 shape 差异（`ch_BeSntXR5`、`ch_M5dNjTj7`）、repeat5 补充 2 条（`ch_CA8Oxk1h`、`ch_jgV1v6VR`：2.2.2 返回 `(1,1)`，1.26.4 报 operand-1 not enough dimensions），b1800 6 次共 4 条；NumPy 2.0 发布说明“Removed ambiguity when broadcasting in np.solve”（`gh-25914` / PR `#25914`），文档 `.. versionchanged:: 2.0` 明确记录；未提交 |
| [20261228-numpy-222-1264-default-ldexp-promotion.md](../triage/20261228-numpy-222-1264-default-ldexp-promotion.md) | 已确认 | 设计差异（NumPy 2.0 NEP 50 类型提升变更，非缺陷） | 默认 216 API 池 b1800 repeat4 的 `np.ldexp` 候选 `ch_fqEwHQuB`：0 维 `int64` + 1 维 `int64` 在 1.26.4 返回 `float16`，2.2.2 与宿主 2.5.1 返回 `float64`，下游 `np.sin` 出现 dtype 差异；与 NumPy 2.0 类型提升规则变更一致，非新 bug；检索到相关 [#29182](https://github.com/numpy/numpy/issues/29182) 但输入形态不同（检索摘要状态，未直接 GitHub API 核实）；未提交 |
| [20261230-numpy-222-1264-t11-svd-eig-degenerate-basis.md](../triage/20261230-numpy-222-1264-t11-svd-eig-degenerate-basis.md) | 非缺陷 | 设计差异/数值算法差异（SVD 退化或重复奇异值下的非唯一基选择、`eig` 特征值顺序差异） | T11 b1800 seed20261227/20261225 共 6 条 `array_data` 候选（3 条 `linalg.svd`、2 条 `linalg.svd` 链路含 `corrcoef`/`divide`、1 条 `linalg.eig`）；NumPy 2.2.2/1.26.4 容器最小复现与 2.5.1/2.6.0 复核显示重建/正交/特征方程残差 ≤ 约 `1e-15`，2.6.0 仍为等价基选择；上游文档与 #12341、#29000 已解释；未提交 |
| [20261230-numpy-222-1264-t11-eig-order.md](../triage/20261230-numpy-222-1264-t11-eig-order.md) | 非缺陷 | 设计差异/数值算法差异（`eig` 特征值无固定顺序、重复零特征值近零舍入） | T11 b1800 补跑 seed20261228/20261229 共 2 条 `array_data` 候选（`ch_6p5qAr37`、`ch_G3zk4gNg`）；NumPy 2.2.2/1.26.4 容器最小复现与 2.5.1/2.6.0 复核显示原始差 0.959/4.583、排序后差 0.0/1.776e-15、残差 ≤ 1.55e-15；上游文档与 #29000 已解释；未提交 |

### 附录 B：运行 ID、日志与原始 `reports/` 路径

所有运行结果位于仓库本地 `results/`，该目录已被 `.gitignore` 忽略、不进入 git。下表列出官方示例、FFT 主实验、L3+ 增强实验、默认 API 池对照、离线机制消融、干净环境复现检查与需求语义固定轮次对照的运行 ID 和关键路径：

| 实验 | 运行 ID | 日志 | 原始 `reports/` 路径 |
|---|---|---|---|
| 官方示例 `-b 10 -i 5 -m 10` | `ga_YT6EIzf4` | [example_numpy_222_1264_run.log](../results/example_numpy_222_1264_run.log) | [statistics.csv](../results/example_numpy_222_1264/ga_YT6EIzf4/reports/statistics.csv) |
| 官方示例 `-b 60 -i 10 -m 20` | `ga_98aVWuOj` | [example_numpy_222_1264_b60_run.log](../results/example_numpy_222_1264_b60_run.log) | [statistics.csv](../results/example_numpy_222_1264_b60/ga_98aVWuOj/reports/statistics.csv) |
| 官方示例 `-b 300 -i 10 -m 20` | `ga_nb08qvb5` | [example_numpy_222_1264_b300_run.log](../results/example_numpy_222_1264_b300_run.log) | [statistics.csv](../results/example_numpy_222_1264_b300/ga_nb08qvb5/reports/statistics.csv) |
| FFT b100 | `ga_EUlA3o5t` | [main_fft_subset_b100_run.log](../results/main_fft_subset_b100_run.log) | [statistics.csv](../results/main_fft_subset_b100/ga_EUlA3o5t/reports/statistics.csv) |
| FFT b600 | `ga_Csvz9Isu` | [main_fft_subset_b600_run.log](../results/main_fft_subset_b600_run.log) | [statistics.csv](../results/main_fft_subset_b600/ga_Csvz9Isu/reports/statistics.csv) |
| FFT b600 repeat2 | `ga_C2a61p9L` | [main_fft_subset_b600_repeat2_run.log](../results/main_fft_subset_b600_repeat2_run.log) | [statistics.csv](../results/main_fft_subset_b600_repeat2/ga_C2a61p9L/reports/statistics.csv)；[bugs.csv](../results/main_fft_subset_b600_repeat2/ga_C2a61p9L/reports/bugs/bugs.csv) 及 `bugs/ch_11VNJCsU`、`bugs/ch_11VNJCsU_minimal` |
| FFT b600 repeat3 | `ga_u7dVPgSK` | [main_fft_subset_b600_repeat3_run.log](../results/main_fft_subset_b600_repeat3_run.log) | [statistics.csv](../results/main_fft_subset_b600_repeat3/ga_u7dVPgSK/reports/statistics.csv)；[bugs.csv](../results/main_fft_subset_b600_repeat3/ga_u7dVPgSK/reports/bugs/bugs.csv) 及 `bugs/ch_kX5u4nQU`、`bugs/ch_kX5u4nQU_minimal` |
| 干净环境官方示例 | `ga_5S5fa6zl` | [example_b10_run.log](../results/clean_env_check_20261224/example_b10_run.log) | [statistics.csv](../results/clean_env_check_20261224/example_b10/ga_5S5fa6zl/reports/statistics.csv) |
| 干净环境 FFT b10 冒烟 | `ga_5AdkG5CK` | [fft_b10_run.log](../results/clean_env_check_20261224/fft_b10_run.log) | [statistics.csv](../results/clean_env_check_20261224/fft_b10/ga_5AdkG5CK/reports/statistics.csv)；[bugs.csv](../results/clean_env_check_20261224/fft_b10/ga_5AdkG5CK/reports/bugs/bugs.csv) 及 `bugs/ch_33qOnnOD`、`bugs/ch_33qOnnOD_minimal`、`bugs/ch_X9qn2tYF`、`bugs/ch_X9qn2tYF_minimal` |
| 脱网复检官方示例 | `ga_NvE3Vrck` | [example_b10_run.log](../results/clean_env_check_20261226/example_b10_run.log) | [statistics.csv](../results/clean_env_check_20261226/example_b10/ga_NvE3Vrck/reports/statistics.csv)（无 `reports/bugs/`） |
| 脱网复检 FFT b10 | `ga_cj26H1K0` | [fft_b10_run.log](../results/clean_env_check_20261226/fft_b10_run.log) | [statistics.csv](../results/clean_env_check_20261226/fft_b10/ga_cj26H1K0/reports/statistics.csv)（无 `reports/bugs/`） |
| 脱网复检固定轮次 pilot（3 轮） | `ga_259Ricc5` | [baseline_20261225.log](../results/clean_env_check_20261226/fixed_rounds_pilot/runs/baseline_20261225.log) | [statistics.csv](../results/clean_env_check_20261226/fixed_rounds_pilot/runs/baseline_20261225/ga_259Ricc5/reports/statistics.csv)；[audit_baseline_20261225.json](../results/clean_env_check_20261226/fixed_rounds_pilot/audit_baseline_20261225.json)（无 `reports/bugs/`） |
| L3+ FFT b600 r2 | `ga_16HhhKrg` | [l3plus_b600_fix_r2_run.log](../results/l3plus_b600_fix_r2_run.log) | [statistics.csv](../results/l3plus_b600_fix_r2/ga_16HhhKrg/reports/statistics.csv)；[bugs.csv](../results/l3plus_b600_fix_r2/ga_16HhhKrg/reports/bugs/bugs.csv) 及 `bugs/ch_IICzp2aZ`、`bugs/ch_IICzp2aZ_minimal` |
| L3+ FFT b600 r3 | `ga_z2p7J1F1` | [l3plus_b600_fix_r3_run.log](../results/l3plus_b600_fix_r3_run.log) | [statistics.csv](../results/l3plus_b600_fix_r3/ga_z2p7J1F1/reports/statistics.csv)；[bugs.csv](../results/l3plus_b600_fix_r3/ga_z2p7J1F1/reports/bugs/bugs.csv) 及 `bugs/ch_PPkjg02S`、`bugs/ch_PPkjg02S_minimal` |
| L3+ FFT b600 r4 | `ga_lYyWcn8j` | [l3plus_b600_fix_r4_run.log](../results/l3plus_b600_fix_r4_run.log) | [statistics.csv](../results/l3plus_b600_fix_r4/ga_lYyWcn8j/reports/statistics.csv)；[bugs.csv](../results/l3plus_b600_fix_r4/ga_lYyWcn8j/reports/bugs/bugs.csv) 及 `bugs/ch_59Vk6DYS`、`bugs/ch_59Vk6DYS_minimal` |
| L3+ FFT b600 r5 | `ga_WtF1Wm0Y` | [l3plus_b600_fix_r5_run.log](../results/l3plus_b600_fix_r5_run.log) | [statistics.csv](../results/l3plus_b600_fix_r5/ga_WtF1Wm0Y/reports/statistics.csv)；[bugs.csv](../results/l3plus_b600_fix_r5/ga_WtF1Wm0Y/reports/bugs/bugs.csv) 及 `bugs/ch_LYHXmBKu`、`bugs/ch_LYHXmBKu_minimal` |
| L3+ FFT b1800 | `ga_11rVp35e` | [l3plus_b1800_fix_run.log](../results/l3plus_b1800_fix_run.log) | [statistics.csv](../results/l3plus_b1800_fix/ga_11rVp35e/reports/statistics.csv)；[bugs.csv](../results/l3plus_b1800_fix/ga_11rVp35e/reports/bugs/bugs.csv) 及 `bugs/ch_5dt2pNrB`、`bugs/ch_UEMcYY26`、`bugs/ch_VcZkoE8x` 及各 `_minimal` 目录 |
| L3+ LinAlg b600 | `ga_iW406Z7s` | [l3plus_linalg_b600_fix_run.log](../results/l3plus_linalg_b600_fix_run.log) | [statistics.csv](../results/l3plus_linalg_b600_fix/ga_iW406Z7s/reports/statistics.csv)（无 `reports/bugs/`） |
| 默认 216 API 池 b600（第 1 次） | `ga_DIFm0qg0` | [default_api_b600_run.log](../results/default_api_b600_run.log) | [statistics.csv](../results/default_api_b600/ga_DIFm0qg0/reports/statistics.csv)；[bugs.csv](../results/default_api_b600/ga_DIFm0qg0/reports/bugs/bugs.csv) 及 `bugs/ch_Lr5P6N5Z`、`bugs/ch_c0twQOfH` 及各 `_minimal` 目录 |
| 默认 216 API 池 b600 repeat2 | `ga_FHJ6wJMe` | [default_api_b600_repeat2_run.log](../results/default_api_b600_repeat2_run.log) | [statistics.csv](../results/default_api_b600_repeat2/ga_FHJ6wJMe/reports/statistics.csv)；[bugs.csv](../results/default_api_b600_repeat2/ga_FHJ6wJMe/reports/bugs/bugs.csv) 及 `bugs/ch_phzRn051`、`bugs/ch_mD3cOGzF`、`bugs/ch_B7nOYbS9` 及各 `_minimal` 目录 |
| 默认 216 API 池 b600 repeat3 | `ga_iT2e3Exi` | [default_api_b600_repeat3_run.log](../results/default_api_b600_repeat3_run.log) | [statistics.csv](../results/default_api_b600_repeat3/ga_iT2e3Exi/reports/statistics.csv)（无 `reports/bugs/`） |
| 默认 216 API 池 b1800（原始缩放） | `ga_Wi0ZKd1G` | [default_api_b1800_run.log](../results/default_api_b1800_run.log) | [statistics.csv](../results/default_api_b1800/ga_Wi0ZKd1G/reports/statistics.csv)；[bugs.csv](../results/default_api_b1800/ga_Wi0ZKd1G/reports/bugs/bugs.csv) 及 16 个 `bugs/ch_*` 与 `_minimal` 目录 |
| 默认 216 API 池 b1800 repeat2 | `ga_yuAT26EZ` | [default_api_b1800_repeat2_run.log](../results/default_api_b1800_repeat2_run.log) | [statistics.csv](../results/default_api_b1800_repeat2/ga_yuAT26EZ/reports/statistics.csv)；[bugs.csv](../results/default_api_b1800_repeat2/ga_yuAT26EZ/reports/bugs/bugs.csv) 及 5 个 `bugs/ch_*` 与 `_minimal` 目录 |
| 默认 216 API 池 b1800 repeat3 | `ga_9p2KQA3v` | [default_api_b1800_repeat3_run.log](../results/default_api_b1800_repeat3_run.log) | [statistics.csv](../results/default_api_b1800_repeat3/ga_9p2KQA3v/reports/statistics.csv)；[bugs.csv](../results/default_api_b1800_repeat3/ga_9p2KQA3v/reports/bugs/bugs.csv) 及 4 个 `bugs/ch_*` 与 `_minimal` 目录 |
| 默认 216 API 池 b1800 repeat4 | `ga_zz2MSh11` | [default_api_b1800_repeat4_run.log](../results/default_api_b1800_repeat4_run.log) | [statistics.csv](../results/default_api_b1800_repeat4/ga_zz2MSh11/reports/statistics.csv)；[bugs.csv](../results/default_api_b1800_repeat4/ga_zz2MSh11/reports/bugs/bugs.csv) 及 7 个 `bugs/ch_*` 与 `_minimal` 目录（含 `ch_fqEwHQuB` `np.ldexp`） |
| 默认 216 API 池 b1800 repeat5 | `ga_cJNpzrbr` | [default_api_b1800_repeat5_run.log](../results/default_api_b1800_repeat5_run.log) | [statistics.csv](../results/default_api_b1800_repeat5/ga_cJNpzrbr/reports/statistics.csv)；[bugs.csv](../results/default_api_b1800_repeat5/ga_cJNpzrbr/reports/bugs/bugs.csv) 及 12 个 `bugs/ch_*` 与 `_minimal` 目录（统计 679 tests / 磁盘 678 对结果） |
| 默认 216 API 池 b1800 repeat6 | `ga_5z7ShD1a` | [default_api_b1800_repeat6_run.log](../results/default_api_b1800_repeat6_run.log) | [statistics.csv](../results/default_api_b1800_repeat6/ga_5z7ShD1a/reports/statistics.csv)；[bugs.csv](../results/default_api_b1800_repeat6/ga_5z7ShD1a/reports/bugs/bugs.csv) 及 7 个 `bugs/ch_*` 与 `_minimal` 目录 |
| 默认 216 API 池 b900（单次） | `ga_Qif3lo6w` | [default_api_b900_run.log](../results/default_api_b900_run.log) | [statistics.csv](../results/default_api_b900/ga_Qif3lo6w/reports/statistics.csv)（无 `reports/bugs/`） |
| 默认 216 API 池 b36000（10 小时单次） | `ga_D20FRsiD` | [default_api_b36000_run.log](../results/default_api_b36000_run.log) | [statistics.csv](../results/default_api_b36000/ga_D20FRsiD/reports/statistics.csv)；[bugs.csv](../results/default_api_b36000/ga_D20FRsiD/reports/bugs/bugs.csv) 及 85 个 `bugs/ch_*` 与 `_minimal` 目录 |
| 离线消融 `RANDOM` b600（首轮） | `ga_KydMYn26` | [ablation_random_b600_run.log](../results/ablation_random_b600_run.log) | [statistics.csv](../results/ablation_random_b600/ga_KydMYn26/reports/statistics.csv)；[bugs.csv](../results/ablation_random_b600/ga_KydMYn26/reports/bugs/bugs.csv) 及 4 个 `bugs/ch_*` 与 `_minimal` 目录 |
| 离线消融 `RANDOM` b600 repeat2 | `ga_b0rO7Tt6` | [ablation_random_b600_repeat2_run.log](../results/ablation_random_b600_repeat2_run.log) | [statistics.csv](../results/ablation_random_b600_repeat2/ga_b0rO7Tt6/reports/statistics.csv)；[bugs.csv](../results/ablation_random_b600_repeat2/ga_b0rO7Tt6/reports/bugs/bugs.csv) 及 2 个 `bugs/ch_*` 与 `_minimal` 目录 |
| 离线消融 `RANDOM` b600 repeat3 | `ga_Bo2TfmW7` | [ablation_random_b600_repeat3_run.log](../results/ablation_random_b600_repeat3_run.log) | [statistics.csv](../results/ablation_random_b600_repeat3/ga_Bo2TfmW7/reports/statistics.csv)；[bugs.csv](../results/ablation_random_b600_repeat3/ga_Bo2TfmW7/reports/bugs/bugs.csv) 及 9 个 `bugs/ch_*` 与 `_minimal` 目录 |
| 离线消融 `no_semantic` b600（首轮） | `ga_Sv3Wyy03` | [ablation_no_semantic_b600_run.log](../results/ablation_no_semantic_b600_run.log) | [statistics.csv](../results/ablation_no_semantic_b600/ga_Sv3Wyy03/reports/statistics.csv)（无 `reports/bugs/`） |
| 离线消融 `no_semantic` b600 repeat2 | `ga_5iQ7LJYE` | [ablation_no_semantic_b600_repeat2_run.log](../results/ablation_no_semantic_b600_repeat2_run.log) | [statistics.csv](../results/ablation_no_semantic_b600_repeat2/ga_5iQ7LJYE/reports/statistics.csv)；[bugs.csv](../results/ablation_no_semantic_b600_repeat2/ga_5iQ7LJYE/reports/bugs/bugs.csv) 及 `bugs/ch_03oQ31sY`、`_minimal` |
| 离线消融 `no_semantic` b600 repeat3 | `ga_5xOVSA8q` | [ablation_no_semantic_b600_repeat3_run.log](../results/ablation_no_semantic_b600_repeat3_run.log) | [statistics.csv](../results/ablation_no_semantic_b600_repeat3/ga_5xOVSA8q/reports/statistics.csv)；[bugs.csv](../results/ablation_no_semantic_b600_repeat3/ga_5xOVSA8q/reports/bugs/bugs.csv) 及 `bugs/ch_7u5uB6Fi`、`_minimal` |
| 离线消融 `no_custom_fitness` b600（首轮） | `ga_0S5z1h8s` | [ablation_no_custom_fitness_b600_run.log](../results/ablation_no_custom_fitness_b600_run.log) | [statistics.csv](../results/ablation_no_custom_fitness_b600/ga_0S5z1h8s/reports/statistics.csv)（无 `reports/bugs/`） |
| 离线消融 `no_custom_fitness` b600 repeat2 | `ga_cR56BZ44` | [ablation_no_custom_fitness_b600_repeat2_run.log](../results/ablation_no_custom_fitness_b600_repeat2_run.log) | [statistics.csv](../results/ablation_no_custom_fitness_b600_repeat2/ga_cR56BZ44/reports/statistics.csv)；[bugs.csv](../results/ablation_no_custom_fitness_b600_repeat2/ga_cR56BZ44/reports/bugs/bugs.csv) 及 4 个 `bugs/ch_*` 与 `_minimal` 目录 |
| 离线消融 `no_custom_fitness` b600 repeat3 | `ga_3b9RR8AA` | [ablation_no_custom_fitness_b600_repeat3_run.log](../results/ablation_no_custom_fitness_b600_repeat3_run.log) | [statistics.csv](../results/ablation_no_custom_fitness_b600_repeat3/ga_3b9RR8AA/reports/statistics.csv)（无 `reports/bugs/`） |
| 固定种子 seed `20261225` ×3 组 | `ga_259Ricc5`（三组相同） | `ablation_{random,no_semantic,no_custom_fitness}_b600_seed20261225_run.log` | `results/ablation_{random,no_semantic,no_custom_fitness}_b600_seed20261225/ga_259Ricc5/reports/statistics.csv`；三组均有 `reports/bugs/bugs.csv`（3/1/1 条） |
| 固定种子 seed `20261226` ×3 组 | `ga_8KZWuV7t`（三组相同） | `ablation_{random,no_semantic,no_custom_fitness}_b600_seed20261226_run.log` | `results/ablation_{random,no_semantic,no_custom_fitness}_b600_seed20261226/ga_8KZWuV7t/reports/statistics.csv`；`RANDOM` 4 条、`no_custom_fitness` 2 条，`no_semantic` 无 `reports/bugs/` |
| 固定种子 seed `20261227` ×3 组 | `ga_83WO8F8W`（三组相同） | `ablation_{random,no_semantic,no_custom_fitness}_b600_seed20261227_run.log` | `results/ablation_{random,no_semantic,no_custom_fitness}_b600_seed20261227/ga_83WO8F8W/reports/statistics.csv`；`RANDOM` 7 条、`no_custom_fitness` 5 条，`no_semantic` 无 `reports/bugs/` |
| 固定种子 seed `20261228` ×3 组 | `ga_tB6zy3aQ`（三组相同） | `ablation_{random,no_semantic,no_custom_fitness}_b600_seed20261228_run.log` | `results/ablation_{random,no_semantic,no_custom_fitness}_b600_seed20261228/ga_tB6zy3aQ/reports/statistics.csv`；`RANDOM` 2 条、`no_custom_fitness` 2 条，`no_semantic` 无 `reports/bugs/` |
| 固定种子 seed `20261229` ×3 组 | `ga_MV4pLd2E`（三组相同） | `ablation_{random,no_semantic,no_custom_fitness}_b600_seed20261229_run.log` | `results/ablation_{random,no_semantic,no_custom_fitness}_b600_seed20261229/ga_MV4pLd2E/reports/statistics.csv`；`RANDOM` 4 条、`no_semantic` 2 条、`no_custom_fitness` 1 条，三组均有 `reports/bugs/bugs.csv` |
| 固定轮次 pilot `baseline` seed `20261225`（3 轮） | `ga_259Ricc5` | [baseline_20261225.log](../results/requirement_semantics/fixed_rounds_pilot/runs/baseline_20261225.log) | [statistics.csv](../results/requirement_semantics/fixed_rounds_pilot/runs/baseline_20261225/ga_259Ricc5/reports/statistics.csv)（无 `reports/bugs/`；pilot 未审计） |
| 固定轮次 3 arm ×10 seed ×6 轮（30 次） | seed25–29 各为 `ga_259Ricc5` / `ga_8KZWuV7t` / `ga_83WO8F8W` / `ga_tB6zy3aQ` / `ga_MV4pLd2E`，seed 20261230–20270103 各为 `ga_QEENhbUw` / `ga_Vj6Z06P4` / `ga_YUVhySWp` / `ga_g370DWk3` / `ga_Rp2iDr25`（三 arm 相同） | `results/requirement_semantics/fixed_rounds/runs/{arm}_{seed}.log` | `results/requirement_semantics/fixed_rounds/runs/{arm}_{seed}/{run_id}/reports/statistics.csv`（30 次均无 `reports/bugs/`；审计位于 `results/requirement_semantics/fixed_rounds/audits/`） |

说明：b100、b600 与 L3+ LinAlg b600 未生成 `reports/bugs/`；默认池 b600 第 3 次重复也未生成 `reports/bugs/`；离线消融 `no_semantic` 首轮与 `no_custom_fitness` 首轮及 repeat3 未生成 `reports/bugs/`；官方示例三次运行也均未生成 `reports/bugs/`；干净环境官方示例未生成 `reports/bugs/`，干净环境 FFT 冒烟生成 2 条候选差异（见 4.4 节）；2026-12-26 脱网复检三项均未生成 `reports/bugs/`。L3+ 的 4 次 b600 与 1 次 b1800 各生成 1 条和 3 条候选差异；无种子离线消融 9 次合计 21 条（首轮 4 + 重复 6 次 17），固定种子 15 次合计 34 条（seed25 5 + seed26–29 29），均归入 `triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`；默认池 b1800 6 次合计生成 51 条 raw candidates（原始 16 + repeat2 5 + repeat3 4 + repeat4 7 + repeat5 12 + repeat6 7）、b900 单次未生成 `reports/bugs/`（0 候选）、b36000 生成 85 条 raw candidates（去重为 5 类已知根因，见 5.6.1 节）；LinAlg b10 预检运行 `ga_1lCCpaXK` 位于 `results/l3plus_linalg_b10_pilot/`，候选复核目录为 `results/l3plus_triage_20261224/`、`results/ablation_random_triage_20261225/`、`results/ablation_triage_20261225/`、`results/ablation_seed_triage_20261225/` 与 `results/ablation_seed_triage_20261226_20261229/`。除上表外，前期 pilot 日志位于 `results/pilot_*_run.log`，`out=` 契约探测与参数差异探测结果见 [10.3 结果文件索引](#103-结果文件索引)；需求语义固定轮次 30 次运行均未生成 `reports/bugs/`（0 候选），其审计、重审与聚合产物见 5.8.3 节与 10.3 节；完整命令与输出摘要见 [notes/command-log.md](../notes/command-log.md)。

### 附录 C：术语表

| 术语 | 含义 |
|---|---|
| AP（array programming）框架 | 以 N 维数组为核心数据结构的数组编程框架，如 NumPy、CuPy、Octave。 |
| ArrayDiff | 论文提出的 LLM 辅助、输入需求感知的数组编程框架差分测试工具。 |
| IRA-ACG | Input-Requirement-Aware API Call Generator，输入需求感知的 API 调用生成器。 |
| handler | ArrayDiff 中封装一个 API 的参数生成、调用代码和输出类型等逻辑的类；本项目为 FFT 家族新增 16 个 handler。 |
| 候选差异（candidate difference） | 差分执行后进入 `reports/bugs/bugs.csv` 的差异，需人工 triage 后才能确定性质。 |
| 有效差异（valid-input difference） | 输入合法且经核实两版本存在真实数组输出差异的结果；本项目将已知上游实现变更/环境差异也计入“有效差异”，但不等于已确认 bug。 |
| 无效差异（invalid-input difference） | 由无效输入、测试自身问题或比较器误报造成的候选差异，不是框架功能缺陷。 |
| triage | 人工复核候选差异，核对版本、文档、上游 issue 和最小复现后记录分类与状态的过程。 |
| 待确认 | 尚未对照最新版本和已有上游 issue 完成核实，不能宣称是已确认 bug 的状态。 |
| 已确认 | 已完成最新版本/文档/上游 issue 核实的状态；可以是已有上游 issue 已确认并修复，不表示本项目新发现。 |
| 已提交 | 已实际向上游提交 issue 或 PR 并附链接的状态；不等于已被维护者确认。 |
| 非缺陷 | 本项目用于标记比较器误报、测试自身问题等不构成框架缺陷的记录状态（对应分类“无效输入或测试问题”）。 |
| `out=` 契约探测 | 用固定用例检查 FFT API 对 `out` 参数形状、dtype、别名、只读、连续性等契约的行为，不依赖随机测试生成。 |

## 写作待办

- [x] 补写摘要、引言、结论。
- [x] 核对并补写第 2 节官方 artifact 基线结果。
- [x] 补写第 4.3 节与第 10.2 节复现命令。
- [x] 补写第 3.1 节选型理由。
- [x] 补入表 3 并分析 API 覆盖方差。
- [x] 补写各 triage 小节和两个次要案例。
- [x] 补写与论文对比、局限与改进方向。
- [x] 补写 LLM 需求迁移最小试点（4.8、5.8 节、表 12/13、10.2.10、10.3 与复现边界/成本口径同步）。
- [x] 补写需求语义进入生成器小实验（4.9、5.8.2、10.2.12 与复现边界/成本口径同步）。
- [x] 补写固定轮次 ×10 种子需求语义对照（4.9、5.8.3、表 12 注、10.2.13、附录 B 与复现边界/成本口径同步）。
- [x] 整理附录 A/B/C。
- [x] 通读检查所有链接、版本号和状态表述，确保未把“待确认”写成“已确认”。
