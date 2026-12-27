# 已知差异正对照基准（2026-12-27，脱网）

## 定位与边界

- **做了什么**：基于默认官方 API 池多轮运行中已确认的 3 类 NumPy 2.2.2 vs 1.26.4 已知差异（`np.delete`/`np.diagflat` 的 NumPy 标量输入、`np.trunc` 的整数输入 + 整数 `out=`），构造两臂离线正对照基准：`baseline` vs 人工构造的 `trigger_aware`。两臂使用相同 API 子集、种子、轮次与预算；先做确定性 handler 采样探针和单种子 pilot，再在固定配置下做 5 种子 × 2 臂矩阵。
- **为什么不设 reference/consensus 臂**：现有冻结 `reference_aware`/`consensus_aware` spec 仅覆盖 16 个 Octave 试点 API，不包含 `Delete`/`DiagFlat`/`Trunc` 映射，不能复用，也不伪造第三臂。
- **正对照的诚实口径**：`trigger_aware` 是在运行时内存中 patch 官方 handler 的采样条件，使其优先选择已确认触发所需的结构；它不代表任何上游方法或 LLM 方案。基线偶尔自然命中属于正常现象，需一并报告；同种子两臂因随机数消耗不同不是严格配对。
- **不宣称什么**：本基准只评估“已知差异触发条件进入官方差分测试生成/比较链路后的检出情况”，不产生新 bug 结论；**新确认 bug 数仍为 0**；0 次 LLM API 调用、0 token 成本、0 GPU、全程 `--network none`。不修改 `artifact/` 或 Docker 镜像。
- **已知差异（已确认，见 triage）**：
  - `delete`：`np.delete(<NumPy 标量>, 0)`；`triage/20261225-numpy-222-1264-default-delete-diagflat.md`（`#28824`）。
  - `diagflat`：`np.diagflat(<NumPy 标量>[, k=...])`；同上（`#16477`/`#27783`）。
  - `trunc`：`np.trunc(<int64 输入>, out=<int64 同形状 out>)`；`triage/20261225-numpy-222-1264-default-trunc-int-out.md`（`#26766`，有意 API 变更）。

## 一、实现

### 1.1 Trigger-aware 采样 patch

`scripts/arraydiff_subset_hook/known_diff_semantics.py`，仅在 `ARRAYDIFF_KNOWN_DIFF_SEMANTICS=1` 时由 `sitecustomize.py` 安装；不改官方源码。

- **DiagFlat**：调用原 `inner_handle` 后，若当前选中变量不是合法触发标量，则从官方同款已知形状且 size < `Properties.DIAG_FLAT_SIZE` 的变量中筛选“0 维且 creation 不是 `CreateArrayBase`（即非 `np.array/zeros/...` 创建）”的 NumPy 标量，并随机重选。
- **Delete**：调用原 `inner_handle` 后，若未满足触发，则在官方 `get_matched_variables()`（`accept_dtypes` 过滤后）中筛选同样定义的 NumPy 标量；重选后清除可能残留的 `opts['axis']`，调用官方 `on_variable_chosen()`（标量路径写 `params=[0]`），并重算 `out_shapes`/`out_dtype`。
- **Trunc**：调用原 `inner_handle` 后，若当前不是“整数输入 + 整数 `out`”，从 `semantic_filters_from_all_vars()` 中选 `Int64` 变量（必要时重选），然后设置 `out_shapes`、`out_dtype=self.get_out_dtype()`、`out=ArrayType(...)`。
- 关键区别：0 维 `ndarray`（如 `np.array(0.0)`、`np.zeros(())`）不会触发 `delete`/`diagflat` 差异，因此 patch 用 `not isinstance(creation.o, CreateArrayBase)` 排除创建类产生的 0 维数组，只选择由 `Take`/`Sum`/`Mean`/`Max`/`PTP`/`Absolute` 等 manipulation 产生的 NumPy 标量。`trunc` 只要求整数 dtype 与整数 `out`，不限制 creation 类型。

### 1.2 候选事件结构追踪

`sitecustomize.py` 新增 `ARRAYDIFF_BENCH_TRACE_PATH`：仅在设置时包装 `GA.write_one_bug_to_report`，把每个候选事件同时追加到 JSONL，记录 round、test_count、elapsed_s、file_name、error、locate、完整生成代码、语句 handler 类列表、`get_bug_expression` 类/代码，以及结构字段 `chosen_shapes`、`chosen_dtype`、`chosen_creation_is_create_array`、`params`、`axis`、`k`、`out_present`、`out_dtype`、`out_shapes`。追踪失败不影响 GA 正常写报告。

### 1.3 分析器与分类规则

`scripts/analyze_known_diff_positive_control.py` 读取每次运行的 `ga_*/reports/statistics.csv`、`bugs.csv`、`bench_events.jsonl` 与探针 JSON，输出 `summary.json`/`summary.md`。已知类别只按结构字段判定，不仅靠代码正则：

- `diagflat`：`bug_expression_class == "DiagFlat"`、`chosen_shapes == []`、`chosen_creation_is_create_array is False`。
- `delete`：`bug_expression_class == "Delete"`、`chosen_shapes == []`、`chosen_creation_is_create_array is False`、`params == [0]`、`axis is None`。
- `trunc`：`bug_expression_class == "Trunc"`、`chosen_dtype == "Int64"`、`out_present is True`、`out_dtype == "Int64"`、`out_shapes == chosen_shapes`。
- `candidate_api` 仅用于报告未分类的目标 API 候选；不把未满足结构条件的候选计入已知命中。

### 1.4 API 子集与配置

- API 子集：`Delete,DiagFlat,Trunc,Max,Sum,Mean,PTP,Take,Absolute`。后 6 个用于在 chromosome 内产生 summary/transform 标量与更多整数变量；现有 hook 的 prefix 匹配也会带入同前缀名称（如 `Maximum`、`SumSQ`、`MeanSQ`、`PTP` 同族等），两臂一致。创建 handler 始终保留。
- Fuzzer 固定参数：`-b 600 -i 5 -m 8 -r /target`，`ARRAYDIFF_MAX_ROUNDS=12`，`ARRAYDIFF_COMPARE_FIX=1`，`ARRAYDIFF_SEED=<seed>`，`PYTHONHASHSEED=0`，`--network none`。
- 种子：`20261225`–`20261229`（5 个）。
- 运行脚本：`scripts/run_known_diff_positive_control.sh`；输出目录 `results/known_diff_positive_control/`（gitignored），每臂每种子 `runs/{arm}_{seed}/`。

## 二、确定性 handler 采样探针

`scripts/known_diff_probe.py` 在镜像内构造含 8 个普通数组、1 个 `CreateArray` 0 维数组、1 个 manipulation-created 0 维 NumPy 标量代理（DiagFlat/Delete）或 8 个普通浮点数组 + 1 个整数 manipulation 变量（Trunc）的 AVM；`Properties.TEST_LIBRARY="numpy"`、`SEMANTIC_CHECK=True`、`P_USE_OUT_VARIABLE=0.05`；对每个 seed（`20261225+i`，i=0..199）重设随机种子构造 200 次。两臂 `ARRAYDIFF_KNOWN_DIFF_SEMANTICS=0/1`，输出 `probes/probe_{arm}.json`。

| arm | handler | trigger_condition/satisfied | 触发率 |
|---|---|---:|---:|
| baseline | DiagFlat | 16/200 | 0.08 |
| baseline | Delete | 16/200 | 0.08 |
| baseline | Trunc | 1/200 | 0.01 |
| trigger_aware | DiagFlat | 200/200 | 1.00 |
| trigger_aware | Delete | 200/200 | 1.00 |
| trigger_aware | Trunc | 200/200 | 1.00 |

说明：首次基线探针因 `Trunc` 官方对象没有 `out_dtype` 字段而在探针脚本读取时抛 `AttributeError`；已修正为从 `out.dtype` 回退读取并重跑基线探针成功。该失败只发生在探针书写，不是 fuzzer 或 patch 失败。

## 三、Pilot

- 6 轮（56 tests）pilot（seed `20261225`）：`baseline` 0 候选；`trigger_aware` 2 候选（`delete`、`trunc`），未命中 `diagflat`——因 `diagflat` 触发需要 population 中已有 manipulation 创建的标量，6 轮尚未出现合适组合。
- 按 pilot 结果将两臂统一提高到 12 轮（104 tests）再试：seed `20261225` 的 `baseline` 0 候选；`trigger_aware` 13 候选、命中全部 3 类（首次 `trunc` round 1/test 24/43.05s、`delete` round 4/test 48/90.54s、`diagflat` round 6/test 64/118.51s）。因此正式矩阵采用 12 轮，两臂一致。

## 四、完整 5 种子 × 2 臂结果

### 4.1 运行设置与实际命令

```bash
cd "D:/paper reproduction/arraydiff-l3"
ARRAYDIFF_POSCTRL_OUT_DIR=results/known_diff_positive_control/pilot \
ARRAYDIFF_POSCTRL_SEEDS=20261225 ARRAYDIFF_POSCTRL_PROBE=0 \
  bash scripts/run_known_diff_positive_control.sh

ARRAYDIFF_POSCTRL_OUT_DIR=results/known_diff_positive_control/pilot_12r \
ARRAYDIFF_POSCTRL_SEEDS=20261225 ARRAYDIFF_POSCTRL_ARMS=trigger_aware \
ARRAYDIFF_POSCTRL_MAX_ROUNDS=12 ARRAYDIFF_POSCTRL_PROBE=0 \
  bash scripts/run_known_diff_positive_control.sh
ARRAYDIFF_POSCTRL_OUT_DIR=results/known_diff_positive_control/pilot_12r \
ARRAYDIFF_POSCTRL_SEEDS=20261225 ARRAYDIFF_POSCTRL_ARMS=baseline \
ARRAYDIFF_POSCTRL_MAX_ROUNDS=12 ARRAYDIFF_POSCTRL_PROBE=0 \
  bash scripts/run_known_diff_positive_control.sh

# 正式矩阵：2 arm × 5 seeds × 12 rounds，串行后台运行（约 33 分钟，含两臂探针）
ARRAYDIFF_POSCTRL_MAX_ROUNDS=12 bash scripts/run_known_diff_positive_control.sh
```

正式矩阵运行时间 11:16–11:47（本地时间），日志 `results/known_diff_positive_control/batch.log`；退出码 0，`failed=0`，自动汇总生成 `summary.json`/`summary.md`。

### 4.2 臂级汇总（5 种子）

| arm | 运行数 | 轮次 | `statistics.csv` time(s) | tests/次 | invalid/次 | 候选事件/次 | 已知事件/次 | 有已知命中运行 | 运行命中率 | 去重已知类别 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `baseline` | 5 | 12.00 ± 0.00 | 200.55 ± 23.18 [170.43–233.31] | 104.00 | 0.00 | 2.40 ± 1.52 [0–4] | 2.40 ± 1.52 [0–4] | 4/5 | 0.80 | `delete, diagflat`（2 类） |
| `trigger_aware` | 5 | 12.00 ± 0.00 | 176.93 ± 3.25 [173.77–181.74] | 104.00 | 0.00 | 12.20 ± 3.42 [8–17] | 12.20 ± 3.42 [8–17] | 5/5 | 1.00 | `delete, diagflat, trunc`（3 类） |

- 两臂均 5/5 完成 12 轮/104 tests，合计 1040 tests、0 invalid、无 early-stop/超时；所有 10 次日志含 `random seed set`、`API subset active`、`fixed round limit enabled: 12`（`trigger_aware` 另有 known-diff 激活行），无 `Traceback`/`ERROR`。`time` 为 fuzzer 内部 `statistics.csv` 时间合计：baseline 1002.77s、trigger_aware 884.64s。
- 追踪与报告一致：10 次运行的 `bench_events.jsonl` 事件数与 `bugs.csv` 数据行数、`statistics.csv` 测试数逐项一致；baseline 共 12 条候选事件，trigger_aware 共 61 条；两臂 `unclassified_target_events=0`、`non_target_events=0`，即所有候选均满足对应已知触发结构条件。
- 运行级边界：`trigger_aware` 并非每个类别的运行命中率都更高——`delete` 为 3/5（baseline 4/5），但 `diagflat` 5/5（baseline 4/5）、`trunc` 5/5（baseline 0/5）；`trigger_aware` 有 3/5 运行同时命中全部 3 类（baseline 0/5），且首次任意已知命中的时间/测试数更早（50.90 ± 17.18s / 28.80 ± 10.73 tests，baseline 126.53 ± 69.43s / 64.00 ± 32.66 tests，仅对命中运行统计）。同种子两臂的 RNG 消耗路径不同，不能把这些差值解释为逐类别因果提升。

### 4.3 各类别检出

| 类别 | arm | 运行命中 | 事件数 | 首次命中 elapsed(s)（命中运行） | 首次命中 tests（命中运行） |
|---|---|---:|---:|---|---|
| `delete` | baseline | 4/5 | 6 | 140.44 ± 72.33 [38.15–205.19] | 72.00 ± 36.37 [24–104] |
| `delete` | trigger_aware | 3/5 | 14 | 79.42 ± 36.80 [44.87–118.12] | 45.33 ± 20.13 [24–64] |
| `diagflat` | baseline | 4/5 | 6 | 156.05 ± 36.73 [116.73–205.06] | 82.00 ± 21.04 [64–104] |
| `diagflat` | trigger_aware | 5/5 | 9 | 100.91 ± 32.97 [65.94–152.79] | 59.20 ± 20.86 [32–88] |
| `trunc` | baseline | 0/5 | 0 | - | - |
| `trunc` | trigger_aware | 5/5 | 38 | 55.84 ± 22.11 [38.32–92.83] | 32.00 ± 13.86 [24–56] |

- 所有 baseline 命中均为官方 manipulation 自然产生的 NumPy 标量（`Mean`/`Take`/`Max`/`PTP`/`Sum` 等），与 `trigger_aware` 选中变量的结构口径一致；baseline 在 12 轮下已能自然检出 `delete`/`diagflat`，但始终未检出 `trunc` 的整数 + 整数 `out=` 组合（0/5）。
- `trigger_aware` 的 `trunc` 事件 38 条覆盖各类整数输入形状（含 0 维 `[]` 与多维），`delete`/`diagflat` 事件全部为 manipulation-created 标量；分类器未发现未分类目标 API 候选。

### 4.4 解释与限制

- 结果支持“正对照机制有效”：探针 100% 命中 + 正式矩阵 5/5 运行命中且覆盖 3/3 类（baseline 4/5、2/3 类），尤其把 12 轮内 baseline 0/5 的 `trunc` 提升到 5/5；这与 `trigger_aware` 强制整数输入/整数 `out` 的构造一致。
- 结果不证明 `trigger_aware` 在所有类别上都优于 baseline：`delete` 运行命中率 3/5 < 4/5；baseline 在更高轮次下也会自然命中 `delete`/`diagflat`，因此本基准的价值在于验证已知差异可被结构化生成与分类，而不是宣称方法优越。
- 12 轮是 pilot 驱动的两臂统一设置（6 轮时 `trigger_aware` 只命中 2/3 类）；仍可能受树搜索随机路径、API 子集 prefix 匹配与固定随机种子影响；5 个种子样本小，未做显著性检验，且两臂非严格 CRN。**不计入前序 37 次主统计，不产生 bug 结论，新确认 bug 数仍为 0**。
