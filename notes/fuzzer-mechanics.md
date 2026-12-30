# ArrayDiff 运行时机制核查（2026-12-24）

范围：只读检查 Docker 镜像 `arraydiff-numpy-222-1264:latest` 内 `/run` 与 artifact `code/` 的差异、API 选择机制、影响速度的参数与执行路径。未运行新的批量实验，未调用 LLM API。

## 1. 镜像 `/run` 与 artifact `code/` 的代码差异

对 artifact `code/` 下 54 个文件逐一计算 SHA-256，并与镜像 `/run` 中同名文件比较：

- 53 个文件哈希完全一致。
- 唯一差异是 `__main__.py`：仅 argparse 的三行展示文本不同：
  - artifact：`prog='ArrayDiff'`、`description='Testing array programming framework'`、`epilog='random/search-based technique'`
  - 镜像 `/run`：`prog='cupytesting'`、`description='Testing cupy'`、`epilog='search-based technique'`
  - 逻辑代码一致。
- 镜像 `/run` 本身是 git 仓库，HEAD 为 `50ad4ca54a939fceceee77cf5e53c38a49594de7`（2025-08-28 09:24:15 +0800，message `fix`）；`git status --short` 仅显示未跟踪的 `.claude/` 和 `adduser`。
- 镜像 `/run` 还包含 artifact `code/` 没有的完整仓库文件，例如 `api_matcher.py`、`api/`、`library_data/`、`llm.Dockerfile`、`octave.Dockerfile`、`Dockerfile.*`、`coverage_summary*.py`、`scripts/run/run_docker*.py`、`scan_runner/`、`artifact/` 等。这些是镜像构建时从完整开发仓库带入的，不是 artifact 压缩包 `code/` 的一部分。

结论：后续运行使用 artifact `code/` 逻辑或镜像 `/run` 均可；两者核心生成/执行代码完全一致（仅 `__main__.py` 帮助文本不同）。

## 2. 如何限制 API 子集

### 2.1 官方 fuzzer 没有 API 过滤 CLI/环境变量

- `-l numpy -o same_library_different_version` 使用 `chromosome/base.py` 中硬编码的 NumPy handler 池。
- `get_all_add_handlers`（`chromosome/base.py:746`，非 Octave）共有 **208** 个 lambda：
  - 10 个创建类（`CreateArray`、`Ones`、`Zeros`、`Full`、`Identity`、`Eye`、`Tri`、`Arange`、`Linspace`、`Logspace`）
  - 3 个多数组创建类（`AtLeast1D/2D/3D`）
  - 其余 195 个为 `manipulation_array.py` 中的数组操作/数学/线性代数/多项式 API
- `get_all_create_handlers`（`chromosome/base.py:727`）有 **10** 个创建 handler。
- Octave 版本：`get_all_add_handlers_octave` 188 个，`get_all_create_handlers_octave` 15 个。
- `AddOperator.mutate_once`（`chromosome/base.py:1013`）调用 `get_add_handler_random_generator`：先对全部 handler lambda 做 `random.shuffle`，然后依次实例化并取第一个 `is_satisfied()` 为真的 handler；不会按 API 名称或类别过滤。`RuntimeControlInstance.is_in_removed_exprs` 会跳过运行时被拉黑的表达式类，这是动态错误规避，不是初始 API 子集选择。
- `ga/fitness_fun.py` 也调用 `get_add_handlers` 构造 fitness 向量；所以修改 handler 池会同时影响测试生成和（若启用）自定义 fitness（本镜像 entrypoint 带 `-n`，日志显示 `custom fitness functions: []`，自定义 fitness 已关闭）。

### 2.2 可用的代码级扩展点

- `chromosome/base.py:971` 提供 `set_add_handlers(handlers)`，可以替换全局 `AddHandlers`。
- 同文件 `chromosome/base.py:968` 的 `CreateHandlers` 全局变量没有 setter，但可直接赋值替换。
- 因此可以在**我们自己的副本/覆盖层**中按类名或映射的 NumPy API 名过滤 `get_all_add_handlers` 返回的列表，或写一个启动包装脚本在 `ga.run()` 前调用 `set_add_handlers(...)`。注意 `__main__.py` 在顶层直接执行 `args` 解析与 `ga.run()`，若直接 import 会触发主流程，需要复制入口逻辑或对代码副本打补丁。
- `library_data/`（镜像内有 2228 个 numpy yaml、1546 个 octave yaml 等）**不参与 fuzzer 运行时生成**；artifact `code/` 中只有 `scripts/numpy_api_cheker.py` 引用它，镜像中的 `api_matcher.py` 也读取它。修改 yaml 不会限制 fuzzing 的 API 池。
- `api_matcher.py` 是 LLM 辅助的 Octave↔NumPy API 需求匹配脚本：
  - `--octave-apis` 可传入逗号分隔的 Octave API 列表，限制要处理的 API；为空则扫描 `library_data/octave/` 下全部 yaml。
  - 使用 `OpenAI()` 无参构造，依赖环境变量（变量名：`OPENAI_API_KEY`，可选 `OPENAI_BASE_URL`）；默认 `--model-name deepseek-chat`、`--temperature 1.0`。
  - 该脚本属于 RQ1/需求迁移阶段，不是 fuzzer 主循环的 API 子集开关；未运行。

### 2.3 对 L3 扩展的建议

- 若扩展“新 API 类别”（例如多项式/线性代数/某类操作），可用 `set_add_handlers` 或补丁副本把 handler 池限制到目标类别的 handler，再跑小预算 pilot 验证生成测试只包含目标 API；注意记录补丁差异和是否影响与官方基线的可比性。
- 若扩展新框架对，框架支持由 `-l` 和 `{LIB}_{VER}_bin` / `{LIB}_{VER}_docker` 环境变量决定，`manipulation_array.py` 里各 handler 的 `get_code`/`get_code_octave` 与 `support_octave` 需要相应适配；这属于后续设计。

## 3. 如何加速（以及为什么约 2 秒/测试）

### 3.1 命令行参数的实际作用

- `-b/--budget`：总墙钟预算秒数，只在 `GA.is_end()`（每轮 `while` 循环开头）检查。一轮执行超过预算时不会中断当前轮，会继续跑完这一轮才退出（b60 实测 `time=78.35 > budget=60`；b300 实测 `time=322.26 > budget=300`）。
- `-m/--max_population`：种群大小；同时设置初始种群大小，直接决定每轮测试数量与单轮耗时（b60 `-m 20` 的 round 0 约 78 秒）。
- `-i/--initial_max_length`：初始测试最大语句数。
- `-t/--max_statement_length`：最大语句数上限。
- `-n/--no_custom_fitness`：关闭自定义 fitness（镜像 entrypoint 已带 `-n`）。
- `-e/--no_semantic`：关闭输入需求语义过滤（会改变实验含义，不建议作为默认加速手段）。
- `-a RANDOM`：切换为 `RandomSearch`（无 MOSA 的 fitness/ranking 计算；但测试执行仍用 coverage，执行耗时占比大，预计加速有限）。
- `-c/--run_code`：`RUN_CHROMOSOME_OFFSET`，非 0 时部分轮次跳过执行只计算 no-run fitness；会改变算法语义，不是单纯加速开关。
- `--docker_nums`：默认 3；仅在版本需要分别启动 Docker 容器（环境变量 `{LIB}_{VER}_docker` 存在且 `{LIB}_{VER}_bin` 不存在）时使用。
  - 本镜像同时设置了 `NUMPY_2_2_2_bin` 和 `NUMPY_1_26_4_bin`，`DifferentPythonRunner.support_batch()` 返回 False（`chromosome/runner.py:775`），`run_population()` 走逐条顺序执行分支；代码中也没有 threading/multiprocessing/ProcessPool。
  - 因此当前 `docker run ... arraydiff-numpy-222-1264` 下 `--docker_nums` **没有加速效果**。
- 本地 binary 路径执行时 `execute_one_python` 的 `subprocess.run` **没有设置 timeout**；只有跨 Docker 容器模式 `execute_one_python_in_docker` 有 60 秒轮询上限，Octave runner 有 `timeout=300`。极端慢测试可能长期占用，长跑前需留意。

### 3.2 每个测试的执行开销

- 每个测试（chromosome）会依次执行**两次** Python 子进程：版本 A 和版本 B，每次命令形如：
  `bin_path -m coverage run --include=<numpy 源文件列表> ./test_<id>.py`
- 随后从每个子目录读取 `.coverage`（SQLite）以及 `result.txt` / `result_arrays.npz` / 错误文件。
- 镜像 entrypoint 传入的 `--lib_version_a_src` 有 59 个路径、`--lib_version_b_src` 有 69 个路径，coverage 只统计这些 numpy 源文件，这是 MOSA 覆盖 fitness（`statement_fitness_vector_size` 约 9000–10500）的数据来源；若直接去掉 coverage，会破坏 MOSA 的覆盖适应度（仅对 `RANDOM` 或改用其他 fitness 时才可考虑）。
- 实测样本（`0/ch_0g2BX87F`，8 条简单语句，在容器 `/tmp` 中执行）：
  - 不使用 coverage：A `147 ms`，B `111 ms`
  - 使用真实 `--include` 列表 + coverage：A `207 ms`，B `206 ms`（单侧约 0.2 秒，A+B 约 0.4 秒）
- 实际 fuzzer 运行中：b300 第 1 轮 21 个测试的 `b/result.txt` mtime 间隔平均约 `1.56 s/test`（最小 1.38 s，最大 1.84 s）；整体统计：
  - b10：`56.94 s / 21 tests ≈ 2.71 s/test`（含启动等固定开销）
  - b60：`78.35 s / 42 tests ≈ 1.87 s/test`
  - b300：`322.26 s / 152 tests ≈ 2.12 s/test`
- 约 2 秒/测试的主要构成（排查结论）：
  1. 每个测试两个串行 Python 子进程（A、B），单次启动 + NumPy import + coverage 约 0.2 秒起；
  2. 生成测试的语句数/运算量不同，平均比样本 8 条语句更重；
  3. Docker Desktop 在 Windows 上通过 bind mount 读写 `/target` 下大量小文件（`.coverage`、`result_arrays.npz`、`result.txt`、`__pycache__` 等）带来额外 I/O 开销（具体占比**待确认**）；
  4. 外层 runner 还要准备测试文件、读取 coverage、加载 npz、做 `allclose` 比较；MOSA 每轮还做 ranking/fitness 更新（占比小）。
- 本次样本在容器 `/tmp` 测得 0.4 秒/侧对，而实际 fuzzer 平均 1.56 秒/测试，差异来源尚需进一步拆分（标明**待确认**，不建议在报告中写成已精确归因）。

### 3.3 可行的加速方向（均需先小规模 pilot 验证）

1. **并行多个独立 fuzzer 进程**：没有内置多进程/sharding/seed 参数；可以手动并行启动多个 `docker run`，各自绑定独立 `-r` 目标目录（如 2–4 个），用总预算换取吞吐。注意无 seed CLI，Python `random` 默认按时间/系统熵初始化，结果只能通过保存的测试目录对照，难以严格逐测试复现；报告需记录这一限制。
2. **缩短单轮与过冲**：pilot 用较小的 `-m`（如 10–20）和 `-b`；因为预算只在轮间检查，小种群能减少退出时超出预算的时间。
3. **减少 I/O 开销**：尝试把 `-r` 目标放到容器内目录或 Docker named volume，运行结束再拷出结果；避免 Windows bind mount 上数百万小文件 I/O（待测试，需确认结果仍可复现）。
4. **算法/执行层改动（非官方基线，仅作扩展实验或 pilot 用）**：如并行执行 A/B、去掉 coverage（仅用于 RANDOM 或自定义评估）、缓存/简化 `get_coverage_data_by_sqlite`；这些会改变与官方主表的可比性，正式复现实验仍应保持官方参数。
5. **API 子集缩短测试执行**：如果只测少量 API，通过第 2 节的 handler 过滤可把生成空间缩小到目标 API；测试本身通常不会因此变快，但更容易覆盖目标行为，适合小预算 pilot。

## 4. 待确认事项

- 实际约 2 秒/测试中 Windows bind mount I/O 的准确占比（待单独 benchmark）。
- 用 `set_add_handlers` 过滤 handler 池时，是否还需要同步过滤 `CreateHandlers` 以及 `fitness_fun.py` 的自定义 fitness 预期（本镜像 `-n` 下只需关注生成）。
- `-a RANDOM` 相对 MOSA 的实际提速幅度（未运行对比实验）。
- `library_data` 各目录完整文件数已有初步统计，但未做全量逐文件校验（只按镜像 `/run` 的目录结构确认存在）。

## 5. API 子集限制 pilot（2026-12-24）

### 5.1 实现方式

新增 `scripts/arraydiff_subset_hook/sitecustomize.py`，通过 Docker 只读挂载到 `/hook` 并设置 `PYTHONPATH=/hook`，Python 启动时自动加载：

- 读取环境变量 `ARRAYDIFF_API_SUBSET`（逗号分隔的 handler 类名前缀，如 `Poly`、`LinAlg`）。
- 将 `chromosome.base.AddHandlers` 替换为过滤函数：保留 13 个创建类 handler（`CreateArray`、`Ones`、`Zeros`、`Full`、`Identity`、`Eye`、`Tri`、`Arange`、`Linspace`、`Logspace`、`AtLeast1D/2D/3D`），只保留 lambda 的 `__code__.co_names` 中类名匹配指定前缀的操作 handler。
- 未修改镜像或 artifact 文件，仍使用镜像默认 entrypoint 的参数（`-n -l numpy -o same_library_different_version --lib_version_a 2_2_2 --lib_version_b 1_26_4 --lib_version_a_src ... --lib_version_b_src ...`），只追加 `-b/-i/-m/-r`。

冒烟验证（容器内直接调用 `get_add_handlers`）：

- `ARRAYDIFF_API_SUBSET=Poly`：从 208 个 handler 过滤为 19 个（13 创建 + 6 个 Poly：`PolyCompanion`、`PolyTrimCOEF`、`PolyTrimSeq`、`PolyVal`、`PolyValFromRoots`、`PolyVander`）。
- `ARRAYDIFF_API_SUBSET=LinAlg`：过滤为 22 个（13 创建 + 9 个 LinAlg handler）。

### 5.2 Poly 子集 pilot

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/pilot_poly_subset
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-pilot-poly \
  -e PYTHONPATH=/hook -e ARRAYDIFF_API_SUBSET=Poly \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/pilot_poly_subset,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 30 -i 5 -m 8 -r /target > results/pilot_poly_subset_run.log 2>&1
```

结果：`RUN_EXIT=0`，`results/pilot_poly_subset/ga_91D52px9/reports/statistics.csv`：`round=1, time=77.72, max_pop=8, budget=30, test_count=16, invalid_test_count=0`。

- 16 个测试的 a/b `result.txt` 全部为 `1` 且一致，无差异，无 `reports/bugs/`。
- 生成代码只出现了创建类 API（`np.array`、`np.arange`、`np.ones`、`np.zeros`、`np.eye`、`np.linspace`、`np.logspace`、`np.tri`、`np.atleast_1d/2d/3d`），**没有生成任何 Poly API 调用**。
- 原因：`Poly*` handler 有较严格的语义前置条件（如要求 `int64`、特定维数/大小范围，`semantic_filter` 才通过），这次 16 个短测试的随机输入没有产出满足条件的变量，因此 Poly handler 没有被选中；这是 pilot 观察到的限制，不代表过滤失败（冒烟已验证 19 个 handler 中确实保留 Poly）。

### 5.3 LinAlg 子集 pilot

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/pilot_linalg_subset
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-pilot-linalg \
  -e PYTHONPATH=/hook -e ARRAYDIFF_API_SUBSET=LinAlg \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/pilot_linalg_subset,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 15 -i 5 -m 6 -r /target > results/pilot_linalg_subset_run.log 2>&1
```

结果：`RUN_EXIT=0`，`results/pilot_linalg_subset/ga_f7z3icR8/reports/statistics.csv`：`round=1, time=54.45, max_pop=6, budget=15, test_count=12, invalid_test_count=0`。

- 生成测试中出现了目标 API：`np.linalg.matrix_rank`（出现在 `0/ch_U9tYbjHJ` 的 a/b 两侧），其余 `np.*` 均为创建类 API；没有出现任何非 LinAlg 的数组操作 API。
- 12 个测试的 a/b `result.txt` 全部为 `1` 且一致，无差异，无 `reports/bugs/`。
- 该次实际耗时 54.45 秒远超 `-b 15`：预算只在每轮循环开头检查，round 0 初始化种群并执行了 12 个测试；且该次单测平均约 4.4 秒，高于之前 b300 的约 2.1 秒/测试，具体原因待确认（观察到明显波动）。

### 5.4 结论与后续

- 通过只读挂载 + `sitecustomize.py` 钩子，已证明可以在不修改镜像/artifact 的前提下把 fuzzer handler 池限制到指定 API 子集，并实际产出目标 API 的测试（LinAlg pilot 的 `np.linalg.matrix_rank`）。
- 对语义前置条件苛刻的 API 子集（如 Poly），小预算 pilot 可能采不到目标调用；后续需增加预算/初始长度，或检查/放宽语义条件，或专门构造能触发该 API 的输入。
- 后续真正的 L3 新 API 类别扩展需要为 `manipulation_array.py` 中缺失的 API 增加 handler，并注意 `get_code`/返回类型/语义过滤等；本 pilot 尚未修改 artifact 代码。

## 6. FFT API 扩展 pilot（2026-12-24）

### 6.1 背景与实现

- 现有 208 个 handler 中 FFT 类 handler 为 0。镜像 `/run/chromosome/manipulation_array.py:3312` 虽然存在一个 `FFT` 类，但 `chromosome/base.py:709` 中的注册已被注释掉，而且该类会生成 `np.fft(...)`（错误路径）并把返回类型写成 `Float64`（实际为 `complex128`），不能直接注册。
- 在项目自有 overlay `scripts/arraydiff_subset_hook/` 中新增：
  - `fft_handlers.py`：实现 `FftForward`（`np.fft.fft`）、`FftInverse`（`np.fft.ifft`）、`FftRealForward`（`np.fft.rfft`）、`FftRealInverse`（`np.fft.irfft`），继承 `ExecTransformManipulation`；输入限定为 Float64/Int64、`len(shapes) >= 1`、`0 < size <= 128`；随机选择可选参数 `axis`、`norm`、`n`；前三个返回 `Complex`，`irfft` 返回 `Float64`。
  - `sitecustomize.py`：`ARRAYDIFF_ENABLE_FFT=1` 时将 4 个 FFT lambda 追加到 `base.AddHandlers`；保留原有 `ARRAYDIFF_API_SUBSET` 过滤（按 handler `co_names | co_freevars` 匹配）；日志改为输出到 stderr（避免 bash/conda 启动脚本 eval stdout 时被日志行干扰）。
- 未修改镜像或 artifact 代码。

### 6.2 冒烟验证

```bash
cd "D:/paper reproduction/arraydiff-l3"
MSYS_NO_PATHCONV=1 docker run --rm \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --entrypoint bash arraydiff-numpy-222-1264:latest -c '
cd /run
python3 - <<"PY"
# 统计 handler 数量并检查 FFT handler 生成代码与返回 dtype
PY
'
```

结果：

- `ARRAYDIFF_ENABLE_FFT=1 ARRAYDIFF_API_SUBSET=Fft`：过滤后 17 个 handler（13 个创建 + 4 个 FFT：`FftForward`、`FftInverse`、`FftRealForward`、`FftRealInverse`）。
- 生成代码示例：`np.fft.rfft(a, axis=1, norm='forward')`、`np.fft.irfft(b, norm='forward')` 等；返回 dtype 分别为 `DType.Complex` / `DType.Float64`，输出 shape 由 `ExecTransformManipulation.get_out_shapes` 实测得到。
- 兼容性：`ARRAYDIFF_ENABLE_FFT=1` 无 subset 时 212 个 handler（208 + 4）；`ARRAYDIFF_API_SUBSET=Poly` 且启用 FFT 时仍为 19 个且不含 FFT。
- NumPy 2.2.2 与 1.26.4 对 `fft/ifft/rfft/irfft` 在 `n=None/1/2/4`、`axis=None/0/-1` 下的输出 shape 和 dtype 探测结果一致（见 command-log）。

### 6.3 FFT subset pilot

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/pilot_fft_subset
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-pilot-fft \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/pilot_fft_subset,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 10 -i 5 -m 4 -r /target > results/pilot_fft_subset_run.log 2>&1
```

结果：`RUN_EXIT=0`，`results/pilot_fft_subset/ga_tg3vgtsj/reports/statistics.csv`：`round=1, time=62.3, max_pop=4, budget=10, test_count=8, invalid_test_count=0`。

- 8 个测试（`0/ch_*`）的 a/b `result.txt` 全部为 `1` 且一致，无 `error.txt`/`traceback.txt`，无 `reports/bugs/`。
- 3/8 个测试包含 FFT 调用：`np.fft.irfft` 2 个测试、`np.fft.rfft` 1 个测试（a/b 两侧各一份）；本次小样本未出现 `fft`/`ifft` 调用，原因待确认。
- `result_arrays.npz` 检查：`rfft` 输出 `complex128`，例如 `ch_8CgU3258` 中 `a14` 为 `complex128 (7,)`；`irfft` 输出 `float64`，例如 `ch_37dg4GZO` 中 `a17` 为 `float64 (22,)`。
- 除 `np.savez` 和创建类 API 外，没有生成其他操作 API。
- pilot 实际耗时 62.3 秒（预算 10 秒，8 个测试），单测耗时偏高，原因待确认（可能与 Docker/Windows bind mount I/O 波动或首轮初始化开销有关）。

### 6.4 扩大 FFT subset pilot（验证 `fft`/`ifft` 生成）

第一次用 `-b 15 -i 5 -m 12` 运行时在初始化阶段崩溃（日志保留在 `results/pilot_fft_subset_m12_crash.log`）：

- 报错：`ValueError: Invalid number of FFT data points (0) specified.`，发生在 `FftRealInverse.get_out_shapes` 的 `eval` 中。
- 原因：NumPy 2.2.6 的 `irfft` 在 `n=None` 时按 `n = (a.shape[axis] - 1) * 2` 计算；输入变量 shape 为 `(1,)` 或所选轴长度为 1 时得到 `n=0`，而原 `semantic_filter` 只限制总元素数 `> 0`，未排除该情况。
- 修复：在 `FftRealInverse.on_variable_chosen` 中，若未显式指定 `n` 且所选轴长度 `< 2`，自动补 `opts["n"] = 2`（未修改 artifact/镜像）。

修复后重跑：

```bash
cd "D:/paper reproduction/arraydiff-l3"
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-pilot-fft-m12 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/pilot_fft_subset_m12,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 15 -i 5 -m 12 -r /target > results/pilot_fft_subset_m12_run.log 2>&1
```

结果：`RUN_EXIT=0`，`results/pilot_fft_subset_m12/ga_Q9FMYkOO/reports/statistics.csv`：`round=1, time=88.96, max_pop=12, budget=15, test_count=25, invalid_test_count=0`。

- 25 个测试的 a/b `result.txt` 共 50 个文件全部为 `1` 且一致；无 `error.txt`/`traceback.txt`，无 `reports/bugs/`，无差异。
- 目标 API 覆盖（按测试数统计）：
  - `np.fft.fft`：7 个测试（如 `ch_UYuUpm8V` 中 `a19 = np.fft.fft(a18, axis=-1)`）。
  - `np.fft.ifft`：3 个测试（如 `ch_7KDsUj3p` 中 `a56 = np.fft.ifft(a55, n=1)`）。
  - `np.fft.irfft`：1 个测试（`ch_zXisCkqp` 中 `a39 = np.fft.irfft(a35, norm='forward', n=2)`，其中 `a35 = np.atleast_1d(1)`，恰好验证了上述长度 1 轴修复）。
  - `np.fft.rfft`：本次 0 个测试（上一次 pilot 已出现 1 个测试）。
  - 合计 10/25 个测试包含至少一个 FFT 调用（`fft` 7 + `ifft` 3；`irfft` 所在测试同时含 `fft`）。
- 两次 pilot 合起来四类 FFT handler（`fft`/`ifft`/`rfft`/`irfft`）均已被实际生成；本次确认 `fft` 与 `ifft` 可以生成并执行通过。
- 单测平均耗时约 3.6 秒（实际 88.96 秒 / 25 测试，预算 15 秒），耗时波动原因仍待确认。

### 6.5 FFT2/shift/freq 扩展 pilot（2026-12-24）

在 `scripts/arraydiff_subset_hook/fft_handlers.py` 中新增 8 个 handler（总计 12 个 FFT handler）：

- 2D FFT：`Fft2Forward`（`np.fft.fft2`）、`Fft2Inverse`（`np.fft.ifft2`）、`Fft2RealForward`（`np.fft.rfft2`）、`Fft2RealInverse`（`np.fft.irfft2`）。输入限制 Float64/Int64、`len(shapes) >= 2`、`0 < size <= 128`；随机选择 `axes`（三维及以上以 0.6 概率选两个不同轴，否则用默认 `(-2, -1)`）、`norm`、`s`（长度为 2 的随机元组）。前三个返回 `DType.Complex`，`irfft2` 返回 `DType.Float64`。
- `irfft2` 同样规避 `n=0`：若未显式指定 `s` 且最后变换轴长度 `< 2`，自动构造 `s` 并令最后一个长度为 `2`。
- 移位：`FftShift`（`np.fft.fftshift`）、`FftInverseShift`（`np.fft.ifftshift`），输入支持 Int64/Float64/Complex，随机选择 `axes` 子集或使用默认全部轴，输出 dtype 保持不变。
- 频率轴创建：`FftFreq`（`np.fft.fftfreq`）、`FftRealFreq`（`np.fft.rfftfreq`），继承 `CreateArrayBase`，`n` 取 1–16，`d` 取 `0.1/0.5/1.0/2.0`，输出形状分别为 `(n,)` 和 `(n//2+1,)`，dtype 为 Float64。
- `sitecustomize.py` 在 `ARRAYDIFF_ENABLE_FFT=1` 时注册全部 12 个 FFT handler；冒烟验证：`Fft` subset 下 25 个 handler（13 创建 + 12 FFT），无 subset + FFT 共 220 个（208 + 12），`Poly` subset + FFT 仍为 19 个且不含 FFT；对 `(3,1)`、`(1,3)`、`(1,1)`、`(2,3,1)`、`(2,3)` 等形状各 100 次初始化新 handler 均无异常。
- 签名探测：NumPy 2.2.2 与 1.26.4 的 `fft2/ifft2/rfft2/irfft2/fftshift/ifftshift/fftfreq/rfftfreq` 签名一致，仅 2.2.2 多 `out`/`device` 可选参数；`irfft2` 在未给 `s` 且末变换轴长度为 1 时两个版本都会报 `ValueError: Invalid number of FFT data points (0) specified`。

Pilot：

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/pilot_fft_extended_subset
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-pilot-fft2 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/pilot_fft_extended_subset,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 20 -i 6 -m 16 -r /target > results/pilot_fft_extended_subset_run.log 2>&1
```

结果：`RUN_EXIT=0`，`results/pilot_fft_extended_subset/ga_1LQhMuP6/reports/statistics.csv`：`round=1, time=207.04, max_pop=16, budget=20, test_count=33, invalid_test_count=0`。

- 33 个测试的 a/b `result.txt` 共 66 个文件全部为 `1` 且一致；无 `error.txt`/`traceback.txt`，无 `reports/bugs/`，无差异。
- 本次生成的 FFT API 测试覆盖（同一测试可能含多个 API）：
  - `np.fft.fft` 3 个测试、`np.fft.ifft` 1 个测试、`np.fft.rfft` 2 个测试、`np.fft.irfft` 3 个测试；
  - `np.fft.fft2` 2 个测试、`np.fft.ifft2` 2 个测试、`np.fft.rfft2` 4 个测试、`np.fft.irfft2` 2 个测试；
  - `np.fft.fftshift` 9 个测试、`np.fft.ifftshift` 本次 0 个测试（handler 冒烟可生成 `np.fft.ifftshift(a, axes=(2,))`）；
  - `np.fft.fftfreq` 2 个测试、`np.fft.rfftfreq` 2 个测试。
- 生成代码示例：`np.fft.fft2(a36, norm='forward')`、`np.fft.ifft2(a49, norm='forward', s=(2, 6))`、`np.fft.rfft2(a13, norm='backward', s=(1, 2))`、`np.fft.irfft2(a13, s=(1, 2))`、`np.fft.fftshift(a18, axes=(1, 2, 0))`、`np.fft.fftfreq(15, d=0.1)`、`np.fft.rfftfreq(11, d=0.1)`。
- 平均单测耗时约 6.3 秒（实际 207.04 秒 / 33 测试，预算 20 秒），耗时波动原因待确认。

### 6.6 观察与后续

- 已验证“项目 overlay 新增 handler + subset hook”可以在不修改 artifact 的前提下引入新 API 类别；`ExecTransformManipulation.get_out_shapes` 能正确处理 `n/axis/norm/s/axes` 及 `irfft`/`irfft2` 的输出长度变化。
- 三次 FFT pilot 均无差异，符合小预算预期；后续需增加测试数量/重复运行以估计方差，并考虑专门构造 `out=`/`device=` 参数差异测试（1.26.4 不支持这些参数，会产生 TypeError 差异，需单独分类），以及继续扩展到 `fftn/ifftn/rfftn/irfftn` 等 API。

### 6.7 N 维 FFT API 扩展（2026-12-24）

- 在 `scripts/arraydiff_subset_hook/fft_handlers.py` 新增 `FftNTransformManipulation` 及 4 个 handler：
  - `FftNForward`（`np.fft.fftn`）、`FftNInverse`（`np.fft.ifftn`）、`FftNRealForward`（`np.fft.rfftn`）、`FftNRealInverse`（`np.fft.irfftn`）。
  - 输入限定 Float64/Int64、`len(shapes) >= 2`、`0 < size <= 128`；随机选择 `axes`（0.6 概率选 1..ndim 个不同轴）、`norm`、`s`（长度等于有效 axes 数，各值 1..8）。前三个返回 `DType.Complex`，`irfftn` 返回 `DType.Float64`。
  - 当选择 `s` 但未选择 `axes` 时显式补 `axes=tuple(range(ndim))`，避免 NumPy 2.x 报 `DeprecationWarning: axes should not be None if s is not None`。
  - `irfftn` 未给 `s` 且最后变换轴长度 `< 2` 时，自动构造 `s`（最后一个长度为 2）并显式写出 `axes`，规避默认 `s=None` 时长度 1 轴产生 `n=0` 的 `ValueError`。
- `scripts/arraydiff_subset_hook/sitecustomize.py` 注册全部 16 个 FFT handler，日志更新为 `[arraydiff-hook] FFT extension enabled (16 handlers)`。
- 冒烟：`FftN` subset 17 个 handler（13 创建 + 4 ND FFT）；`Fft` subset 29 个（13 + 16）；无 subset + FFT 224 个（208 + 16）；`Poly` subset + FFT 仍为 19 个且不含 FFT。对 `(2,3)`、`(2,3,4)`、`(3,1)`、`(3,1,2)`、`(2,3,1)`、`(1,1,1)` 各初始化 100 次并 eval 生成代码，全部无异常且 shape/dtype 与预测一致；用 `warnings.simplefilter("error", DeprecationWarning)` 验证无弃用警告。
- N 维 FFT subset pilot：

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/pilot_fftn_subset
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-pilot-fftn \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=FftN \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/pilot_fftn_subset,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 20 -i 6 -m 16 -r /target > results/pilot_fftn_subset_run.log 2>&1
```

结果：`RUN_EXIT=0`，`results/pilot_fftn_subset/ga_0508fqa8/reports/statistics.csv`：`round=1, time=187.24, max_pop=16, budget=20, test_count=33, invalid_test_count=0`。

- 33 个测试的 a/b `result.txt` 共 66 个文件全部为 `1` 且一致；无 `error.txt`/`traceback.txt`，无 `reports/bugs/`，无差异；run log 中未出现 warning/error/traceback。
- 目标 API 覆盖（按测试数统计，同一测试可含多个 API）：`np.fft.fftn` 4 个测试、`np.fft.ifftn` 2 个测试、`np.fft.rfftn` 1 个测试、`np.fft.irfftn` 5 个测试；合计 11/33 个测试包含至少一个 N 维 FFT 调用，4 个 N 维 API 均已被实际生成并执行通过。
- 生成代码示例：`np.fft.fftn(a34, axes=(0,), s=(6,))`、`np.fft.fftn(a16, norm='forward')`、`np.fft.ifftn(a13, axes=(1,), norm='forward')`、`np.fft.rfftn(a23, axes=(0, 1), norm='backward', s=(6, 4))`、`np.fft.irfftn(a44, axes=(1, 0), norm='ortho', s=(7, 4))`、`np.fft.irfftn(a52, norm='backward')`。
- 平均单测耗时约 5.7 秒（实际 187.24 秒 / 33 测试，预算 20 秒），耗时波动原因待确认。

### 6.8 `out=`/`device=` 参数差异测试与 triage（2026-12-24）

- 新增可复现探测脚本 `scripts/fft_param_diff_probe.py`（15 个固定用例，输出 JSON），分别在两个环境运行：
  - `results/fft_param_diff/numpy_222.json`（Python 3.10.16，NumPy 2.2.2）
  - `results/fft_param_diff/numpy_1264.json`（Python 3.10.18，NumPy 1.26.4）
- `out=` 跨版本差异：2.2.2 的 12 个 FFT 函数全部接受 `out=`；1.26.4 全部抛出 `TypeError: <func>() got an unexpected keyword argument 'out'`。2.2.2 docstring 对 `out` 标注 `.. versionadded:: 2.0.0`，初步分类为设计差异（API 版本演进），待核实。
- `out=` 同版本异常：2.2.2 的 `ifft2`、`irfft2` 虽然签名接受 `out=`，但实际忽略调用方传入的 `out`（`r is out` 为 `False`、`shares_memory` 为 `False`、`out` 未被修改，返回值与不传 `out` 一致）；源码 `numpy/fft/_pocketfft.py` 中 `ifft2`（约 1257 行）和 `irfft2`（约 1687 行）分别硬编码传入 `out=None`。已核实为真实 bug：上游 issue numpy/numpy#30909（2026-03-02 关闭）指出 `hfft`、`ifft2`、`irfft2` 三处问题，修复 PR numpy/numpy#30910 已合并；源码 tag 核实修复首次进入 `2.5.0rc1`/`2.5.0`，`2.4.x` 未包含；当前最新稳定版 2.5.5 已透传 `out`。另有 PR #33654（已合并 main 并经 #33840 回移植进入 2.6.0）处理 `axes=()` 空轴边界，属不同问题。
- `device=` 跨版本差异：2.2.2 的 `fftfreq`/`rfftfreq` 接受 `device="cpu"` 并返回正确频率数组；1.26.4 抛出 `TypeError: <func>() got an unexpected keyword argument 'device'`。初步分类为设计差异，待核实。
- Triage 记录（均未新建 issue）：
  - `triage/20261224-numpy-222-1264-fft-out-parameter.md`（状态：已确认（有意 API 变更，非缺陷）；分类：NumPy 2.0 起新增 `out=`）
  - `triage/20261224-numpy-222-1264-fft-freq-device-parameter.md`（状态：已确认（有意 API 变更，非缺陷）；分类：NumPy 2.0 起 Array API 兼容 `device=`）
  - `triage/20261224-numpy-222-ifft2-irfft2-out-ignored.md`（状态：已确认；分类：真实 bug，上游 #30909 已确认、#30910 已修复，2.5.0 起）
- 2026-12-30 复核：宿主 NumPy 2.5.1 与隔离 2.6.0 实跑 `scripts/fft_param_diff_probe.py`，`fftfreq`/`rfftfreq` 的 `device="cpu"` 与 12 个 FFT API 的 `out=` 均与 2.2.2 一致；NumPy 2.0 release notes（`gh-25233`/PR #25233、`gh-25536`/PR #25536）与 2.6.0 docstring `versionadded:: 2.0.0` 确认是有意 API 新增，1.26.4 无这些参数；两条记录更新为“已确认（有意 API 变更，非缺陷）”，不提交 issue。空 `axes` 记录的 2.6.0 复核见 6.15。

### 6.9 `Fft` 主实验（b100，2026-12-24）

- 运行命令：见 `notes/command-log.md` 对应记录；使用 `-b 100 -i 6 -m 16 -r /target`，结果目录 `results/main_fft_subset_b100`，run log `results/main_fft_subset_b100_run.log`。
- 统计：`results/main_fft_subset_b100/ga_EUlA3o5t/reports/statistics.csv`：`round=1, time=154.79, max_pop=16, budget=100, test_count=33, invalid_test_count=0`。
- 差异与错误：33 个测试的 a/b 共 66 个 `result.txt` 全部为 `1` 且一致；无 `error.txt`/`traceback.txt`，无 `reports/bugs/`；未发现差异。
- 日志确认 `FFT extension enabled (16 handlers)`，API subset 为 `Fft`。
- API 覆盖（按测试数统计，同一测试可含多个 API）：27/33 个测试包含至少一个 `np.fft` 调用；生成到的 API 为 `fftfreq` 7、`fftn` 6、`fftshift` 6、`rfft2` 5、`ifft2` 4、`fft2` 3、`irfft` 3、`rfft` 3、`rfftn` 3、`ifft` 2、`irfftn` 2、`rfftfreq` 1。未生成 `fft`、`ifftn`、`irfft2`、`ifftshift`（0 个测试）。
- 观察：本轮仍为 `round=1`、`test_count=33`，与 b20 扩展 pilot 相同；若后续要扩大测试样本量，需要调整种群/轮次配置或重复多次运行，而不是只提高 `-b`。

### 6.10 `Fft` 主实验（b600，2026-12-24）

- 运行命令：见 `notes/command-log.md` 对应记录；使用 `-b 600 -i 6 -m 16 -r /target`，结果目录 `results/main_fft_subset_b600`，run log `results/main_fft_subset_b600_run.log`。
- 统计：`results/main_fft_subset_b600/ga_Csvz9Isu/reports/statistics.csv`：`round=8, time=605.2, max_pop=16, budget=600, test_count=152, invalid_test_count=0`。
- 轮次明细：完成 round 0–7 共 8 轮；各轮测试数为 round 0 的 33 个，round 1–7 每轮 17 个，合计 152 个。说明预算需明显超过第 0 轮初始种群耗时（b100 约 155 秒）才会进入多轮演化。
- 差异与错误：152 个测试的 a/b 共 304 个 `result.txt` 全部为 `1` 且一致；无 `error.txt`/`traceback.txt`，无 `reports/bugs/`；未发现差异。
- 日志确认 `FFT extension enabled (16 handlers)`，API subset 为 `Fft`；16 个 FFT API 全部被生成且被执行。
- API 覆盖（按测试数统计，同一测试可含多个 API）：146/152 个测试包含至少一个 `np.fft` 调用；各 API 为 `irfftn` 69、`ifftn` 64、`rfftn` 61、`ifftshift` 55、`fftfreq` 50、`rfftfreq` 50、`irfft` 49、`irfft2` 45、`fft` 35、`ifft2` 33、`fftn` 31、`fft2` 28、`ifft` 28、`rfft` 28、`fftshift` 19、`rfft2` 16。

### 6.11 `Fft` 主实验重复（b600 repeat2，2026-12-24）

- 运行命令：见 `notes/command-log.md` 对应记录；使用 `-b 600 -i 6 -m 16 -r /target`，结果目录 `results/main_fft_subset_b600_repeat2`，run log `results/main_fft_subset_b600_repeat2_run.log`。
- 统计：`results/main_fft_subset_b600_repeat2/ga_C2a61p9L/reports/statistics.csv`：`round=9, time=644.71, max_pop=16, budget=600, test_count=169, invalid_test_count=0`。
- 轮次明细：完成 round 0–8 共 9 轮；round 0 为 33 个测试，round 1–8 每轮 17 个，合计 169 个；相比第一次 b600（8 轮、152 个测试），重复实验多进入 1 轮、多生成 17 个测试。
- 差异与错误：169 个测试的 a/b 共 338 个 `result.txt` 全部为 `1` 且一致；无 `error.txt`/`traceback.txt`；`reports/bugs/bugs.csv` 记录 1 条候选差异：`ch_11VNJCsU,array_data,"np.fft.fftn(a372, axes=(2, 1), s=(5, 6))","",586.05`。
- 候选差异核实：原始测试位于 `results/main_fft_subset_b600_repeat2/ga_C2a61p9L/7/ch_11VNJCsU`，最小测试位于 `reports/bugs/ch_11VNJCsU_minimal/`。输入 `a372` 为形状 `(3,5,3)` 的 `float64` 数组并含 `np.inf`。输出 `a374` 形状 `(3,6,5)`、`complex128`，两版本 nan=29、inf=35 且位置一致，15 个有限复数元素差异最大约 `1.60e-14`；唯一不满足 `np.isclose(..., rtol=1e-7, equal_nan=True)` 的元素是 `(1,5,0)` 的 `inf+0.8664813575272332j` vs `inf+0.866481357527233j`（虚部差 1 ULP）。artifact 比较器 `runner.py:612` 使用 `np.allclose(rtol=1e-7, equal_nan=True)`，主进程默认 NumPy 2.2.6 对完整数组返回 `False`，NumPy 2.2.2 返回 `False`，而 NumPy 1.26.4 返回 `True`；属于比较器对复数无穷大元素的 false positive（且比较结果受比较器环境版本影响），不是 `fftn` 功能差异。triage 记录：`triage/20261224-numpy-222-1264-fftn-inf-allclose-false-positive.md`（状态：非缺陷；分类：无效输入或测试问题）。
- 日志确认 `FFT extension enabled (16 handlers)`，API subset 为 `Fft`；16 个 FFT API 全部被生成且被执行。
- API 覆盖（按测试数统计，同一测试可含多个 API；排除 `reports/` 下副本）：152/169 个测试包含至少一个 `np.fft` 调用；各 API 为 `fftfreq` 74、`rfftfreq` 74、`fftshift` 67、`fft` 55、`fft2` 26、`fftn` 52、`ifft` 51、`ifft2` 8、`ifftn` 50、`ifftshift` 17、`irfft` 45、`irfft2` 36、`irfftn` 17、`rfft` 40、`rfft2` 54、`rfftn` 24。
- 结论：本次重复实验覆盖了全部 16 个 FFT API，产生 1 条候选差异但核实为非缺陷 false positive；当前 `Fft` 扩展实验未确认新的真实框架 bug。

### 6.12 非有限数组比较器修复（2026-12-24）

- 新增 `scripts/arraydiff_subset_hook/array_compare.py`：提供 `non_finite_allclose` 与 `NumpyProxy`。先检查形状，再用原始 `np.allclose` 处理普通数组（保持原有有限数组行为）；仅当原比较失败且数组包含 `NaN`/`Inf` 时，按实数/虚部分量分别比较 NaN 掩码、Inf 掩码及正负号、有限值（保持 `rtol`/`atol`）。用于消除 `inf + finite*j` 虚部 1 ULP 差异导致的 false positive，同时保留 Inf/NaN 位置或符号不一致时的真实差异判定。
- 扩展 `scripts/arraydiff_subset_hook/sitecustomize.py`：新增 `ARRAYDIFF_COMPARE_FIX=1` 开关（默认关闭）。开启时仅替换 `chromosome.runner` 模块中的 `np` 为代理对象，使 `runner.py:612` 与 `runner.py:1022` 的数组比较使用修复逻辑；不修改 artifact 原件，不改变 FFT handler。
- 新增固定探测脚本 `scripts/arraydiff_compare_probe.py`，覆盖 13 组合成用例（复数 `inf + finite*j` 1 ULP、Inf 符号/位置不一致、NaN 位置一致/不一致、复分量交换、有限值容差内外、整数、形状不一致）及本次候选 `a374` 保存数组。
- Probe 结果（默认 `/opt/conda/bin/python3`，NumPy 2.2.6）：
  - 开关关闭：`runner_np_type=module`；原始 `np.allclose(a374_a, a374_b, rtol=1e-7, equal_nan=True)=False`；`hook_active_matches_flag` 通过；`RESULT: PASS`。
  - 开关开启：日志输出 `[arraydiff-hook] non-finite array comparison fix enabled`；`runner_np_type=NumpyProxy`；`runner.np.allclose(...)=True`；`RESULT: PASS`。
  - 初次运行 probe 时发现两处测试预期问题（`finite` 差异 1e-13 仍小于 `rtol=1e-7`，以及形状检查应早于 `np.allclose` 的广播行为），已调整用例并将形状检查前置，最终两个模式均 PASS。
- 短 pilot：`-b 20 -i 6 -m 4`，结果目录 `results/pilot_fft_compare_fix_b20_m4/ga_975QFAv8`，`statistics.csv`：`round=1, time=34.03, max_pop=4, budget=20, test_count=8, invalid_test_count=0`；8 个测试的 a/b 共 16 个 `result.txt` 全部为 `1`，无 `error.txt`/`traceback.txt`，无 `reports/bugs/`；run log 同时出现 `non-finite array comparison fix enabled` 与 `FFT extension enabled (16 handlers)`。该短 pilot 仅用于验证修复开关不影响 fuzzer 流程，不作为扩大实验样本。
- 基准行为保持不变：未设置 `ARRAYDIFF_COMPARE_FIX=1` 时仍使用官方 artifact 原始 `np.allclose` 行为；后续正式实验使用该开关时应统一记录在命令和结果说明中。

### 6.13 `Fft` 主实验重复（b600 repeat3，开启比较器修复，2026-12-24）

- 运行命令：见 `notes/command-log.md` 对应记录；使用 `-b 600 -i 6 -m 16 -r /target`，并开启 `ARRAYDIFF_COMPARE_FIX=1`；结果目录 `results/main_fft_subset_b600_repeat3`，运行目录 `results/main_fft_subset_b600_repeat3/ga_u7dVPgSK`，run log `results/main_fft_subset_b600_repeat3_run.log`。
- 统计：`reports/statistics.csv`：`round=11, time=641.06, max_pop=16, budget=600, test_count=203, invalid_test_count=0`。
- 轮次明细：完成 round 0–10 共 11 轮；round 0 为 33 个测试，round 1–10 每轮 17 个，合计 203 个；三次 b600 的测试总数分别为 152、169、203（方差来源包含运行时预算只在轮间检查、无随机种子等）。
- 差异与错误：203 个测试的 a/b 共 406 个 `result.txt` 全部为 `1` 且一致；无 `error.txt`/`traceback.txt`；`reports/bugs/bugs.csv` 记录 1 条候选差异：`ch_kX5u4nQU,array_data,"np.fft.fft(a157, norm='forward')","",459.75`。
- 候选差异核实：原始测试位于 `results/main_fft_subset_b600_repeat3/ga_u7dVPgSK/7/ch_kX5u4nQU`，最小测试位于 `reports/bugs/ch_kX5u4nQU_minimal/`。`a157` 为形状 `(3,8)` 的 `float64` 数组，含 5 个 `np.inf`；输出 `a377` 形状 `(3,8)`、`complex128`。NumPy 2.2.2 的 `a377` 有 6 个 NaN、22 个 Inf，NumPy 1.26.4 有 10 个 NaN、22 个 Inf；`real_close=False`、`imag_close=True`，第 0 行索引 1/3/5/7 在 2.2.2 为有限实部 + ±inf 虚部，在 1.26.4 为 `nan` 实部 + ±inf 虚部。原始 `np.allclose` 与修复后的 `non_finite_allclose` 均返回 False，确认不是比较器 false positive。
- 最小复现：`x = np.array([0,0,0,0,0,0,np.inf,0], dtype=float)` 调用 `np.fft.fft(x)`，NumPy 2.2.2/2.2.6/2.5.1 输出 `['(inf+0j)', 'infj', '(-inf+0j)', '-infj', '(inf+0j)', 'infj', '(-inf+0j)', '-infj']`，NumPy 1.26.4 输出 `['(inf+0j)', '(nan+infj)', '(-inf+0j)', '(nan-infj)', '(inf+0j)', '(nan+infj)', '(-inf+0j)', '(nan-infj)']`；对 `a157` 的 `norm=None/forward/backward/ortho` 均存在同类差异，仅缩放不同。
- 上游核查：NumPy 2.0 的 pocketfft gufunc 重构 PR `numpy/numpy#25536`（2024-01-19 合并）把旧 C pocketfft 替换为 C++ `pocketfft_hdronly.h` 并改用 gufunc；2.0.0–2.5.5 使用相同 pocketfft submodule commit `33ae5dc94c9cdc7f1c78346504a85de87cadaa12`，1.26.4 使用旧 `_pocketfft.c`。2026-12-27 实跑 2.2.2/2.2.6/2.5.1/2.5.5/2.6.0rc1 均为 2.x 模式，1.26.4 不同；未找到 NumPy 上游直接对应此 NaN/Inf 模式差异的 issue；Sagebrush #3270/#3658 与 PDLPorters/pdl #577 有非有限 FFT 输出顺序依赖的旁证。未提交 issue。
- Triage 记录：`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`（状态：已确认（已知上游实现变更/环境差异，非 bug）；分类：NumPy 2.0 PR #25536 C→C++ pocketfft/gufunc 变更；不按 bug 计数）。
- 日志确认 `non-finite array comparison fix enabled`、`FFT extension enabled (16 handlers)`、API subset 为 `Fft`。
- API 覆盖（只统计 a-side 测试，同一测试可含多个 API）：183/203 个测试包含至少一个 `np.fft` 调用；各 API 为 `fft` 82、`fft2` 40、`fftfreq` 82、`fftn` 97、`fftshift` 46、`ifft` 82、`ifft2` 95、`ifftn` 49、`ifftshift` 111、`irfft` 85、`irfft2` 64、`irfftn` 48、`rfft` 84、`rfft2` 53、`rfftfreq` 94、`rfftn` 70。
- 结论：开启比较器修复后的第三次 b600 重复实验仍覆盖全部 16 个 FFT API，产生 1 条候选差异；核实为含 `np.inf` 输入时跨版本 FFT 输出 NaN 模式差异，不是比较器误报，也尚不能确认为上游 bug。

### 6.14 FFT 扩展实验定量汇总与 NumPy 2.5.5 复核（2026-12-24）

- 新增 `notes/fft-experiment-summary.md`，汇总 b100 与三次 b600 的测试数、轮次、耗时、API 覆盖、候选/有效/无效差异及重复方差。
- 三次 b600 核心指标：轮次 8/9/11（均值 9.33 ± 1.53）；测试数 152/169/203（174.67 ± 25.97）；耗时 605.20/644.71/641.06 秒（630.32 ± 21.83）；含 FFT 测试数 146/152/183（160.33 ± 19.86）；每次均覆盖 16/16 个 API；候选差异合计 2 条（repeat2 比较器 false positive 1 条，repeat3 跨版本非有限 FFT 输出差异 1 条待确认）。
- 在隔离目录 `C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255` 实际安装并运行 NumPy 2.5.5（Python 3.12）：最小复现输出与 2.2.x 一致；用保存的 `a157` 计算 `np.fft.fft(a157, norm="forward")` 与 2.2.2 侧保存的 `a377` 逐元素完全一致，与 1.26.4 侧仍差 4 个实部位置（NaN 6 vs 10，Inf 22 vs 22）。
- `triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md` 已补充 2.5.5 证据和提交判断：最新稳定版仍复现，但不建议直接作为 bug issue 提交，因为 `inf` 输入的 FFT 输出模式未被文档保证、数学上也未定义；当前不提交 issue。

### 6.15 系统化 FFT `out=` 契约探测（2026-12-24）

- 新增 `scripts/fft_out_contract_probe.py`：固定 178 个用例，覆盖 14 个 FFT API 的 `basic_valid`、`wrong_shape_axis`、`wrong_shape_other_axis`、`wrong_shape_broadcastable`/`restricted_axes_broadcastable_wrong_shape`、`wrong_dtype_kind`、`narrower_dtype`、`noncontiguous_out`、`readonly_out`、`alias_input`、`n_changed_valid`、`n_changed_wrong_shape`、空 `axes=()` 三种变体、非平凡/单轴/输入 size-1 轴多轴 `s` 等场景；脚本支持 `ARRAYDIFF_PROBE_NUMPY_PATH` 在 `import numpy` 前注入隔离安装路径，并输出每个用例的状态、返回值形状/dtype、是否返回 `out`、内存共享、数值匹配及机械 flags。
- 运行结果：`results/fft_out_contract/numpy_222.json`（NumPy 2.2.2，Python 3.10.16）与 `results/fft_out_contract/numpy_255.json`（NumPy 2.5.5，Python 3.12.9）；每版本 178 用例，机械 flagged 分别为 60 与 36 条（flags 含 `wrong_shape_accepted`、`out_not_used`、`returned_input`、`values_mismatch`、`wrong_dtype_kind_accepted`、`readonly_out_accepted`、`alias_mismatch`）。
- 基础有效 `out`：2.5.5 全部 14/14 函数通过（返回 `out`、共享内存、`out_changed=True`、数值匹配）；2.2.2 中 `hfft`/`ifft2`/`irfft2` 忽略 `out`（已知 #30909），其余 11 个通过。
- 已提交候选契约/形状校验问题：`out` 形状错误但未变换轴输入长度为 1 时，ufunc 广播接受并写入错误形状。最小复现 `x=np.array([[1.,2.,3.]])`、`out=np.full((4,3),-1.0,dtype=np.complex128)`、`r=np.fft.fft(x, axis=-1, out=out)`，2.2.2/2.5.5/2.6.0rc1 均返回 `r is out True`、`r.shape==(4,3)`、4 行均为 `fft(x)` 广播副本，无 `ValueError`。2.5.5/2.6.0rc1 真正广播接受 14/14 API（6 个 1D 输入 2D + 8 个 `axes=(1,)`），2.2.2 11/14；`_raw_fft` 仅检查 `len(shape) != a.ndim or shape[axis] != n_out`，NumPy `main` commit `65f89ed8`（2026-12-23）仍如此；未检索到直接上游 issue/PR。记录 `triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`（状态：已提交、待上游确认；分类：API 契约/形状校验问题；已提交 numpy/numpy#33824，截至 2026-12-30 复核 open/Backlog、5 条评论、updated_at=2026-12-27T17:05:32Z；2026-12-27T13:01:49Z 维护者 `ngoldbaum` 新增反馈 “Don't copy/paste from an LLM. Use your own words.”（comment 8120933396），第三方用户回复同意（comment 8125763432，非技术确认），尚无新的技术结论或维护者确认），上游 issue 记录与已发布回复 `notes/issue-draft-fft-out-wrong-shape-broadcast.md`。2026-12-27 本地 24 用例影响探测（`scripts/fft_out_wrong_shape_impact_probe.py`，结果 `results/fft_out_contract/wrong_shape_impact_{222,251,255,260rc1}.json`）：2.2.2 接受 11 条、2.5.1/2.5.5/2.6.0rc1 接受 14 条，全部 11/11 或 14/14 与广播基线精确一致、数值不一致 0、输入被修改 0、哨兵残留 0（2.2.2 的 3 个 #30909 忽略 `out` 用例外），dtype/多轴广播/非连续视图均正常，未见数值错误或越界写；归类契约/形状校验问题，待上游判断是否为设计行为。
- 同源次要数值错误：`x` 形状 `(1,3)`、`s=(4,5), axes=(0,1)`、`out` 形状 `(4,5)` 时，`fftn(x, out=out, s=(4,5), axes=(0,1))` 在 2.5.5/2.2.2 均返回 `out` 但 `max_abs_diff=18.0`；2.5.5 受影响 `fft2/ifft2/rfft2/fftn/ifftn/rfftn`，2.2.2 受影响 `fft2/rfft2/fftn/ifftn/rfftn`（`ifft2` 忽略 `out`），`irfft2/irfftn` 正确。上游 PR `#32973`（merged 2026-11-16，晚于最新稳定版 2.5.5 发布 2026-11-15）在 2.6.0rc1 中已修复该路径（`max_abs_diff == 0.0`）；2026-12-27 影响探测在 2.2.2/2.5.1/2.5.5 复现 `18.0`、2.6.0rc1 为 `0.0`，与主错误形状广播路径分开记录；主复现在 2.6.0rc1 仍存在。
- 空 `axes=()`：2.2.2/2.5.5（及宿主 2.5.1）相同：`fft2/ifft2/fftn/ifftn` 无 `out` 返回输入本身（`r is x=True`），带 `out` 仍返回输入并忽略 `out`；`rfft2/rfftn` 抛 `IndexError: list index out of range`；`irfft2/irfftn` 抛 `IndexError: tuple index out of range`（`s=(), axes=()` 为 list index out of range）。属已知上游问题：`#28890` 已由 `#32973` 合并 main 解决空 axes 返回输入/IndexError 部分；PR `#33654` 已合并 main（`9c81814d`，2026-12-24）并经 PR `#33840` 回移植（`3af239aa`，合并 `847be6b8`）进入 v2.6.0（tag `58ae5844`，2026-12-28）。2026-12-30 隔离 2.6.0 实测（178 用例）：`fft2/ifft2/rfft2/fftn/ifftn/rfftn` 三种空 axes 用例发 `DeprecationWarning`，仍返回输入并忽略 `out`（`rfft2/rfftn` 不再抛 `IndexError`）；`irfft2/irfftn` 改抛 `ValueError: N-D transforms need at least one axis to transform.`；最终 diff 未实现 copy/`out` 写入。记录 `triage/20261224-numpy-222-255-fft-empty-axes-out.md`（状态：已确认/已知上游问题；未重复提交）。
- 其他：非连续步长 2 的 `out` 在 2.5.5 全部正常；只读 `out` 在 2.5.5 全部抛 `ValueError`，2.2.2 的 #30909 三个函数因忽略 `out` 而接受；别名 `out=x` 在 2.5.5 的 6 个 complex 输入函数原地正常，2.2.2 `ifft2` 忽略 `out`；dtype 检查中实数输出函数接受 complex128 `out` 属 safe cast，窄 dtype 转换产生精度损失属 dtype 观察。
- 对报告的意义：系统化 probe 加固了“FFT `out=` 契约”一节的证据链，区分了已确认 #30909 修复、已知上游空 axes 问题、以及一个待确认的广播形状校验缺口；当前不宣称新 bug，等待是否提交上游的决定。

### 6.16 FFT 非有限输入过滤/标记（2026-12-27）

- 目的：针对 65 条 `np.inf` 候选全部来自直接含 `np.inf`/`np.nan` 的 FFT 输入（已知上游实现变更/环境差异，PR #25536，非 bug），在项目只读 hook 中提供可选策略，避免同类候选反复挤占有效差异统计；官方 artifact 与 handler 未修改。
- 实现位置：`scripts/arraydiff_subset_hook/fft_handlers.py`、`sitecustomize.py`。新增 `ARRAYDIFF_FFT_NONFINITE_MODE=off|mark|filter`，默认 `mark`；非法值启动时报 `ValueError` 并在 stderr 打印实际策略。
  - `off`：保持原行为。
  - `mark`：若 FFT handler 选中的输入数组在创建代码中静态直接含 `np.inf`/`np.nan`，在生成语句末尾追加注释 `# fft_nonfinite_input`；不改变生成/筛选行为，保持既有复现口径。
  - `filter`：`semantic_filter` 排除创建代码中静态直接含 `np.inf`/`np.nan` 的可选数组；若无其他满足形状约束的候选，则该 handler 本次视为不满足。
- 检测方式与修正：通过创建对象的 `get_create_array_code("np")` 匹配 `\bnp\.(?:inf|nan)\b`。`CreateFixedMultipleArraysBase`（如 `np.atleast_2d([[...]], [[np.inf,...]])`）初始时所有子数组共享同一创建 wrapper；首轮真实 mark pilot 因此误标了有限的 `a13`。修正为在同一 `ArrayVariableManager` 中按共享 `creation.o` 的兄弟顺序解析到具体子数组的创建对象；修正后同一固定种子（`20261227`）重跑不再误标。
- 边界：这是静态创建来源检测，不检查运行时值；由运算派生的非有限值（如 `np.log(0)`、除以零）不会被识别。`mark` 注释只做可见标记，不改变测试结果；`filter` 可能缩小可选变量集合、影响生成覆盖。策略尚未用于重跑既有 37 次主统计与 65 条 triage，历史记录口径不变。
- 离线验证：确定性探测 `scripts/fft_nonfinite_input_probe.py` 在容器 `/opt/conda/bin/python` 下 51 项检查全部通过（覆盖 `off`/`mark`/`filter`、默认 `mark`、非法值报错、1D/2D/N-D/shift、`Full`/`AtLeast2D` 固定多数组分支）；固定种子 1 轮 pilot（`ARRAYDIFF_MAX_ROUNDS=1`、`-b 240 -i 4 -m 8`、`--network none`）mark 与 filter 均生成 16 tests、0 invalid。mark 修正前 pilot 的误标说明见 `notes/command-log.md` 2026-12-27 条目。
- b600 filter 对照（2026-12-27，对齐 L3+ 统一比较器配置，`--network none`，`-b 600 -i 6 -m 16`）：退出码 0，日志确认 policy `filter`；`round=12, time=615.25, test_count=220, invalid_test_count=0`，0 候选、0 error/traceback，202/220 个测试含 FFT 调用、覆盖 16/16 API。与 L3+ 统一比较器 b600 ×5（测试 182.60±14.22、候选 5/5）相比方向一致但仅单次无种子，不能作显著性或因果结论；结果目录 `results/fft_nonfinite_filter_b600/`（gitignored），不计入既有 37 次统计。
- filter 边界实测：静态 AST 审计发现 1/220 个测试（`5/ch_f2dcRDiY`）仍使用直接含 `np.inf` 的 `a41 = np.full((9, 1), np.inf, ...)` 作为 `fftn`/`rfft` 输入（2/4732 个 FFT 调用）；该测试两侧一致、0 候选。filter 仅在 handler 选变量时过滤，后续变异可把已选数组的创建语句改为含 `np.inf` 的 `Full`（与 `ChangeOperator.mutate_array_create_once` 路径一致，具体轨迹未逐日志记录）；严格排除需生成后审计或约束创建语句变异。
- 生成后静态审计（2026-12-27 追加，仅 `filter` 模式）：新增 `scripts/arraydiff_subset_hook/fft_static_audit.py`，对生成测试做 AST 扫描（支持顶层与函数体、`If`/`Try`/循环/`with`、单/多目标 `np.atleast_*` 对齐、有限重赋值清除），标记 14 个 `np.fft` transform/shift API 输入参数（位置首参或关键字 `a`/`x`）为静态直接含 `np.inf`/`np.nan` 的变量或直接字面量的调用。`sitecustomize.py` 在 `ARRAYDIFF_ENABLE_FFT=1` 且 `ARRAYDIFF_FFT_NONFINITE_MODE=filter` 时内存包装 `DifferentPythonRunner.run` 与 `run_batch`：执行前审计 `chromosome.statements.get_code("np")`；若违规，先 `prepare_file_to_execute` 保留生成文件，再返回 skipped `RunnerResult(success=True, error=None, locate=-1, coverage={})`，不执行测试、不产生结果/候选/invalid（GA 已递增的 `test_count` 不变），向 `<run_dir>/fft_static_audit.jsonl` 追加 `{"lib","file_name","rs","sub_dir","violations"}` 并打印 stderr 跳过信息；`run_batch` 仅把无违规染色体按原顺序交给原实现。`dry_run=True`（报告写入路径）不受影响；官方 artifact 未修改。启动日志新增 `FFT post-generation static audit enabled`。
- 审计验证（2026-12-27）：`fft_nonfinite_input_probe.py` 扩展至 62 项全部通过；新增 `fft_static_audit_probe.py` 在容器内对真实 `Chromosome` 验证 `run_batch`/`run` 跳过路径、生成文件保留、无 `result.txt`、JSONL 2 条事件；对既有 b600 结果只读重审准确命中 `ga_kCzmZQ0c/5/ch_f2dcRDiY` a/b 各 2 个调用（共 4 处），无其他命中；固定种子 1 轮离线 pilot（`-b 240 -i 4 -m 8`）16 tests、0 invalid、0 跳过、0 错误。边界同前：不识别运行时派生非有限值。
- 带审计 filter b600 对照（2026-12-27，`--network none`，`-b 600 -i 6 -m 16`，对齐 L3+ 统一比较器配置）：退出码 0；`ga_3vq7W5hZ`：`round=13, time=628.43, test_count=237, invalid_test_count=0`。审计跳过 2 个测试并保留生成文件（`10/ch_dHD9otAP` 的 `ifft2(a130)`、第 11 行 `a130` 含 `np.inf`；`11/ch_gjRgP9fn` 的 `irfft2(a156)`、第 36 行 `a156 = np.full((5, 6, 1), np.inf, ...)`），各有 1 条 JSONL 事件；实际执行 235 个测试，a/b 共 470 个 `result.txt` 全为 1，0 候选、0 error/traceback，执行测试中 222/235 含 FFT、覆盖 16/16 API（5580 次调用）。独立重审仅命中这 2 个测试的 a/b 共 4 处违规，无其他静态直接非有限 FFT 输入。结果目录 `results/fft_static_audit_filter_b600/`（46MB，gitignored），不计入既有 37 次统计。



