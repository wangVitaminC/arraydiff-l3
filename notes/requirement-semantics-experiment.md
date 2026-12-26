# 需求语义进入生成器：小实验（2026-12-25，脱网）

## 定位与边界

- **做了什么**：在不修改官方 artifact/Docker 源码的前提下，通过 `scripts/arraydiff_subset_hook/requirement_semantics.py` 在运行时内存 patch 现有 handler 的采样方法，让冻结试点 spec 中已映射的 requirement 实际约束可选参数采样；先运行确定性 handler 采样探针，再运行 3 个 arm × 2 个固定种子的 120 秒脱网 fuzzer。随后为解决墙钟截断导致的轮次漂移，新增可选 `ARRAYDIFF_MAX_ROUNDS` 固定轮次 hook，并完成 3 个 arm × 10 个种子 × 6 轮的脱网对照（第一批 5 个种子 2026-12-25，追加 5 个种子 2026-12-26；见第五节）。
- **规则来源与操作化**：规则在实验前按已展示方案确定，值域依据官方 RQ1 参考 YAML 描述与现有 handler 的合法范围；不是官方 `api_matcher.py` 多阶段 RQ1 复现，也不是通用 IRA-ACG 重建。
  - `dynamic_range`：参数显式出现在生成代码中，并从数组/形状相关的合法范围采样。
  - `static_range`：参数显式出现并取固定合法集合。
  - `none` / 缺失 / 未映射：保持官方默认采样。
- **不宣称什么**：同种子下各 arm 因随机数消耗不同不是严格配对；120 秒小样本只用于观察机制与合规性，不宣称需求语义改善缺陷发现；第五节的固定轮次 ×10 种子对照虽消除了本轮墙钟截断，但仍非严格 CRN、种子数仍有限，也不宣称改善检出；均不产生 bug 结论，不计入前序 37 次有效运行统计（23792.05s / 9483 tests / 69 候选）；**新确认 bug 数仍为 0**；0 次 LLM API 调用、0 token 成本。
- **范围**：NumPy 2.2.2（A）vs 1.26.4（B）、16 个试点 Octave API；创建 handler 的 13 个类始终保留；比较器修复 `ARRAYDIFF_COMPARE_FIX=1` 开启。

## 一、实现的规则与 patch 位置

规则表位于 `scripts/arraydiff_subset_hook/requirement_semantics.py`，仅在 `ARRAYDIFF_REQUIREMENT_SEMANTICS=1` 时由 `sitecustomize.py` 加载，并读取 `ARRAYDIFF_LLM_SPEC_PATH` 对应的冻结 spec；未设置时行为与原来一致。

| handler 类 | requirement（type） | 映射参数 | 运行语义 |
|---|---|---|---|
| `Sum`/`Mean`/`All`/`Max` | `dim`（dynamic） | `axis` | `inner_handle` 后将 `axis` 强制为 `0..ndim-1`（排除 `None`；0 维跳过），按原 `axis`/`keep_dims` 逻辑重算 `out_shapes` 与 `out` metadata |
| `Sort` | `dim`（dynamic） | `axis` | `on_variable_chosen` 后将 `opts['axis']` 强制为 `0..ndim-1` 整数（替换官方可能取到的字符串 `"None"`） |
| `Convolve` | `shape`（static） | `mode` | `on_variable_chosen` 后强制 `opts['mode']` 为带引号字符串 `"full"`/`"valid"`/`"same"` 之一（排除 `None`）；随后 `get_out_shapes` 使用新模式 |
| `Diff` | `dim`（dynamic） | `axis` | `on_variable_chosen` 后强制 `opts['axis']` 为 `0..ndim-1` 整数 |
| `Diff` | `k`（dynamic） | `n` | 在同一方法中根据实际 axis 形状强制 `opts['n']` 非 `None`，从 `range(0, max(1, shape[real_axis]*2))` 采样 |
| `Diag` | `k`（dynamic，仅共识） | `k` | `inner_handle` 后强制 `self.k` 非 `None`，从 `range(-max(shape), max(shape)+1)` 采样；参考 spec 无此需求，保持默认 |
| `Zeros`/`Ones`/`Eye` | `class`（static） | `dtype` | 现有创建 handler 已始终输出 `dtype` 且仅来自 `Float64`/`Int64`；审计记录为 `dtype_static`，不额外改动采样 |
| 未映射项（`sum.type`、`mean.vecdim/all/outtype/nanflag`、`sort.mode`、`reshape.…` 等） | — | — | 保持官方默认采样，不冒充已实现 |

- 所有 patch 均检查 `Properties.SEMANTIC_CHECK`；`__main__ -l numpy` 在运行时设置 `Properties.TEST_LIBRARY`，patch 在实际运行 handler 时读取 `Properties`，未在 import 时固化库类型。
- `ARRAYDIFF_REQUIREMENT_SEMANTICS=1` 但缺少 `ARRAYDIFF_LLM_SPEC_PATH` 时显式报错，避免静默退化为基线。
- 两 spec 的实际激活规则（hook 启动日志）：
  - 参考：`All:summary_axis, Convolve:conv_mode, Diff:diff_axis+diff_n, Eye:dtype_static, Max:summary_axis, Mean:summary_axis, Ones:dtype_static, Sort:sort_axis, Sum:summary_axis, Zeros:dtype_static`。
  - 共识：`All:summary_axis, Convolve:conv_mode, Diag:diag_k, Diff:diff_axis, Eye:dtype_static, Max:summary_axis, Mean:summary_axis, Ones:dtype_static, Sort:sort_axis, Sum:summary_axis, Zeros:dtype_static`（无 `diff.k`）。

## 二、确定性 handler 采样探针

探针脚本 `scripts/requirement_semantics_probe.py` 在容器内（`--network none`、`PYTHONPATH=/hook`、`PYTHONHASHSEED=0`）固定 `Properties.TEST_LIBRARY="numpy"`、`SEMANTIC_CHECK=True`、`P_USE_OUT_VARIABLE=-1`；对每个 handler 用 `seed+i`（`seed=20261225`，`i=0..199`）重设随机种子后构造 200 次。二维 shape 为 `(3,4)`、`(2,3)`；`Convolve` 用一维 `(3,)`、`(4,)` 以满足 `np.convolve` 的一维要求。输出在 `results/requirement_semantics/probes/probe_{baseline,reference_aware,consensus_aware}.json`。

| handler / 参数 | baseline（无需求语义） | reference-aware | consensus-aware |
|---|---|---|---|
| `Sum`/`Mean`/`All`/`Max` `axis` | 显式 129/200；`None` 71、`0` 67、`1` 62 | 显式 200/200；`0` 105、`1` 95 | 显式 200/200；`0` 105、`1` 95 |
| `Sort` `axis`（keyword 总是输出） | 值分布 `"None"` 45、`-1` 43、`-2` 39、`0` 38、`1` 35 | 值分布 `0` 94、`1` 106；无 `None` | 值分布 `0` 94、`1` 106；无 `None` |
| `Convolve` `mode` | 显式 148/200；`full` 53、`None` 52、`same` 51、`valid` 44 | 显式 200/200；`full` 61、`same` 69、`valid` 70 | 显式 200/200；`full` 61、`same` 69、`valid` 70 |
| `Diff` `axis` / `n` | `axis` 显式 165/200（含 `None` 35）；`n` 显式 167/200（含 `None` 33） | `axis` 200/200（`0` 93、`1` 107）；`n` 200/200（`0..7`，无 `None`） | `axis` 200/200（`0` 93、`1` 107）；`n` 显式 167/200（含 `None` 33，保持默认） |
| `Diag` `k` | 显式 192/200（含 `None` 8）；范围含 `-10..9` 与端点 | 与 baseline 相同（参考无 `diag.k`） | 显式 200/200；值 `-4..4`（`0` 37、`2` 28、`-3` 25、`-2` 24、`3` 24、`-1` 24、`1` 20、`-4` 10、`4` 8），无 `None` |
| `Zeros`/`Ones`/`Eye` `dtype` | 200/200 显式 `int64` | 200/200 显式 `int64`（不改采样） | 200/200 显式 `int64`（不改采样） |

探针结论：需求语义 patch 确实改变了已映射 handler 的采样行为（显式参数、排除 `None`、收紧到合法维度/集合/范围），且 `dtype_static` 与未激活的 `diag.k`/`diff.k` 行为保持不变。探针输出中的 0 errors 仅说明采样与代码生成未抛异常，不是语义正确性证明。

## 三、端到端 fuzzer 设置

- 3 个 arm：`baseline`（`ARRAYDIFF_LLM_SPEC_PATH=spec_reference.json`、`ARRAYDIFF_REQUIREMENT_SEMANTICS=0`，只做 handler 筛选，与 5.8.1 基线等价）；`reference_aware`（reference spec + 需求语义=1）；`consensus_aware`（consensus spec + 需求语义=1）。
- 2 个固定种子：`20261225`、`20261226`；均 `PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`、`--network none`、`-b 120 -i 5 -m 8 -r /target`。
- 运行目录 `results/requirement_semantics/runs/{arm}_{seed}/`，日志 `results/requirement_semantics/runs/{arm}_{seed}.log`；审计输出 `results/requirement_semantics/audits/{arm}_{seed}.json`。

### 实际运行命令

```bash
cd "D:/paper reproduction/arraydiff-l3"
/d/Python312/python.exe -m py_compile scripts/arraydiff_subset_hook/sitecustomize.py \
  scripts/arraydiff_subset_hook/requirement_semantics.py scripts/requirement_semantics_probe.py \
  scripts/analyze_requirement_semantics.py
mkdir -p results/requirement_semantics/probes results/requirement_semantics/runs results/requirement_semantics/audits

# 探针（3 种模式，参数 --samples 200 --seed 20261225；baseline 不设 ARRAYDIFF_REQUIREMENT_SEMANTICS）
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-req-probe-baseline --entrypoint python3 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_LLM_SPEC_PATH=/spec/spec_reference.json -e PYTHONHASHSEED=0 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/probe_scripts,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/specs,target=/spec,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/requirement_semantics/probes,target=/target,type=bind' \
  arraydiff-numpy-222-1264:latest -u /probe_scripts/requirement_semantics_probe.py \
  --output /target/probe_baseline.json --samples 200 --seed 20261225

# 6 次 fuzzer（串行）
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
```

## 四、端到端结果

### 4.1 运行级统计

6 次运行均 `--network none`、退出码 0；运行日志均含 `random seed set`、`LLM spec exact handler filter active`、`algorithm: MOSA`、`input requirement aware: True`；两个 aware arm 日志额外含 `requirement semantics active from ...`，baseline 日志不含该行。所有测试 `invalid_test_count=0`，审计 `unexpected_np_calls` 为空，`candidate_bug_rows=0`。

| arm | seed | run ID | `statistics.csv` time(s) | 轮次 | 测试数 | invalid | 目标 API 覆盖 | 目标 API 调用 | 意外 np 调用 | 候选差异 |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 20261225 | `ga_259Ricc5` | 141.31 | 4 | 40 | 0 | 16/16 | 195 | 0 | 0 |
| baseline | 20261226 | `ga_8KZWuV7t` | 150.04 | 4 | 40 | 0 | 15/16 | 141 | 0 | 0 |
| reference_aware | 20261225 | `ga_259Ricc5` | 136.41 | 3 | 32 | 0 | 10/16 | 63 | 0 | 0 |
| reference_aware | 20261226 | `ga_8KZWuV7t` | 139.75 | 4 | 40 | 0 | 12/16 | 125 | 0 | 0 |
| consensus_aware | 20261225 | `ga_259Ricc5` | 146.89 | 4 | 40 | 0 | 11/16 | 118 | 0 | 0 |
| consensus_aware | 20261226 | `ga_8KZWuV7t` | 138.84 | 4 | 40 | 0 | 14/16 | 117 | 0 | 0 |

合计：baseline 80 tests / 336 次目标 API 调用；reference_aware 72 tests / 188 次；consensus_aware 80 tests / 235 次；共 232 tests，0 invalid，0 候选。

### 4.2 需求参数审计（AST keyword 层）

`scripts/llm_pilot_to_fuzzer.py audit` 对 6 份运行目录逐一审计，`scripts/analyze_requirement_semantics.py` 聚合为 `results/requirement_semantics/summary.{json,md}`。下表按 requirement 汇总两个种子的 `present/observations`（`observations` 为该 API 调用的可观测次数）；`—` 表示该 arm 的 spec 未包含该需求或无调用。

| requirement | 映射参数 | baseline | reference_aware | consensus_aware |
|---|---|---:|---:|---:|
| `sum.dim` (dynamic) | `axis` | 18/19 | 12/12 | 12/12 |
| `mean.dim` (dynamic) | `axis` | 6/13 | 22/22 | 28/28 |
| `sort.dim` (dynamic) | `axis` | 21/21 | 12/12 | 13/13 |
| `conv.shape` (static) | `mode` | 4/6 | —（0 次调用） | —（0 次调用） |
| `zeros.class` (static) | `dtype` | 27/27 | 18/18 | 32/32 |
| `ones.class` (static) | `dtype` | 31/31 | 36/36 | 42/42 |
| `all.dim` (dynamic) | `axis` | 18/23 | —（0 次调用） | 6/6 |
| `diff.k` (reference dynamic) | `n` | 12/26 | 6/6 | —（共识无此需求） |
| `diff.dim` (dynamic) | `axis` | 10/26 | 6/6 | 13/13 |
| `max.dim` (dynamic) | `axis` | 13/25 | 27/27 | 24/24 |
| `eye.class` (static) | `dtype` | 31/31 | 25/25 | 10/10 |
| `diag.k` (consensus dynamic) | `k` | —（参考 spec 无此需求） | —（参考 spec 无此需求） | 10/10 |

值分布（聚合两个种子；完整表见 `results/requirement_semantics/summary.md`）：

- baseline 仍出现官方采样缺省与负轴：`mean.dim` 仅 6/13、`all.dim` 18/23、`max.dim` 13/25、`diff.dim` 10/26、`diff.k` 12/26；值包含 `diff.axis=-1/-2`、`sort.axis=-1`、`diff.n=0/1/8` 等。
- reference_aware 观测到请求的参数均为显式且为合法非负轴/非空范围：`mean.dim` 22/22、`max.dim` 27/27、`diff.dim` 6/6、`diff.k` 6/6；`diff.axis` 值 `0/1/4`、`diff.n` 值 `0/3/5/8`；`sum.dim` 12/12（`0`×10、`1`×2）。
- consensus_aware 观测到：`mean.dim` 28/28、`max.dim` 24/24、`diff.dim` 13/13、`diag.k` 10/10；`diag.k` 值 `1`×6、`-1`×1、`-3`×1、`0`×1、`3`×1（均非 `None`）；`diff.dim` 值 `0/1/3`。`conv.shape` 在两个 aware arm 的 120 秒预算下均未调用，因此 fuzzer 审计无法观察其 `mode`；探针已覆盖该 handler（200/200 显式，`full`/`same`/`valid` 均出现）。
- 所有已观测 mapped requirement 的 `violations` 均为 0；dtype 类创建 handler 在所有 arm 均 `dtype` 显式（`int64`/`float64`）。`sort.dim` 的 baseline `axis` keyword 虽 21/21 出现，但官方值域包含负轴和字符串 `"None"`（探针 baseline 中 `"None"` 45/200），因此“keyword 出现”不等于满足非负维度语义；reference-aware/consensus-aware 已通过探针与审计观察到仅取 `0..ndim-1` 整数。

### 4.3 观察与解释边界

- **机制生效**：确定性探针在每个已映射 handler 上验证了采样变化，fuzzer 审计在已调用 API 上验证了 aware arm 的显式参数率 100% 与 0 语法违规；fuzzer 运行日志显示相应规则已激活。
- **不能从 2 个种子推断检出效果**：reference_aware 覆盖 10/16、12/16，consensus_aware 覆盖 11/16、14/16，baseline 为 16/16、15/16；目标 API 调用总数也较低（188/235 vs 336）。这些差异受到随机路径、墙钟截断轮次（reference_aware seed25 仅 3 轮 32 tests，其余 4 轮/40 tests）和未覆盖 API（aware 运行均未调用 `np.convolve`）影响；本次没有共同随机数配对或足够重复，不能归因为需求语义导致覆盖下降或提升。baseline seed25 与 5.8.1 中同配置的参考运行（32 tests/3 轮）也有差异，进一步说明墙钟预算下运行级测试数并非严格可复现。
- **无 bug 结论**：6 次运行均无 `bugs.csv`（候选差异 0），`unexpected_np_calls` 为 0；本次仅验证需求语义进入 handler 采样的工程链路和局部合规性，不证明缺陷发现能力变化，不计入 37 次主统计；**新确认 bug 数仍为 0**，0 次 LLM API 调用/0 token 成本。

## 五、固定轮次 ×10 种子对照实验（2026-12-25/26，脱网）

### 5.1 目的与设计

- **目的**：上一轮 120 秒小实验中，`reference_aware` seed25 仅完成 3 轮 32 tests，其余运行 4 轮 40 tests；同配置的基线运行在不同批次间也有轮次/测试数差异。为消除墙钟截断带来的轮次漂移，本轮新增可选 `ARRAYDIFF_MAX_ROUNDS`，在完成固定轮次后停止，并用 10 个固定种子重复 3 个 arm（首批 `20261225`–`20261229`，追加 `20261230`–`20270103`）。
- **固定轮次 hook**：`scripts/arraydiff_subset_hook/sitecustomize.py` 读取 `ARRAYDIFF_MAX_ROUNDS`（必须为正整数；未设置时行为不变），仅在主 fuzzer 进程内 patch `ga.base.GA.is_end`：当 `self.round >= max_rounds` 时返回 `True`；否则调用原始时间预算检查；若 `-b` 时间预算先于轮次达到，向 stderr 输出 `[arraydiff-hook] fixed round limit ... not reached; stopping at round ... due to time budget` 警告。`-b` 保留为安全时间上限，不替代轮次限制。
- **Pilot**：`baseline`、seed `20261225`、`ARRAYDIFF_MAX_ROUNDS=3`、`-b 300 -i 5 -m 8`；仅验证 hook 与运行链路，`ARRAYDIFF_FIXED_AUDIT=0` 未审计。
- **Full matrix**：3 个 arm（`baseline`、`reference_aware`、`consensus_aware`）× 10 个种子（`20261225`–`20261229` 与 `20261230`–`20270103`）× 6 轮，共 30 次；其中后 5 个种子为 2026-12-26 复用同一配置追加。统一 `--network none`、`PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 600 -i 5 -m 8`；`baseline` 使用 `spec_reference.json` 且 `ARRAYDIFF_REQUIREMENT_SEMANTICS=0`，两个 aware arm 使用各自 spec 且语义=1。每次运行均有审计，并由 `scripts/analyze_requirement_semantics.py` 聚合均值与样本标准差（`ddof=1`）。追加批次第一次启动时 Docker Desktop 引擎未运行，15 次运行在 0–1 秒内因连接 Docker API 失败而退出，未产生结果；启动 Docker Desktop 后重跑该批次全部成功。
- **审计 allowlist 修正**：首次 15 份审计发现官方 `Empty` 创建类（`artifact/extracted/array_diff_artifact/code/chromosome/create_array.py:368`、`base.py:1065-1067`）会为支持 `out` 的 handler 生成 `np.empty(...)` 缓冲区，而原 `ALLOWED_NP_CALLS` 未列 `np.empty`，因而被记为 `unexpected_np_calls`。确认这是官方合法创建路径后，将 `"np.empty"` 加入 `scripts/llm_pilot_to_fuzzer.py` 的 allowlist，并只重跑 15 份审计与聚合（未重跑 fuzzer）；重审后 `unexpected_np_calls` 全部为空。

### 5.2 实际运行命令

```bash
cd "D:/paper reproduction/arraydiff-l3"

# Pilot（3 轮，300 秒安全上限，不做审计）
ARRAYDIFF_FIXED_OUT_DIR=results/requirement_semantics/fixed_rounds_pilot \
ARRAYDIFF_FIXED_MASTER_LOG=results/requirement_semantics/fixed_rounds_pilot/batch.log \
ARRAYDIFF_FIXED_SEEDS=20261225 ARRAYDIFF_FIXED_ARMS=baseline \
ARRAYDIFF_FIXED_MAX_ROUNDS=3 ARRAYDIFF_FIXED_BUDGET=300 \
ARRAYDIFF_FIXED_AUDIT=0 bash scripts/run_requirement_semantics_fixed_rounds.sh

# Full 第一批：3 arm ×5 seed ×6 轮（默认 600 秒安全上限；批次约 43 分钟）
bash scripts/run_requirement_semantics_fixed_rounds.sh

# allowlist 修正后重审首批 15 份审计并重新聚合（未重跑 fuzzer；追加批次随后直接使用修复后的审计）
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

# 备份修正后的 5 种子汇总，再追加第二批 5 个种子（2026-12-26；复用已有 15 次运行，批次约 37 分钟）
cp results/requirement_semantics/fixed_rounds/summary.json results/requirement_semantics/fixed_rounds/summary_5seeds.json
cp results/requirement_semantics/fixed_rounds/summary.md results/requirement_semantics/fixed_rounds/summary_5seeds.md
ARRAYDIFF_FIXED_SEEDS="20261230 20261231 20270101 20270102 20270103" \
  bash scripts/run_requirement_semantics_fixed_rounds.sh
```

脚本每次运行在 Docker 内设置 `PYTHONPATH=/hook`、`ARRAYDIFF_LLM_SPEC_PATH=/spec/<spec>`、`ARRAYDIFF_REQUIREMENT_SEMANTICS`、`ARRAYDIFF_COMPARE_FIX=1`、`ARRAYDIFF_SEED=<seed>`、`ARRAYDIFF_MAX_ROUNDS=6`、`PYTHONHASHSEED=0`，挂载 hook/spec 只读与输出目录，并传 `-b 600 -i 5 -m 8 -r /target`；详细实现见 `scripts/run_requirement_semantics_fixed_rounds.sh` 与 `notes/command-log.md`。

### 5.3 Pilot 结果

| arm | seed | run ID | `statistics.csv` time(s) | 轮次 | 测试数 | invalid | 墙钟耗时 |
|---|---:|---|---:|---:|---:|---:|---:|
| baseline | 20261225 | `ga_259Ricc5` | 87.8 | 3 | 32 | 0 | 98s（22:37:15–22:38:54） |

日志包含 `[arraydiff-hook] fixed round limit enabled: 3`，无时间预算 early-stop warning；pilot 确认在 300 秒安全上限内可按轮次停止。

### 5.4 Full matrix 结果

第一批 15 次运行（2026-12-25，批次 `22:39:04–23:22:19`，墙钟约 2595 秒）与追加批次 15 次运行（2026-12-26，批次 `10:04:04–10:41:24`，墙钟约 2240 秒）均退出码 0，合计 30 次均完成 6 轮、56 tests，`failed=0`。全部运行日志含 `fixed round limit enabled: 6`，两个 aware arm 日志含 `requirement semantics active from ...`，baseline 不含该行；无 `stopping at round ... due to time budget` 警告。`statistics.csv` time 合计 4762.96 秒（第一批 2556.30 + 追加 2206.66），合计 1680 tests、12 invalid、0 candidate bug rows、0 unexpected NumPy 调用（allowlist 修正后重审全部审计）；目标 API 调用合计 8554（baseline 3213 / reference_aware 2560 / consensus_aware 2781）。旧 5 种子汇总保存在 `summary_5seeds.json` / `summary_5seeds.md`。

| arm | n | 轮次 | `statistics.csv` time(s) | 测试数 | invalid/次（合计） | 目标 API 覆盖 | 目标 API 调用/次（合计） | 候选/次（合计） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline` | 10 | 6.00 ± 0.00 | 168.48 ± 48.60 [124.55–287.20] | 56.00 ± 0.00 | 0.30 ± 0.48（3） | 15.70 ± 0.48 | 321.30 ± 59.69（3213） | 0（0） |
| `reference_aware` | 10 | 6.00 ± 0.00 | 148.44 ± 25.68 [116.81–180.14] | 56.00 ± 0.00 | 0.50 ± 0.71（5） | 15.20 ± 1.32 | 256.00 ± 42.00（2560） | 0（0） |
| `consensus_aware` | 10 | 6.00 ± 0.00 | 159.38 ± 48.16 [109.62–240.93] | 56.00 ± 0.00 | 0.40 ± 0.52（4） | 15.40 ± 0.97 | 278.10 ± 39.28（2781） | 0（0） |

每运行明细（`statistics.csv` time 来自各运行；目标调用按全部生成测试 AST 统计）：

| arm | seed | run ID | time(s) | 轮次 | tests | invalid | 覆盖 | 目标调用 | 缺失目标 API | 候选 | unexpected |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| baseline | 20261225 | `ga_259Ricc5` | 162.76 | 6 | 56 | 1 | 16/16 | 446 | — | 0 | `{}` |
| baseline | 20261226 | `ga_8KZWuV7t` | 174.37 | 6 | 56 | 0 | 16/16 | 301 | — | 0 | `{}` |
| baseline | 20261227 | `ga_83WO8F8W` | 170.92 | 6 | 56 | 1 | 16/16 | 321 | — | 0 | `{}` |
| baseline | 20261228 | `ga_tB6zy3aQ` | 163.56 | 6 | 56 | 0 | 15/16 | 356 | `np.linalg.inv` | 0 | `{}` |
| baseline | 20261229 | `ga_MV4pLd2E` | 146.30 | 6 | 56 | 0 | 16/16 | 389 | — | 0 | `{}` |
| baseline | 20261230 | `ga_QEENhbUw` | 202.05 | 6 | 56 | 0 | 16/16 | 301 | — | 0 | `{}` |
| baseline | 20261231 | `ga_Vj6Z06P4` | 124.55 | 6 | 56 | 1 | 16/16 | 292 | — | 0 | `{}` |
| baseline | 20270101 | `ga_YUVhySWp` | 287.20 | 6 | 56 | 0 | 15/16 | 249 | `np.linalg.inv` | 0 | `{}` |
| baseline | 20270102 | `ga_g370DWk3` | 126.94 | 6 | 56 | 0 | 15/16 | 268 | `np.sin` | 0 | `{}` |
| baseline | 20270103 | `ga_Rp2iDr25` | 126.11 | 6 | 56 | 0 | 16/16 | 290 | — | 0 | `{}` |
| reference_aware | 20261225 | `ga_259Ricc5` | 175.20 | 6 | 56 | 1 | 16/16 | 222 | — | 0 | `{}` |
| reference_aware | 20261226 | `ga_8KZWuV7t` | 180.14 | 6 | 56 | 0 | 12/16 | 217 | `np.convolve`、`np.all`、`np.trace`、`np.linalg.inv` | 0 | `{}` |
| reference_aware | 20261227 | `ga_83WO8F8W` | 175.45 | 6 | 56 | 0 | 15/16 | 210 | `np.linalg.inv` | 0 | `{}` |
| reference_aware | 20261228 | `ga_tB6zy3aQ` | 150.07 | 6 | 56 | 1 | 16/16 | 337 | — | 0 | `{}` |
| reference_aware | 20261229 | `ga_MV4pLd2E` | 168.70 | 6 | 56 | 0 | 16/16 | 232 | — | 0 | `{}` |
| reference_aware | 20261230 | `ga_QEENhbUw` | 123.81 | 6 | 56 | 0 | 15/16 | 257 | `np.linalg.inv` | 0 | `{}` |
| reference_aware | 20261231 | `ga_Vj6Z06P4` | 150.87 | 6 | 56 | 1 | 16/16 | 253 | — | 0 | `{}` |
| reference_aware | 20270101 | `ga_YUVhySWp` | 118.08 | 6 | 56 | 2 | 16/16 | 300 | — | 0 | `{}` |
| reference_aware | 20270102 | `ga_g370DWk3` | 125.23 | 6 | 56 | 0 | 16/16 | 296 | — | 0 | `{}` |
| reference_aware | 20270103 | `ga_Rp2iDr25` | 116.81 | 6 | 56 | 0 | 14/16 | 236 | `np.mean`、`np.linalg.inv` | 0 | `{}` |
| consensus_aware | 20261225 | `ga_259Ricc5` | 175.20 | 6 | 56 | 1 | 16/16 | 227 | — | 0 | `{}` |
| consensus_aware | 20261226 | `ga_8KZWuV7t` | 175.57 | 6 | 56 | 1 | 15/16 | 214 | `np.convolve` | 0 | `{}` |
| consensus_aware | 20261227 | `ga_83WO8F8W` | 235.50 | 6 | 56 | 0 | 15/16 | 310 | `np.all` | 0 | `{}` |
| consensus_aware | 20261228 | `ga_tB6zy3aQ` | 158.48 | 6 | 56 | 0 | 13/16 | 244 | `np.reshape`、`np.max`、`np.linalg.inv` | 0 | `{}` |
| consensus_aware | 20261229 | `ga_MV4pLd2E` | 144.08 | 6 | 56 | 1 | 16/16 | 296 | — | 0 | `{}` |
| consensus_aware | 20261230 | `ga_QEENhbUw` | 126.45 | 6 | 56 | 0 | 16/16 | 285 | — | 0 | `{}` |
| consensus_aware | 20261231 | `ga_Vj6Z06P4` | 240.93 | 6 | 56 | 1 | 16/16 | 277 | — | 0 | `{}` |
| consensus_aware | 20270101 | `ga_YUVhySWp` | 109.62 | 6 | 56 | 0 | 16/16 | 312 | — | 0 | `{}` |
| consensus_aware | 20270102 | `ga_g370DWk3` | 115.03 | 6 | 56 | 0 | 16/16 | 337 | — | 0 | `{}` |
| consensus_aware | 20270103 | `ga_Rp2iDr25` | 112.98 | 6 | 56 | 0 | 15/16 | 279 | `np.linalg.inv` | 0 | `{}` |

- **12 个 invalid tests**：baseline 3、reference_aware 5、consensus_aware 4；全部 invalid example 均为 `a_error=b_error=<TRIGGER_ERROR>Singular matrix</TRIGGER_ERROR>`、`a_result=b_result=0`，即 A/B 两侧同错，不是跨版本差异或候选 bug。
- **轮次可比性**：固定轮次使 30 次运行严格完成相同轮次与测试数（6 轮、56 tests），消除了本轮墙钟截断；但同种子各 arm 的随机数消耗路径仍不同，不是严格 common random numbers 配对，不能把覆盖/调用差异单独归因于需求语义。

### 5.5 需求参数审计（AST keyword 层）

`scripts/analyze_requirement_semantics.py` 聚合 30 份审计为 `summary.json` / `summary.md`。10 个种子合计 `present/observations` 如下；`—` 表示该 arm 的 spec 无此需求或无观测：

| requirement | 映射参数 | baseline | reference_aware | consensus_aware |
|---|---|---:|---:|---:|
| `sum.dim` (dynamic) | `axis` | 163/220 | 169/175 | 165/174 |
| `mean.dim` (dynamic) | `axis` | 131/216 | 172/178 | 211/216 |
| `sort.dim` (dynamic) | `axis` | 173/173 | 160/160 | 157/157 |
| `conv.shape` (static) | `mode` | 71/97 | 104/104 | 73/73 |
| `zeros.class` (static) | `dtype` | 316/316 | 241/241 | 315/315 |
| `ones.class` (static) | `dtype` | 283/283 | 317/317 | 304/304 |
| `all.dim` (dynamic) | `axis` | 97/157 | 101/102 | 102/119 |
| `diff.k` (reference dynamic) | `n` | 168/255 | 155/155 | —（共识无此需求） |
| `diff.dim` (dynamic) | `axis` | 173/255 | 155/155 | 181/181 |
| `max.dim` (dynamic) | `axis` | 163/246 | 186/198 | 127/128 |
| `eye.class` (static) | `dtype` | 237/237 | 211/211 | 184/184 |
| `diag.k` (consensus dynamic) | `k` | —（参考无此需求） | —（参考无此需求） | 217/217 |

值分布关键点（完整见 `results/requirement_semantics/fixed_rounds/summary.md`）：

- **baseline**：仍出现缺省/负轴，`sort.dim` 值 `0:50, 1:49, None:32, -1:24, -2:14, 2:4`；`diff.dim` 含 `-1:87`、`-2:7`；`diff.k` 含 `0:60`、`1:39`、`27:10` 等；`conv.shape` 观测到 `'valid':33, 'full':24, 'same':14`（present 71/97，仍存在未显式或缺省）；`max.dim` 163/246、`mean.dim` 131/216。
- **reference_aware**：`sort.dim` 仅 `0:125, 1:33, 2:2`（无非负范围外值）；`conv.shape` 为 `'same':51, 'valid':30, 'full':23`；`diff.dim` 为 `0:86, 1:45, 2:23, 4:1`；`diff.k` 为 `0:35, 1:27, 15:19, 2:18, 12:14, 3:13, 11:11, 7:9, 9:3, 5:2, 8:2, 30:2`；`sum.dim` 为 `0:120, 1:39, 2:5, 3:5`、`mean.dim` 为 `0:121, 1:45, 2:6`、`max.dim` 为 `0:114, 1:63, 2:8, 4:1`。
- **consensus_aware**：`sort.dim` 为 `0:101, 1:41, 2:11, 3:4`；`conv.shape` 为 `'valid':32, 'full':26, 'same':15`；`diff.dim` 为 `0:96, 1:67, 2:13, 3:5`；`diag.k` 为 `0:60, 1:47, -2:23, -1:18, -3:15, 7:15, 9:12, -4:7, 3:6, 2:5, 10:5, -5:2`；`sum.dim` 为 `0:149, 1:15, 2:1`、`mean.dim` 为 `0:122, 1:76, 2:9, 3:4`、`max.dim` 为 `1:62, 0:61, 2:4`。
- 少数 `present/observations` 的 absent 项对应 handler 对 0 维/空 shape 的设计跳过路径；所有已观测 mapped requirement 的 `violations` 均为 0。这里 `violations=0` 是当前 AST 语法/取值类型审计口径：`dynamic` 规则接受整数/含负整数与 `None`，因此 baseline 的 `None`/负轴不会在该口径下计为违规，不能把 `violations=0` 解读为已满足 Octave 非负轴语义；语义生效的证据仍是 aware arm 的显式参数率、值分布与确定性探针。

### 5.6 观察、成本与边界

- 固定轮次 hook 在 30 次运行中均生效，且没有一次触发时间预算 early-stop；因此本轮 30 次的轮次/测试数对齐是确定的，pilot 与 full batch 的日志证据一致。
- 覆盖与目标调用仍可见差异：baseline 覆盖均值 15.70、目标调用 321.30/次；reference_aware 15.20 / 256.00；consensus_aware 15.40 / 278.10。固定轮次消除了墙钟轮次漂移，但没有消除随机路径差异，10 个种子仍不足以做显著性检验或宣称需求语义提升/降低覆盖与检出，**不产生 bug 结论**。
- **0 候选的下限效应（floor effect）**：30 次共 1680 tests 全部 0 候选，不能用 0/30 或 0/1680 推断“需求语义消除差异”。按精确二项分布，候选运行率的 95% 单侧置信上界为 `1 - 0.05^(1/30) = 9.50%`（双侧 95% 上界约 11.57%），候选测试率的 95% 单侧上界为 `1 - 0.05^(1/1680) = 0.178%`（双侧约 0.219%）。本轮总测试量仅为前序 9483 tests 的约 17.7%，且事件数为 0，对稀有候选差异功效很低；因此只保留机制/合规性结论，不做零效应结论。
- 本轮 30 次运行不计入前序 37 次有效主实验统计（其 23792.05 秒 / 9483 tests / 69 候选口径不变）；本轮 0 次 LLM API 调用、0 token 成本；**新确认 bug 数仍为 0**。
- 审计口径变更：`np.empty` 加入 `ALLOWED_NP_CALLS` 后只重跑了审计与聚合，原始运行目录、日志、`statistics.csv` 均未改变；`reaudit.log` 记录了第一批 15 次重审和 `REAUDIT SUMMARY DONE`；2026-12-26 追加的 15 次运行使用修复后的 allowlist 重新审计，30 份审计的 `unexpected_np_calls` 均为空。
- 批次异常记录：2026-12-26 追加批次首次启动时 Docker Desktop 未运行，15 次均在 0–1 秒失败，未生成结果；`batch.log` 保留了该失败记录，启动 Docker Desktop 后重跑成功。原 5 种子汇总备份为 `summary_5seeds.json` / `summary_5seeds.md`。

## 六、产物索引

| 路径 | 说明 |
|---|---|
| `scripts/arraydiff_subset_hook/requirement_semantics.py` | 需求语义规则解析与 handler 内存 patch |
| `scripts/requirement_semantics_probe.py` | 确定性 handler 采样探针 |
| `scripts/run_requirement_semantics_fixed_rounds.sh` | 固定轮次 ×3 arm 脱网批次脚本（支持环境变量覆盖，可复用已有种子并追加新种子） |
| `scripts/analyze_requirement_semantics.py` | 聚合需求语义审计 JSON（含均值/样本标准差汇总） |
| `results/requirement_semantics/probes/` | 3 份探针 JSON 与日志（gitignored） |
| `results/requirement_semantics/runs/` | 旧 6 次 fuzzer 输出与日志（gitignored） |
| `results/requirement_semantics/audits/` | 旧 6 份 AST 审计 JSON 与日志（gitignored） |
| `results/requirement_semantics/summary.json`、`summary.md`、`summarize.log` | 旧 6 次实验聚合结果（gitignored） |
| `results/requirement_semantics/fixed_rounds_pilot/` | 固定轮次 pilot 输出与 `batch.log`（gitignored） |
| `results/requirement_semantics/fixed_rounds/` | 30 次固定轮次运行（20261225–20270103）、日志、30 份审计 JSON/日志、`summary.json`/`summary.md`、`summary_5seeds.json`/`summary_5seeds.md`、`batch.log`、`reaudit.log`、`summarize.log`（gitignored） |
