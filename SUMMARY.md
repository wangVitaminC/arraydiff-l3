# ArrayDiff L3 复现与 FFT 扩展：两页总结

> 项目：FSE 2026 ArrayDiff 的 L3 部分复现与 L3+ FFT 扩展（NumPy 2.2.2 vs 1.26.4）；日期：2026-12-30。完整证据与命令见 [report/report.md](report/report.md)。

## 一句话结论

- **正结果**：官方 artifact/baseline、差分测试主流程、16 个 FFT handler 扩展、178 个 `out=` 契约用例、已知差异正对照管线均已端到端跑通；默认 216 API 池 b900 单次、b1800 ×6（1 原始 + 5 重复）与 b36000（10 小时单次）缩放验证已完成（b900 单次 254 tests、0 raw candidates、覆盖 196/214；b1800 均值 622.33 ± 78.76 tests、51 条 raw candidates、并集覆盖 203/214；b36000 10,199 tests、85 条 raw candidates、覆盖 203/214）；另完成 T11 定向 11-API 离线 CPU 探索（b480/r4 修复后 5 种子 320 tests、0 候选，b1800 5 种子 1,984 tests、8 条 raw candidates；b1800 143 invalid 全部两侧同错（含 1 条 bincount 负输入两侧同报同错），8 条 raw candidates 经复核均为 SVD/eig 非唯一基或顺序差异、非缺陷）；`numpy/numpy#33824` 已提交且仍待上游确认（截至 2026-12-30 复核为 open/Backlog、5 条评论，2026-12-27 维护者新增反馈要求不要复制 LLM 文本，尚无新的技术结论或维护者确认）。
- **负结果**：37 次有效运行的新确认 bug 数为 **0**；69 条候选中 63 条 `np.inf` 差异经源码级核对为**已知上游实现变更/环境差异**（NumPy PR #25536 的 C→C++ pocketfft/gufunc 重构，非 bug），5 条为默认池已知问题/有意 API 变更，1 条为比较器误报；`#33824` 本地 24 用例影响探测未见数值错误、越界写或内存破坏，分类为 API 契约/形状校验问题（待上游确认）。另有默认池 b900 单次 0 条 raw candidates；默认池 b1800 ×6 51 条 raw candidates，去重为 4 类已知上游问题/有意 API 变更与 1 条 `np.ldexp` NEP 50 类型提升设计差异（`np.delete` 24、`np.diagflat` 16、`np.trunc`/`np.ceil` 6、`np.linalg.solve` 4、`np.ldexp` 1；repeat5 `statistics.csv` 计 679 tests、磁盘 678 对结果，差 1 为官方计数口径/待确认）；10 小时单次运行 85 条 raw candidates，去重为 5 类已知上游问题/有意 API 变更（`np.diagflat` 25、`np.delete` 16、`np.trunc` 12、`np.ceil` 2、`np.linalg.solve` 30），新确认 bug 仍为 0；T11 定向 11-API 离线探索的 8 条 raw candidates 均为 SVD/eig 非唯一基或顺序差异（非缺陷，2.6.0 仍为等价输出）；这些运行不计入 37 次主统计，也不是论文原 5 框架对/5 模型 10 小时全量复现。
- **性质**：这是部分复现 + FFT 扩展，不是论文全量复现；LLM 标定与 n=4 重采样是探索性结果，不证明需求语义改善检出，也不改变“新确认 bug 数为 0”。

## 1. 复现矩阵

| 论文内容 | 本项目状态 | 关键证据 / 缺口 |
|---|---|---|
| 官方 artifact / baseline | 已复现 | 2,771,009 个文件与清单一致；3 组官方示例；NumPy-27902 核验 |
| 差分测试与 triage | 已复现并扩展 | 37 次有效运行、9,483 tests、69 候选（68 有效/1 无效）；13 条 triage 记录（9 已确认/1 已提交/3 非缺陷/0 待确认）；单一 CPU 框架对，跨配置非严格配对 |
| 新 API 类别（FFT） | 已扩展 | 16 个 handler、178 个固定 `out=` 契约用例 × 3 个 NumPy 版本；仅一个 API 类别 |
| RQ1 LLM 需求迁移 | 未完整复现；完成官方 `api_matcher.py` 标定与最小试点 | 5 个国产模型 × 16 个 Octave API（80 对）；Debian Octave 7.3.0，非论文 10.1.0/原 5 模型 |
| 5 个框架对 / 10 小时预算 | 部分/未复现 | 论文原 5 个框架对/5 模型 10 小时全量未复现；已另做默认 216 API 池 b100/b600/b900 单次/b1800 ×6（1 原始 + 5 重复）及 b36000（10 小时）单次缩放；无 CuPy/GPU、Octave、跨架构框架对 |

## 2. 正结果（已完成、可复核）

### 2.1 测试引擎、FFT 扩展与上游提交

- 完成 b100 ×1、b600 ×3 主实验，以及 L3+ 增强实验（统一比较器 b600 ×5、b1800 FFT、LinAlg b600 对照）；三次 b600 与增强实验均覆盖 16/16 个 FFT API。后在默认 216 API 池完成 b1800 ×6（原始 `ga_Wi0ZKd1G` + repeat2 `ga_yuAT26EZ`、repeat3 `ga_9p2KQA3v`、repeat4 `ga_zz2MSh11`、repeat5 `ga_cJNpzrbr`、repeat6 `ga_5z7ShD1a`；均值 622.33 ± 78.76 tests、1894.32 ± 135.12 秒、35.67 ± 4.63 rounds、50.17 ± 7.81 invalid、8.50 ± 4.59 raw candidates，并集覆盖 203/214）、b900 单次（`ga_Qif3lo6w`，14 rounds、958.70 秒、254 tests、5 invalid 均两侧同错、0 raw candidates，覆盖 196/214）与 b36000/10 小时单次（`ga_D20FRsiD`，10,199 tests、599 rounds、1,871 invalid、85 条 raw candidates，覆盖 203/214）缩放运行，均为已知根因或设计差异、非新 bug，不计入 37 次主统计，非论文原 5 框架对全量复现；另完成 T11 定向 11-API 离线 CPU 验证（b480/r4 修复后 5 种子 320 tests、0 候选；b1800 5 种子 1,984 tests、8 条 raw candidates 均复核为 SVD/eig 非唯一基/顺序差异非缺陷），0 新确认 bug，不计入主统计。
- 178 个 `out=` 用例在 2.2.2、2.5.5、2.6.0rc1 上确认 `#30909` 已修复，并提交 `numpy/numpy#33824`（open/Backlog；截至 2026-12-30 共 5 条评论：维护者质疑 AI 文本与真实影响，第三方用户同意该批评、非维护者确认，2026-12-27T06:51:24Z 本项目已发布回复 comment 8114234529，2026-12-27T13:01:49Z 维护者 `ngoldbaum` 新增反馈 “Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），2026-12-27T17:05:32Z 第三方用户 `yassinox-uz` 回复同意该反馈（comment 8125763432，非技术确认）；尚无新的技术结论或维护者确认，未确认 bug）。关联第三方 PR #33826/#33827 均关闭未合并，**不属于本项目贡献**。2026-12-30 复核关闭原 3 条待确认 FFT triage 记录：FFT `fftfreq`/`rfftfreq` 的 `device=` 与 12 个 FFT 例程的 `out=` 为 NumPy 2.0 有意 API 新增（`gh-25233`/PR #25233、`gh-25536`/PR #25536；2.5.1/2.6.0 复核一致），空 `axes=()` 为已知上游问题（PR #33654 已合并并经 #33840 回移植进入 2.6.0：6 个 complex/`rfft*` API 发 `DeprecationWarning` 仍返回输入并忽略 `out`，`irfft2`/`irfftn` 改抛 `ValueError`）；triage 归零待确认，不重复提交。
- 默认 216 API 池 b600 三次重复去重 3 类：`np.delete`（#28824）、`np.diagflat`（#16477/#27783）为已知上游问题，`np.trunc`（#26766）为有意 API 变更；非新 bug。2026-12-28 追加 b1800 5 次重复后共 6 次，51 条 raw candidates 去重 5 类：`np.delete` 24、`np.diagflat` 16、`np.trunc`/`np.ceil` 6（#26766）、`np.linalg.solve` 4（#25914）、`np.ldexp` 1（NumPy 2.0 NEP 50 类型提升设计差异，非缺陷），仍非新 bug；6 次 invalid 合计 301（292 两侧同错 + 9 异错），覆盖 202/203/202/202/203/203、并集 203/214。b900 单次 254 tests、5 invalid（4 `Singular matrix` + 1 `Series ...`，均两侧同错）、0 raw candidates、覆盖 196/214（91.6%）、0.26494 tests/s，低于 b600 均值但位于 b1800 6 次速率范围内，单次探索性另计。10 小时单次运行 85 条 raw candidates 去重 5 类：`np.diagflat` 25、`np.delete` 16、`np.trunc` 12、`np.ceil` 2、`np.linalg.solve` 30（NumPy 2.0 PR #25914 有意 API/广播变更）；仍非新 bug。b36000 相对原始 b1800 测试数 14.304×、耗时 19.915×、速率 -28.2%；相对 b1800 6 次均值测试数 16.388×、耗时 19.021×、速率 -14.7%，且 b36000 速率 0.28306 tests/s 位于 b1800 6 次范围 0.22691–0.39409 内（CV 17.5%），不宜解读为确定减速。

### 2.2 官方 `api_matcher.py` 标定与定向重采样

- 使用未修改的官方 `/run/api_matcher.py` 与本地 Octave 7.3.0 校准镜像：`deepseek-flash` 单 API（`sin`）3 次/4,719 tokens，单模型 16 API 86 次/182,706 tokens；5 模型 ×16 API 批量共 410 次成功响应、1,286,553 tokens、80/80 YAML 可生成、映射 80/80 与官方参考一致、YAML 原始完全一致 34/80。
- 离线字段级分析（可解析 79/80）：基础字段 79/79、`optional_parameters` 集合 57/79、需求名称 F1 0.879518、type 一致 97.26%、描述精确一致 41.1%；原始完全一致会低估结构一致性（如 `sum`/`sort` 原始 0/5 但需求名称/类型 10/10）。
- 定向重采样 n=4（2 模型 ×4 API，基线 + 3 次重采样，合计 149 次请求/462,342 tokens，24/24 YAML、映射 24/24 一致、0 拦截）：三次复现基线全部主要结构类别为 **3/8、4/8、3/8**，严格同集合为 **2/8、3/8、3/8**，均按预注册规则倾向 **H2（采样方差）**；三次均严格同集合仅 `deepseek:mean`（1/8），三次均未复现全部基线类别的是 `deepseek:diag`、`dashscope:diag`、`dashscope:reshape`。n=4 为探索性，不改变主口径。

### 2.3 已知差异正对照（管线验证，不是方法优越性主张）

- 两臂 `baseline` vs 人工构造的 `trigger_aware`，固定 5 种子 ×12 轮，共 10 次离线运行、各 104 tests、0 invalid、共 1,040 tests；确定性探针中 baseline 的 DiagFlat/Delete/Trunc 触发率为 16/200、16/200、1/200，`trigger_aware` 均 200/200。
- **去重类别与首次命中时机**（仅统计命中运行）：

| 类别 | baseline 运行命中 / 事件 | baseline 首次命中 | trigger_aware 运行命中 / 事件 | trigger_aware 首次命中 |
|---|---:|---|---:|---|
| `delete` | 4/5，6 条 | 140.44 ± 72.33 s，72.00 ± 36.37 tests | 3/5，14 条 | 79.42 ± 36.80 s，45.33 ± 20.13 tests |
| `diagflat` | 4/5，6 条 | 156.05 ± 36.73 s，82.00 ± 21.04 tests | 5/5，9 条 | 100.91 ± 32.97 s，59.20 ± 20.86 tests |
| `trunc` | 0/5，0 条 | — | 5/5，38 条 | 55.84 ± 22.11 s，32.00 ± 13.86 tests |
| 任意已知类 | 4/5，12 条，2/3 类 | 126.53 ± 69.43 s，64.00 ± 32.66 tests | 5/5，61 条，3/3 类 | 50.90 ± 17.18 s，28.80 ± 10.73 tests |

- 解释：结果说明固定差异可被结构化生成、追踪与分类，且 `trunc` 从 0/5 提升到 5/5；但 `delete` 运行命中率 3/5 低于 baseline 4/5，两臂同种子非严格配对、仅 5 种子单一 API 子集，因此**不宣称 `trigger_aware` 全面优于 baseline，也不把本基准计入前序 37 次主统计或作为新 bug 结论**。

## 3. 负结果、归因与限制（没有证明什么）

### 3.1 37 次主统计结果漏斗与 `np.inf` 归因

- **37 次有效运行 → 9,483 tests → 69 候选（68 有效/1 无效）**：63 条为 `np.inf` 输入下的跨版本 NaN/Inf 模式差异（连同干净环境检查 2 条共 65 条 triage 记录），5 条为默认池已知问题/API 变更，1 条无效为比较器误报；**新确认 bug = 0**。默认池 b900 单次、b1800 ×6 与 10 小时单次运行独立于 37 次统计：b900 单次 254 tests、5 invalid（均两侧同错）、0 raw candidates、覆盖 196/214；b1800 6 次共 3,734 tests、301 invalid（292 两侧同错 + 9 异错）、51 条 raw candidates，归为 4 类已知根因与 1 条 `np.ldexp` NEP 50 设计差异（repeat5 统计 679/磁盘 678 对）；10 小时单次 10,199 tests、1,871 invalid、85 条 raw candidates，全部归入 5 类已知根因。
- 63/65 条已通过源码级核对归因到 NumPy 2.0 PR #25536（“MAINT, ENH: Implement calling pocketfft via gufunc and allow out argument”，2024-01-19 合并，提交 `539dafa3…`）：该 PR 将旧 C pocketfft 头文件 `pocketfft.h` 替换为 C++ `pocketfft_hdronly.h`，并将 `fft_loop` 从旧 C plan API 改为 C++ plan；NumPy 1.26.4 使用 `numpy/fft/_pocketfft.c`/`_pocketfft_internal`，2.x 使用 `_pocketfft_umath`。已在隔离的 2.5.5 与 2.6.0rc1 上复核最小复现；未找到针对性 NumPy 上游 issue，文档也不保证 NaN/Inf 传播。因此这是**已知上游实现变更/环境差异，不是 bug**，后续 fuzzer 应过滤或标记 `np.inf`/`np.nan` 输入；归因只到实现/版本边界，不做逐行 NaN 传播推断。

### 3.2 `#33824` 本地影响与定性边界

- 24 用例影响探测（14 个错误形状可广播 `out` 用例 + dtype/多轴/非连续/只读/别名/控制用例）在 2.2.2、2.5.1、2.5.5、2.6.0rc1 上运行：2.2.2 接受 11 个、忽略 `out` 3 个（受旧 `#30909` 影响），2.5.1/2.5.5/2.6.0rc1 均接受 14/14；所有已接受用例返回值均为 `out`，与广播基线**逐用例精确一致**，`max_abs_diff=0.0`，未观察到数值错误、越界写、输入被改或哨兵残留。只读 `out` 报错，错误变换轴长度/不可广播轴按预期报错。
- 另有一个独立路径：`nontrivial_s_size1_axis_out`（`x (1,3)`、`s=(4,5)`、`axes=(0,1)`、`out (4,5)`）在 2.2.2/2.5.1/2.5.5 上 `max_abs_diff=18.0`，在 2.6.0rc1 上已由 PR `#32973` 修复为 0；不是主错误形状广播路径，不混为一类。
- 因此主问题分类为 **API 契约/形状校验问题（待上游确认）**，不再表述为“疑似真实 bug”；本地分析没有发现实际用户影响。`#33824` 状态仍为已提交/open、待维护者确认（2026-12-30 复核：open/Backlog、无 labels/assignees/milestone、comments=5、updated_at=2026-12-27T17:05:32Z；2026-12-27T13:01:49Z 维护者 `ngoldbaum` 新增反馈 “Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），随后第三方用户 `yassinox-uz` 回复同意（comment 8125763432，非技术确认）；尚无新的技术结论或维护者确认）；回复已于 2026-12-27T06:51:24Z 发布（[comment 8114234529](https://github.com/numpy/numpy/issues/33824#issuecomment-8114234529)）。

### 3.3 LLM 与机制实验的边界

- 最小试点（5 个国产模型 ×16 Octave API，80 对）为单提示词单次采样：schema 合法 72/80、映射正确 72/80；8 条 `max_tokens=4096` 截断在 8192 下补跑 8/8 合法（51,028 tokens），但这是 `temperature=1.0` 的新采样，不替换主口径。原始 `kimi-k3` 的 `zeros.yaml` 不可解析、首轮 502 根因仍待确认（均不宣称 bug）。
- 2 次 handler 子集接回验证、6 次 120 秒需求语义实验、30 次固定轮次 ×10 种子对照（1,680 tests、12 个两侧同错 invalid、0 候选）只验证接线/合规性和规则进入采样；零事件下限效应明显（运行率 95% 单侧上界约 9.50%），**均不能推断 LLM 需求语义或规则提升检出效果的因果关系**。
- 消融实验（无种子 9 次、固定种子 15 次）同样只产生同类 `np.inf` 环境差异候选（34 条均与 2.5.5 一致），未提供方法优越性证据；跨配置非严格配对，样本量有限。

## 4. 结论与下一步

1. 对外口径保持：**新确认 bug 数为 0**；63/65 条 `np.inf` 为已知上游实现变更/环境差异；默认池 b900 单次 0 条 raw candidates，b1800 ×6 的 51 条 raw candidates 去重为 4 类已知根因与 1 条 `np.ldexp` NEP 50 类型提升设计差异（非缺陷），10 小时单次运行 85 条 raw candidates 去重为 5 类已知根因（含 `np.linalg.solve` API 变更 PR #25914）；T11 8 条 raw candidates 均为 SVD/eig 非唯一基或顺序差异（非缺陷，2.6.0 仍为等价输出），未提交；`#33824` 为已提交、待上游确认的 API 契约/形状校验问题，本地未见数值错误。
2. 若继续 FFT fuzzer：已在项目 hook 实现 `ARRAYDIFF_FFT_NONFINITE_MODE=off|mark|filter`（默认 `mark`），并为 `filter` 加入生成后 AST 静态审计（执行前跳过仍含静态非有限 FFT 输入的生成测试，保留文件、写 `<run_dir>/fft_static_audit.jsonl`，不计 invalid 仍计入 `test_count`）；filter 单次 b600 对照（对齐 L3+ 统一比较器配置，脱网）完成 12 轮、220 tests、0 invalid、0 候选，覆盖 16/16 API，事后审计发现 1 个测试仍有 2 个 `np.inf` FFT 调用（filter 只在选变量时生效，后续变异可改写创建语句）；新增 62 项确定性探测、runner 集成探针与 1 轮离线 pilot（16 tests、0 invalid、0 跳过）通过；随后完成 1 次带生成后审计的离线 filter b600 对照（对齐 L3+ 统一比较器配置），13 轮、237 tests（审计跳过 2 个违规测试、执行 235 个）、0 invalid、0 候选、16/16 API，独立重审仅命中这 2 个测试的 a/b 共 4 处，尚未重跑主批次，该次不计入既有 37 次统计；默认 216 API 池 b900 单次、b1800 ×6（1 原始 + 5 重复，方差较大：测试 622.33 ± 78.76、速率 CV 17.5%）与 b36000（10 小时单次）缩放已完成并同步文档（b900 单次 0 候选，仅探索性中间点）；尚无 10 小时重复或其他框架对，b36000 相对 b1800 6 次均值速率 -14.7% 且落在 b1800 范围内，不解读为确定减速；等待 `#33824` 上游维护者回应（本项目回复已于 2026-12-27 发布；截至 2026-12-30 复核为 open/Backlog、5 条评论，2026-12-27 维护者新增反馈要求不要复制 LLM 文本，尚无新的技术结论或维护者确认），未经明确批准不发布其他回复、不把第三方关闭 PR 计为贡献。
3. 若继续 LLM 方向：仅在明确预算批准后考虑温度/提示词消融；不把正对照扩种子或 n=4 重采样作为论文主声明。第二 API 类别/Octave/CuPy 与温度消融均非当前优先级。
