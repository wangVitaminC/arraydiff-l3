# 命令日志（ArrayDiff L3）

> 只记录在当前机器实际执行过的重要命令和结果；不记录任何 API key/token。

## 2026-12-24 解压校验

- 提取 artifact 到独立目录（bsdtar，后台）：
  ```bash
  cd "D:/paper reproduction/arraydiff-l3/artifact"
  mkdir -p extracted
  /c/Windows/System32/tar.exe -xf array_diff_artifact.zip -C extracted
  ```
  结果：无报错输出；`EXTRACT_EXIT=0`（注：该命令经 `| tail -5` 管道，退出码实际取自 tail，另做文件计数校验）。
- 完整性校验（Python 只读对比 zip 清单与磁盘）：
  - code 54/54、differences 5/5、rq1 626/626、rq2 2,770,315/2,770,315；总计 2,771,009 个文件全部匹配。
  - 解压后最长路径 184 字符，无 ≥260 路径。
- 只读流式解析 `arraydiff.tar`（未解压镜像）：镜像清单 `arraydiff-numpy-222-1264:latest`，10 层，layer 合计 1.98 GB；`WORKDIR /run`；env `NUMPY_2_2_2_bin`、`NUMPY_1_26_4_bin`。

## 2026-12-24 镜像加载

```bash
cd "D:/paper reproduction/arraydiff-l3/artifact/extracted/array_diff_artifact"
docker load --input arraydiff.tar
```
结果：`Loaded image: arraydiff-numpy-222-1264:latest`，LOAD_EXIT=0，耗时约 21 秒，镜像大小 4.09 GB（ID 3c6611a3032d）。

镜像内只读检查：
```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash arraydiff-numpy-222-1264:latest -lc 'pwd; ls -la; python3 --version; /opt/conda/envs/py_310_numpy_222/bin/python -c "import numpy; print(numpy.__version__)"; /opt/conda/envs/py_310_numpy_1264/bin/python -c "import numpy; print(numpy.__version__)"'
```
结果：`/run` 下为完整仓库（含 `api_matcher.py`、`library_data/`、各 `Dockerfile.*`、`llm.Dockerfile`、`artifact/npy-matlab-master` 等）；Python 3.12.8；NumPy 2.2.2 / 1.26.4 可用。镜像默认环境变量无任何 API key/token。

## 2026-12-24 官方示例（第一次，失败）

```bash
docker run --rm --name arraydiff-example --mount src="D:/paper reproduction/arraydiff-l3/results/example_numpy_222_1264",target=/target,type=bind arraydiff-numpy-222-1264 -b 10 -i 5 -m 10 -r /target
```
结果：失败。Git Bash（MSYS）把 `-r /target` 自动转换为 `D:/LeStoreDownload/Git/target`，容器内报 `FileNotFoundError: [Errno 2] No such file or directory: 'D:/LeStoreDownload/Git/target/ga_rMQA76VN'`。解决：加 `MSYS_NO_PATHCONV=1`。

## 2026-12-24 官方示例（第二次，成功）

```bash
cd "D:/paper reproduction/arraydiff-l3"
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-example \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/example_numpy_222_1264',target=/target,type=bind \
  arraydiff-numpy-222-1264 -b 10 -i 5 -m 10 -r /target > results/example_numpy_222_1264_run.log 2>&1
```
结果：RUN_EXIT=0，约 57 秒。`results/example_numpy_222_1264/ga_YT6EIzf4/reports/statistics.csv`：`round=1, time=56.94, max_pop=10, budget=10, test_count=21, invalid_test_count=0`；共生成 21 个测试，全部 a/b 结果一致，**未检测到差异**（小预算预期结果）。

## 2026-12-24 NumPy-27902 片段（Docker 内两个 NumPy 环境）

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python arraydiff-numpy-222-1264:latest -c "import numpy as np; print('numpy', np.__version__); print(np.dot(np.array([[np.nan]]), np.array(0.))); print(np.dot(np.array([[np.nan, np.nan]]), np.array(0.)))"
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_1264/bin/python arraydiff-numpy-222-1264:latest -c "import numpy as np; print('numpy', np.__version__); print(np.dot(np.array([[np.nan]]), np.array(0.))); print(np.dot(np.array([[np.nan, np.nan]]), np.array(0.)))"
```
结果：两个版本均输出 `numpy 2.2.2` / `numpy 1.26.4`，随后 `[[nan]]` 与 `[[0. 0.]]`（与 `differences_with_valid_input.md` 第 6 条 Output 一致）。该条状态 Fixed，两个版本行为相同，未体现跨版本差异。

## 2026-12-24 更大预算官方示例（-b 60 -i 10 -m 20）

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/example_numpy_222_1264_b60
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-example-b60 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/example_numpy_222_1264_b60',target=/target,type=bind \
  arraydiff-numpy-222-1264 -b 60 -i 10 -m 20 -r /target > results/example_numpy_222_1264_b60_run.log 2>&1
```
结果：RUN_EXIT=0，约 82 秒。`results/example_numpy_222_1264_b60/ga_98aVWuOj/reports/statistics.csv`：`round=1, time=78.35, max_pop=20, budget=60, test_count=42, invalid_test_count=0`。只跑了第 0 轮（第 0 轮初始种群执行耗时 78 秒已超过 60 秒预算，未进入演化）；42 个测试 a/b 结果全部一致，未检测到差异，未生成 `reports/bugs/`。

## 2026-12-24 b300 官方示例（-b 300 -i 10 -m 20）

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/example_numpy_222_1264_b300
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-example-b300 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/example_numpy_222_1264_b300',target=/target,type=bind \
  arraydiff-numpy-222-1264 -b 300 -i 10 -m 20 -r /target > results/example_numpy_222_1264_b300_run.log 2>&1
```
结果：RUN_EXIT=0，约 324 秒。`results/example_numpy_222_1264_b300/ga_nb08qvb5/reports/statistics.csv`：`round=6, time=322.26, max_pop=20, budget=300, test_count=152, invalid_test_count=1`。完成第 0–5 共 6 轮；152 个测试 a/b `result.txt` 全部一致，未检测到差异，`reports/` 只有 `statistics.csv`（无 `bugs/`）。唯一无效测试 `4/ch_rSUTy1yn`：两版本均 `Singular matrix`（`np.linalg.tensorinv`）。

## 2026-12-24 固化笔记与 triage 模板

```bash
cd "D:/paper reproduction/arraydiff-l3"
git status --short
git add .gitignore notes/artifact-readme-notes.md notes/command-log.md
git commit -m "Record artifact inspection and example-run notes; ignore results output"
```
结果：提交 `7503024`；`.gitignore` 新增忽略 `results/` 和 `.pytest_cache/`。`AGENTS_ArrayDiff.md` 仍为未跟踪文件，未修改也未提交。

新建 `triage/template.md` 与 `triage/README.md`。

## 2026-12-24 镜像 `/run` 与 artifact `code/` 代码对比

```bash
cd "D:/paper reproduction/arraydiff-l3/artifact/extracted/array_diff_artifact/code"
OUT="/c/Users/Len/AppData/Local/Temp/arraydiff-setup"
find . -type f | sort | xargs sha256sum | sed 's#  \./#  #' | sort -k2 > "$OUT/local_code_hashes.txt"
find . -type f -printf '%P\n' | sort | MSYS_NO_PATHCONV=1 docker run --rm -i --entrypoint bash \
  arraydiff-numpy-222-1264:latest -lc 'cd /run && while read -r f; do if [ -f "$f" ]; then sha256sum "$f"; else echo "MISSING  $f"; fi; done' \
  | sed 's#  #  #' | sort -k2 > "$OUT/image_code_hashes.txt"
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash arraydiff-numpy-222-1264:latest -lc \
  'cd /run && git log --oneline -10 && git status --short && git log -1 --format="%H %ad %s" --date=iso'
```
结果：54 个文件中 53 个哈希一致，仅 `__main__.py` 因 argparse 帮助文本不同；镜像 `/run` 是 git 仓库，HEAD `50ad4ca`（2025-08-28 `fix`），工作区仅 `?? .claude/`、`?? adduser`。

## 2026-12-24 单测试耗时与 API 池统计（只读检查）

```bash
# 样本测试在容器 /tmp 中分别用直接运行和真实 include 列表的 coverage 计时
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/example_numpy_222_1264_b300/ga_nb08qvb5/0/ch_0g2BX87F,target=/data,type=bind,readonly' \
  --mount 'src=C:/Users/Len/AppData/Local/Temp/arraydiff-setup,target=/setup,type=bind,readonly' \
  arraydiff-numpy-222-1264:latest -lc 'TMP=$(mktemp -d); cp -r /data/a/* "$TMP"/; cd "$TMP"; ...'
# 第 1 轮 b/result.txt mtime 间隔
find 1 -path '*/b/result.txt' -printf '%T@ %p\n' | sort -n | awk '...'
# AST 统计 handler 数量（本地 python -I，只解析不执行）
/d/Python312/python.exe -I - <<'PY' ... PY
```
结果：样本直接运行 A/B 分别 147/111 ms，coverage 分别 207/206 ms；第 1 轮平均约 1.56 s/test；`get_all_add_handlers` 208 个、`get_all_create_handlers` 10 个、Octave add/create 188/15 个。详见 `notes/fuzzer-mechanics.md`。

## 2026-12-24 API 子集限制 pilot（`scripts/arraydiff_subset_hook/sitecustomize.py`）

```bash
cd "D:/paper reproduction/arraydiff-l3"
# 冒烟：Poly 过滤后 19 个 handler；LinAlg 过滤后 22 个 handler
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint python3 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_API_SUBSET=Poly \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  arraydiff-numpy-222-1264:latest -c '...'
# Poly pilot：-b 30 -i 5 -m 8
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-pilot-poly \
  -e PYTHONPATH=/hook -e ARRAYDIFF_API_SUBSET=Poly \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/pilot_poly_subset,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 30 -i 5 -m 8 -r /target > results/pilot_poly_subset_run.log 2>&1
# LinAlg pilot：-b 15 -i 5 -m 6
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-pilot-linalg \
  -e PYTHONPATH=/hook -e ARRAYDIFF_API_SUBSET=LinAlg \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/pilot_linalg_subset,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 15 -i 5 -m 6 -r /target > results/pilot_linalg_subset_run.log 2>&1
```
结果：
- Poly pilot `RUN_EXIT=0`，`ga_91D52px9/reports/statistics.csv`：`round=1, time=77.72, max_pop=8, budget=30, test_count=16, invalid_test_count=0`；16 个测试 a/b 结果全部一致（`1`），无差异；只生成创建类 API，未出现 Poly API。
- LinAlg pilot `RUN_EXIT=0`，`ga_f7z3icR8/reports/statistics.csv`：`round=1, time=54.45, max_pop=6, budget=15, test_count=12, invalid_test_count=0`；12 个测试 a/b 结果全部一致（`1`），无差异；出现 1 个目标 API 调用 `np.linalg.matrix_rank`（`0/ch_U9tYbjHJ` a/b），其余为创建类 API，无非 LinAlg 操作 API。详见 `notes/fuzzer-mechanics.md` 第 5 节。

## 2026-12-24 FFT API 扩展 pilot（`scripts/arraydiff_subset_hook/fft_handlers.py`）

先探测两个 NumPy 版本中 FFT 签名与行为：

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash arraydiff-numpy-222-1264:latest -lc '
for env in py_310_numpy_222 py_310_numpy_1264; do
  PY=/opt/conda/envs/$env/bin/python
  $PY -c "import numpy as np, inspect; ..."
done'
```

结果：2.2.2 的 `fft/ifft/rfft/irfft/fft2/hfft/ihfft` 比 1.26.4 多 `out=None`，`fftfreq/rfftfreq` 多 `device=None`；`fft/ifft/rfft/irfft` 在 `n=None/1/2/4`、`axis=None/0/-1` 下各 shape/dtype 行为一致。

实现：

- 新增 `scripts/arraydiff_subset_hook/fft_handlers.py`：`FftForward`、`FftInverse`、`FftRealForward`、`FftRealInverse`，基于 `ExecTransformManipulation`，输入 Float64/Int64、`len(shapes)>=1`、`0 < size <= 128`，随机参数 `axis/norm/n`；`fft/ifft/rfft` 返回 `DType.Complex`，`irfft` 返回 `DType.Float64`。
- 修改 `scripts/arraydiff_subset_hook/sitecustomize.py`：`ARRAYDIFF_ENABLE_FFT=1` 时追加 4 个 FFT handler；保留 `ARRAYDIFF_API_SUBSET` 过滤并纳入 `co_freevars`；hook 日志改写到 stderr。

冒烟与兼容性检查：

```bash
MSYS_NO_PATHCONV=1 docker run --rm \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --entrypoint bash arraydiff-numpy-222-1264:latest -c 'cd /run; python3 - <<"PY" ... PY'
```

结果：`Fft` subset 下 17 个 handler（13 创建 + 4 FFT）；生成示例 `np.fft.rfft(a, axis=1, norm='forward')`、`np.fft.irfft(b, norm='forward')`，返回 dtype 分别为 `Complex`/`Float64`；无 subset + FFT 共 212 个 handler；`Poly` subset + FFT 仍为 19 个且不含 FFT。

Pilot：

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/pilot_fft_subset
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-pilot-fft \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/pilot_fft_subset,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 10 -i 5 -m 4 -r /target > results/pilot_fft_subset_run.log 2>&1
```

结果：`RUN_EXIT=0`，`results/pilot_fft_subset/ga_tg3vgtsj/reports/statistics.csv`：`round=1, time=62.3, max_pop=4, budget=10, test_count=8, invalid_test_count=0`；8 个测试 a/b `result.txt` 全部为 `1` 且一致，无错误文件、无 `reports/bugs/`；3/8 个测试包含 FFT 调用（`np.fft.irfft` 2 个、`np.fft.rfft` 1 个），未出现 `fft/ifft`；`result_arrays.npz` 中 `rfft` 输出 `complex128`、`irfft` 输出 `float64`。详见 `notes/fuzzer-mechanics.md` 第 6 节。

扩大 pilot（`-b 15 -i 5 -m 12`，验证 `fft`/`ifft` 生成）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
# 第一次运行在 FftRealInverse.get_out_shapes 崩溃：irfft 对长度 1 的轴默认 n=0
# 保留失败日志 results/pilot_fft_subset_m12_crash.log，并在 fft_handlers.py 中修复：
# FftRealInverse.on_variable_chosen 在未指定 n 且所选轴长度 < 2 时自动设 n=2
mv results/pilot_fft_subset_m12_run.log results/pilot_fft_subset_m12_crash.log
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-pilot-fft-m12 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/pilot_fft_subset_m12,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 15 -i 5 -m 12 -r /target > results/pilot_fft_subset_m12_run.log 2>&1
```

结果：`RUN_EXIT=0`，`results/pilot_fft_subset_m12/ga_Q9FMYkOO/reports/statistics.csv`：`round=1, time=88.96, max_pop=12, budget=15, test_count=25, invalid_test_count=0`；25 个测试 a/b 共 50 个 `result.txt` 全部为 `1` 且一致，无 `error.txt`/`traceback.txt`、无 `reports/bugs/`；共 10/25 个测试包含 FFT 调用：`np.fft.fft` 7 个测试、`np.fft.ifft` 3 个测试、`np.fft.irfft` 1 个测试（`ch_zXisCkqp`，同时含 `fft`）、`rfft` 本次 0 个（上次 pilot 已出现 1 个）。详见 `notes/fuzzer-mechanics.md` 第 6.4 节。

