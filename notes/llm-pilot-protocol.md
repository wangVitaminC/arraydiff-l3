# LLM 需求迁移最小试点协议（2026-12-25 冻结）

## 定位与边界

- 本试点是对官方 RQ1 需求迁移流程的**轻量单提示词近似**，不是官方 `api_matcher.py` 的完整多阶段复现：官方脚本包含 API 匹配、代码等价证明、可选参数提取、参数需求迁移和逐项代码验证等多轮 LLM 调用及 Octave/NumPy 执行；本试点用单次结构化 JSON 输出观察迁移质量与成本，不改动 fuzzer，不产生 bug 结论。
- 模型为 5 个国产 OpenAI 兼容模型的扩展验证，**不是论文原始 5 个模型**（deepseek-chat/reasoner、llama-maverick、qwen3-14B/32B）。
- 关键限制：
  - 每个 (provider, API) 只调用 1 次，`temperature=1.0`（与官方默认一致，也满足 Kimi 只允许 1 的约束）；不能据此宣称模型稳定性。
  - 评估依赖冻结参考标签；参考标签来自官方 Octave 文档与官方 RQ1 输出中跨模型一致的 NumPy 映射，属于人工/规则冻结，不是新的人工标注研究。
  - `description` 字段的语义正确性采用事后人工抽查，不纳入自动 schema 评分；其余指标完全自动计算。

## 冻结的 16 个 Octave API 与参考标签

候选 NumPy API 目录来自官方 artifact `library_data/numpy_functions.csv` + `library_data/numpy/*.yaml`，共 215 个（`numpy_functions.csv` 216 行中 1 个缺少 YAML），描述按官方 `api/helper.py` 截断为 80 字符。

| Octave API | 对应 NumPy API | 参考: 带取值的可选参数需求 |
| --- | --- | --- |
| sum | sum | dim: dynamic_range; type: static_range |
| mean | mean | dim: dynamic_range; vecdim: dynamic_range; all: static_range; outtype: static_range; nanflag: static_range |
| sort | sort | dim: dynamic_range; mode: static_range |
| conv | convolve | shape: static_range |
| zeros | zeros | class: static_range |
| ones | ones | class: static_range |
| diag | diag | （无） |
| reshape | reshape | （无） |
| transpose | transpose | （无） |
| all | all | dim: dynamic_range |
| diff | diff | k: dynamic_range; dim: dynamic_range |
| trace | trace | （无） |
| max | max | dim: dynamic_range |
| eye | eye | class: static_range |
| inv | linalg.inv | （无） |
| sin | sin | （无） |

说明：
- `corresponding_numpy_api` 在官方 RQ1 五模型已有输出中一致（缺失的 API 除外）。
- 只把“取值受约束”的可选参数计入需求评分（共 17 条）。`diag` 的 `k`、`max` 的 `y`、`zeros/ones` 的 `like` 等不视为取值范围需求；模型输出 type=`none` 不计入 precision 的预测需求。
- `conv` 的文档在 artifact YAML 中丢失了 `full/same/valid` 字面值，`mean.outtype` 的候选值在文档中也有残缺；需求类型仍可判定，但 description 抽查对这两处从宽，只检查语义方向与是否虚构约束。
- `diff.k` 不是有限枚举，也不是输入维度范围；按官方 deepseek-chat/qwen3-32B 输出口径归入 `dynamic_range`（非负整数、受数组大小/维度约束），描述检查从宽并记录这一口径选择。

## 提示词与输出 schema

- 系统提示词与用户提示词完整定义在 `scripts/llm_pilot_migrate.py`。
- 输入：官方 Octave API YAML 原文 + 215 个 NumPy 候选的 `name (description[:80])` 目录。
- 输出：严格单 JSON 对象，无 Markdown/额外文本：
  - `octave_api`: string
  - `corresponding_numpy_api`: 候选目录中的名字或 `null`
  - `parameters`: 必填参数名数组
  - `optional_parameters`: 可选参数名数组
  - `optional_parameter_requirements`: 数组，每项 `{name, type, description}`，`type` 属于 `dynamic_range|static_range|none`，需覆盖所有 `optional_parameters`
- 采样参数：`temperature=1.0`、`max_tokens=4096`、`stream=false`；网络错误/429/5xx 最多重试 3 次（初始 + 2 次退避），格式错误或 `finish_reason=length` 不重试。
- 解析顺序：直接 `json.loads` → 去除 ```json 围栏 → 提取首尾大括号；记录 `json_parse_mode`。
- schema 校验：必需键/类型、`octave_api` 与输入一致、NumPy API 必须在候选目录或为 null、requirement 名称属于 `optional_parameters`、无重名、type 枚举合法；不把“是否覆盖全部可选参数”并入 schema 合法率，而是单列覆盖率。

## 评估指标

- `schema_valid_rate`：schema 合法调用数 / 16。
- `mapping_accuracy`：`corresponding_numpy_api` 精确等于参考映射的 API 数 / 16（所有调用分母；另报 schema 合法输出的准确率）。
- 需求迁移（在 schema 合法输出上聚合）：
  - 预测需求集合 = `optional_parameter_requirements` 中 type 为 `dynamic_range` 或 `static_range` 的条目；
  - `precision = TP / 预测需求数`、`recall = TP / 17`、`F1`；
  - `type_accuracy`：命中参考名称的条目中 type 与参考一致的比例；
  - `optional_requirement_coverage`：每个 API 的 requirement 覆盖其 `optional_parameters` 的比例（描述性）。
- API/调用可靠性：HTTP 成功数、重试次数、错误、平均/最大耗时、token 用量（prompt/completion/total/reasoning，缺失则记 null）。
- 费用：以各 API 返回的 token 用量为事实数据；因未采集官方实时单价，报告给出 token 总量与按保守单价的区间估算，并明确“以各平台账单为准”。
- 人工抽查：事后聚合所有命中的 requirement description，按 Octave 文档与参考标签逐类抽查；记录通过/问题条目，不做自动语义打分。

## 调用量与费用预估（dry-run）

- 调用矩阵：5 providers × 16 APIs = **80 次请求**（每次 1 次成功调用；不含网络重试）。
- 单次提示词长度：14,992–16,591 字符，平均 15,637；按 3 字符/token 保守上界，单次输入 ≤ **5,531 tokens**。
- 每个 provider：输入 ≤ **88,496 tokens**，输出 ≤ 16 × 4096 = **65,536 tokens**。
- 全 5 家：输入 ≤ 442,480 tokens，输出 ≤ 327,680 tokens，合计 ≤ **770,160 tokens**。
- 费用：若按 10 元/百万 token 混合单价，上限约 **7.7 元**；按 30 元/百万 token，约 **23.1 元**；按 50 元/百万 token，约 **38.5 元**。这些只是保守上界，实际 flash/turbo 档单价通常更低且输出很少达到 4096；预计实际总额明显低于 20 元。以各平台账单为准。
- 时长：80 次调用并发 4，单次 10–60 秒、含失败重试预计约 **5–15 分钟**。

## 冻结标识

- `protocol.json`（`results/llm_pilot_20261225/`，gitignored）：`catalog_sha256=600c24ecd25877642e2d2de457188b0ff8d74be2c2d6f957c10f525227826dd0`，`system_prompt_sha256=8336ee9f0340034317b0d27e2784c6e50234136738344b84129f96c07125086f`。
- 实现：`scripts/llm_pilot_migrate.py`；dry-run 命令：
  `/d/Python312/python.exe scripts/llm_pilot_migrate.py --dry-run`。
- 说明：正式批量调用已于 2026-12-25 获得用户明确批准后执行；冻结协议与参数未修改，实际执行与结果见文末“执行结果”与报告 5.8 节。

## 执行结果（2026-12-25，协议冻结后）

- 批量执行：`--workers 4` 完成 5 家 × 16 API；Moonshot 初次 4 并发 12 个 API 遇到 HTTP 429，失败记录保留于 `results/llm_pilot_20261225/raw_initial_429/`，随后 `--providers moonshot --only-missing --workers 1` 单并发补齐（`diff` 经一次额外重试成功）。最终 80/80 pair HTTP 200；按保留记录估计共约 122 次 HTTP 尝试；429 无 token。
- 自动指标（主口径保持冻结的 17 条参考需求、schema 非法 API 的参考需求计入 recall 分母）：
  - schema 合法 72/80（90%）；映射正确 72/80（90%），schema 合法输出中 72/72（100%）；所有非空输出均为 direct JSON。
  - `deepseek-flash` schema 15/16、P/R/F1 0.8824/0.8824/0.8824、type 15/15；`qwen3.8-flash` 16/16、0.8333/0.8824/0.8571、15/15；`glm-5.3-flash` 14/16、0.8824/0.8824/0.8824、14/15；`doubao-seed-2-2-turbo-261215` 15/16、0.9286/0.7647/0.8387、13/13；`kimi-k3` 12/16、0.6154/0.4706/0.5333、8/8。
  - 8/80 为 `finish_reason=length` 截断（reasoning 耗尽 `max_tokens=4096`、content 空）：deepseek diag；zhipu diag/zeros；ark zeros；moonshot eye/max/mean/ones；按协议不重试。
  - 成功响应 tokens 424,752（prompt 295,182 / completion 129,570；reasoning 122,590）；按 10/30/50 元每百万混合单价约 4.25/12.74/21.24 元，以平台账单为准。
- 事后人工抽查：66 条 TP 需求描述 66/66 语义一致；1 个类型分歧（zhipu `diff.k` 判 static_range vs 冻结 dynamic_range）；13 个 FP 全属参考标签边界族（diag-extra 5、reshape-extra 5、flag-like 2、max-y 1）。
- 事后参考敏感度（不替换主口径）：若排除 `mean.all`（17 → 16），五家 P/R/F1 为 deepseek 0.8824/0.9375/0.9091、dashscope 0.8333/0.9375/0.8824、zhipu 0.8824/0.9375/0.9091、ark 0.9286/0.8125/0.8667、moonshot 0.6154/0.5000/0.5517。
- 产物：`results/llm_pilot_20261225/summary.json`、`summary.csv`、`runs.jsonl`、`description_review.txt`、`analysis_extras.json`、`raw/`、`raw_initial_429/`、`run*.log`、`summarize.log`；完整结果与解释见 `report/report.md` 5.8 节。试点本身不接 fuzzer、不产生 bug 结论。
- 下游接线验证（2026-12-25，脱网、无 LLM API 调用）：已将上述冻结 raw 结果转为参考/LLM 共识 handler 选择 spec，各运行 1 次 120 秒（两次共 64 tests、0 invalid、0 候选、14/16 API 覆盖），并做 AST 参数语法审计；官方 fuzzer 运行时不读取 requirement，仅验证接线/合规性，不改变本协议冻结口径与 37 次 fuzzer 统计，详见 `report/report.md` 5.8.1 节与 `notes/llm-pilot-fuzzer-validation.md`。

## 截断补跑记录（2026-12-26，`max_tokens=8192`；不替换冻结主口径）

- **批准与范围**：2026-12-26 用户明确批准仅补跑上述 8 条 `max_tokens=4096` 截断请求。实现上给 `scripts/llm_pilot_migrate.py` 增加可选 `--pairs provider:api` 精确选择（默认全矩阵行为不变），只对这 8 对、每家 1 次、单并发串行调用，输出到独立目录 `results/llm_pilot_rerun_8_8192_20261226/`，未改写 `results/llm_pilot_20261225/` 冻结主结果。
- **参数核对**：8 条提示词、系统提示词与 215 API 目录哈希均与原冻结协议一致；仅将单次 `max_tokens` 从 4096 提高到 8192（`temperature=1.0`、`max_attempts=3` 不变）；操作上把 timeout 从 240 s 提高到 600 s，以避免 `deepseek:diag` 原 214.7 s 的请求在新预算下被过短超时中断。8 条 prompt 合计 29,287 tokens，与事前估算一致。`protocol.json` 记录 `calls=8`、`selected_pairs=8`、`timeout_s=600`。
- **结果（8 次请求，无网络重试，最终 attempts 合计 8）**：8/8 HTTP 200、`finish_reason=stop`、schema 合法、映射正确（8/8）；0 个错误。总 token 51,028（prompt 29,287 / completion 21,741；reasoning 20,604，占 completion 94.8%），低于事前上界 94,823；按 10/30/50 元每百万 token 混合单价约 0.51/1.53/2.55 元（事前上界 0.95/2.84/4.74 元）。延迟合计 356.965 s，平均 44.621 s、最大 82.471 s（8 次串行墙钟约 6 分钟）。

| (provider, API) | finish | 延迟(s) | prompt / completion / reasoning / total tokens | schema 合法 | 映射正确 | 需求 TP/FP/FN | 需求 F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| `deepseek/diag` | stop | 9.850 | 3,639 / 2,012 / 1,870 / 5,651 | 是 | 是 | 0/1/0 | —（无参考需求） |
| `zhipu/diag` | stop | 49.347 | 3,569 / 3,299 / 3,115 / 6,868 | 是 | 是 | 0/3/0 | —（无参考需求） |
| `zhipu/zeros` | stop | 82.471 | 3,485 / 5,307 / 5,193 / 8,792 | 是 | 是 | 1/0/0 | 1.0000 |
| `ark/zeros` | stop | 58.212 | 3,847 / 3,728 / 3,657 / 7,575 | 是 | 是 | 1/0/0 | 1.0000 |
| `moonshot/eye` | stop | 38.536 | 3,627 / 2,103 / 1,975 / 5,730 | 是 | 是 | 1/0/0 | 1.0000 |
| `moonshot/max` | stop | 19.446 | 3,695 / 1,123 / 1,009 / 4,818 | 是 | 是 | 1/0/0 | 1.0000 |
| `moonshot/mean` | stop | 17.554 | 3,838 / 997 / 776 / 4,835 | 是 | 是 | 4/0/1 | 0.8889 |
| `moonshot/ones` | stop | 81.549 | 3,587 / 3,172 / 3,009 / 6,759 | 是 | 是 | 1/1/0 | 0.6667 |

- **新采样性质与关键限制**：`temperature=1.0` 下这 8 次是**新的随机采样**，不是对原截断响应的续写；原 4096 记录全部恰好生成 4096 completion/reasoning tokens 并以 `length` 结束，而补跑中 7/8 的 completion 小于 4096（997–3,728），仅 `zhipu/zeros` 为 5,307。因此补跑证明“提高上限后新采样均可完成且合法”，不能证明原截断轨迹只需略增预算即可完成，也不能把 8/8 合法当作 `max_tokens=4096` 截断率在重复采样下的稳定估计。
- **补跑需求质量**：8 条新输出共 TP 9 / FP 5 / FN 1（微平均 P/R/F1 = 0.6429/0.9000/0.7500）；5 个 FP 为 `deepseek/diag` 的 `k`（1）、`zhipu/diag` 的 `k/m/n`（3）、`moonshot/ones` 的 `like`（1），1 个 FN 为 `moonshot/mean` 缺 `all`，仍都落在原参考标签边界族，无新的明显幻觉；schema 与映射均为 8/8 正确。
- **事后敏感性（仅作描述，不替换主口径）**：若把冻结 80 对中的 8 条截断记录替换为本次 8192 新采样，逐模型需求 P/R/F1 从 `deepseek` 0.8824/0.8824/0.8824 → 0.8333/0.8824/0.8571、`qwen3.8-flash` 不变（0.8333/0.8824/0.8571）、`glm-5.3-flash` 0.8824/0.8824/0.8824 → 0.7619/0.9412/0.8421、`doubao` 0.9286/0.7647/0.8387 → 0.9333/0.8235/0.8750、`kimi-k3` 0.6154/0.4706/0.5333 → 0.7143/0.8824/0.7895；整体 schema/映射 72/80 → 80/80，微平均 P/R/F1 0.8354/0.7765/0.8049 → 0.8065/0.8824/0.8427。`deepseek` 与 `glm` 因新采样多出边界族 FP 而 precision 下降，说明 schema 合法率提高并不单调带来需求 F1 提高；由于新采样非原轨迹，这些数值也不能解释为单纯提高预算的因果效应。
- **产物**：`results/llm_pilot_rerun_8_8192_20261226/protocol.json`、`raw/`（8 条）、`summary.json`、`summary.csv`、`runs.jsonl`、`run_*.log`、`summarize.log`；完整表与敏感性见 `report/report.md` 5.8.4 节。
