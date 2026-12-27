# 官方 api_matcher 字段级差异定向实验设计（2026-12-27，待批准）

> 状态：仅离线设计与预算估算，**尚未执行**；无 LLM API 调用，未创建新的 results 目录。依据 `results/official_matcher_calib_20261226/field_level_analysis_20261227/field_level_report.md` 对现有 5 模型 ×16 API 共 80 个 YAML 的字段级分析。

## 1. 目标与假设

现有 80 个 YAML 中，原始文本完全一致 34/80，但可解析文件的标量字段 `name`/`html_filename`/`parameters`/`corresponding_numpy_api` 均 79/79（100%），映射文本 80/80；差异集中在 `optional_parameters` 和 `optional_parameter_requirements`。本实验只做**同一官方流程下的定向重采样**，不修改官方 `api_matcher.py`、prompt 或 Octave 环境，目的是区分字段差异是系统性问题还是 `temperature=1.0` 下的采样方差：

- **H1（系统性）**：新采样重复基线中相同的缺失/类型/多余字段，说明差异来自模型/prompt/API 语义，而非单次随机波动。
- **H2（采样方差）**：新采样中同一接口的字段差异类别改变或消失，说明需要重复采样后再下结论。
- 本实验不验证 prompt 改进效果，不宣称提高 P/R/F1，也不改变既有 80 个主结果的口径。

## 2. 目标 API 与模型

聚焦字段级分析中差异最集中的 4 个 API（参考结构来自 `artifact/extracted/array_diff_artifact/rq1/deepseek-chat/exp_1/`）：

| API | 参考结构 | 现有 5 模型主要差异 |
|---|---|---|
| `mean` | 需求 `dim` / `all` / `nanflag` / `outtype` / `vecdim` | 5/5 缺 `all`；qwen3.8-flash、doubao 另缺 `vecdim`；`type` 匹配全一致 |
| `diff` | 需求 `k`（`dynamic_range`）、`dim`（`dynamic_range`） | deepseek-flash、glm-5.3-flash 将 `k` 判为 `static_range`；qwen3.8-flash、doubao 缺 `k`；kimi-k3 缺整段需求 |
| `diag` | 可选参数仅 `k`，无需求 | 5/5 额外加入 `m`/`n`；deepseek-flash、qwen3.8-flash、kimi-k3 另加需求 |
| `reshape` | 无可选参数/无需求 | deepseek-flash 多 `m`/`n`/`…`；qwen3.8-flash 另加需求 `n`/`m`/`...`；kimi-k3 多 `n` 需求；glm-5.3-flash、doubao 与参考一致 |

最小实验选择 2 个模型 ×4 个 API = **8 个模型×API 组合**：

| 模型 | 覆盖的失败类型 | 选择理由 |
|---|---|---|
| `deepseek-flash` | `diff:k` 类型错误；`mean` 缺 `all`；`diag`/`reshape` 多余字段 | 延迟/用量最低，覆盖类型错误 |
| `qwen3.8-flash` | `mean` 缺 `all`+`vecdim`；`diff` 缺 `k`；`reshape` 多余需求 | 覆盖缺失参数与额外需求两类模式 |

暂不纳入 `glm-5.3-flash`（`diff:k` 与 deepseek 同类，且全 16 API 用量 416,110 tokens 最高）、`doubao`（缺 `k` 与 qwen 同类）、`kimi-k3`（曾受 3 次/分钟限流与 429 影响，`zeros` 解析问题不在本批 4 API 范围内）。若本批结果不支持系统性假设，再决定是否扩展到 glm/doubao 或增加重复次数。

## 3. 执行方案（待批准后才运行）

- 沿用本地校准镜像 `arraydiff-octave-calib:20261226`（Debian Octave 7.3.0，非官方 10.1.0）、未修改官方 `/run/api_matcher.py`、`temperature=1.0`，与既有 5 模型批次保持一致。
- 使用新目录 `results/official_matcher_calib_20261226/targeted_4api_20261227/`，不覆盖既有基线结果；API key 仅从环境变量读取，日志不含 key/Authorization。
- 每个 provider 串行执行；代理硬上限 `MAX_REQUESTS=60`/provider，批次在 provider 完成后检查累计 `MAX_TOTAL_TOKENS=250000`。注意该 token 门槛是 provider 间检查，**不是单请求硬上限**；若触发上限、持续 429/502/鉴权失败或 `verified_exit_code != 0`，停止并保留日志，不自动加预算或额外重试（官方脚本内部最多 3 次尝试除外）。

建议命令（本次未执行；`OUT_BASE` 使用脚本同口径的 Windows 风格绝对路径以适配 Docker 挂载）：

```bash
ROOT_W="$(cd "$(dirname scripts/run_official_matcher_5models.sh)/.." && pwd -W)"
OUT_BASE="$ROOT_W/results/official_matcher_calib_20261226/targeted_4api_20261227" \
APIS=mean,diff,diag,reshape \
PROVIDERS=deepseek,dashscope \
MAX_REQUESTS=60 \
MAX_TOTAL_TOKENS=250000 \
bash scripts/run_official_matcher_5models.sh
```

## 4. 预算与耗时估算

以下为基于现有日志的**启发式估算**，不是平台报价，实际以账单为准：

- 单模型 `deepseek-flash` 16 API 标定中，目标 4 个 API 的实际用量为 `mean` 8 次/16,934 tokens、`diff` 5 次/8,571、`diag` 6 次/16,249、`reshape` 7 次/14,956，合计 **26 次调用 / 56,710 tokens**。
- 用现有 5 模型全量批次相对单模型批次的 token 比例外推：deepseek-flash `219,367/182,706≈1.20` → 约 68k tokens；qwen3.8-flash `305,118/182,706≈1.67` → 约 95k tokens；两模型合计约 **163k tokens**。
- 预留 30%–50% 采样波动/重试余量：约 **16–25 万 tokens**；按 10/30/50 元每百万混合单价估算约 **1.6–2.5 / 4.9–7.5 / 8.1–12.5 元**。
- 请求数预计约 40–80 次（每 provider 约 20–40 次；`MAX_REQUESTS=60` 为硬上限）。按已有成功请求平均延迟（deepseek 约 6.9 s、qwen 约 29.2 s）粗估总耗时约 10–25 分钟。

## 5. 成功标准与判定规则

**运行有效性（操作标准）**

- 8/8 模型×API 组合生成 YAML；8/8 `corresponding_numpy_api` 与官方参考一致。
- 无被 `MAX_REQUESTS` 拦截的请求；`verified_exit_code=0`；无因本批引入的 YAML 解析错误（`mean`/`diff`/`diag`/`reshape` 现有均可解析）。
- 日志与记录不含 API key/Authorization；原基线结果未被改写。

**字段级判定（科学标准）**

将每个新 YAML 同时与官方参考和该模型既有基线输出比较，逐项记录 `optional_parameters` 集合/顺序、需求名称集合/顺序、`type`、`description`，分类为：

- **稳定复现**：与基线相同的差异类别（如 `diff:k` 仍为 `static_range`、`mean` 仍缺 `all`、`diag` 仍多 `m`/`n`）。
- **未复现/改变**：该差异类别消失或变为其他类别。
- **新增**：出现基线未见的差异类别。

判定规则（仅作为预先约定，避免事后挑选）：

- 若 8 个组合中 **≥6 个**重复基线的主要差异类别，倾向支持 H1（`temperature=1.0` 下单次采样差异较稳定，应优先从模型/prompt/API 语义层面排查）；仍只作为 n=2 样本的探索性结果，不作显著性结论。
- 若多个组合出现未复现/改变，倾向支持 H2，先增加重复或采用多次采样汇总，再讨论 prompt 修改。
- 本实验不设“字段完全一致”成功线（因为不修改流程，预期原始/解析完全一致仍为 0/8 左右）；`description` 词面相似度仅作措辞统计，不作语义正确性判定。

## 6. 执行后产物与离线分析

- 产物：上述新目录下的 `run_config.json`、`llm_requests.jsonl`、`output/*.yaml`、`matcher.log`、`verified_exit_code`（均位于 gitignored 的 `results/`）。
- 执行后用现有 `scripts/analyze_official_matcher_fields.py` 的对比逻辑做离线字段级分析；执行前如需将新目录纳入脚本，应作为单独代码改动并在无 API 调用下先校验。结果与基线/官方参考并列报告，不替换 5 模型 ×16 API 主口径。
- 本次仅完成设计，尚未申请或执行任何外部 LLM 调用；若批准执行上述命令，预计外部请求约 40–80 次、约 16–25 万 tokens，按假定价约 1.6–2.5 / 4.9–7.5 / 8.1–12.5 元。
