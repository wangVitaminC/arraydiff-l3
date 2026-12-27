# LLM 试点接回 fuzzer：小预算离线验证（2026-12-25）

## 定位与结论先行

- **做了什么**：把冻结的 16-API LLM 需求迁移试点输出转成 handler 选择 spec，用扩展后的 `sitecustomize.py` 精确筛选官方 fuzzer 的 handler 池，以固定种子、脱网、`-b 120 -i 5 -m 8` 分别运行参考 spec 与 LLM 共识 spec，并审计生成的测试代码、无效测试与候选差异。
- **没有做什么 / 不宣称什么**：官方 fuzzer 运行时不读取 `library_data` YAML 或需求 requirement；可选参数语义硬编码在 `chromosome/manipulation_array.py`、`create_array.py` 的 handler 中。因此本次不是“从 LLM 需求自动重建 IRA-ACG”，也没有让 LLM 的需求条目在运行时改变 handler 语义；它只验证映射层与 handler 筛选接线、小预算 API 合规性，不产生 bug 结论。
- **结果**：两次运行均退出码 0、32 个测试、0 invalid、0 候选差异；16 个目标 API 中 14 个在 120 秒预算内被调用，`np.convolve` 与 `np.linalg.inv` 未被调用（handler 已加载，非被过滤）。无意外 NumPy API 调用；可观测可选参数共 11 类映射，参考/共识 spec 审计 present 58/22、64/16（present/absent），未发现语法层违规。
- **与 LLM 需求差异的关系**：参考与共识映射 16/16 相同，handler 类集合也相同，因此两次运行使用完全相同的 26 个 handler（13 创建 + 13 目标操作）。官方 fuzzer 不消费需求条目，同种子下 31/32 个测试文件字节完全一致，1 个仅两个语句赋值顺序不同；所以本次不能作为“LLM 需求迁移改善 fuzzer 缺陷发现”的因果证据。**新确认 bug 数仍为 0**，本次也不计入前序 37 次 fuzzer 统计。

## 一、实现改动

1. 新增 `scripts/llm_pilot_to_fuzzer.py`：
   - `build`：读取 `results/llm_pilot_20261225/raw/*.json` 的 80 条最终记录，筛选 `metrics.schema_valid == true` 且 `parsed` 非空的 72 条记录，生成 `spec_reference.json` 与 `spec_llm_consensus.json`。
     - 映射：每个 API 在 schema 合法 provider 中按多数票选择 `corresponding_numpy_api`，并保留票数；16/16 与参考一致。
     - 需求：按 schema 合法 provider 多数票选择 `type`；未列出某可选参数视为 `none`（无约束），保留 `votes` 与 `status`；本批共识 0 conflict（`diff.k` 为 `none`: 4/5 none、1/5 static_range）。
     - `handler_classes`：16 个 API 精确映射到 artifact 已有 handler 类（`conv→Convolve`、`inv→LinAlgInv`、`sin→Sin` 等），合并集合 16 个类（其中 `Zeros`/`Ones`/`Eye` 属创建类）。
   - `audit`：解析 run 目录 `ga_*/**/a/test_*.py` 的 AST，统计目标 API 调用与 kwargs、无效测试、候选 `bugs.csv` 行数及每条 spec requirement 的可观测参数使用情况。
   - `summarize`：汇总两份审计 JSON 为 `comparison.json`。
2. 扩展 `scripts/arraydiff_subset_hook/sitecustomize.py`：
   - 新增环境变量 `ARRAYDIFF_LLM_SPEC_PATH=<spec.json>`；hook 加载 spec 的 `handler_classes` 并按类名**精确匹配**筛选操作 handler，同时保留 `_CREATE_HANDLERS` 的 13 个创建 handler。
   - 未设置该变量时行为与原来完全一致；与 `ARRAYDIFF_ENABLE_FFT`/`ARRAYDIFF_API_SUBSET`/`ARRAYDIFF_SEED`/`ARRAYDIFF_COMPARE_FIX` 可共存。
   - 精确匹配避免前缀误伤（如 `Sin` 不引入 `Sinh`/`Sind`/`SinC`/`SinPi`）。

Docker 冒烟（`--network none`，挂载 hook 与 specs）确认：

```text
[arraydiff-hook] LLM spec loaded: /spec/spec_llm_consensus.json (16 handler classes)
TOTAL 26
CREATE 13 ['Arange','AtLeast1D','AtLeast2D','AtLeast3D','CreateArray','Eye','Full','Identity','Linspace','Logspace','Ones','Tri','Zeros']
TARGET 13 ['All','Convolve','Diag','Diff','LinAlgInv','Max','Mean','Reshape','Sin','Sort','Sum','Trace','Transpose']
OTHER 0 []
BAD Sinh 0 / Sind 0 / SinC 0 / SinPi 0 / Cos 0 / Tan 0
```

## 二、运行命令（脱网、无 LLM API 调用）

工作目录 `D:/paper reproduction/arraydiff-l3`：

```bash
# 语法检查 + 由冻结 raw 记录生成两个 spec
/d/Python312/python.exe -m py_compile scripts/llm_pilot_to_fuzzer.py scripts/arraydiff_subset_hook/sitecustomize.py
/d/Python312/python.exe scripts/llm_pilot_to_fuzzer.py build

# 参考 spec 小预算运行
mkdir -p results/llm_pilot_to_fuzzer/run_reference results/llm_pilot_to_fuzzer/run_llm_consensus
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-llm-spec-reference \
  -e PYTHONPATH=/hook -e ARRAYDIFF_LLM_SPEC_PATH=/spec/spec_reference.json \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_SEED=20261225 -e PYTHONHASHSEED=0 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/specs,target=/spec,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/run_reference,target=/target,type=bind' \
  arraydiff-numpy-222-1264:latest -b 120 -i 5 -m 8 -r /target \
  > results/llm_pilot_to_fuzzer/run_reference.log 2>&1

# LLM 共识 spec 小预算运行
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-llm-spec-consensus \
  -e PYTHONPATH=/hook -e ARRAYDIFF_LLM_SPEC_PATH=/spec/spec_llm_consensus.json \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_SEED=20261225 -e PYTHONHASHSEED=0 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/specs,target=/spec,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/run_llm_consensus,target=/target,type=bind' \
  arraydiff-numpy-222-1264:latest -b 120 -i 5 -m 8 -r /target \
  > results/llm_pilot_to_fuzzer/run_llm_consensus.log 2>&1

# 审计与汇总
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

实际命令日志与输出重定向分别保存在 `results/llm_pilot_to_fuzzer/run_*.log`、`audit_*.log`、`summarize.log`。

## 三、结果

### 3.1 运行级统计

| Spec | 运行目录 | run ID | `statistics.csv` time(s) | 轮次 | 测试数 | invalid tests | 覆盖目标 API | 目标 API 调用 | 意外 np 调用 | 候选差异 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `spec_reference.json` | `results/llm_pilot_to_fuzzer/run_reference` | `ga_259Ricc5` | 136.33 | 3 | 32 | 0 | 14/16 | 111 | 0 | 0 |
| `spec_llm_consensus.json` | `results/llm_pilot_to_fuzzer/run_llm_consensus` | `ga_259Ricc5` | 136.82 | 3 | 32 | 0 | 14/16 | 111 | 0 | 0 |

- 两次运行日志开头均显示 `random seed set: 20261225`、`LLM spec loaded`、`non-finite array comparison fix enabled`、`input requirement aware: True`、`algorithm: MOSA`；`--network none`，无 LLM API 调用、无 token 成本。
- 32/32 测试两边 `result.txt` 均为 `1`（`statistics.csv` `invalid_test_count=0`），无 error/traceback；两次运行均无 `reports/bugs/bugs.csv`（候选差异 0）。
- `unexpected_np_calls` 为空：除 16 个目标 API 与允许的创建/保存 API（`np.array`、`np.savez`、`np.full`、`np.empty`、`np.identity`、`np.tri`、`np.arange`、`np.linspace`、`np.logspace`、`np.atleast_*`）外，没有其他 `np.*` 调用。注：本次 2 轮未观测到 `np.empty`；后续固定轮次实验确认官方 `Empty` 创建类会为 `out` 生成 `np.empty`，已将该调用补入 `ALLOWED_NP_CALLS` 并重审，不影响本次结果。

### 3.2 目标 API 覆盖（两次运行相同）

| API | 调用数 | 出现测试数 | 说明 |
|---|---:|---:|---|
| `np.sin` | 16 | 13 | 覆盖 |
| `np.eye` | 14 | 13 | 覆盖（创建 handler） |
| `np.all` | 12 | 8 | 覆盖 |
| `np.max` | 12 | 8 | 覆盖 |
| `np.sort` | 11 | 9 | 覆盖 |
| `np.transpose` | 10 | 6 | 覆盖 |
| `np.ones` | 8 | 7 | 覆盖（创建 handler） |
| `np.sum` | 6 | 6 | 覆盖 |
| `np.diag` | 6 | 6 | 覆盖 |
| `np.diff` | 6 | 6 | 覆盖（6 次均为默认调用 `np.diff(a)`） |
| `np.zeros` | 4 | 4 | 覆盖（创建 handler） |
| `np.trace` | 3 | 3 | 覆盖 |
| `np.reshape` | 2 | 2 | 覆盖 |
| `np.mean` | 1 | 1 | 覆盖 |
| `np.convolve` | 0 | 0 | **未覆盖**（handler 已加载） |
| `np.linalg.inv` | 0 | 0 | **未覆盖**（handler 已加载） |

合计 111 次目标 API 调用（含 `zeros`/`ones`/`eye` 创建调用 26 次；其余 85 次为操作 handler 调用）。

### 3.3 可观测可选参数审计（AST keyword 层面）

按 handler 源码，将参考/共识 requirement 名称映射到实际生成的 NumPy 参数：`dim→axis`（`sum`/`mean`/`sort`/`all`/`diff`/`max`）、`shape→mode`（`conv`）、`class→dtype`（`zeros`/`ones`/`eye`）、`k→n`（`diff` 参考）、`k→k`（`diag` 共识额外项）。其余为 Octave 专有或 handler 不直接输出，记为 unmapped，不冒充已覆盖。

| Spec | 活跃 requirement | 已映射 | 未映射 | mapped present | mapped absent | 语法违规 |
|---|---:|---:|---:|---:|---:|---:|
| reference | 17 | 11 | 6 | 58 | 22 | 0 |
| llm_consensus | 17 | 11 | 6 | 64 | 16 | 0 |

逐项观察（两次运行共享的已观测项数值一致）：

| requirement | 映射参数 | 观测调用 | present | absent | 值分布（观测值） |
|---|---|---:|---:|---:|---|
| `sum.dim` (dynamic) | `axis` | 6 | 6 | 0 | `0`×4、`1`×2 |
| `mean.dim` (dynamic) | `axis` | 1 | 0 | 1 | — |
| `sort.dim` (dynamic) | `axis` | 11 | 11 | 0 | `1`×6、`0`×3、`-1`×2 |
| `conv.shape` (static) | `mode` | 0 | 0 | 0 | 未调用（API 未覆盖） |
| `zeros.class` (static) | `dtype` | 4 | 4 | 0 | `'int64'`×3、`'float64'`×1 |
| `ones.class` (static) | `dtype` | 8 | 8 | 0 | `'int64'`×6、`'float64'`×2 |
| `eye.class` (static) | `dtype` | 14 | 14 | 0 | `'int64'`×8、`'float64'`×6 |
| `all.dim` (dynamic) | `axis` | 12 | 11 | 1 | `0`×9、`1`×2 |
| `diff.dim` (dynamic) | `axis` | 6 | 0 | 6 | 默认省略 |
| `max.dim` (dynamic) | `axis` | 12 | 4 | 8 | `0`×4 |
| `diff.k` (reference dynamic / consensus none) | `n` | 6（参考） | 0 | 6 | 共识 spec 中该需求为 `none`，不审计 |
| `diag.k` (consensus dynamic) | `k` | 6（共识） | 6 | 0 | `4`×6 |
| `reshape.…` (consensus dynamic) | unmapped | 2 | — | — | handler 以位置参数生成新 shape，未映射 |
| `sum.type`、`mean.vecdim`/`outtype`/`nanflag`、`sort.mode` 等 | unmapped | — | — | — | Octave 专有或现有 handler 不输出 |

说明：这里的“0 违规”只表示已出现的 keyword 值满足语法检查（axis 为 int/None、dtype 为非空字符串、mode 属于 full/valid/same），**不是**已验证语义满足 Octave 需求；`absent` 表示该调用省略参数、走 NumPy 默认值。`conv.shape` 因 API 未覆盖而未获得任何观察。

### 3.4 参考 spec 与 LLM 共识 spec 的差异

- 映射层：16/16 一致（含 `conv→convolve`、`inv→linalg.inv`）；handler 类集合一致。
- 需求层：两者活跃 requirement 均为 17 条，但组成不同：
  - 共识缺失 2 条参考需求：`mean.all`（4 个有效 `mean` 均未列出；与试点 FP 分析一致）、`diff.k`（共识票数 `none`×4、`static_range`×1，归为无约束；参考为 `dynamic_range`）。
  - 共识新增 2 条参考未含项：`diag.k`（dynamic，3/3 有效 provider）、`reshape.…`（dynamic，4/5 有效 provider）；两者在试点中均属 FP 边界族。
  - 其余 15 条一致；schema 非法 provider 不参与投票。
- 由于官方 fuzzer 不读取 requirement，两个 spec 下运行时差异仅为 metadata；同种子生成结果 31/32 测试文件字节完全相同，唯一不同文件 `2/ch_BwHZC2mb/a/test_BwHZC2mb.py` 仅交换了 `a8 = np.eye(...)` 与 `a9 = np.full(...)` 两个独立赋值语句顺序（返回值与 `np.savez` 次序随之变化，API 与常量相同；推测运行时序/随机消耗路径差异，未进一步归因，标记为待确认）。

## 四、产物索引

| 路径 | 说明 |
|---|---|
| `results/llm_pilot_to_fuzzer/specs/spec_reference.json` | 16 API 参考映射 + handler 类 + 17 条参考需求 |
| `results/llm_pilot_to_fuzzer/specs/spec_llm_consensus.json` | 16 API 多数票映射 + 需求票数/冲突/状态 |
| `results/llm_pilot_to_fuzzer/specs/spec_build_summary.json` | 构建审计（80 记录、72 schema 合法、0 conflict 等） |
| `results/llm_pilot_to_fuzzer/run_reference/`、`run_llm_consensus/` | 两次脱网 fuzzer 输出（各 `ga_259Ricc5`、`reports/statistics.csv`、32 个测试） |
| `results/llm_pilot_to_fuzzer/run_reference.log`、`run_llm_consensus.log` | 两次运行日志 |
| `results/llm_pilot_to_fuzzer/audit_reference.json`、`audit_llm_consensus.json` | 完整审计（API 覆盖、kwargs、requirement_audit、逐测试明细等） |
| `results/llm_pilot_to_fuzzer/comparison.json` | 两轮对比摘要 |
| `results/llm_pilot_to_fuzzer/audit_*.log`、`summarize.log` | 审计与汇总日志 |

结果目录 `results/` 均被 `.gitignore` 忽略；相关文件已提交（`bd19c07`）。
