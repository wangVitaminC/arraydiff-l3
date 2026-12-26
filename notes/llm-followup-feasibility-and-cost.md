# LLM 后续动作：可行性与成本估算及动作 A/B 标定结果（2026-12-26）

> 第 2–3 节为执行前的只读可行性与成本估算；动作 A（8 条截断补跑）已于 2026-12-26 获用户明确批准并执行，实际结果见 2.4 节与 `report/report.md` 5.8.4 节。动作 B（官方 `api_matcher.py`）已于 2026-12-26 获批准完成 `deepseek-flash` × `sin` 单 API 真实标定（3 次外部调用、4,719 tokens）和 `deepseek-flash` ×16 API 单模型批量标定（86 次调用、182,706 tokens），5 模型 ×16 API 批量仍未执行，官方 artifact 未修改；同日前置完成 Octave 校准镜像与单 API 离线 stub dry-run（无外部 LLM 调用），见第 3 节末尾小节。所有金额均为按假设混合单价换算的估计，不是平台实时报价，实际以平台账单为准。

## 1. 范围

两项待批动作（其中动作 A 已完成）：

1. 仅重跑 2026-12-25 最小试点中因 `max_tokens=4096` 截断的 8 个 `(provider, octave_api)` 请求，观察提高推理预算后能否得到合法 JSON（**已完成，8 次调用**）。
2. 评估使用官方多阶段 `api_matcher.py` 对同一 16 个 Octave API 跑 5 个国产模型（或论文原始模型）的可行性与成本（**5 模型 ×16 API 批量未执行；单 API `deepseek-flash` × `sin` 与单模型 `deepseek-flash` ×16 API 已于 2026-12-26 完成真实标定**）。

## 2. 动作 A：重跑 8 个被截断请求（已完成）

### 2.1 事实基础

- 截断记录共 8 个：`deepseek/diag`、`zhipu/diag`、`zhipu/zeros`、`ark/zeros`、`moonshot/eye`、`moonshot/max`、`moonshot/mean`、`moonshot/ones`。
- 8 条记录均 `finish_reason=length`、`content` 为空、`completion_tokens=4096`，`reasoning_tokens=4096` 左右，`reasoning_content` 字符数 7,108–20,101。
- 8 条提示词 `prompt_tokens` 合计 29,287；原始 80 对总用量 424,752 tokens，其中 completion 129,570、reasoning 122,590（占 completion 94.6%）。各 provider 推理风格差异很大，不能用统一长度推断补齐所需 token 数。

### 2.2 调用量与费用上界（事前估算）

按每个 `(provider, octave_api)` 仅补 1 次请求、不自动重试 `length`、`temperature=1.0`、单次 `max_tokens=8192` 计算：

- 请求数：8 次；prompt 约 29,287 tokens；completion 上界 8 × 8192 = 65,536；总 token 上界 94,823。
- 按 10 / 30 / 50 元每百万 token 混合单价，估算上界约 **0.95 / 2.84 / 4.74 元**。
- 若把上限提高到 `max_tokens=16384`，completion 上界 131,072，总 token 上界 160,359，估算上界约 **1.60 / 4.81 / 8.02 元**。

实际费用通常低于上界，但 reasoning 模型可能继续在更高上限下大量推理；若仍截断，建议只记录失败，不做多轮加码重试，避免无界成本。

### 2.3 时长与操作风险（事前）

- 8 条截断记录原始耗时合计约 868 秒（约 14.5 分钟，单条 74.6–214.7 秒）；提高上限后单条可能更长。并发 2–4 预计约 5–10 分钟，但 Moonshot 在 4 并发下曾触发 429，建议最多 2 并发或按 provider 串行。
- 需固定模型名、协议和输入内容，建议保存为独立目录（如 `results/llm_pilot_rerun_8_*/`），不改写原 `results/llm_pilot_20261225/` 的冻结主结果；事后只能作为“提高预算后的敏感性/截断归因”单独报告，不替换 `max_tokens=4096` 主口径。
- dry-run 字段与 `--only-missing` 不足以直接筛出这 8 对，执行前需在脚本副本中增加明确的 8 对列表/dry-run 预览，并核对不会重跑其余 72 对；是否修改脚本及执行调用均需用户明确批准。

### 2.4 执行结果（2026-12-26，已获批准）

- **执行方式**：为 `scripts/llm_pilot_migrate.py` 增加 `--pairs provider:api` 精确选择，dry-run 确认 `selected_pairs=8` 且提示词/系统提示词/目录哈希与原冻结协议一致；仅改 `max_tokens=8192`（`temperature=1.0`、最多 3 次尝试不变），操作 timeout 设为 600 s，单并发串行执行。输出位于独立目录 `results/llm_pilot_rerun_8_8192_20261226/`，原 `results/llm_pilot_20261225/` 未被改写。
- **实际总量**：恰好 8 次 API 请求，最终 attempts 合计 8、0 次网络重试、0 个错误；8/8 HTTP 200、`finish_reason=stop`、schema 合法、映射正确。总 token **51,028**（prompt 29,287 / completion 21,741；reasoning 20,604，占 completion 94.8%），低于上界 94,823；按 10/30/50 元每百万混合单价约 **0.51 / 1.53 / 2.55 元**（事前上界 0.95/2.84/4.74 元）。8 次延迟合计 356.965 s，平均 44.621 s、最大 82.471 s。
- **逐条结果**：

| (provider, API) | finish | 延迟(s) | prompt / completion / reasoning / total | schema | 映射 | 需求 TP/FP/FN |
|---|---|---:|---:|---:|---:|---:|
| `deepseek/diag` | stop | 9.850 | 3,639 / 2,012 / 1,870 / 5,651 | 是 | 是 | 0/1/0 |
| `zhipu/diag` | stop | 49.347 | 3,569 / 3,299 / 3,115 / 6,868 | 是 | 是 | 0/3/0 |
| `zhipu/zeros` | stop | 82.471 | 3,485 / 5,307 / 5,193 / 8,792 | 是 | 是 | 1/0/0 |
| `ark/zeros` | stop | 58.212 | 3,847 / 3,728 / 3,657 / 7,575 | 是 | 是 | 1/0/0 |
| `moonshot/eye` | stop | 38.536 | 3,627 / 2,103 / 1,975 / 5,730 | 是 | 是 | 1/0/0 |
| `moonshot/max` | stop | 19.446 | 3,695 / 1,123 / 1,009 / 4,818 | 是 | 是 | 1/0/0 |
| `moonshot/mean` | stop | 17.554 | 3,838 / 997 / 776 / 4,835 | 是 | 是 | 4/0/1 |
| `moonshot/ones` | stop | 81.549 | 3,587 / 3,172 / 3,009 / 6,759 | 是 | 是 | 1/1/0 |

- **限制与解释**：`temperature=1.0` 下这是 8 次新采样，不是原截断轨迹的续写；7/8 新采样 completion 小于 4096，仅 `zhipu/zeros` 为 5,307（原 4096 记录均恰好写满 4096 reasoning tokens 后 `length` 结束）。因此只能表述为“提高预算后新采样全部完成且合法”，不能推断原截断响应只需略增 token 即可继续，也不能把 8/8 合法当作重复采样下的稳定截断率。补跑 8 条需求合计 TP 9 / FP 5 / FN 1（FP/FN 仍均属参考标签边界族）。若将这 8 条新采样事后替换原 80 对中的截断记录（不替换冻结主口径），整体 schema/映射 72/80 → 80/80，微平均需求 P/R/F1 0.8354/0.7765/0.8049 → 0.8065/0.8824/0.8427；详见 `notes/llm-pilot-protocol.md` 补跑记录与 `report/report.md` 5.8.4 节。
- **产物**：`results/llm_pilot_rerun_8_8192_20261226/`（`protocol.json`、`raw/`、`summary.json`、`summary.csv`、`runs.jsonl`、`run_*.log`、`summarize.log`）；密钥仅从环境变量读取，日志与记录不含明文 key。

## 3. 动作 B：官方 `api_matcher.py` 可行性与成本（单 API 与单模型 16 API 真实标定已执行，5×16 批量未执行）

### 官方流程结构（只读源码检查）

检查对象为 `results/llm_pilot_ref/api_matcher.py`（官方文件副本，共 994 行，8 处 `OpenAI()` 调用）：

1. `get_numpy_api_name_from_octave_api`：每个 Octave API 1 次映射调用；失败重试至多 3 次。
2. `prove_numpy_octave_api_match`：生成两侧代码并调用 `check_octave_numpy_equivalent`，后者执行 `python run.py` 与 `octave-cli run.m`；代码解析失败、执行失败或不一致均视为失败并重试至多 3 次。
3. `get_octave_api_optional_parameters`：提取 Octave 可选参数；失败重试至多 3 次。
4. 对匹配后的 NumPy API 过滤官方 `optional_parameter_requirement.yaml`：每个需求调用 `get_numpy_api_optional_parameter_requirement_from_octave_api`；若找到对应 Octave 参数，再调用 `prove_numpy_octave_api_parameter_match`（同样含代码执行与至多 3 次重试）。
5. 对其余未匹配的 Octave 可选参数调用 `get_octave_api_parameter_requirement`；失败重试至多 3 次。
6. 未在首轮成功处理的 API 进入第二轮 `is_non_array_manipulation_api`（至多 3 次）；仍未排除的非数组 API 可能再触发 `identify_shared_signature`（至多 3 次）。

注意：
- **必须显式传入 `--octave-apis` 限定 16 个 API**：源码第 729–737 行在参数为空时会自动遍历 `library_data/octave` 下全部 YAML（本地参考数据约 1,546 个文件），而不是只处理空列表；一旦运行未改脚本且漏传参数，会触发全量 API 的大规模调用。建议先复制/隔离到 results 工作目录并在命令中写死 16 个 API 名称。
- 官方脚本使用 `OpenAI()` 客户端默认配置读取环境变量 `OPENAI_API_KEY` / `OPENAI_BASE_URL`，没有内置多 provider 路由；`--model-name` 只改变模型名（默认 `deepseek-chat`）。若接 5 家国产 API，需要对每家分别设置环境变量/运行，属于“官方脚本流程 + 国产模型”的近似扩展，**不是论文原始 5 个模型的严格 RQ1 复现**。
- 官方脚本未设置 `max_tokens` 或请求 timeout；对长推理模型可能产生较长输出、解析失败和费用波动，重试会进一步放大用量。执行前若有用量护栏需求，应先讨论是否允许在副本中加 token 上限/调用记录包装器，而不是把未改脚本直接放大到 5 家全量。

### 16 个 API 的调用量估算

按 `optional_parameter_requirement.yaml` 统计，16 个映射后的 NumPy API 共有 12 条官方需求（`sum/mean/sort/conv/zeros/ones/all/max/eye/reshape` 各 1，`trace` 2；`diag/diff/inv/sin/transpose` 为 0）。若 `trace` 提取不到可选参数会跳过参数需求阶段，其余 10 条需求进入映射；每个映射成功还需 1 次参数证明。

首轮全部一次成功的**最低**请求量（单个模型）：

- 映射 16 + API 等价证明 16 + 可选参数提取 16 = 48；
- 10 条 NumPy 参数需求映射 10 + 可能参数证明 ≤10；
- 对未匹配 Octave 可选参数的需求提取：试点从 16 个 API 提取到的可选参数最多合计约 26 个（不同模型输出有 0–4 个/API 的波动）；扣掉已被需求证明消费的参数后，估计约 10–20 次；
- 合计约 **80–95 次/模型**（假设全部一次成功）；5 个模型约 **400–475 次**。若 20%–50% 的阶段触发重试，约 **500–800 次**。理论上若所有阶段都重试到上限 3 次，5 个模型可达到约 1,300–1,500 次（含第二轮的少量调用）；实际取决于模型格式遵循能力和代码执行成功率。

> 注：以上是 2026-12-25 标定前的初步估算；2026-12-26 完成官方脚本静态清点与离线 dry-run 后，已在下一节将单模型基线修订为 **77–90 次**（5 个模型约 460–675 次含重试），费用量级修订为 6–20 / 18–60 / 30–100 元。

### 费用量级

官方调用输入长度因阶段而异：映射阶段包含 215 个 NumPy API 目录（与试点接近），等价证明/参数阶段主要包含两份 YAML，输出多为短 JSON 或代码。官方脚本不设 `max_tokens`，且推理模型输出不确定性高，无法像动作 A 那样给出可靠硬上界。仅作数量级参考：

- 若 500 次调用平均 3,000 tokens/次，总约 1.5M tokens；
- 若 1,200 次调用平均 4,000 tokens/次，总约 4.8M tokens；
- 按 10 / 30 / 50 元每百万混合单价，粗略约 **15–48 / 45–144 / 75–240 元**。该区间不是承诺上界，必须在实跑前用单 API 标定实际 token/调用数，并设置明确的总预算与停止条件。

### 当前环境阻塞与前置条件（2026-12-25 初始检查）

只读检查结果：

- 本机未安装 `octave-cli` / `octave`（`command -v` 均未找到）；官方 Docker 镜像 `arraydiff-numpy-222-1264:latest` 内也**没有** `octave-cli` / `octave`，但存在 `/run/artifact/npy-matlab-master` 与 `/run/library_data`。
- 本机 `python` 指向 `/d/Python312/python`，已有 `numpy`、`openai 2.38.0`、`yaml`；`run_numpy_code` 的 `python run.py` 可执行，但 `run_octave_code` 会因缺少 `octave-cli` 在替换阶段失败。届时每个 API 的等价证明最多重试 3 次仍失败，既浪费调用也无法产生有效匹配结果。
- 因此当时官方多阶段流程**不具备端到端运行条件**；仅执行映射/参数文本阶段得到的结果不能代表官方流程。

建议的 go/no-go 顺序（每一步都需明确批准）：

1. 先只做动作 A（8 次请求，`max_tokens=8192`），确认截断补齐效果与账单。
2. 若继续官方流程，先补齐 Octave 运行环境（如新建/修改本地测试镜像或安装 Octave CLI），用 1 个 API 验证 `octave-cli run.m` + `npy-matlab` 的保存/比较链路，不调用 LLM。
3. 再选 1 家模型 × 1–2 个 API 做调用标定（记录实际调用数、tokens、失败阶段），据此更新预算；经批准后才扩展到 5 家 × 16 API。
4. 全程 API key 只从环境变量读取，不写入脚本、日志、笔记或 git；输出写入独立 results 目录。

### 2026-12-26 单 API 前置标定（离线 dry-run，无外部 LLM 调用）

- **环境补齐**：新增 `scripts/octave_calib.Dockerfile`，基于原有 `arraydiff-numpy-222-1264:latest`（未修改旧镜像）安装 Debian bookworm `octave 7.3.0-2`（`--no-install-recommends`，约 139.6 MiB 下载），构建本地镜像 `arraydiff-octave-calib:20261226`（4.89 GB）；容器内 `/usr/bin/octave-cli` 可用。注意：这是 Debian Octave 7.3.0，不是官方 `llm.Dockerfile` 源码编译的 Octave 10.1.0，只能证明前置链路可运行，不宣称复现官方 Octave 版本环境。
- **离线验证**：新增 `scripts/octave_matcher_stub.py`（本地 OpenAI 兼容桩），对 `sin` 的映射、API 等价证明、可选参数提取三个阶段返回固定响应。在容器内运行未修改的官方 `/run/api_matcher.py --octave-apis sin --model-name stub-model --temperature 1.0`，设置 `OPENAI_BASE_URL=http://127.0.0.1:18080/v1` 和占位 `OPENAI_API_KEY`，输出写入 `results/official_matcher_calib_20261226/`（gitignored）。结果：3 次本地 loopback stub 请求、0 外部 LLM 调用，脚本输出 `The two APIs are proved to be equivalent`，生成 `sin.yaml` 与官方 `rq1/deepseek-chat/exp_1/sin.yaml` 一致；`octave_api_not_handle.csv` 与 `octave_api_non_array.csv` 仅表头，`run_path` 临时目录已清理。stub 日志三次 prompt 字符数为 13,843 / 3,417 / 994（合计 18,254），请求均未设置 `max_tokens`、`temperature=1.0`。
- **调用量细化（按官方 16 API 列表、官方模板与 YAML、官方 `deepseek-chat` 参考输出静态估算，不是实测账单）**：
  - 已验证 `sin` 最少 3 次调用（映射、API 等价证明、可选参数提取；`sin` 无官方参数需求）。
  - 16 个 API 首轮固定 3×16=48 次调用，对应 prompt 共 327,031 字符（按 3 字符/token 保守 ≤109,010 tokens；按冻结试点实际 4.24 字符/token 约 77,130 tokens）。
  - 按官方 `deepseek-chat` 参考输出（20 个可选参数、12 条官方需求，其中 9 个带可选参数的 API 进入需求阶段），参考流程合计约 77 次调用（48 基础 + 9 参数需求映射 + 9 参数证明 + 11 其余可选参数需求），prompt 约 412,712 字符（≈97,338 tokens @4.24 字符/token，≤137,571 tokens @3 字符/token）。不同模型可选参数数量不同（试点最多约 26 个）时约 77–90 次/模型；含 20%–50% 重试约 92–135 次/模型，5 家约 460–675 次；若各阶段均重试到上限 3 次，理论上限约 1,155–1,350 次（5 家）。前文“80–95 次/模型、5 家 400–800 次”是保守粗估，修订为上述区间。
  - 费用：仅输入 token 5 家约 0.49–0.69M（按 4.24 字符/token 至 3 字符/token），含 20%–50% 重试约 0.58–1.03M；官方脚本无 `max_tokens`/timeout，推理模型输出可能显著增加总 tokens。按输入+输出/推理总计约 0.6–2.0M、10/30/50 元每百万混合单价，粗估约 6–20 / 18–60 / 30–100 元；若推理输出多或重试接近上限，仍可能落入前文 15–48 / 45–144 / 75–240 元区间。单 API `sin` 真实标定实际 3 次调用、总 4,719 tokens（prompt 4,487 / completion 232，含 reasoning 125），实测 prompt token 与字符比约 4.07 字符/token；按此对 16 API 静态字符数外推，基础 48 次约 80,400 prompt tokens、参考 77 次流程约 101,450 prompt tokens（仅单 API 标定点外推，非账单）。
- **真实单 API 标定（2026-12-26，已获用户批准并执行）**：在隔离目录 `results/official_matcher_calib_20261226/real_sin/` 使用官方 `/run/api_matcher.py --octave-apis sin --model-name deepseek-flash --temperature 1.0`，通过新增的仅回环转发代理 `scripts/openai_usage_proxy.py` 转发到 `https://api.deepseek.com/v1`，代理强制最多 3 次外部请求并记录请求元数据与响应 `usage`（不记录 key/Authorization）。结果：退出码 0，3/3 次 HTTP 200、`finish_reason=stop`、0 重试、无第 4 次外部请求；逐次 prompt chars/tokens：13,843/3,193、3,417/1,040、994/254；completion tokens 20/145/67（其中 reasoning 18/42/65）；总计 prompt 4,487 + completion 232 = **4,719 tokens**，延迟 0.509/1.032/0.853 s。按 10/30/50 元每百万混合单价约 0.05/0.14/0.24 元（以平台账单为准）。官方脚本判定 NumPy `sin` 与 Octave `sin` 等价，可选参数 `[]`，输出 `sin.yaml` 与官方 `rq1/deepseek-chat/exp_1/sin.yaml` 完全一致；`run_path` 无残留，日志与记录不含鉴权信息。该结果只覆盖 `deepseek-flash` 单个 `sin` API、`temperature=1.0` 单次采样，不能直接当作其他 15 个 API 或其他模型的账单上界。
- **单模型 16 API 批量标定（2026-12-26，已获批准并执行）**：在 `results/official_matcher_calib_20261226/real_16api/` 对 16 个 API（`sum/mean/sort/conv/zeros/ones/diag/reshape/transpose/all/diff/trace/max/eye/inv/sin`）运行未修改官方 `/run/api_matcher.py --model-name deepseek-flash --temperature 1.0`，经仅回环转发代理设置 `--max-requests 270` 硬上限并记录 usage（不记录 key/Authorization）。实际 86 次外部请求，0 次被上限拦截、86/86 HTTP 200、86/86 `finish_reason=stop`、0 重试；构成为基础 48（16 映射 + 16 API 等价证明 + 16 可选参数提取）+ NumPy 参数需求映射 10 + 参数证明 5 + 其余 Octave 参数需求提取 23 = 86（落在事前 77–90 次区间内）。总 tokens **182,706**（prompt 106,516 / completion 76,190；其中 reasoning 73,465，占 completion 96.4%），prompt 字符 421,000；总延迟 424.478 s、均值 4.936 s、最大 40.569 s；按 10/30/50 元每百万混合单价约 **1.83 / 5.48 / 9.14 元**（实际以平台账单为准）。
  - 输出：16 个 YAML 与 2 个仅表头 CSV（`octave_api_not_handle.csv`、`octave_api_non_array.csv`）；`run_path` 无残留、代理日志为空、请求记录不含鉴权字段。16/16 `corresponding_numpy_api` 与官方 `deepseek-chat` 参考一致（`conv→convolve`、`inv→linalg.inv`，其余同名）；完整 YAML 与官方参考一致 6/16（`conv/transpose/all/trace/inv/sin`），其余 10 个（`sum/mean/sort/zeros/ones/diag/reshape/diff/max/eye`）仅可选参数/需求列表不同，映射阶段一致。
  - 逐 API 调用数/总 tokens：`sum` 6/12,514；`mean` 8/16,934；`sort` 6/8,622；`conv` 5/14,613；`zeros` 6/12,567；`ones` 7/21,251；`diag` 6/16,249；`reshape` 7/14,956；`transpose` 3/5,126；`all` 5/9,249；`diff` 5/8,571；`trace` 3/5,013；`max` 6/10,434；`eye` 7/15,858；`inv` 3/5,851；`sin` 3/4,898。
  - 边界：`temperature=1.0` 下每 API 为单次采样；本批 `sin` 重采样为 3 次调用、prompt 4,487 + completion 411 = 4,898 tokens（reasoning 304），与更早单 API `sin` 的 4,719 tokens（completion 232 / reasoning 125）prompt 相同而输出用量不同，说明 token 用量存在采样方差。该批次只覆盖 `deepseek-flash` 单模型，不能代替 5 模型批量或论文原始模型。
- **下一步（5×16 批量待批准，仍未发起）**：单模型 16 API 实测 86 次、182,706 tokens（按 10/30/50 元每百万约 1.83/5.48/9.14 元）。若按本次单模型用量线性外推，5 模型约 430 次、0.91M tokens（约 9.1/27.4/45.7 元 @10/30/50 元每百万）；考虑模型间可选参数数量、推理输出与重试差异，批量估算仍按约 460–675 次与约 **0.9–2.0M tokens**（约 9–20 / 27–60 / 46–100 元）准备预算。需用户明确批准批量预算和执行计划后再启动；后续继续使用代理请求上限、独立输出目录和逐次 usage 记录。

## 4. 当前结论

- 动作 A 已于 2026-12-26 获批准并执行 8 次，实际 8/8 HTTP 200、`stop`、schema 合法、映射正确，0 重试；实际 token 51,028（事前上界 94,823），按 10/30/50 元每百万混合单价约 0.51/1.53/2.55 元。因 `temperature=1.0` 下为新采样且 7/8 completion 小于 4096，只作为 8192 预算可行性补跑，不替换冻结 4096 主口径，也不作预算因果结论。
- 动作 B 的 Octave/`npy-matlab` 前置链路已于 2026-12-26 通过离线 stub dry-run（`sin` 3 阶段、0 外部 LLM 调用；使用 Debian Octave 7.3.0，非官方 10.1.0）；同日获批准完成 `deepseek-flash` × `sin` 真实单 API 标定（3 次外部调用、4,719 tokens、0 重试，输出与官方参考一致）及 `deepseek-flash` ×16 API 单模型批量标定（86 次外部调用、182,706 tokens、0 重试，按 10/30/50 元每百万约 1.83/5.48/9.14 元；16/16 映射与官方参考一致，6/16 YAML 完全一致）。官方脚本无 token 上限/多 provider 路由，5 家 ×16 API 批量仍未执行；按单模型实测外推 5 模型约 430 次/0.91M tokens，考虑模型与推理输出差异按约 460–675 次与 0.9–2.0M tokens 准备预算，需用户另行批准后再启动。
