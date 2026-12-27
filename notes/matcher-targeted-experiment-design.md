# 官方 api_matcher 字段级差异定向实验设计（2026-12-27，已执行）

> 状态：设计已获用户批准并于 2026-12-27 执行；首轮（run1）8/8 YAML、50 次请求、159,878 tokens、0 拦截，离线字段分析仅 3/8 复现基线全部主要结构类别。随后经用户批准追加两次重复（rep2/rep3），凑成 n=4（基线 + 3 次定向重采样）：三次分别 50/49/50 次请求、159,878/145,393/157,071 tokens，均 8/8 YAML、映射一致、0 拦截；三次逐次仅 3/8、4/8、3/8 复现基线全部主要结构类别，严格同集合 2/8、3/8、3/8；n=4 汇总中仅 `deepseek:mean` 三次重采样均严格同集合，总体仍倾向 H2（采样方差，需更多重复）。详见第 7、8 节。原设计内容保留如下。依据 `results/official_matcher_calib_20261226/field_level_analysis_20261227/field_level_report.md` 对现有 5 模型 ×16 API 共 80 个 YAML 的字段级分析。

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

## 3. 执行方案（原设计；已按批准执行）

- 沿用本地校准镜像 `arraydiff-octave-calib:20261226`（Debian Octave 7.3.0，非官方 10.1.0）、未修改官方 `/run/api_matcher.py`、`temperature=1.0`，与既有 5 模型批次保持一致。
- 使用新目录 `results/official_matcher_calib_20261226/targeted_4api_20261227/`，不覆盖既有基线结果；API key 仅从环境变量读取，日志不含 key/Authorization。
- 每个 provider 串行执行；代理硬上限 `MAX_REQUESTS=60`/provider，批次在 provider 完成后检查累计 `MAX_TOTAL_TOKENS=250000`。注意该 token 门槛是 provider 间检查，**不是单请求硬上限**；若触发上限、持续 429/502/鉴权失败或 `verified_exit_code != 0`，停止并保留日志，不自动加预算或额外重试（官方脚本内部最多 3 次尝试除外）。

执行命令（已在批准后按原设计执行；`OUT_BASE` 使用脚本同口径的 Windows 风格绝对路径以适配 Docker 挂载）：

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
- 原设计估算外部请求约 40–80 次、约 16–25 万 tokens，按假定价约 1.6–2.5 / 4.9–7.5 / 8.1–12.5 元；实际执行结果见下节。

## 7. 执行结果（2026-12-27，已获用户批准）

- **执行命令**：使用第 3 节建议命令（`OUT_BASE=.../targeted_4api_20261227`、`APIS=mean,diff,diag,reshape`、`PROVIDERS=deepseek,dashscope`、`MAX_REQUESTS=60`、`MAX_TOTAL_TOKENS=250000`，输出经 `tee` 写入 `batch.log`）；官方镜像、未修改 `/run/api_matcher.py`、prompt 与 Octave 环境均未改动。运行后新增离线分析脚本 `scripts/analyze_targeted_matcher_resampling.py`（复用既有字段级对比逻辑，无网络/LLM 调用），命令为 `/d/Python312/python.exe -I scripts/analyze_targeted_matcher_resampling.py`。
- **产物目录**：`results/official_matcher_calib_20261226/targeted_4api_20261227/`（gitignored；含 `deepseek/`、`dashscope/`、`batch.log`）与 `field_level_analysis/`（`targeted_field_summary.json`、`targeted_field_records.json`、`targeted_field_per_combo.csv`、`targeted_field_report.md`；gitignored）。既有基线输出未写入（文件 mtime 均仍为 2026-12-26）。

### 7.1 运行与预算

| provider | model | 请求 / HTTP 200 / `stop` | 非 200 / 拦截 | prompt / completion / reasoning / total tokens | 成功延迟合计 / 均值 / 最大 (s) | YAML / 可解析 / 映射一致 | `verified_exit_code` |
|---|---|---:|---:|---|---:|---:|---:|
| `deepseek` | `deepseek-flash` | 26 / 26 / 26 | 0 / 0 | 30,849 / 30,541 / 29,706 / 61,390 | 133.675 / 5.141 / 18.725 | 4 / 4 / 4 | 0 |
| `dashscope` | `qwen3.8-flash` | 24 / 24 / 24 | 0 / 0 | 31,559 / 66,929 / 66,070 / 98,488 | 798.546 / 33.273 / 116.393 | 4 / 4 / 4 | 0 |
| **合计** | — | **50 / 50 / 50** | **0 / 0** | **62,408 / 97,470 / 95,776 / 159,878** | **932.221 / — / —** | **8 / 8 / 8** | 两 provider 均 0 |

- 两 provider 的 `host_exit_code=0`、`matcher_exit_code=0`、`verified_exit_code=0`；`batch.log` 记录 `BATCH_DONE overall_status=0 cumulative_tokens=159878`，未触发 25 万 tokens 门槛（159,878 ≤ 250,000），0 次被 `MAX_REQUESTS` 拦截，无 429/502/鉴权失败。成功请求时间 2026-12-27 03:55:38–03:57:51 UTC（DeepSeek）与 03:57:57–04:10:51 UTC（DashScope）；两个 `octave_api_*.csv` 均仅表头。
- 实际 159,878 tokens（略低于事前约 16–25 万估算），按 10/30/50 元每百万混合单价约 **1.60 / 4.80 / 7.99 元**（以平台账单为准）；5 模型批次及本批累计 1,681,629 tokens，官方 `api_matcher.py` 真实调用累计 1,869,054 tokens。

### 7.2 字段级判定

| 模型 | API | 基线主要结构类别 | 新采样主要结构类别 | 复现全部 / 同集合 | 判定 |
|---|---|---|---|---|---|
| `deepseek-flash` | `mean` | `optional_missing:all`, `req_missing:all`, `req_order_changed` | 同左 | 是 / 是 | 稳定同集合 |
| `deepseek-flash` | `diff` | `req_type_mismatch:k` | `req_type_mismatch:k`, `req_order_changed` | 是 / 否 | `diff:k` 类型差异稳定复现，另新增需求顺序差异（`dim,k` vs `k,dim`） |
| `deepseek-flash` | `diag` | `optional_extra:m,n`, `req_extra:k,m,n`, `requirements_presence_changed` | `optional_extra:m,n`, `req_extra:n`, `requirements_presence_changed` | 否 / 否 | 部分改变：`req_extra:k,m` 消失，仍多可选参数 `m/n` 与需求 `n` |
| `deepseek-flash` | `reshape` | `optional_extra:m,n,…`, `optional_presence_changed` | 同左 | 是 / 是 | 稳定同集合 |
| `qwen3.8-flash` | `mean` | `optional_missing:all,vecdim`, `req_missing:all,vecdim`, `req_order_changed` | `optional_missing:all`, `req_missing:all`, `req_order_changed` | 否 / 否 | `vecdim` 缺失消失（新采样补回），仍缺 `all` 且需求顺序不同 |
| `qwen3.8-flash` | `diff` | `req_missing:k` | `req_type_mismatch:k` | 否 / 否 | 缺 `k` 消失但变为 `k` 类型 `static_range` 不匹配（改变类别） |
| `qwen3.8-flash` | `diag` | `optional_extra:m,n`, `req_extra:k`, `requirements_presence_changed` | `req_extra:k`, `requirements_presence_changed` | 否 / 否 | 可选参数 `m,n` 多出消失，仍多需求 `k` |
| `qwen3.8-flash` | `reshape` | `optional_extra:m,n,...`, `optional_presence_changed`, `req_extra:n,m,...`, `requirements_presence_changed` | `optional_extra:m,n,…`, `optional_presence_changed`, `req_extra:…`, `requirements_presence_changed` | 否 / 否 | 多出需求 `n,m` 消失；省略号从 ASCII `...` 变为 Unicode `…` |

- **预注册规则结果**：8 个组合中仅 **3/8** 复现基线全部主要结构类别（`deepseek-flash` 的 `mean`/`diff`/`reshape`，`qwen3.8-flash` 0/4），严格类别集合相同仅 **2/8**（`deepseek-flash` 的 `mean`/`reshape`）；未达到 ≥6/8 的 H1 阈值，倾向支持 **H2（采样方差，需更多重复或多次采样汇总）**。分模型：DeepSeek 3/4 复现全部、2/4 同集合；DashScope 0/4、0/4。
- **解释边界**：上述类别按字段名/值精确比较，Unicode `…` 与 ASCII `...` 记为不同名称；即使把两种省略号视为同一变体，`qwen3.8-flash:reshape` 仍丢失需求 `n,m`，且 `deepseek:diag`、`qwen:mean/diff/diag` 的主要类别也发生改变，复现全部类别仍不足 6/8，H2 倾向不变。原始文本完全一致 **0/8**、解析后字典完全一致 **0/8**（符合设计预期，且设计未设该成功线）；`description` 措辞差异仅作统计，不作语义判定。该强制复采样结果仍是 n=2（基线 + 本次）探索性证据，不作显著性结论，不修改既有 5 模型 ×16 API 主口径，也不产生新 bug 结论。
- **成功标准与安全检查**：8/8 YAML 生成且全部可解析、8/8 `corresponding_numpy_api` 与官方参考一致；0 次被上限拦截；两 provider `verified_exit_code=0`；无新增 YAML 解析错误；对结果目录 31 个文件扫描，敏感鉴权前缀/头字段模式 0 命中，`DEEPSEEK_API_KEY` 与 `DASHSCOPE_API_KEY` 环境变量值出现 0 次；JSONL 50 行全部合法且无鉴权类字段。既有主口径、官方 artifact 与基线输出未被改写。

## 8. 追加重复至 n=4（2026-12-27，经用户批准）

- **批准与预算**：用户明确指示“再跑两次，凑到 n=4”，批准在 run1 后追加两次同流程重复。事前按每轮约 16 万 tokens 量级估算，两次合计约 32 万 tokens，按 10/30/50 元每百万约 3.20/9.60/15.98 元；未增加 API 预算上限之外的重试或额外调用。
- **执行命令**（两次串行、输出目录独立且 gitignored；沿用校准镜像、未修改官方 `/run/api_matcher.py` 与 `temperature=1.0`）：

```bash
cd "/d/paper reproduction/arraydiff-l3" && set -o pipefail && ROOT_W="$(cd "$(dirname scripts/run_official_matcher_5models.sh)/.." && pwd -W)" && OUT2="$ROOT_W/results/official_matcher_calib_20261226/targeted_4api_20261227_rep2" && OUT3="$ROOT_W/results/official_matcher_calib_20261226/targeted_4api_20261227_rep3" && mkdir -p "$OUT2" && echo "=== REP2 START $(date -u +%FT%TZ) ===" && APIS=mean,diff,diag,reshape PROVIDERS=deepseek,dashscope MAX_REQUESTS=60 MAX_TOTAL_TOKENS=250000 OUT_BASE="$OUT2" bash scripts/run_official_matcher_5models.sh 2>&1 | tee "$OUT2/batch.log" && echo "=== REP2 DONE $(date -u +%FT%TZ) ===" && mkdir -p "$OUT3" && echo "=== REP3 START $(date -u +%FT%TZ) ===" && APIS=mean,diff,diag,reshape PROVIDERS=deepseek,dashscope MAX_REQUESTS=60 MAX_TOTAL_TOKENS=250000 OUT_BASE="$OUT3" bash scripts/run_official_matcher_5models.sh 2>&1 | tee "$OUT3/batch.log" && echo "=== REP3 DONE $(date -u +%FT%TZ) ==="
```

- **批次运行结果**：rep2 于 04:25:01–04:38:20 UTC 运行，49 次请求全部 HTTP 200/`stop`、0 非 200、0 拦截，145,393 tokens，8/8 YAML 且 8/8 可解析、映射一致，两 provider `verified_exit_code=0`；rep3 于 04:38:20–04:53:18 UTC 运行，50 次请求全部 HTTP 200/`stop`、0 非 200、0 拦截，157,071 tokens，8/8 YAML 且 8/8 可解析、映射一致，两 provider `verified_exit_code=0`。两次 `batch.log` 均记录 `BATCH_DONE overall_status=0`，未触发 25 万 tokens 门槛或 `MAX_REQUESTS` 拦截。

| 样本 | provider / model | 请求 / HTTP 200 / `stop` | prompt / completion / reasoning / total tokens | 成功延迟合计 / 均值 / 最大 (s) | YAML / 可解析 / 映射一致 |
|---|---|---:|---|---:|---:|
| run1 | `deepseek` / `deepseek-flash` | 26 / 26 / 26 | 30,849 / 30,541 / 29,706 / 61,390 | 133.675 / 5.141 / 18.725 | 4 / 4 / 4 |
| run1 | `dashscope` / `qwen3.8-flash` | 24 / 24 / 24 | 31,559 / 66,929 / 66,070 / 98,488 | 798.546 / 33.273 / 116.393 | 4 / 4 / 4 |
| rep2 | `deepseek` / `deepseek-flash` | 26 / 26 / 26 | 30,849 / 30,950 / 30,096 / 61,799 | 144.362 / 5.552 / 36.295 | 4 / 4 / 4 |
| rep2 | `dashscope` / `qwen3.8-flash` | 23 / 23 / 23 | 30,776 / 52,818 / 51,921 / 83,594 | 637.536 / 27.719 / 193.407 | 4 / 4 / 4 |
| rep3 | `deepseek` / `deepseek-flash` | 27 / 27 / 27 | 32,507 / 34,803 / 33,898 / 67,310 | 152.018 / 5.630 / 40.589 | 4 / 4 / 4 |
| rep3 | `dashscope` / `qwen3.8-flash` | 23 / 23 / 23 | 30,776 / 58,985 / 58,117 / 89,761 | 732.800 / 31.861 / 135.644 | 4 / 4 / 4 |
| **追加两次合计** | — | **99 / 99 / 99** | **124,908 / 177,556 / 174,032 / 302,464** | **1,666.716 / — / —** | **16 / 16 / 16** |
| **三次重采样合计** | — | **149 / 149 / 149** | **187,316 / 275,026 / 269,808 / 462,342** | **2,598.937 / — / —** | **24 / 24 / 24** |

- **费用与累计**：追加两次实际 302,464 tokens（低于约 32 万估算），按 10/30/50 元每百万约 **3.02/9.07/15.12 元**；三次定向重采样合计 462,342 tokens（约 4.62/13.87/23.12 元；以平台账单为准）。5 模型批次及全部定向重采样累计 1,984,093 tokens（约 19.84/59.52/99.20 元），连同单 API/单模型官方 `api_matcher.py` 累计 2,171,518 tokens（约 21.72/65.15/108.58 元）。
- **离线分析命令**（无网络/LLM 调用）：对 rep2/rep3 分别运行既有单批分析器，再用新增汇总脚本合并 n=4：

```bash
/d/Python312/python.exe -I scripts/analyze_targeted_matcher_resampling.py --target-dir results/official_matcher_calib_20261226/targeted_4api_20261227_rep2 --output-dir results/official_matcher_calib_20261226/targeted_4api_20261227_rep2/field_level_analysis
/d/Python312/python.exe -I scripts/analyze_targeted_matcher_resampling.py --target-dir results/official_matcher_calib_20261226/targeted_4api_20261227_rep3 --output-dir results/official_matcher_calib_20261226/targeted_4api_20261227_rep3/field_level_analysis
/d/Python312/python.exe -I scripts/aggregate_targeted_matcher_n4.py
```

- **n=4 汇总结果**：每个组合为基线 + run1 + rep2 + rep3 共 4 次观测，8 组合共 32 个组合×观测；三次重采样共 24 个组合×观测。逐次预注册判定仍均未达到 ≥6/8 阈值（复现全部基线主要类别：run1 3/8、rep2 4/8、rep3 3/8；严格同集合：run1 2/8、rep2 3/8、rep3 3/8），标签均为 `H2_sampling_variance_or_more_repeats_needed`。24 个重采样观测中复现全部 10/24、严格同集合 8/24。

| 模型 | API | 基线类别数 | run1 / rep2 / rep3 类别数 | 复现全部次数 | 严格同集合次数 | n=4 稳定性摘要 |
|---|---|---:|---|---:|---:|---|
| `deepseek-flash` | `mean` | 3 | 3 / 3 / 3 | 3/3 | 3/3 | 三次均严格同集合，n=4 唯一集合不变组合 |
| `deepseek-flash` | `diff` | 1 | 2 / 1 / 1 | 1/3 | 0/3 | `k` 类型差异仅 run1 复现；rep2/rep3 为缺 `k`，类别不稳定 |
| `deepseek-flash` | `diag` | 6 | 4 / 4 / 4 | 0/3 | 0/3 | 三次均保留 `m/n` 多出与 presence 变化，但新增需求集合在 `k`/`n` 间变化，未复现完整基线 |
| `deepseek-flash` | `reshape` | 4 | 4 / 6 / 4 | 3/3 | 2/3 | 基线类别三次均复现；rep2 额外多出需求 `…` 与 presence 变化 |
| `qwen3.8-flash` | `mean` | 5 | 3 / 5 / 4 | 1/3 | 1/3 | 仅 rep2 严格同集合；全集合缺 `all` 持续，`vecdim` 缺失 2/3、顺序变化 2/3 |
| `qwen3.8-flash` | `diff` | 1 | 1 / 1 / 1 | 2/3 | 2/3 | rep2/rep3 缺 `k`；run1 为 `k` 类型不匹配 |
| `qwen3.8-flash` | `diag` | 4 | 2 / 2 / 2 | 0/3 | 0/3 | 三次重采样彼此一致（`req_extra:k` + presence 变化），但均缺基线多出的可选 `m/n`，0/3 复现完整基线 |
| `qwen3.8-flash` | `reshape` | 8 | 6 / 8 / 7 | 0/3 | 0/3 | 三次均未复现完整基线；需求 `m/n` 与省略号变体在重采样间变化，0/3 严格同集合 |

- **n=4 稳定性归纳**：三次重采样均严格同集合仅 `deepseek:mean`（1/8）；三次均复现基线全部类别为 `deepseek:mean`、`deepseek:reshape`（2/8）；部分复现（1–2/3）为 `deepseek:diff`、`dashscope:mean`、`dashscope:diff`（3/8）；三次均未复现全部基线类别为 `deepseek:diag`、`dashscope:diag`、`dashscope:reshape`（3/8）。三次重采样集合彼此完全相同仅 `deepseek:mean`、`dashscope:diag`（2/8），而 n=4 中 7/8 组合类别集合发生变化。分模型 12 个重采样观测：DeepSeek 复现全部 7/12、严格同集合 5/12；DashScope 3/12、3/12。
- **省略号归一化敏感性**：将 Unicode `…` 与 ASCII `...` 视为同一名称后，24 个重采样观测中复现全部 11/24、严格同集合 9/24；逐次复现全部为 run1 3/8、rep2 5/8、rep3 3/8；三次均严格同集合仍仅 `deepseek:mean`。没有样本达到 ≥6/8 阈值，H2 倾向不变。
- **校验与安全检查**：rep2/rep3 各 31 个文件，JSONL 26+23 与 27+23 行全部合法且均为 HTTP 200、`blocked=0`，无鉴权类字段；各 provider 退出码均 0，YAML 各 4/4 解析且映射一致；结果目录与 n=4 汇总目录敏感鉴权前缀/头字段模式及环境变量值命中 0；`key_env` 仅作为 `run_config.json`/嵌入摘要中的变量名元数据出现；既有 DeepSeek/DashScope 基线输出与官方参考文件 mtime 未变。`scripts/aggregate_targeted_matcher_n4.py` 已通过 `py_compile`；结果写入 `results/official_matcher_calib_20261226/targeted_4api_n4_analysis_20261227/`（gitignored）。
- **解释边界**：n=4 仍仅覆盖 2 个国产模型 ×4 API，每组合共 4 次观测，是探索性重复采样证据，不作显著性结论、不估计稳定方差；不改变既有 5 模型 ×16 API 主口径，不产生新 bug 结论，也不据此调整 prompt。`description` 措辞差异仍未计入主要结构类别。
