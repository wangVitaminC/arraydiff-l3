# ArrayDiff Artifact 阅读笔记（README / INSTALL / 配置）

> 记录时间：2026-12-24。来源：Zenodo v2（https://zenodo.org/records/19312972）下载的 `artifact/array_diff_artifact.zip`。
> 本轮仅做只读检查与解压，未运行任何 artifact 脚本、未调用 LLM API、未运行 GPU 任务、未加载 Docker 镜像。
> 所有内容以解压后的原始文件为准；原文用引用块标出，总结中的推断均标为“待确认”。

---

## 1. 压缩包与解压信息

| 项目 | 值 |
|---|---|
| 路径 | `artifact/array_diff_artifact.zip`（不提交 git） |
| 大小 | 3,645,757,574 字节（约 3.6 GB） |
| 类型 | zip（整体 store 不压缩），顶层目录 `array_diff_artifact/` |
| MD5 | `bf975a01133e36e0f06d929b131e3144`（与 Zenodo 元数据一致） |
| 条目数 | 3,269,667 个条目（2,771,009 个文件条目） |
| zip 头记录的解压总大小 | 约 12.14 GB |
| 解压位置 | `artifact/extracted/array_diff_artifact/`（`artifact/` 已被 .gitignore 忽略） |

解压工具：Windows 自带 bsdtar（`C:/Windows/System32/tar.exe -xf array_diff_artifact.zip -C extracted`）。

解压校验结果（2026-12-24）：
- tar 无报错输出（输出仅 `EXTRACT_EXIT=0`；注：原命令经管道 `| tail -5`，该退出码实际是 tail 的，故另做了文件计数校验）。
- 按顶层目录比对文件数：code 54/54、differences 5/5、rq1 626/626、rq2 2,770,315/2,770,315，其余顶层文件逐个存在且大小与 zip 一致；合计 2,771,009 个文件，**全部匹配**。
- 路径长度：解压后最长路径 184 字符，没有 ≥260 的路径，无 Windows 路径过长/截断问题。
- 顶层 16 个条目全部存在：README.md、INSTALL.md、REQUIREMENTS.md、STATUS.md、LICENSE、paper.pdf、differences_with_valid_input.md、differences_with_invalid_input.md、arraydiff.tar、code/、differences/、rq1/、rq2/。

### 关于“12.14 GB vs 30 GB”
- Zenodo 记录描述原文：
  > After unzipping the zip file (This requires 30GB disk space), the main file, **README.md**, is in the root directory.
- 解压后的 4 个 md 文档（README/INSTALL/REQUIREMENTS/STATUS）**没有**提任何磁盘或内存数字。
- 差异说明（待确认部分为推断）：zip 头里所有文件未压缩大小之和约 12.14 GB，这只是文件逻辑大小；实际有约 277 万个极小文件（大量 `.py/.m` 测试），NTFS 按簇分配（每文件至少 4 KB）叠加目录元数据后实际占用会明显膨胀，再加上 Docker 加载镜像（`arraydiff.tar` 1.98 GB，加载后占用更大），作者给出 30 GB 的保守要求是合理的。实际占用需在解压完成后用可靠方式核对（本轮未精确统计）。

---

## 2. 解压后顶层目录结构

```
artifact/extracted/array_diff_artifact/
├── README.md                      # 入口说明（524 B）
├── INSTALL.md                     # 安装/运行说明（3425 B）
├── REQUIREMENTS.md                # 运行要求（231 B）
├── STATUS.md                      # 徽章申请（392 B）
├── LICENSE                        # BSD-3-Clause（1530 B）
├── paper.pdf                      # 论文（1,881,000 B）
├── differences_with_valid_input.md    # 51 条有效输入差异（38950 B）
├── differences_with_invalid_input.md  # 54 条无效输入差异（33912 B）
├── arraydiff.tar                  # Docker 镜像 tar，1,981,450,240 B（约 1.98 GB）
├── code/                          # ArrayDiff 原型源码（Python）
│   ├── __main__.py                # 主入口（argparse）
│   ├── requirements.txt
│   ├── requirements_cupy.txt
│   ├── chromosome/                # 染色体/测试生成：runner.py, manipulation_array.py, base.py, create_array.py, basic.py, statement.py, scalar.py, utils.py
│   ├── ga/                        # 搜索算法：fitness_fun.py, fitness.py, mosa.py, base.py
│   ├── utils/                     # properties.py, helper.py
│   ├── scripts/                   # numpy_api_miner.py, octave_api_miner.py, numpy_api_cheker.py, check_api_shared_signature.py, check_api_yaml_file.py
│   └── test/                      # 31 个 pytest 测试文件 + mock_numpy_min.py
├── differences/                   # assert_utils.py, test_argmax_axis.py, test_reshape.py 及输出 txt
├── rq1/                           # 5 个模型的 API 映射结果
│   ├── deepseek-reasoner/exp_1/   # exp_1.log, 约 111–132 个 Octave API yaml（如 sin.yaml）, api_shared_signature.csv 等 3 个 csv
│   ├── deepseek-chat/exp_1/
│   ├── llama-maverick/exp_1/
│   ├── qwen3-32B/exp_1/
│   └── qwen3-14B/exp_1/
└── rq2/                           # 实验原始数据
    ├── numpy_cupy/                # NumPy 2.1.0 - CuPy
    ├── numpy_2.2.2_cupy/          # NumPy 2.2.2 - CuPy
    ├── numpy_versions/            # NumPy 两个版本
    ├── octave_versions/           # Octave 两个版本
    ├── numpy_archs/               # NumPy 跨两种 CPU 架构
    ├── ghostwrite_tests/          # GhostWriter 生成的测试
    ├── titan/                     # Titan 生成的测试（titan_octave_1..5 等）
    ├── run_results_ghostonnumpyversion/
    └── run_results_ghostonnumpyarch/
```

- 压缩包内**没有 Dockerfile**，也**没有 `.env`、`.cfg`、`.sh` 等配置文件**；Docker 镜像构建过程只能从 `arraydiff.tar` 的镜像 history 中看到（见第 6 节）。
- 扩展名统计（zip）：py 2,234,769；m 526,474；txt 3,645；npz 1,826；coverage 1,798；lock 1,792；yaml 606；npy 65；csv 15；md 6；json 5；log 5；pdf 1；tar 1。
- `rq2/*/.../reports/bugs/ch_*/` 下是检测到的差异样例，每个有 `ch_<id>` 和最小化版本 `ch_<id>_minimal`。

---

## 3. README / INSTALL / REQUIREMENTS / STATUS 原文

### README.md（全文）
> # Artifact of LLM-Assisted Input-Requirement-Aware Differential Testing of Array Programming Frameworks
>
> This artifact includes:
> 1. The source code.
> 2. The Docker image containing ArrayDiff prototype.
> 3. The experimental data.
>
> The introduction to use the artifact is in [INSTALL.md](INSTALL.md). The requirements for running ArrayDiff are in [REQUIREMENTS.md](REQUIREMENTS.md). The status of our artifact evaluation is in [STATUS.md](STATUS.md). The license is in [LICENSE](LICENSE). The paper is in [PAPER.pdf](PAPER.pdf).

### REQUIREMENTS.md（全文）
> # Requirements for running ArrayDiff
>
> To run ArrayDiff, you need to prepare a Unix-like (for basic unix commands) computer with [Docker](https://www.docker.com/) or [docker-desktop](https://www.docker.com/products/docker-desktop/).

### STATUS.md（全文）
> # Badges
>
> We apply for the badges Artifacts Evaluated - Functional, Artifacts Evaluated - Reusable, and Artifacts Available.
>
> Our artifact contains ArrayDiff's source code, the Docker image for running ArrayDiff, and the experimental data. We have provided detailed instructions for using the artifact in [README.md](README.md) and [INSTALL.md](INSTALL.md). We release the artifact on Zenodo.

### INSTALL.md（关键原文）
> ## ArrayDiff Prototype
>
> [code](./code) contains the source code of ArrayDiff prototype. The main file is [__main__.py](./code/__main__.py).
>
> To run ArrayDiff out of the box, we provide a Docker image containing the prototype. You need to prepare a Unix-like (for basic unix commands) computer with [Docker](https://www.docker.com/) or [docker-desktop](https://www.docker.com/products/docker-desktop/).
>
> ### Load docker image
> ```bash
> docker load --input arraydiff.tar
> ```
>
> ### Prepare output dir
> ```bash
> mkdir -p output
> ```
>
> ### Run ArrayDiff
> ```bash
> docker run -it --rm --mount src="$(pwd)/output",target=/target,type=bind arraydiff-numpy-222-1264 -b 10  -i 5  -m 10 -r /target
> ```
> This command runs ArrayDiff on NumPy-2.2.2 and NumPy-1.26.4. The budget is 10 seconds, the initial test length is 5, and the max population is 10. You can increase them to generate more tests for difference detection.

RQ1 原文（节选）：
> The results of five models are in:
> 1. [deepseek-reasoner](./rq1/deepseek-reasoner/exp_1): [log_file](./rq1/deepseek-reasoner/exp_1/exp_1.log) shows the original output of LLM. [sin.yaml](./rq1/deepseek-reasoner/exp_1/sin.yaml) shows the api match. [api_shared_signature.csv](./rq1/deepseek-reasoner/exp_1/api_shared_signature.csv) shows the indirect match. [non_array.csv](./rq1/deepseek-reasoner/exp_1/octave_api_non_array.csv) shows the non-array APIs identified by LLM.
> 2. [deepseek-chat](./rq1/deepseek-chat/exp_1)
> 3. [llama-maverick](./rq1/llama-maverick/exp_1)
> 4. [qwen3-32B](./rq1/qwen3-32B/exp_1)
> 5. [qwen3-14B](./rq1/qwen3-14B/exp_1)

RQ2 原文（节选）：
> The original data of ArrayDiff on four experimental testing pairs (NumPy-CuPy, NumPy's two versions,  Octave's two versions, NumPy across two architectures) are in:
> 1. [NumPy_2.1.0-CuPy](./rq2/numpy_cupy)
> 2. [NumPy_2.2.2-CuPy](./rq2/numpy_2.2.2_cupy)
> 3. [NumPy's two versions](./rq2/numpy_versions)
> 4. [Octave's two versions](./rq2/octave_versions)
> 5. [NumPy across two architectures](./rq2/numpy_archs)
>
> We leverage [NumPy-CuPy's one execution data](./rq2/numpy_cupy/ga_semantic_nan/ga_2SQWU9A0/reports/bugs) as an example to illustrate them. It stores all differences detected in the genetic algorithm. An item contains a reproducible test. Each item has a folder ending with "_minimal". For example, [ch_0013zWWR](...) 's minimized version is [ch_0013zWWR_minimal](...).
>
> We do not include all the tests generated in the algorithm since the data are too large. The artifact only contains those detecting differences.
>
> [ghostwriter_tests](./rq2/ghostwrite_tests) stores GhostWriter's generated tests for NumPy APIs.
>
> [titan](./rq2/titan) stores Titan's generated tests for NumPy/CuPy and Octave.

差异汇总（节选）：
> 1. [differences_with_valid_input.md](./differences_with_valid_input.md) presents 51 differences with valid inputs (24 only by ArrayDiff; 3 only by TitanFuzz; 23 by ArrayDiff and TitanFuzz; 1 only by GhostWriter).
> 2. [differences_with_invalid_input.md](./differences_with_invalid_input.md) presents 54 differences with invalid inputs.

> 注：README 写 "four experimental testing pairs" 但下面列了 5 项（另有 `numpy_archs`），且实际 `rq2/` 中还有 README 未提及的 `run_results_ghostonnumpyarch`、`run_results_ghostonnumpyversion`。均以实际目录为准。

---

## 4. 官方运行方式、依赖与磁盘需求

- **官方运行方式：Docker（首选，开箱即用）**。在类 Unix 环境（含 docker-desktop，Windows 下用 Docker Desktop + WSL2 即可）加载 `arraydiff.tar` 后运行 `arraydiff-numpy-222-1264` 镜像；镜像内是 Python 3 Conda 环境。
- 也提供**本地 Python 源码**（`code/`，入口 `__main__.py`），但本地运行需要自行准备两个 NumPy 版本的 Python 环境、Octave 等；官方文档没有给出本地直接运行的步骤（待确认是否可行/需要额外配置）。
- **不用 GPU 的组合也可运行**：官方默认示例 `arraydiff-numpy-222-1264` 是 NumPy-2.2.2 vs NumPy-1.26.4，CPU 即可。
- **Python 依赖**（`code/requirements.txt`）：
  ```
  numpy~=2.2.2
  mock~=4.0.3
  pytest~=8.3.3
  coverage~=7.6.4
  sympy~=1.13.2
  instructor~=1.8.3
  pydantic~=2.11.2
  openai~=1.84.0
  beautifulsoup4
  pyyaml
  ```
  `code/requirements_cupy.txt` 仅把 `numpy~=2.2.2` 改为 `numpy==2.1.0`，其余相同。
- **磁盘/内存**：四个官方文档都没有写内存要求；磁盘仅在 Zenodo 描述中写 “After unzipping the zip file (This requires 30GB disk space)”。参考值：zip 3.6 GB、解压文件逻辑大小约 12.14 GB、镜像 tar 1.98 GB、Docker 加载镜像后另占空间；手头交接文档建议预留 50–100 GB。
- **镜像构建痕迹**（来自 `arraydiff.tar` 的 config history）：
  - 基础：Anaconda Miniconda（`Miniconda3-py312_24.11.1-0-Linux-x86_64`）
  - `conda create -n py_310_numpy_222 python=3.10`，pip 安装 `numpy==2.2.2 pytest coverage`（阿里云镜像源）
  - `conda create -n py_310_numpy_1264 python=3.10`，pip 安装 `numpy==1.26.4 pytest coverage`
  - `WORKDIR /run`，`COPY . .`，`pip install -r requirements.txt`
  - 架构：`amd64`

---

## 5. LLM / API 配置

- **README / INSTALL / REQUIREMENTS / STATUS 中没有任何 LLM/API 配置说明**（没有环境变量、模型提供方、模型名、`base_url`、`api_key` 的说明）。
- **`code/` 非测试源码中检索不到任何 LLM 调用或 API 配置**：对 `openai|instructor|anthropic|deepseek|qwen|llama|base_url|api_key|LLM` 的搜索为空；`code/test/` 中同样为空。
- **`rq1/` 的小文件中同样未发现** `openai|instructor|anthropic|deepseek|base_url|api_key|OPENAI_API_KEY` 字样（注意：`deepseek` 只出现在目录名和日志文件名中，不是配置）。
- **`openai~=1.84.0`、`instructor~=1.8.3`、`pydantic~=2.11.2` 只出现在依赖清单里**。推测用于论文 RQ1 的 LLM API 映射/输入需求迁移步骤（对应 `rq1/` 的 5 个模型结果），但 artifact 压缩包内的 `code/` 中**未提供**调用 LLM 的脚本。
- **补充（2026-12-24，加载镜像后发现）**：Docker 镜像 `/run` 内是完整仓库，包含压缩包 `code/` 里没有的 `api_matcher.py`（LLM API 匹配入口）、`api/`、`llm.Dockerfile`、`llm-shortcut.Dockerfile`、`ping_llm.py`、`scripts/run/`、各框架 `Dockerfile.*` 和 `library_data/`（2228 个 NumPy yaml、1546 个 Octave yaml）。`api_matcher.py` 关键事实：
  - 调用方式为 `client = OpenAI()`（不传参数），即依赖 OpenAI Python SDK 的默认环境变量：`OPENAI_API_KEY` 和可选的 `OPENAI_BASE_URL`（SDK 标准行为，代码中未显式写 `base_url`/`api_key`；是否支持任意 OpenAI 兼容 base_url 取决于 SDK 与提供方，**待确认**）。
  - 命令行参数：`--model-name`（默认 `deepseek-chat`）、`--temperature`（默认 1.0）、`--run-path`、`--npy-matlab-path`、`--output-dir`、`--octave-apis`；默认入口 `python -u api_matcher.py --run-path ./test_target --npy-matlab-path /app/artifact/npy-matlab-master/npy-matlab`。
  - `llm.Dockerfile` 基于 `continuumio/miniconda3` 从源码编译 Octave 10.1.0；`llm-shortcut.Dockerfile` 的 `FROM llm-api-miner` 未见对应 Dockerfile（待确认）。
  - 镜像默认 env 中没有任何 API key/token，也没有 `OPENAI_*` 变量。
- **RQ1 涉及的 5 个模型**（来自结果目录名，非配置）：`deepseek-reasoner`、`deepseek-chat`、`llama-maverick`、`qwen3-32B`、`qwen3-14B`。
- **运行 ArrayDiff 原型本身只需要以下环境变量**（`code/__main__.py` 与镜像 config）：
  - 镜像内置：`NUMPY_2_2_2_bin=/opt/conda/envs/py_310_numpy_222/bin/python`，`NUMPY_1_26_4_bin=/opt/conda/envs/py_310_numpy_1264/bin/python`
  - 一般规则（`__main__.py`）：`{LIBRARY}_{VERSION}_bin` 或 `{LIBRARY}_{VERSION}_docker`（如 `NUMPY_2_2_2_bin`；版本号点号写成下划线、整体大写）
  - Octave 版本模式：`OCTAVE_NPY_PATH`
  - `CP_PWD`：覆盖项目路径；`HOST_PATH_FOR_DOCKER`（命令行 `--host_path_for_docker`，默认 `/run`）
  - `chromosome/runner.py` 中还有 `SYCL_ENABLE_HOST_DEVICE="1"`（硬编码，不是外部配置）
- **未发现任何 API key / token**（文档、源码、rq1 小文件、镜像 config 均无）。

---

## 6. Docker 镜像 `arraydiff.tar` 检查结果（只读流式，未完整解压）

- 格式：docker save tar，10 个 layer，layer.tar 合计 1,981.4 MB（与 1.98 GB 一致）。
- **镜像名/tag**：`arraydiff-numpy-222-1264:latest`
- **架构**：`amd64`
- **WorkingDir**：`/run`
- **内置环境变量**：
  - `PATH=/opt/conda/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin`
  - `LANG=C.UTF-8`、`LC_ALL=C.UTF-8`
  - `NUMPY_2_2_2_bin=/opt/conda/envs/py_310_numpy_222/bin/python`
  - `NUMPY_1_26_4_bin=/opt/conda/envs/py_310_numpy_1264/bin/python`
- **入口命令（Entrypoint）**：
  ```
  python3 -u __main__.py -n -l numpy -o same_library_different_version \
    --lib_version_a 2_2_2 --lib_version_b 1_26_4 \
    --lib_version_a_src <numpy 2.2.2 site-packages 下的 71 个 .py 文件，逗号分隔> \
    --lib_version_b_src <numpy 1.26.4 site-packages 下的 70 个 .py 文件，逗号分隔>
  ```
  即镜像默认启动 ArrayDiff 在 NumPy 2.2.2 与 1.26.4 之间做同库跨版本差分测试；`-n` 关闭自定义 fitness，`-o same_library_different_version` 指定模式。
- `Cmd` 为空，`User` 空，无 `ExposedPorts`。镜像内不含任何 LLM/API 环境变量或 key。
- **镜像 `/run` 比压缩包 `code/` 多出**：`api_matcher.py`、`api/`、`library_data/`、`artifact/`（含 `npy-matlab-master`、`api_from_llm` 等）、`scripts/run/`、`Dockerfile.cupy-10.1.0`、`Dockerfile.cupy-13.0.0`、`Dockerfile.cupy-13.3.0`、`Dockerfile.dpnp-3.12`、`Dockerfile.numpy-222-1264`、`Dockerfile.numpst-numpy-amd-arm-222`、`octave.Dockerfile`、`llm.Dockerfile`、`running_mark.md`、`examples/`、`ping_llm.py` 等。说明预构建镜像来自一个更完整的开发仓库（`running_mark.md` 记录了各镜像的 `docker build -f ...` 命令）；压缩包只附了其子集代码。这些 Dockerfile 位于镜像内，可作为后续搭 Octave/CuPy/跨架构环境的参考，但构建仍需完整 build context 和网络依赖。
- 注意：`arraydiff.tar` 仅包含这一个镜像（`arraydiff-numpy-222-1264:latest`），其它框架对（CuPy、Octave、跨架构）的镜像/环境不在 artifact 中（待确认是否需自行构建，README 未给 Dockerfile）。

---

## 7. 支持的框架对与运行入口

| 组合 | 数据目录 | 模式/库参数（`__main__.py`） | 是否需要 GPU |
|---|---|---|---|
| NumPy 2.1.0 vs CuPy | `rq2/numpy_cupy` | 外部库差分（默认 mode，`-l cupy` + `-s` 源码） | 需要 NVIDIA GPU + CUDA（CuPy 依赖；待确认版本） |
| NumPy 2.2.2 vs CuPy | `rq2/numpy_2.2.2_cupy` | 同上 | 需要 NVIDIA GPU + CUDA |
| NumPy 2.2.2 vs NumPy 1.26.4 | `rq2/numpy_versions`；`arraydiff-numpy-222-1264` 镜像 | `-l numpy -o same_library_different_version` | **不需要 GPU** |
| Octave 两个版本 | `rq2/octave_versions` | `-l octave -o same_library_different_version`，需 `OCTAVE_NPY_PATH` | **不需要 GPU** |
| NumPy 跨两种架构（AMD/ARM） | `rq2/numpy_archs` | `-l numpy -o same_library_different_arch` | **不需要 GPU**（但需要两种架构的 NumPy 环境，artifact 未提供镜像） |
| 其它 `--library` 可选值（代码中） | — | `fake_np`、`dpnp`（默认 `-l` 为 `cupy`） | `dpnp` 为 CPU 后端（待确认）；`fake_np` 为测试/模拟用 |

- `__main__.py` 参数要点：`-r/--run`（必填，输出目录）、`-l/--library`（默认 `cupy`，可选 `cupy/fake_np/dpnp/numpy/octave`）、`-b/--budget`、`-m/--max_population`、`-i/--initial_max_length`、`-o/--mode`（`default`、`SAME_LIBRARY_DIFFERENT_VERSION`、`SAME_LIBRARY_DIFFERENT_ARCH`；`numpy/octave` 不能用 default）、`-a/--algorithm`（`MOSA`/`RANDOM`）、`-d/--debug`、`-c/--run_code`、`-t/--max_statement_length`、`-n/--no_custom_fitness`、`-e/--no_semantic`、`--no_delete_nan`、`--mosa_only_add`、`--mosa_no_delete`、`--lib_version_a/b`、`--lib_version_a_src/b_src`、`--host_path_for_docker`、`--docker_nums`。
- RQ1 的 `rq1/<model>/exp_1/*.yaml` 是 Octave API → NumPy API 的映射结果（如 `sin.yaml`: `name: sin` / `html_filename: Trigonometry.html` / `parameters: [x]` / `corresponding_numpy_api: sin`），另有 `api_shared_signature.csv`（间接匹配）和 `octave_api_non_array.csv`（非数组 API）。

---

## 8. 复现 NumPy-27902 对应差异

- **artifact 中没有以 27902 命名的独立示例脚本/目录**；NumPy-27902 是 `differences_with_valid_input.md` 中第 6 条差异。原文：

> ## 6.  `numpy.dot` result changes based on shape when the inputs contains `nan`
>
> Reproducible test:
> ```py
> import numpy as np
>
> print(np.dot(np.array([[np.nan]]), np.array(0.)))
> print(np.dot(np.array([[np.nan, np.nan]]), np.array(0.)))
> ```
> Output:
> ```bash
> [[nan]]
> [[0. 0.]]
> ```
>
> 1. Reporting Link: [https://github.com/numpy/numpy/issues/27902](https://github.com/numpy/numpy/issues/27902)
> 2. Status: Fixed

- **是否需要 LLM API**：不需要（已实测）。理由：`code/` 非测试源码无 LLM 调用；官方 INSTALL 的 Docker 运行命令是直接运行原型（NumPy 2.2.2 vs 1.26.4），镜像内置配置无任何 API 变量；2026-12-24 实测官方命令在无任何 OpenAI 环境变量下成功运行。LLM（`api_matcher.py`）只用于 RQ1 的 API 匹配，不影响 `-l numpy -o same_library_different_version` 的运行。
- **实测（2026-12-24，Docker 内两个 NumPy 环境）**：对同一 3 行片段，NumPy 2.2.2 与 1.26.4 均输出 `[[nan]]` 与 `[[0. 0.]]`，与 artifact `differences_with_valid_input.md` 第 6 条记录的 Output 一致。由于该条 `Status: Fixed`，这两个版本上已经是相同（修复后）行为，**不能**仅凭这两个环境复现“跨版本差异”；若要复现修复前行为需找对应旧版本或查看 numpy/numpy#27902 历史（待确认）。
- **具体命令**（两阶段，均为下一步待执行，本轮未运行）：
  1. 官方加载并运行（README/INSTALL 命令）：
     ```bash
     cd artifact/extracted/array_diff_artifact
     docker load --input arraydiff.tar
     mkdir -p output
     docker run -it --rm --mount src="$(pwd)/output",target=/target,type=bind arraydiff-numpy-222-1264 -b 10 -i 5 -m 10 -r /target
     ```
     （该命令让 ArrayDiff 随机/搜索式生成测试并找差异，不针对单条差异。）
  2. 若想直接验证第 6 条差异本身：需在镜像的两个环境中分别执行上面的 3 行复现脚本（覆盖 entrypoint），例如（**待下一步确认镜像内命令**）：
     ```bash
     docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python arraydiff-numpy-222-1264:latest -c "<复现脚本>"
     docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_1264/bin/python arraydiff-numpy-222-1264:latest -c "<复现脚本>"
     ```
     注意：差异 #6 状态为 Fixed，在 NumPy 2.2.2 与 1.26.4 上是否仍能复现该历史差异**待确认**（可能需特定版本）。

---

## 9. 下载镜像 / 模型 / 数据的步骤

- README/INSTALL **没有**额外的下载步骤。
- 镜像已随 artifact 打包在 `arraydiff.tar`（1.98 GB）中，只需本地 `docker load --input arraydiff.tar`，无需联网拉取镜像。
- **没有模型权重**需要下载（LLM 仅用于 RQ1 并已随 artifact 给出结果；如需自己重跑 RQ1 需自行调用对应模型，artifact 未提供脚本/配置）。
- 数据全部包含在压缩包中（`rq1/`、`rq2/`、`differences*/`），约 12.14 GB 解压逻辑大小。

---

## 10. 当前机器环境状态（本轮未改动）

- WSL：3.0.5.0，kernel 6.18.58.1-1，`wsl -l -v` 显示 `docker-desktop Running 2`。
- Docker Desktop 4.103.0，Docker client/server 29.10.2；`docker run --rm hello-world` 之前已验证通过（通过 `~/.docker/daemon.json` 中配置的国内 registry mirrors）。
- `arraydiff.tar` **尚未**执行 `docker load`（留待下一步，经用户确认后再做）。
- CUDA Toolkit 未安装；本机无已验证的 NVIDIA GPU 相关工作；CuPy 相关框架对暂不展开。
- 本轮未调用 LLM API、未运行 GPU 任务、未执行 artifact 中的任何脚本、未运行示例。

---

## 11. 复核发现的不一致/待确认点

1. README 说 RQ2 是 "four experimental testing pairs"，但列出并实际存在 5 个（含 `numpy_archs`）。
2. README 未提及 `rq2/run_results_ghostonnumpyarch`、`rq2/run_results_ghostonnumpyversion`。
3. 解压逻辑大小（zip 头）约 12.14 GB，Zenodo 描述要求 30 GB；README 等文件未解释，属推断（小文件簇开销 + 镜像占用），待实际占用核对。
4. README RQ1 中 `[non_array.csv](./rq1/deepseek-reasoner/exp_1/octave_api_non_array.csv)` 链接文字与实际文件名不同。
5. artifact 没有 Dockerfile，只有预构建的 `arraydiff-numpy-222-1264:latest` 镜像；CuPy/Octave/跨架构组合的运行镜像与环境未随 artifact 提供（如何构建/复现待确认）。
6. LLM API 配置（提供方、模型参数、`base_url`、环境变量）在 artifact 中无任何说明或代码，`openai/instructor` 仅作为依赖出现；RQ1 复现方式待确认。
7. 差异 #6（NumPy-27902）目前状态 Fixed；在当前镜像的 NumPy 2.2.2/1.26.4 下实测两个版本都输出 `[[nan]]` / `[[0. 0.]]`（与文档记录 Output 一致），无法体现跨版本差异，属已修复行为。

---

## 12. 2026-12-24 实测记录（镜像加载 + 官方示例 + NumPy-27902）

1. **加载镜像**：`docker load --input arraydiff.tar` 成功（约 21 秒），得到 `arraydiff-numpy-222-1264:latest`（ID `3c6611a3032d`，占用 4.09 GB）。
2. **首次运行失败（Git Bash 路径转换）**：在 Git Bash 中执行官方命令，`-r /target` 被 MSYS 自动转换为 `D:/LeStoreDownload/Git/target`，容器内 `os.mkdir` 报 `FileNotFoundError: 'D:/LeStoreDownload/Git/target/ga_rMQA76VN'`。**修复：命令前加 `MSYS_NO_PATHCONV=1`**（并给 `--mount` 的 src 用带引号的 Windows 路径）。
3. **官方示例成功**：
   - 命令（项目根目录下执行）：
     ```bash
     MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-example \
       --mount 'src=D:/paper reproduction/arraydiff-l3/results/example_numpy_222_1264',target=/target,type=bind \
       arraydiff-numpy-222-1264 -b 10 -i 5 -m 10 -r /target
     ```
   - 结果：退出码 0；日志见 `results/example_numpy_222_1264_run.log`；输出目录 `results/example_numpy_222_1264/ga_YT6EIzf4/`。
   - `reports/statistics.csv`：`round=1, time=56.94, max_pop=10, budget=10, test_count=21, invalid_test_count=0`。
   - 共生成 21 个测试（`0/ch_*/a|b/test_*.py`），本次小预算运行**未检测到差异**（`reports/bugs/` 未生成，21 个测试的 `a`/`b` 结果均一致）。符合小预算预期，不代表工具异常。
   - 说明：实际耗时约 57 秒（包含初始种群执行/子进程启动开销），大于 `budget=10` 秒的搜索时间本身；`round=1` 表示只跑了第 0 轮就结束。
4. **NumPy-27902 片段**：见第 8 节“实测”条目。
5. **镜像内容补充**：见第 5、6 节。
6. **更大预算运行（2026-12-24）**：命令参数 `-b 60 -i 10 -m 20 -r /target`，输出到 `results/example_numpy_222_1264_b60/`（日志 `results/example_numpy_222_1264_b60_run.log`）。
   - 退出码 0，耗时约 82 秒；`ga_98aVWuOj/reports/statistics.csv`：`round=1, time=78.35, max_pop=20, budget=60, test_count=42, invalid_test_count=0`。
   - 同样只完成了第 0 轮（`evolve in round 0 [population: 20]` 后直接 `doing report works...`）：MOSA 的计时从第 0 轮开始，而第 0 轮评估初始种群耗时 78 秒已超过 60 秒预算，`while not is_end()` 随即退出，因此没有进入后续演化。结论：预算需明显大于单轮初始种群执行时间（受 `-i/-m` 影响）才能看到多轮演化。
   - 42 个测试的 `a`/`b` 结果全部一致，**未检测到差异**（`reports/bugs/` 未生成）。
7. **-b 300 运行（2026-12-24）**：参数 `-b 300 -i 10 -m 20`，输出到 `results/example_numpy_222_1264_b300/`（日志 `results/example_numpy_222_1264_b300_run.log`）。
   - 退出码 0，耗时约 324 秒；`ga_nb08qvb5/reports/statistics.csv`：`round=6, time=322.26, max_pop=20, budget=300, test_count=152, invalid_test_count=1`。
   - 完成了第 0–5 共 6 轮（每轮 22–42 个测试目录，总计 152 个）；152 个测试的 `a`/`b` `result.txt` 全部一致，**未检测到差异**，`reports/` 只有 `statistics.csv`，无 `bugs/`。
   - 唯一无效测试：`4/ch_rSUTy1yn`，两个版本均触发 `Singular matrix`（`np.linalg.tensorinv`），属无效输入。
   - 参考：镜像内 `running_mark.md` 记录的论文实验运行参数为 `-b 86400 -i 50 -m 200` 量级（原命令含未知的 `-p 50`），远大于本地 5 分钟测试，因此小规模未发现差异属预期，不能据此判断工具效果。
