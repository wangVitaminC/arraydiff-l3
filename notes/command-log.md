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

## 2026-12-24 FFT2/shift/freq API 扩展（2026-12-24）

提交上一轮修改：

```bash
cd "D:/paper reproduction/arraydiff-l3"
git add -- notes/command-log.md notes/fuzzer-mechanics.md scripts/arraydiff_subset_hook/fft_handlers.py
git commit -m "Fix irfft length-1 axis case and record expanded FFT pilot"
```

结果：commit `9543724`；未提交的 `AGENTS_ArrayDiff.md` 保持未跟踪。

签名/行为探测：

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash arraydiff-numpy-222-1264:latest -c '
for env in py_310_numpy_222 py_310_numpy_1264; do
  /opt/conda/envs/$env/bin/python - <<"PY"
import numpy as np, inspect
for name in ["fft2","ifft2","rfft2","irfft2","fftshift","ifftshift","fftfreq","rfftfreq"]:
    print(name, inspect.signature(getattr(np.fft, name)))
# 以及若干 shape/参数组合的行为探测
PY
done'
```

结果：两版本签名一致，仅 2.2.2 多 `out`/`device`；`irfft2` 默认 `s=None` 且末变换轴长度为 1 时两版本均报 `ValueError: Invalid number of FFT data points (0) specified`；`rfft2` 对 complex 输入在 2.2.2 抛 TypeError、1.26.4 丢弃虚部并警告（因此 handler 输入继续限制为 Int64/Float64）。

实现：

- `fft_handlers.py` 新增 `Fft2Forward`、`Fft2Inverse`、`Fft2RealForward`、`Fft2RealInverse`、`FftShift`、`FftInverseShift`、`FftFreq`、`FftRealFreq`；`Fft2RealInverse` 在未给 `s` 且末变换轴长度 `< 2` 时自动补 `s` 末项为 2。
- `sitecustomize.py` 注册全部 12 个 FFT handler，日志更新为 `FFT extension enabled (12 handlers)`。

冒烟与压力检查：

```bash
MSYS_NO_PATHCONV=1 docker run --rm \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --entrypoint bash arraydiff-numpy-222-1264:latest -c 'cd /run; /opt/conda/bin/python3 - <<"PY" ... PY'
```

结果：`Fft` subset 下 25 个 handler（13 创建 + 12 FFT）；无 subset + FFT 为 220 个（208 + 12）；`Poly` + FFT 仍为 19 个且不含 FFT；对 2D/3D 及含长度 1 轴形状各 100 次初始化新 handler 全部无异常；生成示例包括 `np.fft.fft2(a, norm='ortho')`、`np.fft.irfft2(a, ...)`、`np.fft.fftshift(a, axes=(2, 0))`、`np.fft.fftfreq(13, d=2.0)` 等。

扩展 pilot：

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/pilot_fft_extended_subset
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-pilot-fft2 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/pilot_fft_extended_subset,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 20 -i 6 -m 16 -r /target > results/pilot_fft_extended_subset_run.log 2>&1
```

结果：`RUN_EXIT=0`，`results/pilot_fft_extended_subset/ga_1LQhMuP6/reports/statistics.csv`：`round=1, time=207.04, max_pop=16, budget=20, test_count=33, invalid_test_count=0`；33 个测试 a/b 共 66 个 `result.txt` 全部为 `1` 且一致，无错误/回溯文件、无 `reports/bugs/`；各 API 测试数：`fft` 3、`ifft` 1、`rfft` 2、`irfft` 3、`fft2` 2、`ifft2` 2、`rfft2` 4、`irfft2` 2、`fftshift` 9、`ifftshift` 0、`fftfreq` 2、`rfftfreq` 2。详见 `notes/fuzzer-mechanics.md` 第 6.5 节。

## 2026-12-24 N 维 FFT 扩展与 out=/device= 参数差异测试（2026-12-24）

只读探测 `fftn/ifftn/rfftn/irfftn` 两版本签名与行为：

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash arraydiff-numpy-222-1264:latest -c '
for env in py_310_numpy_222 py_310_numpy_1264; do
  /opt/conda/envs/$env/bin/python - <<"PY"
import numpy as np, inspect
for name in ["fftn", "ifftn", "rfftn", "irfftn"]:
    print(name, inspect.signature(getattr(np.fft, name)))
# 探测默认 axes/s/输出 shape 以及 irfftn 长度 1 轴边界
PY
done'
```

结果：两版本行为一致，仅 2.2.2 多 `out` 参数；`irfftn((3, 1))` 在默认 `axes=None, s=None` 下会因长度 1 轴导致 `ValueError: Invalid number of FFT data points (0) specified`；`s` 与 `axes` 长度必须一致。

实现：

- `scripts/arraydiff_subset_hook/fft_handlers.py` 新增 `FftNTransformManipulation` 及 `FftNForward`（`np.fft.fftn`）、`FftNInverse`（`np.fft.ifftn`）、`FftNRealForward`（`np.fft.rfftn`）、`FftNRealInverse`（`np.fft.irfftn`）。
- 输入限制 Float64/Int64、`len(shapes) >= 2`、`0 < size <= 128`；随机选择 `axes` 非空子集、`norm`、`s`（长度等于有效 axes 数）；`irfftn` 未给 `s` 且最后变换轴长度 `< 2` 时自动补齐 `s` 并将 axes 显式写出，避免 NumPy 2.x 的 `DeprecationWarning: axes should not be None if s is not None`。
- `scripts/arraydiff_subset_hook/sitecustomize.py` 注册 16 个 FFT handler，日志更新为 `FFT extension enabled (16 handlers)`。

冒烟验证：

```bash
MSYS_NO_PATHCONV=1 docker run --rm \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=FftN \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --entrypoint bash arraydiff-numpy-222-1264:latest -c 'cd /run; /opt/conda/bin/python3 - <<"PY" ... PY'
```

结果：`FftN` subset 下 17 个 handler（13 创建 + 4 ND FFT）；`Fft` subset 29 个（13 + 16）；无 subset + FFT 224 个（208 + 16）；`Poly` subset + FFT 仍为 19 个且不含 FFT。对 `(2,3)`、`(2,3,4)`、`(3,1)`、`(3,1,2)`、`(2,3,1)`、`(1,1,1)` 每种 shape 各初始化 100 次（`warnings.simplefilter("error", DeprecationWarning)`）全部无异常，生成代码 eval 的 shape/dtype 与 handler 预测一致。

`out=`/`device=` 参数差异探测：

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  arraydiff-numpy-222-1264:latest -c '/opt/conda/envs/py_310_numpy_222/bin/python /scripts/fft_param_diff_probe.py' \
  > results/fft_param_diff/numpy_222.json
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  arraydiff-numpy-222-1264:latest -c '/opt/conda/envs/py_310_numpy_1264/bin/python /scripts/fft_param_diff_probe.py' \
  > results/fft_param_diff/numpy_1264.json
```

结果（15 个固定用例）：

- `out=`：2.2.2 的 12 个 FFT 函数（`fft/ifft/rfft/irfft/fft2/ifft2/rfft2/irfft2/fftn/ifftn/rfftn/irfftn`）均接受 `out=`；其中 10 个写入并返回 `out`，但 `ifft2`、`irfft2` 接受 `out=` 后完全忽略它（`returned_is_out=False`、`shares_memory=False`、`out_changed=False`，返回值与不传 `out` 相同）；源码 `numpy/fft/_pocketfft.py` 中 `ifft2` 和 `irfft2` 分别硬编码 `out=None` 传入内部调用。错误形状 `out` 在 2.2.2 抛 `ValueError: output array has wrong shape.`。
- `out=`：1.26.4 的 12 个 FFT 函数均抛 `TypeError: <func>() got an unexpected keyword argument 'out'`。
- `device=`：2.2.2 的 `fftfreq(4, d=1.0, device="cpu")` 返回 `(4,) float64 [0.0, 0.25, -0.5, -0.25]`，`rfftfreq` 返回 `(3,) float64 [0.0, 0.25, 0.5]`；1.26.4 两者均抛 `TypeError: <func>() got an unexpected keyword argument 'device'`。
- Triage 记录（状态均为“待确认”，未宣称已确认新 bug）：`triage/20261224-numpy-222-1264-fft-out-parameter.md`（分类：设计差异）、`triage/20261224-numpy-222-1264-fft-freq-device-parameter.md`（分类：设计差异）、`triage/20261224-numpy-222-ifft2-irfft2-out-ignored.md`（分类：待确认，初步疑似真实 bug）。

N 维 FFT subset pilot：

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/pilot_fftn_subset
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-pilot-fftn \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=FftN \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/pilot_fftn_subset,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 20 -i 6 -m 16 -r /target > results/pilot_fftn_subset_run.log 2>&1
```

结果：`RUN_EXIT=0`，`results/pilot_fftn_subset/ga_0508fqa8/reports/statistics.csv`：`round=1, time=187.24, max_pop=16, budget=20, test_count=33, invalid_test_count=0`；33 个测试 a/b 共 66 个 `result.txt` 全部为 `1` 且一致，无错误/回溯文件、无 `reports/bugs/`；4 个 N 维 API 均被生成：`fftn` 4 个测试、`ifftn` 2 个、`rfftn` 1 个、`irfftn` 5 个，合计 11/33 个测试含 N 维 FFT 调用。详见 `notes/fuzzer-mechanics.md` 第 6.7 节。

## 2026-12-24 核实 ifft2/irfft2 的 out 异常（2026-12-24）

本地最小复现（Docker `arraydiff-numpy-222-1264:latest`，NumPy 2.2.2）：

```bash
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python arraydiff-numpy-222-1264:latest -c "import numpy as np; a=np.ones((2, 3)); out=np.full((2, 3), -99.0, dtype=np.complex128); r=np.fft.ifft2(a, out=out); print(np.__version__, 'is_out=', r is out, 'shares=', np.shares_memory(r, out), 'out_unchanged=', bool(np.all(out == -99.0)), 'matches=', bool(np.allclose(r, np.fft.ifft2(a))))"
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python arraydiff-numpy-222-1264:latest -c "import numpy as np; a=np.ones((2, 2), dtype=np.complex128); out=np.full((2, 2), -99.0, dtype=np.float64); r=np.fft.irfft2(a, s=(2, 2), out=out); print(np.__version__, 'is_out=', r is out, 'shares=', np.shares_memory(r, out), 'out_unchanged=', bool(np.all(out == -99.0)), 'matches=', bool(np.allclose(r, np.fft.irfft2(a, s=(2, 2)))))"
```

结果：

```text
2.2.2 is_out= False shares= False out_unchanged= True matches= True
2.2.2 is_out= False shares= False out_unchanged= True matches= True
```

上游核实（`WebFetch` 对 github.com / raw.githubusercontent.com 返回域名安全验证失败，改用 `curl` 访问 GitHub REST API、raw tag 源码与 PyPI JSON）：

```bash
curl -L -sS --max-time 20 https://pypi.org/pypi/numpy/json | /d/Python312/python.exe -c "import sys,json; d=json.load(sys.stdin); print(d['info']['version'])"

curl -L -sS --max-time 20 -H "Accept: application/vnd.github+json" https://api.github.com/repos/numpy/numpy/issues/30909
curl -L -sS --max-time 20 -H "Accept: application/vnd.github+json" https://api.github.com/repos/numpy/numpy/pulls/30910
curl -L -sS --max-time 20 -H "Accept: application/vnd.github+json" https://api.github.com/repos/numpy/numpy/pulls/30910/files
curl -L -sS --max-time 20 -H "Accept: application/vnd.github+json" https://api.github.com/repos/numpy/numpy/issues/30909/comments
curl -L -sS --max-time 20 -H "Accept: application/vnd.github+json" https://api.github.com/repos/numpy/numpy/pulls/33654

for tag in v2.4.2 v2.4.3 v2.4.4 v2.4.5 v2.4.6 v2.5.0rc1 v2.5.0 v2.5.5 main; do
  echo "--- $tag ---"
  curl -L -sS --max-time 30 "https://raw.githubusercontent.com/numpy/numpy/$tag/numpy/fft/_pocketfft.py" | grep -nE "output = irfft\(conjugate\(a\)|return _raw_fftnd\(a, s, axes, ifft|return irfftn\(a, s, axes, norm"
done
```

结果：

- PyPI 最新稳定版：`2.5.5`（2026-11-15 发布）。
- issue **numpy/numpy#30909** “BUG: np.fft.hfft ignores the 'out' parameter [DeepTest]”：`state=closed`、`state_reason=completed`，创建 2026-03-02T01:27:04Z，关闭 2026-03-02T07:16:42Z；报告环境 NumPy 2.3.5 / Python 3.13.12；维护者 WarrenWeckesser 于 2026-03-02T02:08:03Z 评论确认 `hfft`、`ifft2`、`irfft2` 三处均有该问题。
- 修复 PR **numpy/numpy#30910** “BUG: fft: Fix handling of out parameter for hfft, ifft2 and irfft2.”：`merged=true`，合并于 2026-03-02T07:16:41Z，merge commit `f4a9e6561293871d790d67e724a8784a7d0155f7`；修改 `_pocketfft.py` 3 处 `out=None` → `out=out`，并在 `test_pocketfft.py` 新增 `test_ifft2_out`、`test_irfft2_out`、`test_hfft_out`（断言 `result is out`）。
- 版本源码核对：`v2.4.2`–`v2.4.6` 的 `hfft/ifft2/irfft2` 仍为 `out=None`（`v2.4.3` 2026-03-09 发布但未包含修复）；`v2.5.0rc1`（2026-06-02）、`v2.5.0`（2026-06-21）、`v2.5.5`（2026-11-15）、`main` 均为 `out=out`。因此首次包含修复的版本是 `2.5.0rc1`，首次稳定版是 `2.5.0`；NumPy 2.2.2 受影响。
- 相关但不同的问题：PR **numpy/numpy#33654**（`axes=()` 空轴时 N 维 FFT 忽略 `out`，2026-12-11 打开，仍 open），不影响本记录默认非空 axes 的结论。
- 最新版是否仍可复现：否（基于 `v2.5.5` tag 源码，未在本地安装 2.5.5 实跑）。

已更新：

- `triage/20261224-numpy-222-ifft2-irfft2-out-ignored.md`：状态改为“已确认（上游已有 issue #30909，修复 PR #30910，NumPy 2.5.0 起）”，分类为真实 bug（已在上游确认并修复），补充 issue/PR/版本证据。
- `notes/fuzzer-mechanics.md` 第 6.8 节同步核实结论。

## 2026-12-24 b100 Fft 主实验

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/main_fft_subset_b100
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-main-fft-b100 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/main_fft_subset_b100,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 100 -i 6 -m 16 -r /target > results/main_fft_subset_b100_run.log 2>&1
```

结果：`RUN_EXIT=0`；`results/main_fft_subset_b100/ga_EUlA3o5t/reports/statistics.csv`：`round=1, time=154.79, max_pop=16, budget=100, test_count=33, invalid_test_count=0`；33 个测试 a/b 共 66 个 `result.txt` 全部为 `1` 且一致，无 `error.txt`/`traceback.txt`，无 `reports/bugs/`；日志显示 `FFT extension enabled (16 handlers)`。覆盖 12 个 API（`fftfreq` 7、`fftn` 6、`fftshift` 6、`rfft2` 5、`ifft2` 4、`fft2` 3、`irfft` 3、`rfft` 3、`rfftn` 3、`ifft` 2、`irfftn` 2、`rfftfreq` 1 个测试），27/33 个测试含至少一个 `np.fft` 调用；未生成 `fft`、`ifftn`、`irfft2`、`ifftshift`。详见 `notes/fuzzer-mechanics.md` 第 6.9 节。

## 2026-12-24 b600 Fft 主实验

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/main_fft_subset_b600
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-main-fft-b600 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/main_fft_subset_b600,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 600 -i 6 -m 16 -r /target > results/main_fft_subset_b600_run.log 2>&1
```

结果：`RUN_EXIT=0`；`results/main_fft_subset_b600/ga_Csvz9Isu/reports/statistics.csv`：`round=8, time=605.2, max_pop=16, budget=600, test_count=152, invalid_test_count=0`；完成 round 0–7 共 8 轮（round 0 为 33 个测试，round 1–7 每轮 17 个，合计 152 个）；152 个测试 a/b 共 304 个 `result.txt` 全部为 `1` 且一致，无 `error.txt`/`traceback.txt`，无 `reports/bugs/`；日志显示 `FFT extension enabled (16 handlers)`。146/152 个测试含至少一个 `np.fft` 调用，全部 16 个 FFT API 均被生成：`irfftn` 69、`ifftn` 64、`rfftn` 61、`ifftshift` 55、`fftfreq` 50、`rfftfreq` 50、`irfft` 49、`irfft2` 45、`fft` 35、`ifft2` 33、`fftn` 31、`fft2` 28、`ifft` 28、`rfft` 28、`fftshift` 19、`rfft2` 16。详见 `notes/fuzzer-mechanics.md` 第 6.10 节。

## 2026-12-24 b600 Fft 主实验重复（repeat2）

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/main_fft_subset_b600_repeat2
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-main-fft-b600-repeat2 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/main_fft_subset_b600_repeat2,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 600 -i 6 -m 16 -r /target > results/main_fft_subset_b600_repeat2_run.log 2>&1
```

结果：`RUN_EXIT=0`；`results/main_fft_subset_b600_repeat2/ga_C2a61p9L/reports/statistics.csv`：`round=9, time=644.71, max_pop=16, budget=600, test_count=169, invalid_test_count=0`；完成 round 0–8 共 9 轮（round 0 为 33 个测试，round 1–8 每轮 17 个，合计 169 个）；169 个测试 a/b 共 338 个 `result.txt` 全部为 `1` 且一致，无 `error.txt`/`traceback.txt`；`reports/bugs/bugs.csv` 有 1 条候选差异 `ch_11VNJCsU,array_data,"np.fft.fftn(a372, axes=(2, 1), s=(5, 6))","",586.05`。152/169 个测试含至少一个 `np.fft` 调用（排除 reports 下副本），全部 16 个 FFT API 均被生成：`fftfreq` 74、`rfftfreq` 74、`fftshift` 67、`fft` 55、`fft2` 26、`fftn` 52、`ifft` 51、`ifft2` 8、`ifftn` 50、`ifftshift` 17、`irfft` 45、`irfft2` 36、`irfftn` 17、`rfft` 40、`rfft2` 54、`rfftn` 24。候选差异核实为比较器 `np.allclose(rtol=1e-7, equal_nan=True)` 对复数 `inf + finite*j` 的 false positive（主进程 NumPy 2.2.6 返回 False，NumPy 2.2.2 返回 False，NumPy 1.26.4 返回 True），已记录 `triage/20261224-numpy-222-1264-fftn-inf-allclose-false-positive.md`（状态：非缺陷；分类：无效输入或测试问题）。详见 `notes/fuzzer-mechanics.md` 第 6.11 节。

## 2026-12-24 复核候选差异的 complex-infinity 比较

```bash
cd "D:/paper reproduction/arraydiff-l3"
for py in /opt/conda/envs/py_310_numpy_222/bin/python /opt/conda/envs/py_310_numpy_1264/bin/python /opt/conda/bin/python3; do
  echo "--- $py ---"
  MSYS_NO_PATHCONV=1 docker run --rm --entrypoint "$py" \
    --mount 'src=D:/paper reproduction/arraydiff-l3/results/main_fft_subset_b600_repeat2/ga_C2a61p9L/7/ch_11VNJCsU,target=/case,type=bind,readonly' \
    arraydiff-numpy-222-1264:latest -W ignore -c "import numpy as np; print('version', np.__version__); A=np.load('/case/a/result_arrays.npz'); B=np.load('/case/b/result_arrays.npz'); a=A['a374']; b=B['a374']; print('full_allclose', bool(np.allclose(a,b,rtol=1e-7,equal_nan=True)), 'isclose_false', int((~np.isclose(a,b,rtol=1e-7,equal_nan=True)).sum())); x=np.array([np.inf+0.8664813575272332j]); y=np.array([np.inf+0.866481357527233j]); print('min_allclose', bool(np.allclose(x,y,rtol=1e-7,equal_nan=True)))"
done
```

结果：`py_310_numpy_222`（NumPy 2.2.2）`full_allclose=False, isclose_false=1, min_allclose=False`；`py_310_numpy_1264`（NumPy 1.26.4）`full_allclose=True, isclose_false=0, min_allclose=True`；默认 `/opt/conda/bin/python3`（NumPy 2.2.6，artifact 比较器主进程环境）`full_allclose=False, isclose_false=1, min_allclose=False`。详见新 triage 记录。

## 2026-12-24 非有限数组比较器修复

修改文件：

- 新增 `scripts/arraydiff_subset_hook/array_compare.py`
- 修改 `scripts/arraydiff_subset_hook/sitecustomize.py`（新增 `ARRAYDIFF_COMPARE_FIX=1` 开关）
- 新增 `scripts/arraydiff_compare_probe.py`

Probe 命令（开关关闭时去掉 `-e ARRAYDIFF_COMPARE_FIX=1`）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/bin/python3 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_COMPARE_FIX=1 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/main_fft_subset_b600_repeat2/ga_C2a61p9L/7/ch_11VNJCsU,target=/case,type=bind,readonly' \
  arraydiff-numpy-222-1264:latest /scripts/arraydiff_compare_probe.py /case
```

结果：开关关闭 `RESULT: PASS`（`runner_np_type=module`，原数组 `allclose=False`，hook 未激活）；开关开启 `RESULT: PASS`（输出 `[arraydiff-hook] non-finite array comparison fix enabled`，`runner_np_type=NumpyProxy`，实际 `a374` 数组比较为 `True`）。初次 probe 发现两处测试预期问题并已修正后重跑通过。

短 pilot（开启比较器修复）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/pilot_fft_compare_fix_b20_m4
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-pilot-fft-compare-fix \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft -e ARRAYDIFF_COMPARE_FIX=1 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/pilot_fft_compare_fix_b20_m4,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 20 -i 6 -m 4 -r /target > results/pilot_fft_compare_fix_b20_m4_run.log 2>&1
```

结果：`RUN_EXIT=0`；`results/pilot_fft_compare_fix_b20_m4/ga_975QFAv8/reports/statistics.csv`：`round=1, time=34.03, max_pop=4, budget=20, test_count=8, invalid_test_count=0`；8 个测试 a/b 共 16 个 `result.txt` 全部为 `1`，无 `error.txt`/`traceback.txt`，无 `reports/bugs/`；日志同时显示比较器修复与 FFT hook 已启用。详见 `notes/fuzzer-mechanics.md` 第 6.12 节。

## 2026-12-24 b600 Fft 主实验重复（repeat3，开启比较器修复）

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/main_fft_subset_b600_repeat3
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-main-fft-b600-repeat3 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft -e ARRAYDIFF_COMPARE_FIX=1 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/main_fft_subset_b600_repeat3,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 600 -i 6 -m 16 -r /target > results/main_fft_subset_b600_repeat3_run.log 2>&1
```

结果：`RUN_EXIT=0`；`results/main_fft_subset_b600_repeat3/ga_u7dVPgSK/reports/statistics.csv`：`round=11, time=641.06, max_pop=16, budget=600, test_count=203, invalid_test_count=0`；完成 round 0–10（round 0 为 33 个测试，round 1–10 每轮 17 个，合计 203 个）；203 个测试 a/b 共 406 个 `result.txt` 全部为 `1` 且一致，无 `error.txt`/`traceback.txt`；`reports/bugs/bugs.csv` 记录 1 条候选差异 `ch_kX5u4nQU,array_data,"np.fft.fft(a157, norm='forward')","",459.75`。

候选差异核实：

- 原始测试 `results/main_fft_subset_b600_repeat3/ga_u7dVPgSK/7/ch_kX5u4nQU`，最小测试 `reports/bugs/ch_kX5u4nQU_minimal/`。
- 输入 `a157` 为 `(3, 8)` `float64` 数组，含 5 个 `np.inf`；输出 `a377` 为 `(3, 8)` `complex128`。
- 在比较器主进程 NumPy 2.2.6 中加载保存数组：`nan` 数量 2.2.2 侧 6、1.26.4 侧 10，`inf` 两侧均为 22；`real_close=False`、`imag_close=True`；第 0 行索引 1/3/5/7 在 2.2.2 为 `2.5274793588603677±infj` / `-10.609979358860368±infj`，在 1.26.4 为 `nan±infj`。原始 `np.allclose` 与修复后 `non_finite_allclose` 均返回 `False`。
- 最小复现 `np.fft.fft([0,0,0,0,0,0,np.inf,0])`：NumPy 2.2.2/2.2.6/2.5.1 输出有限/零实部 + ±inf 虚部；NumPy 1.26.4 输出 `nan` 实部 + ±inf 虚部。对 `norm=None/forward/backward/ortho` 均存在同类差异。
- API 覆盖（只统计 a-side 测试）：183/203 个测试包含至少一个 `np.fft` 调用；`fft` 82、`fft2` 40、`fftfreq` 82、`fftn` 97、`fftshift` 46、`ifft` 82、`ifft2` 95、`ifftn` 49、`ifftshift` 111、`irfft` 85、`irfft2` 64、`irfftn` 48、`rfft` 84、`rfft2` 53、`rfftfreq` 94、`rfftn` 70。

Triage 记录：`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`（状态：待确认；分类：环境差异；未提交 issue）。详见 `notes/fuzzer-mechanics.md` 第 6.13 节。

## 2026-12-24 FFT 实验汇总与 NumPy 2.5.5 复核

汇总 b100 与三次 b600（只统计 a-side 测试并排除 `reports/` 副本）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
/d/Python312/python.exe -I - <<'PY'
# 读取四组 runs 的 statistics.csv、bugs.csv、result.txt、a-side test_*.py
# 统计轮次/测试数/耗时/API 覆盖/差异，并计算 b600 三次样本方差（ddof=1）
PY
```

结果：

- b100：`round=1, time=154.79, test_count=33, invalid=0, fft_tests=27, apis=12/16, bugs=0`。
- b600：`round=8, time=605.2, test_count=152, invalid=0, fft_tests=146, apis=16/16, bugs=0`。
- b600 repeat2：`round=9, time=644.71, test_count=169, invalid=0, fft_tests=152, apis=16/16, bugs=1`（比较器 false positive）。
- b600 repeat3：`round=11, time=641.06, test_count=203, invalid=0, fft_tests=183, apis=16/16, bugs=1`（跨版本非有限 FFT 输出差异，待确认）。
- 三次 b600 样本统计：轮次 `9.33 ± 1.53`（方差 2.33）；测试数 `174.67 ± 25.97`（方差 674.33）；耗时 `630.32 ± 21.83` s（方差 476.72）；含 FFT 测试数 `160.33 ± 19.86`（方差 394.33）；覆盖 API 数均为 `16/16`。

安装并实跑 NumPy 2.5.5（隔离目录，未改宿主环境）：

```bash
/d/Python312/python.exe -m pip install --no-deps --only-binary=:all: --disable-pip-version-check \
  --target "C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255" "numpy==2.5.5"

/d/Python312/python.exe -I - <<'PY'
import sys
sys.path.insert(0, r"C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255")
sys.path.insert(0, r"D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook")
import numpy as np
from array_compare import non_finite_allclose
# 1) 最小复现 np.fft.fft([0,0,0,0,0,0,np.inf,0])
# 2) 加载 repeat3 保存数组 a157/a377，重新计算并与 2.2.2 侧和 1.26.4 侧比较
PY
```

结果：下载 wheel 12.6 MB，安装成功；`np.__version__ == '2.5.5'`，`np.__file__` 指向隔离目录。最小复现输出 `[(inf+0j), infj, (-inf+0j), -infj, (inf+0j), infj, (-inf+0j), -infj]`，与 2.2.x 一致；对 `a157` 重新计算 `np.fft.fft(a157, norm="forward")` 与保存的 2.2.2 侧 `a377` `np.array_equal(..., equal_nan=True)=True`，与 1.26.4 侧 `non_finite_allclose(..., rtol=1e-7, atol=0, equal_nan=True)=False`，NaN 数 6 vs 10、Inf 数 22 vs 22、`real_close=False`、`imag_close=True`。

更新文件：

- 新增 `notes/fft-experiment-summary.md`（报告用表 1–3 与复核结论）。
- 更新 `triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`：补充 NumPy 2.5.5 实跑证据；仍为“待确认/环境差异”，不建议作为 bug issue 提交，未提交 issue。
- 更新 `notes/fuzzer-mechanics.md` 第 6.14 节。


## 2026-12-24 系统化 FFT `out=` 契约探测

新增 `scripts/fft_out_contract_probe.py`（178 个固定用例，覆盖 14 个 FFT API 的 `out` 形状/dtype/非连续/只读/别名/`n`/空 `axes`/多轴 `s` 等契约），分别在隔离 NumPy 2.5.5 与 Docker 2.2.2 运行：

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/fft_out_contract

ARRAYDIFF_PROBE_NUMPY_PATH="C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255" \
  /d/Python312/python.exe -I scripts/fft_out_contract_probe.py \
  > results/fft_out_contract/numpy_255.json

MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  arraydiff-numpy-222-1264:latest -c \
  '/opt/conda/envs/py_310_numpy_222/bin/python /scripts/fft_out_contract_probe.py' \
  > results/fft_out_contract/numpy_222.json
```

结果摘要：

- 2.5.5：`case_count=178`，`flagged_cases` 36 条；14/14 个 API 基础有效 `out` 全部返回 `out`、共享内存、数值匹配。
- 2.2.2：`case_count=178`，`flagged_cases` 60 条；`hfft`/`ifft2`/`irfft2` 忽略 `out`（已确认 #30909），其余 11 个基础有效 `out` 正常。
- 错误形状广播：`x=np.array([[1.,2.,3.]])`、`out=np.full((4,3),-1.0,dtype=np.complex128)`、`r=np.fft.fft(x, axis=-1, out=out)` 在 2.2.2 与 2.5.5 均返回 `out` 且 `r.shape==(4,3)`，无 `ValueError`；2.5.5 14/14 API、2.2.2 11/14 API 的同类用例被广播接受。记录 `triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`（状态：待确认）。
- 多轴 `s` + size-1 轴：`x` 形状 `(1,3)`、`s=(4,5), axes=(0,1)`、`np.fft.fftn` 返回 `out` 但 `max_abs_diff=18.0`；2.5.5 的 6 个复数输出 API 与 2.2.2 的 5 个 API 复现，`irfft2/irfftn` 正确；PR #32973 已合并 main（2026-11-16，晚于 2.5.5 发布）可能已修复该路径。
- 空 `axes=()`：`fft2/ifft2/fftn/ifftn` 返回输入并忽略 `out`；`rfft2/rfftn` `IndexError: list index out of range`；`irfft2/irfftn` `IndexError: tuple index out of range`；2.2.2/2.5.5 相同。记录 `triage/20261224-numpy-222-255-fft-empty-axes-out.md`（状态：待确认/已知上游问题，相关 #28890/#32973/#33654）。
- 其他：非连续 `out`、只读 `out`、别名 `out=x`、dtype 提升/窄化均有记录；`wrong_dtype_kind_accepted` 中实数输出函数接受 complex128 `out` 属 safe cast。

上游核查与更新文件：

- 检查 NumPy `main` 2026-12-24 源码：`_raw_fft` 形状检查仍为 `len(shape) != a.ndim or shape[axis] != n_out`，未补全非变换轴校验；`#32973` 只改 `_raw_fftnd` 等。
- 新增 `triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`、`triage/20261224-numpy-222-255-fft-empty-axes-out.md`。
- 更新 `triage/20261224-numpy-222-ifft2-irfft2-out-ignored.md`：补充 178 用例 probe 在 NumPy 2.5.5 实跑确认修复的备注。
- 更新 `notes/fft-experiment-summary.md` 第 5.3 节与 `notes/fuzzer-mechanics.md` 第 6.15 节；未提交 git commit。

## 2026-12-24 上游可提交性核验与 issue 起草

上游状态与源码核验（GitHub REST API，只读）：

```bash
/d/Python312/python.exe -I - <<'PY'
# 查询 numpy/numpy commits/main、PR #33654/#32973 状态和 diff、搜索相关 issue/PR
# 读取 main 的 numpy/fft/_pocketfft.py 并检查 _raw_fft 形状校验
# 查询 PyPI numpy 2.6.0rc1 上传时间与 wheel 信息、scientific-python nightly wheel 列表
PY
```

结果：

- `main` commit `65f89ed83667761ae728c513d40aa5642a868583`（2026-12-23），`_raw_fft` 第 97–99 行仍仅检查 `len(shape) != a.ndim or shape[axis] != n_out`，随后 `ufunc(..., out=out)`。
- PR `#33654`（empty axes）仍为 open（updated 2026-12-23），其 diff 只改 `_cook_nd_args`/`_raw_fftnd`、测试与 release note，不触及 `_raw_fft` 形状校验；PR `#32973` 已 merged（2026-11-16）。
- PyPI 最新稳定版为 2.5.5；`2.6.0rc1` 已上传（2026-12-08），GitHub release `v2.6.0rc1` 发布于 2026-12-08；正式 wheel 大小 16,397,206 bytes。
- 搜索结果未发现直接报告 size-1 未变换轴错误 `out` 形状被广播接受的 issue/PR。

隔离安装并实跑 NumPy 2.6.0rc1：

```bash
/d/Python312/python.exe -m pip install --no-deps --only-binary=:all: --disable-pip-version-check \
  --target "C:/Users/Len/AppData/Local/Temp/arraydiff-numpy260rc1" "numpy==2.6.0rc1"

ARRAYDIFF_PROBE_NUMPY_PATH="C:/Users/Len/AppData/Local/Temp/arraydiff-numpy260rc1" \
  /d/Python312/python.exe -I scripts/fft_out_contract_probe.py \
  > results/fft_out_contract/numpy_260rc1.json
```

结果：

- 安装 wheel 14.0 MB，成功；`results/fft_out_contract/numpy_260rc1.json`：`python=3.12.9, numpy=2.6.0rc1, case_count=178, flagged_cases=36`，`wrong_shape_accepted` 14 个（14/14 API）。
- 最小复现（`x` `(1,3)`、`out` `(4,3)`、`fft(axis=-1)`）：2.6.0rc1 返回 `r is out=True`、`r.shape=(4,3)`、4 行均为 `fft(x)` 广播副本，无 `ValueError`；`fftn(x, axes=(1,), out=out)` 同样返回 `out` `(4,3)`。
- 对照：错误 ndim、被变换轴长度错误抛 `ValueError: output array has wrong shape.`；未变换轴 2→3 抛 ufunc broadcast `ValueError`；仅可广播的 size-1 轴被静默接受。
- `nontrivial_s_size1_axis_out` 在 2.6.0rc1 输出 `r is out=True, max_abs_diff=0.0`，说明 PR #32973 已修复该旧稳定版次要数值路径。
- 默认 axes 延伸：2.6.0rc1 上 `fft2/ifft2/rfft2/fftn/ifftn/rfftn` 对 `x` `(1,3)`、`out` `(4,3)` 返回新 `(1,3)` 数组但向 `out` 写入（`r is out=False`）；`axes=(1,)` 时返回 `out` `(4,3)`；`irfft2/irfftn` 默认 axes 返回 `out` `(4,4)`。

新增/更新文件：

- 新增 `notes/issue-draft-fft-out-wrong-shape-broadcast.md`：上游 issue 英文标题与正文草稿（未提交）。
- 更新 `triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`：补充 2.6.0rc1 实跑、main commit、PR #33654 diff/搜索结论、纠正 `wrong_shape_other_axis` 实际抛的是 ufunc 广播 `ValueError`、关联 issue 草稿；状态仍为待确认/未提交。
- 更新 `notes/fft-experiment-summary.md` 第 5.3 节与 `notes/fuzzer-mechanics.md` 第 6.15 节。

## 2026-12-24 提交上游 issue numpy/numpy#33824

- 通过 GitHub 网页手动提交（当前终端无 `gh`，也无 `GITHUB_TOKEN` / GitHub 凭据；浏览器提交过程中出现网络转圈和 “Unable to create issue” 报错，刷新/重试后成功）。
- 创建结果：**https://github.com/numpy/numpy/issues/33824**，标题 `BUG: fft functions silently accept wrong-shaped out arrays when an untransformed axis has length 1`。
- GitHub REST API 核实（`GET https://api.github.com/repos/numpy/numpy/issues/33824`）：

```text
number: 33824
title: BUG: fft functions silently accept wrong-shaped out arrays when an untransformed axis has length 1
state: open
created_at: 2026-12-24T09:02:04Z
updated_at: 2026-12-24T09:02:04Z
html_url: https://github.com/numpy/numpy/issues/33824
author: wangVitaminC
labels: []
comments: 0
```

- 更新记录：
  - `triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`：状态改为“已提交”，记录 issue 编号、链接、创建时间；分类保持“待确认（疑似真实 bug，等待上游确认）”。
  - `notes/issue-draft-fft-out-wrong-shape-broadcast.md`：标记已提交并附链接。
  - `notes/fft-experiment-summary.md` 第 5.3 节与 `notes/fuzzer-mechanics.md` 第 6.15 节同步状态。

## 2026-12-24 干净环境复现检查（官方示例 + FFT 小预算冒烟）

- 目的：在全新容器、全新输出目录中确认官方示例和 FFT hook 小预算运行可完成，不覆盖既有主实验结果。
- 开始前只读检查：

```bash
git status --short
docker images --format '{{.Repository}}:{{.Tag}} {{.ID}} {{.Size}}'
ls -d results/clean_env_check* 2>/dev/null || echo "no existing clean_env_check dirs"
```

结果：工作区仅有既有的 `?? AGENTS_ArrayDiff.md`；本地镜像 `arraydiff-numpy-222-1264:latest 3c6611a3032d 4.09GB` 可用；无既有 `clean_env_check*` 目录。

- 干净官方示例（新容器、新输出目录，退出码 0）：

```bash
mkdir -p results/clean_env_check_20261224/example_b10
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-clean-example-b10 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/clean_env_check_20261224/example_b10',target=/target,type=bind \
  arraydiff-numpy-222-1264 -b 10 -i 5 -m 10 -r /target \
  > results/clean_env_check_20261224/example_b10_run.log 2>&1
```

结果：运行目录 `results/clean_env_check_20261224/example_b10/ga_5S5fa6zl`；`reports/statistics.csv` 为 `round=1, time=61.63, max_pop=10, budget=10, test_count=21, invalid_test_count=0`；21 个测试、42 个 `result.txt` 全部为 `1`，日志无 error/traceback，无 `reports/bugs/`。

- 干净 FFT 子集冒烟（新容器、新输出目录，README 中的 hook 挂载和子集环境变量，退出码 0）：

```bash
mkdir -p results/clean_env_check_20261224/fft_b10
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-clean-fft-b10 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook',target=/hook,type=bind,readonly \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/clean_env_check_20261224/fft_b10',target=/target,type=bind \
  arraydiff-numpy-222-1264 -b 10 -i 5 -m 10 -r /target \
  > results/clean_env_check_20261224/fft_b10_run.log 2>&1
```

结果：运行目录 `results/clean_env_check_20261224/fft_b10/ga_5AdkG5CK`；日志含 `[arraydiff-hook] FFT extension enabled (16 handlers)`；`reports/statistics.csv` 为 `round=1, time=52.42, max_pop=10, budget=10, test_count=21, invalid_test_count=0`；21 个测试、42 个 `result.txt` 全部为 `1`，无 error/traceback。本次生成的 FFT API 为 `fft2, fftfreq, fftn, fftshift, ifftn, ifftshift, irfft2, irfftn, rfft, rfft2, rfftn`（11 个，b10 冒烟不代表 16 个全部覆盖）。

- 候选差异：本次冒烟生成 `reports/bugs/`，`bugs.csv` 有 2 条候选：
  - `ch_33qOnnOD,array_data,"np.fft.fft2(a47, norm='forward')","",52.11`
  - `ch_X9qn2tYF,array_data,"np.fft.fft2(a47, norm='forward')","",52.37`
  两者输入 `a47` 为含 `np.inf` 的 `(8, 5)` `float64` 数组；输出 `a49` 两版本均为 `(8, 5)` `complex128`，NumPy 2.2.2 侧 NaN 37 个/Inf 11 个，NumPy 1.26.4 侧 NaN 39 个/Inf 11 个，位置 `[3,0]` 为 `inf-infj` vs `nan-infj`、位置 `[5,0]` 为 `inf+infj` vs `nan+infj`；`np.allclose(..., equal_nan=True)` 为 `False`。属于既有 `fft-inf-nan-pattern` 同类跨版本非有限值输出模式差异，不是比较器 `inf+finite*j` 误报；仍“待确认/环境差异”。
- 新增/更新记录：
  - 新增 `triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md` 的干净环境补充章节（记录 `fft2` 同类差异，状态仍待确认）。
  - 干净检查输出目录 `results/clean_env_check_20261224/` 及日志位于被 `.gitignore` 忽略的 `results/` 下，未改动既有主实验结果，未提交。

## 2026-12-24 L3+ 增强实验批次（4×b600 + b1800 + LinAlg b600）

- 目的：在原始 b100/三次 b600 主实验基础上，补齐统一开启比较器修复的重复实验、1800 秒更长预算 FFT 实验，以及同 hook/比较器下的 LinAlg b600 对照。
- 开始前只读检查与批准：用户确认提高标准并批准“开始执行”；预估新增磁盘约 220–300 MB；脚本新增为 `scripts/run_l3plus_experiments.sh`（未跟踪，未提交）。运行前工作区未改动既有结果目录。
- 批次脚本（顺序执行，任一失败即停止）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
bash scripts/run_l3plus_experiments.sh > results/l3plus_batch_stdout.log 2>&1
```

脚本内部对 FFT 运行使用：

```bash
MSYS_NO_PATHCONV=1 docker run --rm --name "arraydiff-l3plus-$tag" \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft -e ARRAYDIFF_COMPARE_FIX=1 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/<outdir>,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b "$budget" -i 6 -m 16 -r /target > "results/<run>.log" 2>&1
```

LinAlg 对照使用 `-e PYTHONPATH=/hook -e ARRAYDIFF_API_SUBSET=LinAlg -e ARRAYDIFF_COMPARE_FIX=1`（不设置 FFT 环境变量），参数 `-b 600 -i 6 -m 16 -r /target`。

- 批次时间线（`results/l3plus_batch.log`）：2026-12-24T18:15:06+08:00 开始，19:37:51+08:00 完成，约 83 分钟；6/6 退出码 0。

| 运行 | 运行 ID | 墙钟 elapsed | statistics.csv | 候选 |
|---|---|---:|---|---|
| b600_fix_r2 | `ga_16HhhKrg` | 609s | `round=10, time=607.9, test_count=186, invalid_test_count=0` | `ch_IICzp2aZ`（1） |
| b600_fix_r3 | `ga_z2p7J1F1` | 602s | `round=9, time=600.24, test_count=169, invalid_test_count=0` | `ch_PPkjg02S`（1） |
| b600_fix_r4 | `ga_lYyWcn8j` | 656s | `round=10, time=654.26, test_count=186, invalid_test_count=0` | `ch_59Vk6DYS`（1） |
| b600_fix_r5 | `ga_WtF1Wm0Y` | 622s | `round=9, time=619.58, test_count=169, invalid_test_count=0` | `ch_LYHXmBKu`（1） |
| b1800_fix | `ga_11rVp35e` | 1815s | `round=26, time=1812.26, test_count=458, invalid_test_count=0` | `ch_5dt2pNrB`、`ch_UEMcYY26`、`ch_VcZkoE8x`（3） |
| linalg_b600_fix | `ga_iW406Z7s` | 658s | `round=10, time=656.1, test_count=186, invalid_test_count=4` | 0（无 bugs.csv） |

- 日志检查：6 个运行日志均含 `[arraydiff-hook] non-finite array comparison fix enabled`；FFT 日志均含 `[arraydiff-hook] FFT extension enabled (16 handlers)` 与 `API subset active: ['Fft']`；LinAlg 日志含 `API subset active: ['LinAlg']`；日志 error/traceback 匹配数为 0。
- API 覆盖统计（宿主 `/d/Python312/python.exe -I` 扫描 a-side `test_*.py`，排除 `reports/`）：
  - 4 次新 b600 均覆盖 16/16 FFT API；含 FFT 测试数分别为 175/161/175/152（占 186/169/186/169 的 94.1%/95.3%/94.1%/89.9%）。
  - b1800 覆盖 16/16 FFT API，含 FFT 测试 444/458（96.9%）。
  - LinAlg b600 出现 8 个 `np.linalg` API：`det` 63、`inv` 68、`matrix_power` 40、`matrix_rank` 62、`norm` 85、`pinv` 84、`solve` 62、`tensorinv` 32（同一测试可含多个 API）；4 个 invalid tests 为 `6/ch_0ASSy532`、`6/ch_u73laHkh`、`8/ch_BnWD0sBf`、`9/ch_IGmu9C5U`，a/b 两侧 `result.txt` 均为 0，`error.txt` 均为 `<TRIGGER_ERROR>Singular matrix</TRIGGER_ERROR>`。
- 统一比较器 b600 ×5（repeat3 + r2–r5）汇总：轮次 9.80 ± 0.84，测试数 182.60 ± 14.22，墙钟耗时 624.61 ± 22.63s，含 FFT 测试 169.20 ± 12.46；共 913 个测试，均覆盖 16/16 API；候选/有效/无效 = 5/5/0（均待确认环境差异）。
- 磁盘：r2 30M、r3 29M、r4 33M、r5 28M、b1800 110M、LinAlg b600 31M、LinAlg b10 预检 3.1M，另加日志，合计约 264 MB。
- 7 条新增候选复核（复制到 `results/l3plus_triage_20261224/<tag>/{a,b,c255}`，不修改原始结果）：

```bash
# Docker 内 2.2.2 / 1.26.4 分别运行最小测试（示例）
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/l3plus_triage_20261224/r2_IICzp2aZ/a,target=/work,type=bind' \
  arraydiff-numpy-222-1264 -c 'cd /work && /opt/conda/envs/py_310_numpy_222/bin/python test_IICzp2aZ_minimal.py'
# c255 使用隔离的 NumPy 2.5.5（C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255）运行同一最小测试
```

  - 7 条两条版本 `result.txt` 均为 1；输出 shape/dtype 相同；两侧均为有限值的元素 `max_abs_diff=0.0`；差异均为 NaN/Inf 掩码位置（`ch_UEMcYY26`、`ch_VcZkoE8x` 还伴随 Inf 掩码数量差）。
  - 7 条在隔离 NumPy 2.5.5 下输出均与 2.2.2 侧 `np.allclose(rtol=1e-7, equal_nan=True)` 一致、与 1.26.4 侧不一致。
  - 结论：全部归入 `triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md` 的 L3+ 补充章节；状态仍为“待确认 / 环境差异”，未提交上游 issue，不宣称新 bug。

- 更新记录：`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`、`notes/fft-experiment-summary.md`、`report/report.md`、`README.md`、本文件。L3+ 运行结果位于被 `.gitignore` 忽略的 `results/`；`scripts/run_l3plus_experiments.sh` 仍未提交，等待用户决定是否纳入 git。

## 2026-12-25 默认 216 API 池 b600 对照

```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/default_api_b600
MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-default-api-b600 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_COMPARE_FIX=1 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/default_api_b600,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 600 -i 6 -m 16 -r /target \
  > results/default_api_b600_run.log 2>&1
```

结果：`RUN_EXIT=0`；`results/default_api_b600_run.log` 末尾 `doing report works...`；`results/default_api_b600/ga_DIFm0qg0/reports/statistics.csv`：`round=15, time=613.0, max_pop=16, budget=600, test_count=271, invalid_test_count=2`；`reports/bugs/bugs.csv` 有 2 条候选：`ch_Lr5P6N5Z`（`np.diagflat(a1113, k=2)`，shape）、`ch_c0twQOfH`（`np.delete(a1437, 0)`，shape）。2 个 invalid tests 为 `10/ch_Q17SqkjE`、`10/ch_UMw6vXf9`，a/b 两侧 `result.txt=0` 且 `error.txt` 为 `<TRIGGER_ERROR>Singular matrix</TRIGGER_ERROR>`。

API 覆盖与候选复核：

- 从镜像 `/run/library_data/numpy_functions.csv` 提取 216 行（去重 214 个名称）到 `results/default_api_b600/official_numpy_functions_216.txt`；扫描 a-side `test_*.py`（排除 `reports/`、排除常量 `e/inf/euler_gamma/pi/nan/newaxis` 与 `np.savez`）得到 206 个不同名称，其中 200 个在官方清单中（200/214 = 93.5%），另 6 个为 `amax`、`amin`、`conjugate`、`less_equal`、`tri`、`unique`；未覆盖的 14 个清单名称：`bincount`、`corrcoef`、`cross`、`divide`、`histogram`、`linalg.eig`、`linalg.svd`、`linalg.tensorinv`、`linalg.tensorsolve`、`row_stack`、`sinc`、`split`、`swapaxes`、`tensordot`。
- 候选 1 `10/ch_Lr5P6N5Z`：保存数组显示仅 `a1115` 不同（2.2.2 `(3,3)`、1.26.4 `()`）；最小化后 `np.diagflat(np.float64(1.0), k=2)` 在 2.2.2 返回 `(3,3)`（`[0,2]=1`），1.26.4 返回 `()` 的 `0.0`；宿主 NumPy 2.5.1 返回 `(3,3)`。原因：NumPy 标量 `__array_wrap__` 将结果折叠为标量；上游 issue #16477/#27783，PR #27807 在 2.x 修复，未回溯 1.26.x。
- 候选 2 `13/ch_c0twQOfH`：保存数组显示仅 `a1907` 不同（2.2.2 `(0,)` 空数组、1.26.4 `()` 未初始化值）；最小化后 `np.delete(np.float64(0.0), 0)` 在 2.2.2 返回 `(0,)`，1.26.4 返回 `()` 且值为未初始化内存（多次观察 `3.0356e-319`、`8.8284e-319`、`6.27e-310`、`6.45057e-319`）；`np.delete(np.sum(np.array([1])), 0)` 在 1.26.4 返回 `0-d int64 130561`；宿主 NumPy 2.5.1 返回 `(0,)`。上游 issue #28824（1.26.4 bug，2.2.2 已修复，维护者于 2025-04-25 以 1.x 不再计划发布关闭为 not planned）。
- 结论：两条均为 1.26.4 已存在、2.x 已修复的已知上游问题，非新 bug，不重复提交；新增 triage 记录 `triage/20261225-numpy-222-1264-default-delete-diagflat.md`（状态：已确认；分类：真实 bug（已知上游问题））。
- 更新记录：`triage/20261225-numpy-222-1264-default-delete-diagflat.md`、`report/report.md`、`README.md`、本文件。

## 2026-12-25 默认 216 API 池 b600 重复实验（repeat2、repeat3）

```bash
cd "D:/paper reproduction/arraydiff-l3"
for tag in default_api_b600_repeat2 default_api_b600_repeat3; do
  mkdir -p "results/$tag"
  MSYS_NO_PATHCONV=1 docker run --rm --name "arraydiff-${tag}" \
    -e PYTHONPATH=/hook -e ARRAYDIFF_COMPARE_FIX=1 \
    --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
    --mount "src=D:/paper reproduction/arraydiff-l3/results/$tag,target=/target,type=bind" \
    arraydiff-numpy-222-1264 -b 600 -i 6 -m 16 -r /target \
    > "results/${tag}_run.log" 2>&1
done
```

结果：两次均 `RUN_EXIT=0`；日志均含 `[arraydiff-hook] non-finite array comparison fix enabled`，无 error/traceback。

| 运行 | 运行 ID | 墙钟(s) | round | test_count | invalid_test_count | 候选 |
|---|---|---:|---:|---:|---:|---|
| default_api_b600_repeat2 | `ga_FHJ6wJMe` | 629.62 | 18 | 322 | 9 | 3（`ch_phzRn051`、`ch_mD3cOGzF`、`ch_B7nOYbS9`） |
| default_api_b600_repeat3 | `ga_iT2e3Exi` | 606.97 | 15 | 271 | 8 | 0（无 `reports/bugs/`） |

三次默认池 b600 汇总：测试数 288.00 ± 29.44，轮次 16.00 ± 1.73，墙钟耗时 616.53 ± 11.73s；覆盖官方清单 200/203/200（均值 201.0/214，93.9%±1.73 个；并集 203/214，94.9%）；三次均未覆盖 11 个 API：`bincount`、`corrcoef`、`divide`、`histogram`、`linalg.eig`、`linalg.svd`、`row_stack`、`sinc`、`split`、`swapaxes`、`tensordot`；`cross`、`linalg.tensorinv`、`linalg.tensorsolve`、`polynomial.polynomial.polycompanion` 为部分运行覆盖；每次均有清单外 6 个名称 `amax`、`amin`、`conjugate`、`less_equal`、`tri`、`unique`。

- repeat2 候选 1/2：`4/ch_phzRn051` 为 `np.delete(a103, 0)`（`a103 = np.sqrt(np.prod(np.roll(np.logspace(...))))` 得到 `np.float64` 标量），`7/ch_mD3cOGzF` 为 `np.diagflat(a304, k=2)`（`a304 = np.arccosh(np.linalg.norm(...))` 得到 `np.float64` 标量）；与第 1 次默认池的 `np.delete`/`np.diagflat` 同属 `np.float64` 标量输入触发，最小复现和上游结论不变（`np.delete(np.float64(0.0), 0)` #28824；`np.diagflat(np.float64(1.0), k=2)` #16477/#27783）。
- repeat2 候选 3：`8/ch_B7nOYbS9` 为 `np.trunc(a695, out=a697)`，其中 `a695 = np.linspace(-12, -44, 12, dtype="int64")`、`a697 = np.empty((12), dtype="int64", order="F")`；a-side `result.txt=1`，b-side `result.txt=0`，错误为 `Cannot cast ufunc 'trunc' output from dtype('float64') to dtype('int64') with casting rule 'same_kind'`。隔离复现确认：1.26.4 的 `np.trunc(int64_array)` 返回 `float64`，`float64→int64` 的 `out` 触发 same_kind 拒绝；2.2.2 的 `np.trunc(int64_array)` 返回 `int64`（`out` 成功写入 `[-12 ... -44]`）；`float64` 输入配 `int64` 输出在两侧均报同类错误。上游 PR #26766（`ENH: Support integer dtype inputs in rounding functions`，2024-07-23 合并，进入 NumPy 2.1.0）为 `floor`/`ceil`/`trunc` 增加整数/布尔输入循环；issue #19464、文档 issue #27969。宿主 NumPy 2.5.1 与 2.2.2 一致。结论：**有意 API 变更，不是 bug，不提交 issue**；新增 `triage/20261225-numpy-222-1264-default-trunc-int-out.md`（已确认；设计差异（NumPy 2.1 有意的 API 变更））。
- invalid tests：repeat2 共 9 个（`ch_dfB123oN`、`ch_rpO3m2Yu` 为双侧 `array must not contain infs or NaNs`；`ch_zi98Rv39`、`ch_pUXlmBtQ` 为双侧 `Series must have maximum degree of at least 1.`；其余 5 个 `ch_hT3GF5VU`、`ch_WNV7eXg1`、`ch_AEPG2GrS`、`ch_pXF6WJv1`、`ch_FZfpls9Z` 为双侧 `Singular matrix`）；repeat3 共 8 个（`ch_c6fZ0S0c`、`ch_4Fj8zBG0`、`ch_foN9fsLO`、`ch_QOQECZHx`、`ch_7zlIxCDd`、`ch_lW2eQ7fW`、`ch_DV1J4RUT`、`ch_VYSP1Rml`，均为双侧 `Singular matrix`）。全部为 a/b 两侧相同错误，不是跨版本差异；三次默认池无效差异均为 0。
- 更新记录：`triage/20261225-numpy-222-1264-default-trunc-int-out.md`、`report/report.md`、`README.md`、`notes/fft-experiment-summary.md`、本文件。默认池三次运行结果位于被 `.gitignore` 忽略的 `results/`。

## 2026-12-25 离线机制消融（RANDOM、no_semantic、no_custom_fitness）

```bash
cd "D:/paper reproduction/arraydiff-l3"
bash scripts/run_ablation_experiments.sh
```

脚本对每组运行 600 秒、`-i 6 -m 16`，Docker 加 `--network none`，并设置与 L3+ FFT 相同的 hook 环境变量（`PYTHONPATH=/hook`、`ARRAYDIFF_ENABLE_FFT=1`、`ARRAYDIFF_API_SUBSET=Fft`、`ARRAYDIFF_COMPARE_FIX=1`），参数分别为 `-a RANDOM`、`-e`、`-n`。总日志 `results/ablation_batch.log` 使用追加写。

首次运行与失败：

- `RANDOM` 正常完成（11:52:53–12:03:30，批次墙钟 637s）。
- `no_semantic` 在 round 4 以退出码 1 失败（耗时 134s）：关闭语义约束后选到 0 维变量，`FftTransformManipulation.on_variable_chosen` 中 `range(-ndim, ndim)` 为空，触发 `IndexError: Cannot choose from an empty sequence`。
- 修复：在 `scripts/arraydiff_subset_hook/fft_handlers.py` 为 `FftTransformManipulation`、`FftRealInverse`、`Fft2RealInverse`、`FftNTransformManipulation`、`FftNRealInverse`、`FftShiftTransformManipulation` 增加 `ndim >= 1`/`ndim >= 2` 或 `if not shapes: return` 防护；语义开启时这些分支不可达，基线行为不变。`python -m py_compile` 通过。
- 保留失败目录并移出结果路径：`results/ablation_no_semantic_b600_failed_ga_VaRmKNkl`（原运行 ID `ga_VaRmKNkl` 已不在 `ablation_no_semantic_b600` 下）。
- 修改脚本支持只重跑指定 tag：`bash scripts/run_ablation_experiments.sh no_semantic no_custom_fitness`。重跑两组均退出码 0；批次日志时间线：`no_semantic` 12:33:59–12:44:21（622s），`no_custom_fitness` 12:44:21–12:55:02（641s）。

结果（`statistics.csv`）：

| 配置 | 运行 ID | round | time(s) | test_count | invalid_test_count | 候选 / 有效 / 无效 | API 覆盖 |
|---|---|---:|---:|---:|---:|---|---:|
| `RANDOM` | `ga_KydMYn26` | 18 | 630.06 | 322 | 0 | 4 / 4 / 0 | 16/16 |
| `no_semantic` | `ga_Sv3Wyy03` | 14 | 615.04 | 254 | 38 | 0 / 0 / 0 | 16/16 |
| `no_custom_fitness` | `ga_0S5z1h8s` | 7 | 638.99 | 135 | 0 | 0 / 0 / 0 | 16/16 |

- `RANDOM` 4 条候选：`8/ch_qW6xlIuY`（`np.fft.ifftn(a779, norm='ortho', axes=(0,1), s=(8,7))`，输入 `(3,1)` 含 1 个 inf，输出 `a926 (8,7) complex128`，2.2.2 NaN/Inf=0/56 vs 1.26.4=28/56）、`9/ch_s2P268FI`（`np.fft.irfftn(a1278, axes=(1,0,2), norm='forward', s=(8,1,2))`，输入 `(1,8,1)` 含 2 inf，输出 `a1284 (1,8,2) float64`，2/14 vs 10/6）、`16/ch_ih7VE2WZ`（`np.fft.fftn(a2225, axes=(2,1,0), s=(2,8,8))`，输入 `(6,1,2)` 含 4 inf，输出 `a4088 (8,8,2) complex128`，88/56 vs 104/40）、`17/ch_1r0xgy80`（`np.fft.ifft2(a4373, axes=(2,3), norm='forward', s=(8,8))`，输入 `(2,1,2,4,2)` 含 5 inf，输出 `a4479 (2,1,8,8,2) complex128`，36/44 vs 248/232）。4 条最小测试在隔离 NumPy 2.5.5 下输出与 2.2.2 一致、与 1.26.4 不一致；复核产物位于 `results/ablation_random_triage_20261225/<ch>/c255`。已追加至 `triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md` 的 RANDOM 补充章节，该记录共 14 条同类候选（原始 repeat3 1 + 干净环境 2 + L3+ 7 + RANDOM 4）。
- `no_semantic` 的 38 个 invalid 全部为 a/b 同错：25 个 `index -2 is out of bounds for axis 0 with size 1`、7 个 `axis -2 is out of bounds for array of dimension 1`、6 个 `Invalid number of FFT data points (0) specified.`。它们是两侧相同错误，不是跨版本差异；0 候选。
- `no_custom_fitness`：135 tests、7 轮、0 invalid、0 候选，轮次和测试数低于基线均值（9.80 ± 0.84 轮、182.60 ± 14.22 tests）。
- 解释边界：三组各 1 次，无固定随机种子，且与基线 5 次样本不是配对设计，只作方向性消融，不做显著性结论；全部为本地 CPU + Docker，无 LLM API 调用，LLM/token 成本为 0。
- 成本口径：16 次有效运行（不含失败运行）共 10729.78s、3486 tests、18 条候选（17 有效/1 无效），全部实验 LLM 调用 0、token 0。
- 更新记录：`scripts/arraydiff_subset_hook/fft_handlers.py`、`scripts/run_ablation_experiments.sh`、`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`、`report/report.md`、`README.md`、`notes/fft-experiment-summary.md`、本文件。消融结果位于被 `.gitignore` 忽略的 `results/`。

## 2026-12-25 复现矩阵与 #33824 证据链补强

- 报告新增第 0 节“复现边界与复现矩阵”，将项目性质明确为 L3 部分复现 + L3+ FFT 扩展，并更新 1.2 节口径。
- #33824 最小复现与版本矩阵核验命令：

```bash
# 宿主 NumPy 2.5.1 与 SciPy 1.18.0 对照
/d/Python312/python.exe -I -c "import numpy as np, scipy; print(np.__version__, scipy.__version__); x=np.array([[1.,2.,3.]]); out=np.full((4,3),-1.0,dtype=np.complex128); r=np.fft.fft(x,axis=-1,out=out); print(r is out, r.shape)"

# Docker 内 NumPy 1.26.4
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /opt/conda/envs/py_310_numpy_1264/bin/python arraydiff-numpy-222-1264:latest -c "import numpy as np; x=np.array([[1.,2.,3.]]); out=np.full((4,3),-1.0,dtype=np.complex128); r=np.fft.fft(x,axis=-1,out=out)"

# 隔离 NumPy 2.5.5 / 2.6.0rc1（sys.path.insert + python -I）
/d/Python312/python.exe -I -c "import sys; sys.path.insert(0, r'C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255'); import numpy as np; x=np.array([[1.,2.,3.]]); out=np.full((4,3),-1.0,dtype=np.complex128); r=np.fft.fft(x,axis=-1,out=out); print(np.__version__, r is out, r.shape)"
```

- 结果：宿主 NumPy 2.5.1 与隔离 2.5.5、2.6.0rc1 均返回 `r is out=True`、`r.shape=(4,3)`、4 行相同；Docker 1.26.4 抛 `TypeError: fft() got an unexpected keyword argument 'out'`。宿主 SciPy 1.18.0 的 `scipy.fft.fft` / `fftn` 也抛 `TypeError: ... unexpected keyword argument 'out'`，因此 SciPy 不能作为 `out` 契约的直接对照。
- 判断修正：内部一致性证据使用同版本 `wrong_shape_axis`、`wrong_shape_other_axis` 均报错，而 size-1 未变换轴的 `wrong_shape_broadcastable` 静默接受；未做 `git bisect`。
- 文档更新：`report/report.md`（第 0 节、7.1 节版本矩阵与可复用 178 用例说明）、`README.md`（复现边界与 #33824 证据链摘要）、`triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`（补充核验章节）、本文件；随后做冻结提交。

## 2026-12-25 离线机制消融补 2 次重复（每组共 3 次）

```bash
cd "D:/paper reproduction/arraydiff-l3"
bash scripts/run_ablation_experiments.sh \
  random_repeat2 random_repeat3 \
  no_semantic_repeat2 no_semantic_repeat3 \
  no_custom_fitness_repeat2 no_custom_fitness_repeat3
```

- 脚本改动：`scripts/run_ablation_experiments.sh` 支持 `_repeatN` 后缀 tag，自动映射到 `results/ablation_<base>_b600_repeatN` 和同名 `_run.log`；`bash -n` 通过。
- 批次时间线（`results/ablation_batch.log`）：`random_repeat2` 13:05:30–13:16:03（633s）、`random_repeat3` 13:16:03–13:26:38（635s）、`no_semantic_repeat2` 13:26:38–13:36:45（607s）、`no_semantic_repeat3` 13:36:45–13:47:12（626s）、`no_custom_fitness_repeat2` 13:47:12–13:57:43（630s）、`no_custom_fitness_repeat3` 13:57:43–14:08:06（623s）；6 次均退出码 0，`--network none`。
- `statistics.csv` 与候选：

| tag | 运行 ID | round | time(s) | test_count | invalid | 候选 | API 覆盖 |
|---|---|---:|---:|---:|---:|---:|---:|
| `random_repeat2` | `ga_b0rO7Tt6` | 14 | 631.38 | 254 | 0 | 2 | 16/16 |
| `random_repeat3` | `ga_Bo2TfmW7` | 18 | 632.91 | 322 | 0 | 9 | 16/16 |
| `no_semantic_repeat2` | `ga_5iQ7LJYE` | 18 | 605.83 | 322 | 45 | 1 | 16/16 |
| `no_semantic_repeat3` | `ga_5xOVSA8q` | 18 | 625.34 | 322 | 47 | 1 | 16/16 |
| `no_custom_fitness_repeat2` | `ga_cR56BZ44` | 16 | 628.47 | 288 | 0 | 4 | 16/16 |
| `no_custom_fitness_repeat3` | `ga_3b9RR8AA` | 15 | 621.96 | 271 | 0 | 0 | 16/16 |

- 3 次汇总（首轮 + 两次重复；均值 ± 样本标准差）：`RANDOM` 测试 299.33 ± 39.26、轮次 16.67 ± 2.31、耗时 631.45 ± 1.43s、候选 15 条（5.00 ± 3.61/次）；`no_semantic` 测试 299.33 ± 39.26、轮次 16.67 ± 2.31、耗时 615.40 ± 9.76s、invalid 43.33 ± 4.73/次（合计 130）、候选 2 条（0.67 ± 0.58/次）；`no_custom_fitness` 测试 231.33 ± 83.86、轮次 12.67 ± 4.93、耗时 629.81 ± 8.59s、候选 4 条（1.33 ± 2.31/次）。9 次均覆盖 16/16 FFT API。
- 新增 17 条候选（RANDOM 2+9、no_semantic 1+1、no_custom_fitness 4）输入均含 `np.inf`，a/b 两侧 `result.txt=1`，输出 shape/dtype 相同，差异集中在 NaN/Inf 掩码；有限元素最大差 ≤ 1.3e-14。最小测试在 `results/ablation_triage_20261225/<ch>/c255` 下用隔离 NumPy 2.5.5 重跑，17 条输出均与 2.2.2 侧逐元素一致、与 1.26.4 不一致。`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md` 已追加 17 条表格，同类候选总数 14 → 31。
- `no_semantic` 130 个 invalid 全部为 a/b 同错：66 个 `index -2 is out of bounds for axis 0 with size 1`、27 个 `axis -2 is out of bounds for array of dimension 1`、28 个 `Invalid number of FFT data points (0) specified.`、3 个 `cannot do a non-empty take from an empty axes.`、4 个 `tuple index out of range`、2 个 `list index out of range`。
- 成本口径更新（2026-12-25 更正：原写 16359.76s、5976 tests，重复计入了无种子消融首轮 3 次 1884.09s/711 tests）：22 次有效运行共 14475.67s、5265 tests、35 条候选（34 有效 / 1 无效）；LLM 调用 0、token 0。
- 更新记录：`scripts/run_ablation_experiments.sh`、`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`、`report/report.md`、`README.md`、`notes/fft-experiment-summary.md`、本文件。

## 2026-12-25 固定种子消融增强可行性检查（未修改正式代码）

- 检查结论：官方 `/run` 代码的随机源全部是 Python 标准库 `random`（`chromosome/*`、`ga/*`、`utils/helper.py`），没有 `np.random`/`numpy.random`；没有 seed CLI 或配置文件入口。`uuid.uuid4()` 仅用于 `Statements` 的 fitness 缓存键，不进入测试代码或文件名。
- 临时探针：在 `results/seed_probe_hook/` 复制只读 overlay，并在 `sitecustomize.py` 导入 `chromosome.base` 前加入 `ARRAYDIFF_SEED` → `random.seed(int(...))`；同一临时副本还加入可选的 `ARRAYDIFF_MAX_ROUNDS` → 包装 `ga.base.GA.is_end`。未修改 `scripts/arraydiff_subset_hook/`、镜像或 artifact。
- 代表性命令（均 `--network none`、`PYTHONPATH=/hook`、FFT subset、比较器修复、临时 hook 挂载）：

```bash
MSYS_NO_PATHCONV=1 docker run --rm --network none \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft -e ARRAYDIFF_COMPARE_FIX=1 \
  -e ARRAYDIFF_SEED=20261225 -e PYTHONHASHSEED=0 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/seed_probe_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/seed_probe_mosa_h0_a,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 5 -i 4 -m 3 -n -r /target
```

- 短预算单轮（`-b 5 -i 4 -m 3`，6 个测试）：`mosa_h0_a`/`mosa_h0_b`（同 seed 20261225、`PYTHONHASHSEED=0`）测试 ID 与文件 SHA-256 逐字节一致；`mosa_h1_a`（`PYTHONHASHSEED=1`）仍一致；`random_h0_a`/`random_h0_b`（`-a RANDOM`）逐字节一致；`nosem_a`/`nosem_b`（`-e`，2 个 invalid）逐字节一致。
- 多轮（`-b 30 -i 4 -m 3 -n`，seed 20261225）：`multi_s1_a` 完成 4 轮 15 个测试、`multi_s1_b` 完成 3 轮 12 个测试；前 12 个测试的 ID 与内容逐字节一致（时间截断导致的超集关系）。`multi_s1_nohash` 不设置 `PYTHONHASHSEED` 仍与 `multi_s1_a` 的 15 个测试完全一致。不同 seed 20261226 的 15 个测试与 seed 20261225 的 30 个测试内容哈希 0 重叠。
- 固定轮数探针（`-b 600 -i 4 -m 3 -n`，`ARRAYDIFF_MAX_ROUNDS=3`，seed 20261225）：`maxrounds_a`/`maxrounds_b` 均 `round=3, test_count=12`（耗时 21.35s/23.13s），12 个测试文件逐字节一致。
- 开销估算：现有 9 次 b600 消融结果共 450MB（单次 21–65MB，均值约 50MB）；5 个种子 × 3 组 = 15 次 b600 约 2.6 小时、约 0.75GB；D 盘空闲 233GB。
- 风险边界：`random.seed` 只能保证随机流一致；官方预算按墙钟时间截断，同一种子仍可能出现轮数差 1–2 轮（本次探针已复现），但已完成的轮次是严格前缀。若要完全配对同测试数，可用 `ARRAYDIFF_MAX_ROUNDS` 固定轮数，或在分析时截取各组共同轮次前缀；这两种做法需在扩展实验说明中标注为不同于官方预算语义。

## 2026-12-25 固定种子 1 种子三组验证（seed=20261225，试点）

- 正式代码改动：
  - `scripts/arraydiff_subset_hook/sitecustomize.py`：导入阶段读取可选 `ARRAYDIFF_SEED`，非空时 `int(...)` 并调用标准库 `random.seed`，向 stderr 输出 `[arraydiff-hook] random seed set: <seed>`。
  - `scripts/run_ablation_experiments.sh`：支持可选环境变量 `ARRAYDIFF_SEED`；设为整数时向 Docker 传入 `ARRAYDIFF_SEED` 与 `PYTHONHASHSEED=0`，输出目录追加 `_seed<seed>` 后缀，`ablation_batch.log` 的批次/START 行记录 seed；未设置时行为与 `7440ecb` 一致。
  - `bash -n scripts/run_ablation_experiments.sh`、`git diff --check` 通过（仅 CRLF 提示）。
- 冒烟验证（正式 hook，`-b 5 -i 4 -m 3 -n`，`ARRAYDIFF_SEED=20261225`、`PYTHONHASHSEED=0`，输出 `results/seed_formal_smoke`）：退出码 0，日志仅 1 行 `random seed set: 20261225`；6 个 a-side `test_*.py` 的 SHA-256 与可行性探针 `results/seed_probe_mosa_h0_a` 逐字节一致。

```bash
cd "D:/paper reproduction/arraydiff-l3"
ARRAYDIFF_SEED=20261225 bash scripts/run_ablation_experiments.sh \
  random no_semantic no_custom_fitness
```

- 批次时间线（`results/ablation_batch.log`）：`random` 14:27:30–14:37:53（623s）、`no_semantic` 14:37:53–14:48:06（613s）、`no_custom_fitness` 14:48:06–14:58:29（622s）；3 次均退出码 0、`--network none`，日志各出现 1 次 `random seed set: 20261225`。
- `statistics.csv`、候选与 API 覆盖：

| tag | 输出目录 | 运行 ID | round | time(s) | test_count | invalid | 候选 | API 覆盖 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `random` | `results/ablation_random_b600_seed20261225` | `ga_259Ricc5` | 19 | 621.43 | 339 | 0 | 3 | 16/16 |
| `no_semantic` | `results/ablation_no_semantic_b600_seed20261225` | `ga_259Ricc5` | 17 | 611.51 | 305 | 45 | 1 | 16/16 |
| `no_custom_fitness` | `results/ablation_no_custom_fitness_b600_seed20261225` | `ga_259Ricc5` | 15 | 620.23 | 271 | 0 | 1 | 16/16 |

- 3 次合计 915 tests、1853.17s、5 条候选（均有效）；
  - `random`：`ch_VyFaTE8f`（`np.fft.ifft(a13, axis=0)`）、`ch_7DqcYN5B`（`np.fft.fftn(a13, axes=(0,))`）、`ch_7XCBD8DQ`（`np.fft.irfftn(a13, axes=(0, 1), s=(8, 2))`）
  - `no_semantic`：`ch_062LODbz`（`np.fft.fftn(a812, axes=(0, 3, 1, 2, 4), norm='backward', s=(8, 2, 6, 8, 2))`）
  - `no_custom_fitness`：`ch_fr44GkWy`（`np.fft.irfft2(a1646, axes=(2, 1), s=(8, 1))`）
- 候选复核：5 条输入均含 `np.inf`，a/b 两侧 `result.txt=1`，输出 shape/dtype 相同，差异集中在 NaN/Inf 掩码；宿主隔离 NumPy 2.5.5 下与 2.2.2 侧 shape/dtype、NaN/Inf 掩码和有限元素逐项一致，与 1.26.4 侧不同（复核产物 `results/ablation_seed_triage_20261225/<ch>/c255`）。已追加至 `triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`，该记录同类候选 31 → 36。
- `no_semantic` 45 个 invalid（a/b 同错，每测试 2 个 `error.txt`）：28 个 `index -2 is out of bounds for axis 0 with size 1`、8 个 `Invalid number of FFT data points (0) specified.`、7 个 `axis -2 is out of bounds for array of dimension 1`、2 个 `tuple index out of range`。
- 配对性检查（2026-12-25 更正）：同一种子在同一配置下可重放已完成轮次（短预算冒烟/探针）。此前记录的“三组第 0 轮测试 ID 与内容互不相同（任一两组交集 0）”不准确：ID 确实两两无交集，但按测试文件内容 SHA-256 检查，`RANDOM` 与 `no_custom_fitness` 共享 16/33 个字节完全相同的内容（ID 不同），`no_semantic` 与二者交集为 0/0；5 个种子合并看，`no_semantic` 与 `RANDOM`/`no_custom_fitness` 的内容交集为 0/0、2/2、0/0、2/2、1/1。墙钟预算还导致同种子三组轮次/测试数不同（seed25 为 19/17/15 轮、339/305/271 tests）。因此固定种子不是严格 common random numbers 配对，只作方向性证据，不并入表 11 的 3 次无种子均值，也不做配对显著性结论。
- 成本口径更新（2026-12-25 更正：原写 18212.93s、6891 tests，同样重复计入首轮 3 次）：25 次有效运行（含本次 3 次，不含失败运行）共 16328.84s、6180 tests、40 条候选（39 有效 / 1 无效）；LLM 调用 0、token 0。
- 更新记录：`scripts/arraydiff_subset_hook/sitecustomize.py`、`scripts/run_ablation_experiments.sh`、`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`、`report/report.md`、`README.md`、`notes/fft-experiment-summary.md`、本文件。

## 2026-12-25 固定种子扩展至 5 种子（seed 20261225–20261229 ×3 组，b600 离线消融）

- 运行命令（seed25 已在上节完成，本节补跑 seed26–29 共 12 次；实际后台执行为逐 seed 循环，追加写 `results/ablation_batch.log`）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
for seed in 20261225 20261226 20261227 20261228 20261229; do
  ARRAYDIFF_SEED="$seed" bash scripts/run_ablation_experiments.sh random no_semantic no_custom_fitness
done
```

- 批次时间线（`results/ablation_batch.log`）：seed26 15:11:16–15:42:02、seed27 15:42:02–16:13:16、seed28 16:13:16–16:43:54、seed29 16:43:55–17:16:16；12 次退出码均 0，`--network none`，全部日志各含 1 次 `random seed set: <seed>`；后台任务最终输出 `Ablation batch complete`。连同 seed25 的 3 次，共 15 次全部成功。
- `statistics.csv` 汇总（seed25 3 行与上节相同，列出以避免重复计数）：

| seed | 配置 | 运行 ID | round | time(s) | test_count | invalid | 候选 |
|---|---|---|---:|---:|---:|---:|---:|
| 20261225 | `RANDOM` | `ga_259Ricc5` | 19 | 621.43 | 339 | 0 | 3 |
| 20261225 | `no_semantic` | `ga_259Ricc5` | 17 | 611.51 | 305 | 45 | 1 |
| 20261225 | `no_custom_fitness` | `ga_259Ricc5` | 15 | 620.23 | 271 | 0 | 1 |
| 20261226 | `RANDOM` | `ga_8KZWuV7t` | 17 | 609.19 | 305 | 0 | 4 |
| 20261226 | `no_semantic` | `ga_8KZWuV7t` | 16 | 607.17 | 288 | 49 | 0 |
| 20261226 | `no_custom_fitness` | `ga_8KZWuV7t` | 18 | 617.62 | 322 | 0 | 2 |
| 20261227 | `RANDOM` | `ga_83WO8F8W` | 18 | 624.00 | 322 | 0 | 7 |
| 20261227 | `no_semantic` | `ga_83WO8F8W` | 17 | 636.13 | 305 | 43 | 0 |
| 20261227 | `no_custom_fitness` | `ga_83WO8F8W` | 18 | 606.25 | 322 | 0 | 5 |
| 20261228 | `RANDOM` | `ga_tB6zy3aQ` | 14 | 606.80 | 254 | 0 | 2 |
| 20261228 | `no_semantic` | `ga_tB6zy3aQ` | 13 | 608.89 | 237 | 32 | 0 |
| 20261228 | `no_custom_fitness` | `ga_tB6zy3aQ` | 12 | 613.90 | 220 | 0 | 2 |
| 20261229 | `RANDOM` | `ga_MV4pLd2E` | 15 | 637.05 | 271 | 0 | 4 |
| 20261229 | `no_semantic` | `ga_MV4pLd2E` | 13 | 643.60 | 237 | 35 | 2 |
| 20261229 | `no_custom_fitness` | `ga_MV4pLd2E` | 12 | 652.61 | 220 | 0 | 1 |

- 5 种子分组汇总（均值 ± 样本标准差，ddof=1；API 覆盖均 16/16）：`RANDOM` 轮次 16.60 ± 2.07、耗时 619.69 ± 12.24s、测试 298.20 ± 35.25、候选 4.00 ± 1.87/次（合计 20）、含 FFT 测试 279.00 ± 32.56（合计 1395）；`no_semantic` 轮次 15.20 ± 2.05、耗时 621.46 ± 17.08s、测试 274.40 ± 34.84、invalid 40.80 ± 7.09/次（合计 204）、候选 0.60 ± 0.89/次（合计 3）、含 FFT 测试 260.80 ± 36.81（合计 1304）；`no_custom_fitness` 轮次 15.00 ± 3.00、耗时 622.12 ± 17.84s、测试 271.00 ± 51.00、候选 2.20 ± 1.64/次（合计 11）、含 FFT 测试 250.40 ± 47.39（合计 1252）。
- 15 次合计：9316.38s、4218 tests（含 FFT 测试 3951）、204 个 invalid tests、34 条候选（均有效）。其中 seed25 3 次 1853.17s/915 tests/5 候选，seed26–29 12 次 7463.21s/3303 tests/29 候选。
- 204 个 invalid 全部来自 `no_semantic`（逐 seed 45/49/43/32/35），且均为 a/b 两侧完全相同错误：`index -2 is out of bounds for axis 0 with size 1` 123、`axis -2 is out of bounds for array of dimension 1` 40、`Invalid number of FFT data points (0) specified.` 31、`list index out of range` 3、`tuple index out of range` 2、`not enough values to unpack (expected 2, got 0)` 2、`axis -1 is out of bounds for array of dimension 0` 1、`axis -2 is out of bounds for array of dimension 0` 1、`cannot do a non-empty take from an empty axes.` 1。
- 候选复核：34 条输入均含 `np.inf`（seed25 `ch_fr44GkWy` 还含 3 个 NaN），a/b 两侧 `result.txt=1`，输出 shape/dtype 相同，有限元素最大绝对差约 7.11e-15，差异集中在 NaN/Inf 掩码。seed26–29 新增 29 条在宿主隔离 NumPy 2.5.5 下重跑，29/29 `result.txt=1`、退出码 0、与 2.2.2 侧 shape/dtype、NaN/Inf 掩码及有限元素完全一致（`max_abs_diff=0.0`），与 1.26.4 不一致（29 条中 19 条同时有 Inf 掩码位置差异）；复核产物 `results/ablation_seed_triage_20261226_20261229/review_summary.json` 与 `<ch>/c255`。34 条 API 分布：`fftn` 6、`ifft` 5、`fft` 4、`ifft2` 4、`irfft2` 4、`rfftn` 3、`ifftn` 3、`irfftn` 2、`rfft2` 2、`fft2` 1（33 个 distinct `locate`）。`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md` 追加 29 条，同类候选总数 36 → 65（repeat3 1 + 干净环境 2 + L3+ 7 + 无种子消融 21 + 固定种子 34）。
- 配对性复核：5 个种子中每种子的三组第 0 轮测试 ID 两两交集为 0；但按内容 SHA-256，`RANDOM` 与 `no_custom_fitness` 每个种子共享 16/33 个字节完全相同的第 0 轮测试内容（ID 不同），`no_semantic` 与这两组的内容交集按 seed25–29 依次为 0/0、2/2、0/0、2/2、1/1。同种子三组轮次差 1–3，墙钟截断导致测试数不同；因此这是方向性重复证据，不是严格配对（common random numbers）实验，不并入无种子 9 次均值。
- 成本口径（唯一合计，更正重复计数后）：37 次有效运行（不含失败运行）= 无种子等 22 次 14475.67s/5265 tests/35 候选 + 固定种子 15 次 9316.38s/4218 tests/34 候选 = **23792.05s、9483 tests、69 条候选（68 有效 / 1 无效）**，约 6 小时 37 分；全部实验 LLM API 调用 0 次、token 0。
- 更新记录：`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`、`notes/fft-experiment-summary.md`、`report/report.md`、`README.md`、本文件；复核产物 `results/ablation_seed_triage_20261226_20261229/`（`results/` 不入 git）。

## 2026-12-25 复查上游 #33824 / #33826 与术语口径

- 复核命令（`gh` 不可用，改用 `curl` GitHub REST API + Python 解析）：
  - `curl -s https://api.github.com/repos/numpy/numpy/issues/33824`
  - `curl -s https://api.github.com/repos/numpy/numpy/issues/33824/comments`
  - `curl -s https://api.github.com/repos/numpy/numpy/pulls/33826`
  - `curl -s https://api.github.com/repos/numpy/numpy/issues/33826/comments`
  - `curl -s -H "Accept: application/vnd.github+json" https://api.github.com/repos/numpy/numpy/issues/33826/timeline`
- #33824：`state=open`、labels 为空、`comments=1`、`updated_at=2026-12-24T14:21:52Z`；NumPy maintainer `ngoldbaum` 于 `2026-12-24T14:21:52Z` 评论原文：“The issue text appears to be AI-generated and there is no analysis about real-world impact.”
- #33826：`state=closed`、`merged=false`、创建 `2026-12-24T11:56:00Z`、关闭 `11:59:35Z`（约 3 分 35 秒）；`11:56:14Z` bot 加 label `00 - Bug`；`jorenham` 评论 “They have not yet been reviewed by a human” 并引用 NumPy AI policy 后关闭；无 review comment、无技术 review 结论。
- 定位调整：维护者评论既未确认也未否认 bug；triage 状态保持“已提交 / 待确认（疑似真实 bug）”，报告、README、triage 与 issue 草稿均补充该上游反馈；不宣称已确认新 bug，不重复提交 AI 生成 PR，若长期无回复或被否将降级为“待确认行为/设计差异”。
- 术语口径补充：报告第 0 节与 README 复现边界新增“测试数 → 候选差异 → 去重行为类别 → 有效/无效输入差异 → 确认 bug”漏斗，明确 **新确认 bug 数为 0**；69 条候选中 65 条为同一类 `np.inf` 环境差异、默认池 3 类为已知问题/API 变更、1 条为比较器误报。
- 更新记录：`triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`、`notes/issue-draft-fft-out-wrong-shape-broadcast.md`、`notes/fft-experiment-summary.md`、`report/report.md`、`README.md`、本文件。未新增实验、未调用 LLM API。

## 2026-12-25 LLM 需求迁移最小试点：协议冻结（尚未批量调用）

- 前置（前序会话）：5 个用户级环境变量均已配置且可读，最小冒烟均通过：DeepSeek `deepseek-flash`、阿里云百炼 `qwen3.8-flash`、智谱 `glm-5.3-flash`、火山方舟 `doubao-seed-2-2-turbo-261215`、Moonshot `kimi-k3`；Kimi 只接受 `temperature=1`；冒烟记录未保存 key。
- 参考脚本与数据：从镜像 `/run/api_matcher.py` 复制到 `results/llm_pilot_ref/api_matcher.py`（994 行，gitignored）；从镜像复制 `/run/library_data` 到 `results/llm_pilot_ref/library_data`（命令：`docker create` + `docker cp <cid>:/run/library_data results/llm_pilot_ref/library_data` + `docker rm`）；查看官方 `rq1/*/exp_1/*.yaml` 输出。
- 新增实现：`scripts/llm_pilot_migrate.py`；协议：`notes/llm-pilot-protocol.md`。
- 冻结 16 个 Octave API：`sum, mean, sort, conv, zeros, ones, diag, reshape, transpose, all, diff, trace, max, eye, inv, sin`；候选 NumPy 目录 215 个（官方 `numpy_functions.csv` + YAML，描述截断 80 字符）；参考映射在官方 RQ1 已有输出中一致；17 条取值受约束的可选参数需求作为需求评分参考。
- 离线校验命令：`/d/Python312/python.exe -m py_compile scripts/llm_pilot_migrate.py`；`/d/Python312/python.exe scripts/llm_pilot_migrate.py --dry-run`；解析/schema/评分函数离线样例测试通过。
- dry-run 估算：5 providers × 16 APIs = 80 次请求；单提示词 14,992–16,591 字符（均值 15,637），按 3 字符/token 上界单次输入 ≤5,531 tokens；每家输入 ≤88,496 tokens、输出 ≤65,536 tokens（`max_tokens=4096`）；5 家合计 ≤770,160 tokens；按 10/30/50 元每百万 token 混合单价上界约 7.7/23.1/38.5 元，实际预计明显低于 20 元，以平台账单为准；并发 4 预计 5–15 分钟。`temperature=1.0`、单次采样、网络/429/5xx 最多 3 次尝试。
- 冻结标识：`results/llm_pilot_20261225/protocol.json` 的 `catalog_sha256=600c24ecd25877642e2d2de457188b0ff8d74be2c2d6f957c10f525227826dd0`、`system_prompt_sha256=8336ee9f0340034317b0d27e2784c6e50234136738344b84129f96c07125086f`。
- 状态：正式批量调用尚未执行；按 AGENTS.md 要求，需用户明确批准上述 80 次调用与费用预估后再运行。未提交 git。

## 2026-12-25 LLM 需求迁移最小试点：80 对批量执行与结果

- 用户批准：dry-run 估算 80 次请求、5 家合计上界 770,160 tokens、预计费用低于 20 元后，用户明确回复“批准执行”。执行期间未打印或写入任何 API key；raw/日志已核对不含明文 key。

执行命令（工作目录 `D:/paper reproduction/arraydiff-l3`）：

```bash
/d/Python312/python.exe scripts/llm_pilot_migrate.py --workers 4 \
  > results/llm_pilot_20261225/run.log 2>&1
# 初次批次 Moonshot 12 个 API HTTP 429；保留 raw_initial_429/ 后单并发补缺失项：
/d/Python312/python.exe scripts/llm_pilot_migrate.py --providers moonshot --only-missing --workers 1 \
  > results/llm_pilot_20261225/run_moonshot_retry.log 2>&1
# 首次恢复后 diff 仍 HTTP 429；再次仅补缺失项：
/d/Python312/python.exe scripts/llm_pilot_migrate.py --providers moonshot --only-missing --workers 1 \
  > results/llm_pilot_20261225/run_moonshot_diff_retry.log 2>&1
# 从 raw/*.json 重建汇总（不重新调用 API）：
/d/Python312/python.exe scripts/llm_pilot_migrate.py --summarize-only \
  > results/llm_pilot_20261225/summarize.log 2>&1
```

- 脚本修复与实现补充（均在 `scripts/llm_pilot_migrate.py`）：
  - 首次批量任务在写 `summary.csv` 时抛 `ValueError: dict contains fields not in fieldnames: 'parse_error'`（exit 1）；将 `parse_error` 加入 CSV `fields`，并从已落盘 raw 记录重建汇总，避免重复 API 调用。
  - 新增 `load_raw_records`、`--only-missing`、`--summarize-only`；`run` 结束时重新加载全部 `raw/*.json`，避免筛选重跑后 summary 不完整；`--only-missing` 只补 raw 不存在或 `http_ok=False` 的 pair。
  - `run_one` 记录非 200 响应的截断 `error_response`（前 1500 字符）用于诊断 429；200 时为 null。
  - 汇总口径修复：`summarize` 的需求 `req_tp/fp/fn/pred/gt` 改为对全部 16 个 API 的 17 条参考需求累计（schema 非法 API 的参考需求计入 FN，`recall=TP/17`），不再只统计 schema 合法行；修正后 Moonshot recall 0.4706、ark recall 0.7647、zhipu/ark FN 更新。
  - 生成 `description_review.txt` 时修复 `reqs` 取值错误（之前把需求 dict 当 type 导致全部误标 `TYPE_WRONG`）；重新生成 66 行 TP 描述抽查表并人工核对。
- 429 与恢复审计：初次 4 并发批次约 105 次 HTTP 尝试（4 家 64 + Moonshot 41，包含 12 个失败 pair ×3 次 = 36 次 429）；Moonshot 失败记录保留在 `raw_initial_429/moonshot__*.json`（12 文件）。单并发恢复 12 个 API：11 个成功，`diff` 仍 429；再单次重试 `diff` 首次成功（9.698s，schema 合法）。按保留记录估计总 HTTP 尝试约 122 次；429 不产生 token。最终 80/80 pair HTTP 200；最终成功记录 attempts 合计 83（4 家各 16、Moonshot 19）。
- 最终指标（`results/llm_pilot_20261225/summary.json`、`summary.csv`、`runs.jsonl`）：
  - `deepseek-flash`：HTTP 16/16，schema 15/16，mapping 15/16，TP/FP/FN 15/2/2，P/R/F1 0.8824/0.8824/0.8824，type 15/15，tokens 57,737/17,232/74,969（reasoning 15,755），平均/最大延迟 195.893/214.678s。
  - `qwen3.8-flash`（阿里云百炼）：HTTP 16/16，schema 16/16，mapping 16/16，15/3/2，0.8333/0.8824/0.8571，type 15/15，tokens 61,041/51,385/112,426（49,622），83.251/219.954s。
  - `glm-5.3-flash`（智谱）：HTTP 16/16，schema 14/16，mapping 14/16，15/2/2，0.8824/0.8824/0.8824，type 14/15（`diff.k` 判 static_range 与冻结 dynamic_range 不一致），tokens 56,430/22,231/78,661（20,757），64.189/115.327s。
  - `doubao-seed-2-2-turbo-261215`（火山方舟）：HTTP 16/16，schema 15/16，mapping 15/16，13/1/4，0.9286/0.7647/0.8387，type 13/13，tokens 62,236/11,955/74,191（10,846），33.990/89.126s。
  - `kimi-k3`（Moonshot）：HTTP 16/16，schema 12/16，mapping 12/16，8/5/9，0.6154/0.4706/0.5333，type 8/8，tokens 57,738/26,767/84,505（25,610），35.468/96.111s，最终记录 attempts 19。
  - 合计：80/80 HTTP 200；schema 合法 72/80（90%）；映射正确 72/80（90%），schema 合法输出中 72/72（100%）；成功响应 tokens 424,752（prompt 295,182 / completion 129,570；reasoning 122,590，占 completion 94.6%）；所有 72 个非空输出均为 direct JSON，无语法错误；schema 合法且 optional_parameters 非空的记录覆盖率均为 1.0。
  - 8 个 schema 非法均为 `finish_reason=length`、空 content、completion_tokens=4096（reasoning chars 7,108–20,101）：`deepseek` diag；`zhipu` diag、zeros；`ark` zeros；`moonshot` eye、max、mean、ones。协议规定截断不重试，保留为失败。
  - 13 条 FP 全属参考标签边界族：`diag-extra` 5、`reshape-extra` 5、`flag-like` 2、`max-y` 1。人工抽查 66 条 TP 描述：66/66 语义一致、0 个明确描述错误；1 个类型分歧即 `zhipu diff.k`；`conv.shape`/`mean.outtype` 文档残缺从宽核对。
  - 参考敏感度（保留主口径 17 条，不替换）：若排除 `mean.all`（参考 16 条），五家 P/R/F1 为 deepseek 0.8824/0.9375/0.9091、dashscope 0.8333/0.9375/0.8824、zhipu 0.8824/0.9375/0.9091、ark 0.9286/0.8125/0.8667、moonshot 0.6154/0.5000/0.5517；记录于 `analysis_extras.json`。
  - 费用估算：按 10/30/50 元每百万 token 混合单价折算约 4.25/12.74/21.24 元；未采集平台实时单价，以各平台账单为准。
- 更新记录：`report/report.md`（第 0 节、摘要、4.8、5.8、表 12、8.1–8.3、9、10.1–10.3）、`README.md`、`notes/llm-pilot-protocol.md`（追加实际执行结果）、`notes/fft-experiment-summary.md`（区分前序 fuzzer 与 LLM 试点成本口径）、本文件；脚本 `scripts/llm_pilot_migrate.py`；结果目录 `results/llm_pilot_20261225/` 与 `results/llm_pilot_ref/` 均 gitignored。
- 状态：未 commit / 未 push（用户未指示提交）；本次试点不接 fuzzer、不产生 bug 结论，不改变“新确认 bug 数为 0”。

## 2026-12-25 LLM 试点接回 fuzzer 小预算验证（脱网，无 LLM API 调用）

- 用户确认：在只读分析与计划给出后，用户回复“确认执行”。本任务不调用 LLM API、不产生 token 费用、不修改既有实验结果。
- 前置只读结论：官方 fuzzer 运行时不读取 `library_data` YAML 或 requirement，需求语义硬编码在 `chromosome/manipulation_array.py`、`create_array.py` 的 handler 中；16 个试点 Octave API 均已有官方 handler。因此本次定位为“spec（mapping + handler_classes + requirements/votes）→ 精确筛选 handler → 小预算离线生成 → AST 审计 API/参数语法合规性”，不宣称重建 IRA-ACG，也不把 requirement metadata 当作运行时语义。
- 实现改动：
  - 新增 `scripts/llm_pilot_to_fuzzer.py`：`build` 从 `results/llm_pilot_20261225/raw/*.json` 读取 80 条最终记录，仅使用 `metrics.schema_valid == true` 且 `parsed` 非空的 72 条；多数票映射（16/16 与参考一致），需求票 `None`/`"missing"` 规范为 `"none"` 后与 optional 并集投票，输出 `spec_reference.json`、`spec_llm_consensus.json`、`spec_build_summary.json`；`audit` 解析 `ga_*/**/a/test_*.py` AST 统计目标/意外 np 调用、kwargs、invalid、候选及 requirement 可观测参数；`summarize` 生成 `comparison.json`。
  - 扩展 `scripts/arraydiff_subset_hook/sitecustomize.py`：新增 `ARRAYDIFF_LLM_SPEC_PATH`；加载 spec 的 `handler_classes` 精确匹配操作 handler，并保留 `_CREATE_HANDLERS` 的 13 个创建 handler；未设置时行为不变。精确匹配避免 `Sin` 误伤 `Sinh`/`Sind`/`SinC`/`SinPi`。
- 语法检查、构建与 Docker 冒烟（`--network none`）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
/d/Python312/python.exe -m py_compile scripts/llm_pilot_to_fuzzer.py scripts/arraydiff_subset_hook/sitecustomize.py
/d/Python312/python.exe scripts/llm_pilot_to_fuzzer.py build
# Docker 冒烟（挂载 hook 与 specs，--network none）：TOTAL 26 / CREATE 13 / TARGET 13 / OTHER 0
# BAD Sinh 0 / Sind 0 / SinC 0 / SinPi 0 / Cos 0 / Tan 0
```

- 构建结果：providers 5、records 80、schema valid 72、invalid 8、valid rate 0.9、mapping_correct_from_metrics 72（schema 合法中 72/72，与参考一致）、reference/consensus active requirement 均 17、consensus_conflict_count 0。
- 两轮 120 秒脱网 fuzzer（固定种子 `20261225`、`PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 120 -i 5 -m 8`）：

```bash
mkdir -p results/llm_pilot_to_fuzzer/run_reference results/llm_pilot_to_fuzzer/run_llm_consensus
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-llm-spec-reference \
  -e PYTHONPATH=/hook -e ARRAYDIFF_LLM_SPEC_PATH=/spec/spec_reference.json \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_SEED=20261225 -e PYTHONHASHSEED=0 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/specs,target=/spec,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/run_reference,target=/target,type=bind' \
  arraydiff-numpy-222-1264:latest -b 120 -i 5 -m 8 -r /target \
  > results/llm_pilot_to_fuzzer/run_reference.log 2>&1
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-llm-spec-consensus \
  -e PYTHONPATH=/hook -e ARRAYDIFF_LLM_SPEC_PATH=/spec/spec_llm_consensus.json \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_SEED=20261225 -e PYTHONHASHSEED=0 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/specs,target=/spec,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/run_llm_consensus,target=/target,type=bind' \
  arraydiff-numpy-222-1264:latest -b 120 -i 5 -m 8 -r /target \
  > results/llm_pilot_to_fuzzer/run_llm_consensus.log 2>&1
```

- 运行结果：两次均退出码 0，运行目录均为 `ga_259Ricc5`；`statistics.csv`：reference `time=136.33, round=3, max_pop=8, budget=120, test_count=32, invalid_test_count=0`；consensus `time=136.82, round=3, test_count=32, invalid_test_count=0`。日志均含 `random seed set: 20261225`、`LLM spec loaded`、`non-finite array comparison fix enabled`、`input requirement aware: True`、`algorithm: MOSA`、`custom fitness functions: []`。两次均无 `reports/bugs/bugs.csv`（候选差异 0）。

```bash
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

- 审计结果（两轮相同）：32 tests、32 valid、0 invalid；目标 API 覆盖 14/16，未覆盖 `np.convolve`、`np.linalg.inv`（handler 已加载）；目标 API 调用 111 次（含创建调用 `zeros` 4、`ones` 8、`eye` 14 共 26 次）；`unexpected_np_calls` 为空；候选 0。调用分布：`np.sin` 16、`np.eye` 14、`np.all` 12、`np.max` 12、`np.sort` 11、`np.transpose` 10、`np.ones` 8、`np.sum` 6、`np.diag` 6、`np.diff` 6、`np.zeros` 4、`np.trace` 3、`np.reshape` 2、`np.mean` 1。
- 可观测可选参数（AST keyword 层）：`sum` axis 6/keepdims 2；`sort` axis 11/kind 11；`zeros` dtype 4/order 3；`ones` dtype 8/order 7；`diag` k 6；`transpose` axes 8；`all` axis 11/keepdims 3；`trace` offset 3/axis2 3/axis1 1；`max` axis 4；`eye` dtype 14；`mean`/`reshape`/`diff` 无 kwargs。requirement 聚合：reference active 17 / mapped 11 / unmapped 6 / present 58 / absent 22 / violation 0；consensus 17 / 11 / 6 / present 64 / absent 16 / violation 0。`diff` 6 次均为默认调用，故参考 `diff.k→n`、`diff.dim→axis` absent；共识 `diag.k→k` 6/6 为值 4；`conv.shape→mode` 因 API 未覆盖无观察。0 违规仅表示 keyword 语法合规，不代表语义满足 Octave 需求。
- 两 spec 差异：映射 16/16 相同、handler 类集合相同（26 个 handler）；需求层均 17 条，但共识缺 `mean.all`、`diff.k`（票数 `none`×4/`static_range`×1），新增 `diag.k`（3/3 有效）、`reshape.…`（4/5 有效），其余 15 条一致，0 conflict。
- 同种子生成内容：31/32 测试文件字节相同；唯一不同 `2/ch_BwHZC2mb/a/test_BwHZC2mb.py` 仅交换 `a8=np.eye(...)` 与 `a9=np.full(...)` 两个独立赋值及返回/保存顺序，原因待确认，未作因果归因。
- 统计口径：本次为独立接线验证，**不计入前序 37 次有效运行**（23792.05s / 9483 tests / 69 候选）；**新确认 bug 数仍为 0**，无 LLM API 调用或费用。
- 更新记录：新增 `scripts/llm_pilot_to_fuzzer.py`、`notes/llm-pilot-fuzzer-validation.md`；修改 `scripts/arraydiff_subset_hook/sitecustomize.py`、`report/report.md`（第 0 节、摘要、4.8、表 12、5.8.1、8.1–8.3、9、10.1、10.2.11、10.3）、`README.md`、`notes/llm-pilot-protocol.md`、`notes/fft-experiment-summary.md`、本文件；结果位于 `results/llm_pilot_to_fuzzer/`（gitignored）。
- 状态：已按用户指示“先提交并推送当前改动”提交并推送（commit `bd19c07`，`main -> origin/main`）；提交前已扫描改动文件、未发现明文 key/token。

## 2026-12-25 需求语义进入生成器小实验（脱网，无 LLM API 调用）

- 批准与范围：用户先要求“先做需求语义进入生成器的小实验”，只读分析并展示方案后回复“开始实现”。不修改官方 artifact/Docker；新增 `ARRAYDIFF_REQUIREMENT_SEMANTICS=1` 内存 patch，`dynamic_range` 显式并从合法范围采样、`static_range` 显式并取固定合法集合、`none`/未映射保持默认；0 次 LLM API 调用/0 token 成本，不计入前序 37 次有效运行。
- 实现并编译：新增 `scripts/arraydiff_subset_hook/requirement_semantics.py`、`scripts/requirement_semantics_probe.py`、`scripts/analyze_requirement_semantics.py`，修改 `scripts/arraydiff_subset_hook/sitecustomize.py`；编译命令：

```bash
cd "D:/paper reproduction/arraydiff-l3"
/d/Python312/python.exe -m py_compile scripts/arraydiff_subset_hook/sitecustomize.py \
  scripts/arraydiff_subset_hook/requirement_semantics.py scripts/requirement_semantics_probe.py \
  scripts/analyze_requirement_semantics.py
```

- 确定性探针（3 次，`--network none`、`--entrypoint python3`、`PYTHONHASHSEED=0`、`--samples 200 --seed 20261225`）：`baseline` 使用 `spec_reference.json`、不设 `ARRAYDIFF_REQUIREMENT_SEMANTICS`；`reference_aware` 使用 `spec_reference.json` + 开关=1；`consensus_aware` 使用 `spec_llm_consensus.json` + 开关=1；输出至 `results/requirement_semantics/probes/`。示例命令：

```bash
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-req-probe-baseline --entrypoint python3 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_LLM_SPEC_PATH=/spec/spec_reference.json -e PYTHONHASHSEED=0 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/probe_scripts,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/llm_pilot_to_fuzzer/specs,target=/spec,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/requirement_semantics/probes,target=/target,type=bind' \
  arraydiff-numpy-222-1264:latest -u /probe_scripts/requirement_semantics_probe.py \
  --output /target/probe_baseline.json --samples 200 --seed 20261225
```

  两次 aware 探针命令同上，增加 `-e ARRAYDIFF_REQUIREMENT_SEMANTICS=1`，分别将 `ARRAYDIFF_LLM_SPEC_PATH` 设为 `/spec/spec_reference.json`、`/spec/spec_llm_consensus.json`，输出 `probe_reference_aware.json`、`probe_consensus_aware.json`。
- 探针结果（200 固定样本）：baseline `Sum/Mean/All/Max` axis 显式 129/200（`None` 71）、`Sort` 值含 `"None"` 45/200 与负轴、`Convolve` mode 显式 148/200、`Diff` axis 165/200 / n 167/200、`Diag` k 192/200（含 `None` 8）；reference_aware 对应 `Sum/Mean/All/Max` 200/200（`0` 105、`1` 95）、`Sort` 200/200（`0` 94、`1` 106）、`Convolve` 200/200（`full` 61、`same` 69、`valid` 70）、`Diff` axis 200/200、n 200/200（`0..7`），`Diag` 与 baseline 相同；consensus_aware 前三者同 reference，`Diff` axis 200/200、n 167/200（保持默认），`Diag` k 200/200（`-4..4`）；创建 `Zeros/Ones/Eye` dtype 均 200/200 `int64`。
- 端到端 fuzzer：3 arm ×2 seed 共 6 次串行运行，均 `--network none`、`PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 120 -i 5 -m 8 -r /target`；命令见 `notes/requirement-semantics-experiment.md` 与报告 10.2.12 节：

```bash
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

- 运行结果（均退出码 0、0 invalid、0 候选、0 意外 np 调用）：
  - baseline seed `20261225`：`ga_259Ricc5`，time 141.31s，4 轮，40 tests，覆盖 16/16，目标调用 195；seed `20261226`：`ga_8KZWuV7t`，time 150.04s，4 轮，40 tests，覆盖 15/16（缺 `np.linalg.inv`），调用 141。
  - reference_aware seed `20261225`：`ga_259Ricc5`，time 136.41s，3 轮，32 tests，覆盖 10/16，调用 63；seed `20261226`：`ga_8KZWuV7t`，time 139.75s，4 轮，40 tests，覆盖 12/16，调用 125。
  - consensus_aware seed `20261225`：`ga_259Ricc5`，time 146.89s，4 轮，40 tests，覆盖 11/16，调用 118；seed `20261226`：`ga_8KZWuV7t`，time 138.84s，4 轮，40 tests，覆盖 14/16，调用 117。
  - 合计 232 tests、0 invalid、0 候选；aware arm 日志含 `requirement semantics active from ...`，baseline 不含。
- AST 审计与聚合：

```bash
for seed in 20261225 20261226; do
  for arm in baseline reference_aware consensus_aware; do
    case "$arm" in
      baseline|reference_aware) spec=spec_reference.json ;;
      consensus_aware) spec=spec_llm_consensus.json ;;
    esac
    /d/Python312/python.exe scripts/llm_pilot_to_fuzzer.py audit \
      --run-dir "results/requirement_semantics/runs/${arm}_${seed}" \
      --spec "results/llm_pilot_to_fuzzer/specs/$spec" \
      --output "results/requirement_semantics/audits/${arm}_${seed}.json" \
      > "results/requirement_semantics/audits/${arm}_${seed}.log" 2>&1
  done
done
/d/Python312/python.exe scripts/analyze_requirement_semantics.py \
  --audits-dir results/requirement_semantics/audits \
  --output-dir results/requirement_semantics \
  > results/requirement_semantics/summarize.log 2>&1
```

- 审计结果：所有已观测 mapped requirement 显式出现、违规 0；`sum.dim` baseline 18/19 → aware 12/12；`mean.dim` 6/13 → 22/22、28/28；`sort.dim` 21/21 → 12/12、13/13；`all.dim` 18/23 → reference 0/0（无调用）、consensus 6/6；`diff.dim` 10/26 → 6/6、13/13；`diff.k` 12/26 → reference 6/6、consensus 无此需求；`max.dim` 13/25 → 27/27、24/24；`conv.shape` baseline 4/6，两个 aware arm 均未调用 `np.convolve`（0/0，探针已覆盖）；`diag.k` consensus 10/10；创建 handler dtype 全 100% 显式。
- 产物：`results/requirement_semantics/probes/`（3 探针 JSON/日志）、`runs/`（6 次运行与日志）、`audits/`（6 份 JSON/日志）、`summary.json`、`summary.md`、`summarize.log`，均 gitignored。
- 更新文档：`notes/requirement-semantics-experiment.md`、`report/report.md`（第 0 节、摘要、4.9、5.8.2、8.1–8.3、表 12 注、9、10.1、10.2.12、10.3）、`README.md`、本文件。
- 边界与状态：同种子各 arm 因 RNG 消耗不同不是严格配对；aware arm 覆盖 10–14/16 低于 baseline 15–16/16，受墙钟截断（reference seed25 3 轮 32 tests）和未覆盖 API 影响；2 个种子不足以推断检出效果，不产生 bug 结论。**新确认 bug 数仍为 0**；实验完成时未 commit/push。
- 提交与推送（用户后续指示“提交并推送”）：提交 `914c419`（`Add requirement-semantics handler sampling experiment`，8 files changed）。`git push origin main` 两次因无法连接 `github.com:443` 超时失败（`curl https://github.com`、`https://api.github.com` 亦超时）；改用已验证认证可用的 SSH 443 推送：`git push ssh://git@ssh.github.com:443/wangVitaminC/arraydiff-l3.git main`，结果 `e6c50ed..914c419 main -> main`；`git ls-remote` 核对远端 `refs/heads/main` 为 `914c41935dda97d3b95caa198ab541e2838928a7`。

## 2026-12-25 需求语义固定轮次 ×5 种子对照实验（脱网，无 LLM API 调用）

- 批准与范围：用户先要求“增加固定轮次或更多种子的对照实验”，只读分析并给出方案后回复“按方案执行”。不修改官方 artifact/Docker；新增可选 `ARRAYDIFF_MAX_ROUNDS` hook：完成指定轮次即停，`-b` 保留为安全时间上限，若时间预算先于轮次达到则输出 warning；目标为消除 120 秒墙钟截断导致的轮次漂移。
- 代码实现：`scripts/arraydiff_subset_hook/sitecustomize.py` 新增 `_fixed_round_limit()`（只接受正整数，未设置不改变行为），在 `import chromosome.base as base` 后 patch `ga.base.GA.is_end`；`self.round >= max_rounds` 时返回 `True`，否则调用原 `is_end`；原时间预算先结束时输出 `[arraydiff-hook] fixed round limit ... not reached; stopping at round ... due to time budget`。新增 `scripts/run_requirement_semantics_fixed_rounds.sh`（3 arm ×5 seed ×6 轮串行 Docker、审计与聚合，支持环境变量覆盖）；`scripts/analyze_requirement_semantics.py` 新增均值/样本标准差（`ddof=1`）与 `Arm metric summary`。`bash -n` 与 `py_compile` 已通过。
- 运行配置：`baseline` 使用 `spec_reference.json` + `ARRAYDIFF_REQUIREMENT_SEMANTICS=0`；`reference_aware` 使用 `spec_reference.json` + 语义=1；`consensus_aware` 使用 `spec_llm_consensus.json` + 语义=1；统一 `--network none`、`PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`、`-i 5 -m 8`，种子 `20261225`–`20261229`。
- Pilot（1 次，`-b 300`、3 轮、`ARRAYDIFF_FIXED_AUDIT=0`）：

```bash
cd "D:/paper reproduction/arraydiff-l3"
ARRAYDIFF_FIXED_OUT_DIR=results/requirement_semantics/fixed_rounds_pilot \
ARRAYDIFF_FIXED_MASTER_LOG=results/requirement_semantics/fixed_rounds_pilot/batch.log \
ARRAYDIFF_FIXED_SEEDS=20261225 ARRAYDIFF_FIXED_ARMS=baseline \
ARRAYDIFF_FIXED_MAX_ROUNDS=3 ARRAYDIFF_FIXED_BUDGET=300 \
ARRAYDIFF_FIXED_AUDIT=0 bash scripts/run_requirement_semantics_fixed_rounds.sh
```

  - Pilot 结果：`baseline_20261225`，run ID `ga_259Ricc5`；`statistics.csv` `round=3, time=87.8, budget=300, test_count=32, invalid_test_count=0`；批次 22:37:15–22:38:54（98s），日志含 `[arraydiff-hook] fixed round limit enabled: 3`，无 early-stop warning；退出码 0。
- Full matrix（15 次，`-b 600`、6 轮；批次 `2026-12-25T22:39:04+08:00` 开始、`2026-12-25T23:22:19+08:00` 完成，墙钟约 2595s，`failed=0`）：

```bash
bash scripts/run_requirement_semantics_fixed_rounds.sh
```

  - 全部 15 次退出码 0、完成 6 轮、每次 56 tests；日志均含 `fixed round limit enabled: 6`，两个 aware arm 含 `requirement semantics active from ...`，baseline 不含；无 `stopping at round ... due to time budget` warning。
  - `statistics.csv` time 合计 2556.30s；合计 840 tests、7 invalid、0 candidate bug rows；重审后 0 unexpected NumPy 调用；目标 API 调用合计 4322。
  - 每 arm 均值 ± 样本标准差：
    - `baseline`（5 runs）：time `163.58 ± 10.83` [146.30–174.37]s；tests `56.00 ± 0.00`；invalid `0.40 ± 0.55`（合计 2）；覆盖 `15.80 ± 0.45`；目标调用 `362.60 ± 57.49`（合计 1813）；候选 0；time 合计 817.91s。
    - `reference_aware`（5 runs）：time `169.91 ± 11.82` [150.07–180.14]s；tests `56.00 ± 0.00`；invalid `0.40 ± 0.55`（合计 2）；覆盖 `15.00 ± 1.73`；目标调用 `243.60 ± 52.82`（合计 1218）；候选 0；time 合计 849.56s。
    - `consensus_aware`（5 runs）：time `177.77 ± 34.83` [144.08–235.50]s；tests `56.00 ± 0.00`；invalid `0.60 ± 0.55`（合计 3）；覆盖 `15.00 ± 1.22`；目标调用 `258.20 ± 42.55`（合计 1291）；候选 0；time 合计 888.83s。
  - 逐运行 coverage/missing：baseline 仅 seed28 缺 `np.linalg.inv`（15/16）；reference seed26 缺 `np.convolve,np.all,np.trace,np.linalg.inv`（12/16）、seed27 缺 `np.linalg.inv`（15/16）；consensus seed26 缺 `np.convolve`、seed27 缺 `np.all`、seed28 缺 `np.reshape,np.max,np.linalg.inv`；其余运行均 16/16。
  - 7 个 invalid tests（baseline 2、reference 2、consensus 3）均为 A/B 两侧同错：`a_error=b_error=<TRIGGER_ERROR>Singular matrix</TRIGGER_ERROR>`、`a_result=b_result=0`，不是跨版本差异或候选 bug。
- 审计 allowlist 修正与重审：首次审计发现 15 份结果中 8 次运行出现 `unexpected_np_calls={"np.empty": ...}`（合计 30 次：baseline 7、reference 5、consensus 18）。只读检查确认来源为官方 `Empty` 创建类（`create_array.py:368`、`base.py:1065-1067`）为支持 `out` 的 handler 生成缓冲区，属于 `ALLOWED_NP_CALLS` 漏列；已将 `"np.empty"` 加入 `scripts/llm_pilot_to_fuzzer.py`，只重跑 15 份审计与聚合（未重跑 fuzzer），输出 `results/requirement_semantics/fixed_rounds/reaudit.log`（含 `REAUDIT SUMMARY DONE`），`unexpected_np_calls` 全部为 `{}`。
- 重审与聚合命令：

```bash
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
```

- 需求审计聚合（5 seeds，`present/observations`）：baseline `sum.dim 73/86`、`mean.dim 73/104`、`sort.dim 104/104`、`conv.shape 30/49`、`zeros.class 154/154`、`ones.class 185/185`、`all.dim 77/113`、`diff.k 93/140`、`diff.dim 92/140`、`max.dim 67/126`、`eye.class 159/159`；reference_aware `80/81`、`84/89`、`64/64`、`30/30`、`97/97`、`165/165`、`42/42`、`88/88`、`88/88`、`98/104`、`122/122`；consensus_aware `68/73`、`108/109`、`52/52`、`19/19`、`157/157`、`118/118`、`50/50`、无 `diff.k`、`91/91`、`63/64`、`98/98`、`diag.k 107/107`。所有已观测 mapped requirement 的 `violations=0`，但该口径为 AST 语法/取值类型合规（`dynamic` 接受整数/负整数/`None`），不等于非负轴语义；baseline 值仍见 `sort.dim` 的 `None:14`/`-1:17`、`diff.dim` 的 `-1:47`、`diff.k` 的 `0:36` 等，aware arm 值分布已收紧（详见 `summary.md`）。
- 产物：`results/requirement_semantics/fixed_rounds_pilot/`（pilot 输出与 `batch.log`）、`results/requirement_semantics/fixed_rounds/`（15 runs、日志、15 份重审 JSON/日志、`summary.json`、`summary.md`、`batch.log`、`reaudit.log`、`summarize.log`），均 gitignored。
- 更新文档：`notes/requirement-semantics-experiment.md`（新增第五节、旧产物索引改为第六节）、`notes/command-log.md`、`report/report.md`、`README.md`。
- 边界与状态：固定轮次在本轮消除墙钟截断且无 early-stop，但同种子各 arm 的 RNG 消耗路径不同，不是严格 CRN；5 seeds 下 aware arm 覆盖/目标调用仍低于 baseline（15.00 vs 15.80；243.60/258.20 vs 362.60），不足以推断需求语义提升或降低检出，**不产生 bug 结论**。本轮 15 次不计入前序 37 次有效主实验统计（23792.05s / 9483 tests / 69 候选）；0 次 LLM API 调用、0 token 成本；**新确认 bug 数仍为 0**。未 commit/push，等待用户指示。

## 2026-12-26 追加 5 个种子，合并为 10 种子固定轮次对照（脱网，无 LLM API 调用）

- 批准与范围：用户于 2026-12-26 回复“按方案执行”，同意在不改动已有 15 次运行的前提下追加种子 `20261230`、`20261231`、`20270101`、`20270102`、`20270103`（3 arm ×5 新种子 = 15 次），保持 6 轮、`-b 600 -i 5 -m 8`、`--network none`、`PYTHONHASHSEED=0`、`ARRAYDIFF_COMPARE_FIX=1`，随后把全部 30 份审计聚合为 10 种子汇总并更新文档。
- 备份旧汇总：

```bash
cp results/requirement_semantics/fixed_rounds/summary.json results/requirement_semantics/fixed_rounds/summary_5seeds.json
cp results/requirement_semantics/fixed_rounds/summary.md results/requirement_semantics/fixed_rounds/summary_5seeds.md
```

- 追加批次首次启动（2026-12-26T10:03:15+08:00–10:03:24+08:00）因 Docker Desktop 未运行而失败：`failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine`，15 次均在 0–1 秒内退出，未产生结果；`batch.log` 保留失败记录。
- 启动 Docker Desktop 后确认 `docker info` 引擎版本 29.10.2，重跑追加批次（2026-12-26T10:04:04+08:00–10:41:24+08:00，墙钟约 2240 秒）：

```bash
ARRAYDIFF_FIXED_SEEDS="20261230 20261231 20270101 20270102 20270103" \
  bash scripts/run_requirement_semantics_fixed_rounds.sh
```

  - 追加 15 次均退出码 0、完成 6 轮/56 tests，`failed=0`；日志含 `fixed round limit enabled: 6`，无 `stopping at round ... due to time budget` warning；两个 aware arm 含 `requirement semantics active from ...`，baseline 不含。
  - 新种子 run ID（三 arm 相同）：`20261230` `ga_QEENhbUw`、`20261231` `ga_Vj6Z06P4`、`20270101` `ga_YUVhySWp`、`20270102` `ga_g370DWk3`、`20270103` `ga_Rp2iDr25`。
  - 追加批次 `statistics.csv` time 合计 2206.66 秒；脚本内审计 15 份并聚合全部 30 份审计，`SUMMARY DONE`，30 份审计 `round=6`、`tests=56`、`unexpected_np_calls={}`、候选 0。
- 合并 10 种子汇总（`summary.json` / `summary.md`，30 次运行）：
  - `baseline`（10 runs）：time `168.48 ± 48.60` [124.55–287.20]s；轮次 `6.00 ± 0.00`；tests `56.00 ± 0.00`；invalid `0.30 ± 0.48`（合计 3）；覆盖 `15.70 ± 0.48`；目标调用 `321.30 ± 59.69`（合计 3213）；候选 0；time 合计 1684.76s。
  - `reference_aware`（10 runs）：time `148.44 ± 25.68` [116.81–180.14]s；轮次 `6.00 ± 0.00`；tests `56.00 ± 0.00`；invalid `0.50 ± 0.71`（合计 5）；覆盖 `15.20 ± 1.32`；目标调用 `256.00 ± 42.00`（合计 2560）；候选 0；time 合计 1484.36s。
  - `consensus_aware`（10 runs）：time `159.38 ± 48.16` [109.62–240.93]s；轮次 `6.00 ± 0.00`；tests `56.00 ± 0.00`；invalid `0.40 ± 0.52`（合计 4）；覆盖 `15.40 ± 0.97`；目标调用 `278.10 ± 39.28`（合计 2781）；候选 0；time 合计 1593.84s。
  - 总计：30 次 1680 tests、12 invalid（全部两侧同错 `Singular matrix`：baseline 3、reference 5、consensus 4）、0 候选、0 意外 NumPy 调用；`statistics.csv` time 合计 4762.96s，目标 API 调用合计 8554。
- 10 种子需求审计 `present/observations`：baseline `sum.dim 163/220`、`mean.dim 131/216`、`sort.dim 173/173`、`conv.shape 71/97`、`zeros.class 316/316`、`ones.class 283/283`、`all.dim 97/157`、`diff.k 168/255`、`diff.dim 173/255`、`max.dim 163/246`、`eye.class 237/237`；reference_aware `169/175`、`172/178`、`160/160`、`104/104`、`241/241`、`317/317`、`101/102`、`155/155`、`155/155`、`186/198`、`211/211`；consensus_aware `165/174`、`211/216`、`157/157`、`73/73`、`315/315`、`304/304`、`102/119`、无 `diff.k`、`181/181`、`127/128`、`184/184`、`diag.k 217/217`。所有已观测 mapped requirement 的 `violations=0`，但该口径仍是 AST 语法/取值类型合规（`dynamic` 接受整数/负整数/`None`），不等于满足 Octave 非负轴语义；baseline 仍出现 `sort.dim` 的 `None:32`/`-1:24`、`diff.dim` 的 `-1:87`、`diff.k` 的 `0:60` 等，aware arm 值分布收紧。
- 新增 15 次明细（time/tests/invalid/覆盖/目标调用）：baseline `20261230` 202.05/56/0/16/301、`20261231` 124.55/56/1/16/292、`20270101` 287.20/56/0/15/249、`20270102` 126.94/56/0/15/268、`20270103` 126.11/56/0/16/290；reference_aware `20261230` 123.81/56/0/15/257、`20261231` 150.87/56/1/16/253、`20270101` 118.08/56/2/16/300、`20270102` 125.23/56/0/16/296、`20270103` 116.81/56/0/14/236；consensus_aware `20261230` 126.45/56/0/16/285、`20261231` 240.93/56/1/16/277、`20270101` 109.62/56/0/16/312、`20270102` 115.03/56/0/16/337、`20270103` 112.98/56/0/15/279。
- 产物：`results/requirement_semantics/fixed_rounds/` 下 30 次 runs 与日志、30 份 audits JSON/日志、`summary.json`、`summary.md`、`summarize.log`、`summary_5seeds.json`、`summary_5seeds.md`、`batch.log`，均 gitignored。
- 更新文档：`notes/requirement-semantics-experiment.md`、`report/report.md`（摘要、4.9、5.8.3、8、9、10.1、10.2.13、10.3、附录 B、写作待办）、`README.md`、`notes/handoff.md`。
- 边界与状态：固定轮次使 30 次的轮次/测试数对齐，但同种子各 arm 的 RNG 消耗路径不同，仍非严格 CRN；10 种子下 aware arm 覆盖（15.20/15.40）与目标调用（256.00/278.10）仍低于 baseline（15.70/321.30），不足以推断需求语义提升或降低检出，**不产生 bug 结论**。本轮 30 次不计入前序 37 次有效主实验统计（23792.05s / 9483 tests / 69 候选）；0 次 LLM API 调用、0 token 成本；**新确认 bug 数仍为 0**。文档改动随后提交并推送为 `39e5a2f`；报告终稿检查后的文档修订见下一节。

## 2026-12-26 报告终稿通读检查与文档一致性修订（只读检查后修改文档，未改动实验数据）

- 检查范围：`report/report.md` 全文、相对链接/行内路径、附录 B 路径与固定轮次 30 次运行产物；重算表 13e/13f 的原始 `statistics.csv` 与审计 JSON，并核对 invalid examples、`unexpected_np_calls`、`candidate_bug_rows`。
- 只读检查命令（示例）：

```bash
git status --short && git log -1 --oneline
/d/Python312/python.exe - <<'PY'
# 解析 report.md 相对链接/行内路径并核对文件存在；重算固定轮次 CSV/JSON 汇总
PY
```

- 检查结果：84 个相对链接、103 个去重行内路径（通配符模板除外）无缺失；30 次运行日志/`statistics.csv`/审计 JSON 均存在；表 13f 30 行与原始 CSV/审计一致；12 个 invalid 均为双侧 `Singular matrix`；30 份审计 `unexpected_np_calls=0`、候选 0；表 13e 均值/标准差与原始数据一致。
- 修订文档：`report/report.md`（顶部日期、表 13e/13g 标题、Section 9 日期与 65 条分解、10.2.13 首批注释、附录 A 65 条分解）、`README.md`（×10 种子快速复现补充追加批次命令）、`notes/requirement-semantics-experiment.md`（5.2 命令按实际时间线重排重审与追加顺序）、`notes/handoff.md`（更新提交状态与下一步）。
- 校验：`git diff --check` 通过；`git status --short` 仅显示上述 5 个文档文件修改；本轮未重跑 fuzzer、未修改实验数据。修订随后提交并推送为 `bb43e5a`（`git push ssh://git@ssh.github.com:443/wangVitaminC/arraydiff-l3.git main`，`39e5a2f..bb43e5a main -> main`）。

## 2026-12-26 交付前干净环境复现复检（全新容器/输出目录，--network none）

- 目的：在交付收尾阶段复检核心流程不依赖既有输出目录或网络；使用全新 Docker 容器与全新输出目录 `results/clean_env_check_20261226/`，不覆盖既有主实验或 2026-12-24 检查结果。
- 开始前只读检查：`git status --short` 为空（工作区干净，最新提交 `bb43e5a`）；Docker 可用（ServerVersion 29.10.2）；`results/clean_env_check_20261226` 不存在。
- 复检命令（依次执行；官方示例和 FFT b10 均加 `--network none`）：

```bash
mkdir -p results/clean_env_check_20261226/example_b10
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-clean-20261226-example-b10 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/clean_env_check_20261226/example_b10',target=/target,type=bind \
  arraydiff-numpy-222-1264 -b 10 -i 5 -m 10 -r /target \
  > results/clean_env_check_20261226/example_b10_run.log 2>&1

mkdir -p results/clean_env_check_20261226/fft_b10
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-clean-20261226-fft-b10 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook',target=/hook,type=bind,readonly \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/clean_env_check_20261226/fft_b10',target=/target,type=bind \
  arraydiff-numpy-222-1264 -b 10 -i 5 -m 10 -r /target \
  > results/clean_env_check_20261226/fft_b10_run.log 2>&1

ARRAYDIFF_FIXED_OUT_DIR=results/clean_env_check_20261226/fixed_rounds_pilot \
ARRAYDIFF_FIXED_MASTER_LOG=results/clean_env_check_20261226/fixed_rounds_pilot/batch.log \
ARRAYDIFF_FIXED_SEEDS=20261225 ARRAYDIFF_FIXED_ARMS=baseline \
ARRAYDIFF_FIXED_MAX_ROUNDS=3 ARRAYDIFF_FIXED_BUDGET=300 \
ARRAYDIFF_FIXED_AUDIT=0 bash scripts/run_requirement_semantics_fixed_rounds.sh

/d/Python312/python.exe scripts/llm_pilot_to_fuzzer.py audit \
  --run-dir results/clean_env_check_20261226/fixed_rounds_pilot/runs/baseline_20261225 \
  --spec results/llm_pilot_to_fuzzer/specs/spec_reference.json \
  --output results/clean_env_check_20261226/fixed_rounds_pilot/audit_baseline_20261225.json \
  > results/clean_env_check_20261226/fixed_rounds_pilot/audit_baseline_20261225.log 2>&1
```

- 结果：
  - 官方示例：退出码 0，运行目录 `results/clean_env_check_20261226/example_b10/ga_NvE3Vrck`；`statistics.csv` 为 `round=1, time=151.57, max_pop=10, budget=10, test_count=21, invalid_test_count=0`；21 个测试、42 个 `result.txt` 全部为 `1`；无 error/traceback，无 `reports/bugs/`。
  - FFT b10：退出码 0，运行目录 `results/clean_env_check_20261226/fft_b10/ga_cj26H1K0`；日志含 `[arraydiff-hook] FFT extension enabled (16 handlers)` 与 `API subset active: ['Fft']`；`statistics.csv` 为 `round=1, time=147.5, max_pop=10, budget=10, test_count=21, invalid_test_count=0`；21 个测试、42 个 `result.txt` 全部为 `1`；无 error/traceback；生成 8 个 FFT API（`fftfreq, fftn, fftshift, ifft, irfft, rfft, rfftfreq, rfftn`），未生成 `reports/bugs/`（0 候选）。
  - 固定轮次 3 轮 pilot（`baseline`，seed `20261225`，`-b 300 -i 5 -m 8`，`--network none`）：退出码 0，运行目录 `results/clean_env_check_20261226/fixed_rounds_pilot/runs/baseline_20261225/ga_259Ricc5`；日志含 `random seed set: 20261225`、`LLM spec loaded`、`fixed round limit enabled: 3`、比较器修复和精确 handler 过滤提示，无 early-stop warning；`statistics.csv` 为 `round=3, time=177.76, max_pop=8, budget=300, test_count=32, invalid_test_count=0`；32 个测试、64 个 `result.txt` 全部为 `1`；无 error/traceback，无 `reports/bugs/`；审计退出码 0，`unexpected_np_calls` 为空、`candidate_bug_rows=0`。
- 说明：本轮三次 `time` 均高于 2026-12-24 检查（机器负载/冷启动等条件未控制，差异待确认），仅作为流程可完成性证据，不用于性能比较。复检产物位于被 `.gitignore` 忽略的 `results/clean_env_check_20261226/`，未改动既有结果；0 次 LLM API 调用、0 token 成本；未新增候选，环境差异记录仍为 65 条，新确认 bug 数仍为 0。
- 更新文档：`README.md`、`report/report.md`（4.4、10.2.6、10.3、附录 B）、`notes/handoff.md`、本文件。

## 2026-12-26 复查上游 #33824 / #33826 / #33827

- 只读检查：`git status --short` 为空（工作区干净，最新提交 `54c86a6`）；`gh` 不可用、直连 GitHub API 超时，改用备用地址 `140.82.112.5`。
- API 抓取命令（`curl --resolve`，JSON 快照保存到 `results/upstream_issue_33824_20261226/`，该目录被 `.gitignore` 忽略）：

```bash
curl --resolve api.github.com:443:140.82.112.5 -sS --max-time 30 \
  -H 'Accept: application/vnd.github+json' \
  https://api.github.com/repos/numpy/numpy/issues/33824
curl --resolve api.github.com:443:140.82.112.5 -sS --max-time 30 \
  -H 'Accept: application/vnd.github+json' \
  'https://api.github.com/repos/numpy/numpy/issues/33824/comments?per_page=100'
curl --resolve api.github.com:443:140.82.112.5 -sS --max-time 30 \
  -H 'Accept: application/vnd.github.mockingbird-preview+json' \
  'https://api.github.com/repos/numpy/numpy/issues/33824/timeline?per_page=100'
for n in 33826 33827; do
  curl --resolve api.github.com:443:140.82.112.5 -sS --max-time 30 \
    -H 'Accept: application/vnd.github+json' \
    "https://api.github.com/repos/numpy/numpy/pulls/$n"
  curl --resolve api.github.com:443:140.82.112.5 -sS --max-time 30 \
    -H 'Accept: application/vnd.github+json' \
    "https://api.github.com/repos/numpy/numpy/issues/$n/comments?per_page=100"
done
```

- #33824：`state=open`、labels/assignees/milestone 为空、`comments=2`、创建 `2026-12-24T09:02:04Z`、`updated_at=2026-12-25T11:29:01Z`；时间线无关闭、重开或标签事件。评论为：
  - 维护者 `ngoldbaum`（`2026-12-24T14:21:52Z`）：“The issue text appears to be AI-generated and there is no analysis about real-world impact.”
  - 第三方用户 `yassinox-uz`（`2026-12-25T11:27:50Z`）：“Indeed, well spotted.”（同意维护者上述批评，非维护者确认）
- 关联 PR：时间线出现两个第三方 PR，均已关闭未合并：
  - #33826（`ege-arhan`，`BUG: Validate full output shape in numpy.fft`）：`2026-12-24T11:56:00Z` 创建、`11:59:35Z` 关闭；`jorenham` 评论未人工审核并引用 NumPy AI policy。
  - #33827（`FaazAbidi`，`BUG: fft: check the full shape of the out argument`）：`2026-12-24T12:03:26Z` 创建、`14:20:23Z` 关闭；`ngoldbaum` 评论 “Please don’t open PRs for issues that have not yet had a maintainer comment on them”。
- 结论：上游仍未确认也未明确否认 bug，无技术 review 结论或修复合并；本条保持“已提交 / 待确认（疑似真实 bug）”，不宣称已确认新 bug、不主动发布 AI 生成回复或 PR。
- 更新文档：`triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`、`notes/issue-draft-fft-out-wrong-shape-broadcast.md`、`notes/fft-experiment-summary.md`、`report/report.md`、`README.md`、`notes/handoff.md`、本文件。本轮未重跑实验、未修改实验数据、0 次 LLM API 调用。

## 2026-12-26 改进清单离线收敛（文档/只读检查，无 LLM API 调用）

- 范围：按用户“按顺序执行”完成四项离线改进：(1) #33824 上游跟进与回复草稿；(2) LLM 试点逐模型错误分类、合法记录敏感度与零候选下限效应；(3) 65 条 `np.inf` 候选归因统一与后续过滤策略；(4) README/报告一页速览、架构图与漏斗图。后续动作只做只读可行性与成本估算。
- 只读数据检查与统计（全部从已有 `results/llm_pilot_20261225/runs.jsonl`、`results/llm_pilot_ref/api_matcher.py` 与参考数据读取，未发网络/API 请求）：
  ```bash
  /d/Python312/python.exe - <<'PY'
  import json
  from pathlib import Path
  rows = [json.loads(x) for x in Path('results/llm_pilot_20261225/runs.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
  # 复核 8 条截断记录、逐 provider token/延迟、可选参数计数与截断 prompt 合计
  PY
  ```
  结果：8 条截断均为 `finish_reason=length`/`completion_tokens=4096`/空 content，截断 prompt 合计 29,287 tokens，原始延迟合计约 868 秒；逐模型错误分类与有效记录 P/R/F1 已写入报告表 13a 及 5.8 节；`0/30` 运行与 `0/1680` 测试的精确二项 95% 单侧上界分别为 9.50% 与 0.178%（双侧约 11.57% / 0.219%）；1680 tests 约为前序 9483 tests 的 17.7%。
- 官方 `api_matcher.py` 只读检查（源码 994 行、8 处 `OpenAI()`；未设置 `max_tokens`/timeout；使用 `OpenAI()` 默认环境配置；`run_octave_code` 调用 `octave-cli run.m` 并依赖 `npy-matlab`；16 个映射 API 在 `optional_parameter_requirement.yaml` 中共 12 条需求）。环境检查：
  ```bash
  command -v octave-cli || echo HOST_NO_OCTAVE_CLI
  command -v octave || echo HOST_NO_OCTAVE
  /d/Python312/python.exe -c "import openai, yaml; print(openai.__version__)"
  MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash arraydiff-numpy-222-1264:latest -lc \
    'command -v octave-cli || echo NO_OCTAVE_CLI; command -v python || echo NO_PYTHON; ls -d /run/artifact/npy-matlab*'
  ```
  结果：本机与官方镜像均无 `octave-cli`/`octave`；镜像内存在 `/run/artifact/npy-matlab-master` 与 `/run/library_data`；本机 `openai 2.38.0`、`yaml` 可用。结论：官方多阶段流程在补齐 Octave 前不可端到端运行，未修脚本/未发起调用。
- 写入文档：
  - 新增 `notes/llm-followup-feasibility-and-cost.md`：8 条截断补跑（`max_tokens=8192` 上界 94,823 tokens，按 10/30/50 元/百万估算约 0.95/2.84/4.74 元；16,384 约 1.60/4.81/8.02 元）与官方流程调用量级（单模型约 80–95 次、5 模型约 400–800 次含重试，无硬 token 上界，需先补 Octave 并做单 API 标定）。
  - `notes/issue-draft-fft-out-wrong-shape-broadcast.md`：追加未发布中文边界说明与英文回复草稿；`triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md` 记录未发布状态。
  - `report/report.md`：新增表 13a、5.8 逐模型错误分类/合法记录敏感度/下限效应、6.1/6.3/7.2/8.2/8.3 的 `np.inf` 统一归因与过滤策略、0.1 一页速览/架构图/漏斗图，并修正 37 次统计与 65 条 triage 记录的 63+2 分解；5.8/8.3 加入成本估算与 Octave 阻塞说明。
  - `README.md`：新增一页速览与 Mermaid 图、边界/漏斗口径修正、LLM 后续估算链接与 triage 状态同步。
  - `triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`、`notes/fft-experiment-summary.md`、`notes/requirement-semantics-experiment.md`：统一“未完全归因的环境差异（疑似 #25536，未源码级逐调用验证）”、过滤/标记策略与下限效应。
- 边界：本轮未重跑 fuzzer、未修改实验数据、未调用 LLM API、未发布上游评论/PR、未提交 git；新确认 bug 数仍为 0。

## 2026-12-26 补跑 8 条截断 LLM 请求（`max_tokens=8192`；用户批准 8 次调用）

- 范围与约束：用户明确批准“补跑 8 条截断请求，先跑 max_tokens=8192”。仅补跑原冻结试点 `results/llm_pilot_20261225/` 中 8 条 `finish_reason=length` 截断对：`deepseek:diag`、`zhipu:diag`、`zhipu:zeros`、`ark:zeros`、`moonshot:eye`、`moonshot:max`、`moonshot:mean`、`moonshot:ones`；写入独立目录 `results/llm_pilot_rerun_8_8192_20261226/`，未改写原冻结目录。API key 仅从用户级环境变量读取，未写入任何记录/日志/文档。
- 代码改动：`scripts/llm_pilot_migrate.py` 增加可选 `--pairs provider:api` 精确选择（默认全矩阵行为不变），`dry_run`/`run` 在 pair 模式下只处理选中的对并核对所选 provider 的密钥；修正 `--summarize-only` 只汇总 raw 中实际出现的 provider（避免把未参与的 provider 写成 0 条）。编译检查：
  ```bash
  /d/Python312/python.exe -m py_compile scripts/llm_pilot_migrate.py
  ```
  结果：退出码 0。
- dry-run（核对仅 8 对、提示词/目录哈希与原冻结协议一致，并生成 `protocol.json`；仅 `max_tokens` 4096→8192，操作 `timeout` 240→600 s）：
  ```bash
  /d/Python312/python.exe scripts/llm_pilot_migrate.py \
    --output-dir results/llm_pilot_rerun_8_8192_20261226 \
    --dry-run --max-tokens 8192 --timeout 600 --workers 1 \
    --pairs deepseek:diag zhipu:diag zhipu:zeros ark:zeros moonshot:eye moonshot:max moonshot:mean moonshot:ones
  ```
  结果：`selected_pairs=8`、`calls=8`、`calls_per_provider={deepseek:1, zhipu:2, ark:1, moonshot:4}`；`max_total_input_tokens_upper_est=44248`、`max_total_output_tokens=65536`；`catalog_sha256=600c24ecd25877642e2d2de457188b0ff8d74be2c2d6f957c10f525227826dd0`、`system_prompt_sha256=8336ee9f0340034317b0d27e2784c6e50234136738344b84129f96c07125086f` 与原始一致；6 个不同 API 的 `prompt_sha256`/`prompt_chars` 与原协议一致。原 `timeout=240` 可能中断原耗时 214.7 s 的 `deepseek:diag`，故本次操作统一用 600 s；8 条 prompt 合计 29,287 tokens。
- 实际调用命令（单并发、按日志分批串行执行；每条均对应同目录日志）：
  ```bash
  /d/Python312/python.exe scripts/llm_pilot_migrate.py \
    --output-dir results/llm_pilot_rerun_8_8192_20261226 \
    --max-tokens 8192 --timeout 600 --workers 1 \
    --pairs zhipu:diag zhipu:zeros ark:zeros \
    > results/llm_pilot_rerun_8_8192_20261226/run_zhipu_ark.log 2>&1

  /d/Python312/python.exe scripts/llm_pilot_migrate.py \
    --output-dir results/llm_pilot_rerun_8_8192_20261226 \
    --max-tokens 8192 --timeout 600 --workers 1 \
    --pairs deepseek:diag \
    > results/llm_pilot_rerun_8_8192_20261226/run_deepseek.log 2>&1

  /d/Python312/python.exe scripts/llm_pilot_migrate.py \
    --output-dir results/llm_pilot_rerun_8_8192_20261226 \
    --max-tokens 8192 --timeout 600 --workers 1 \
    --pairs moonshot:eye \
    > results/llm_pilot_rerun_8_8192_20261226/run_moonshot_eye.log 2>&1

  /d/Python312/python.exe scripts/llm_pilot_migrate.py \
    --output-dir results/llm_pilot_rerun_8_8192_20261226 \
    --max-tokens 8192 --timeout 600 --workers 1 \
    --pairs moonshot:max \
    > results/llm_pilot_rerun_8_8192_20261226/run_moonshot_max.log 2>&1

  /d/Python312/python.exe scripts/llm_pilot_migrate.py \
    --output-dir results/llm_pilot_rerun_8_8192_20261226 \
    --max-tokens 8192 --timeout 600 --workers 1 \
    --pairs moonshot:mean \
    > results/llm_pilot_rerun_8_8192_20261226/run_moonshot_mean.log 2>&1

  /d/Python312/python.exe scripts/llm_pilot_migrate.py \
    --output-dir results/llm_pilot_rerun_8_8192_20261226 \
    --max-tokens 8192 --timeout 600 --workers 1 \
    --pairs moonshot:ones \
    > results/llm_pilot_rerun_8_8192_20261226/run_moonshot_ones.log 2>&1
  ```
  结果（日志逐条 `http_ok=True schema=True mapping=True`，全部 `finish_reason=stop`、attempts=1、0 网络重试）：
  - `deepseek/diag`：9.850 s；3,639 / 2,012 / 1,870 / 5,651；TP/FP/FN 0/1/0。
  - `zhipu/diag`：49.347 s；3,569 / 3,299 / 3,115 / 6,868；0/3/0。
  - `zhipu/zeros`：82.471 s；3,485 / 5,307 / 5,193 / 8,792；1/0/0（F1 1.0）。
  - `ark/zeros`：58.212 s；3,847 / 3,728 / 3,657 / 7,575；1/0/0（F1 1.0）。
  - `moonshot/eye`：38.536 s；3,627 / 2,103 / 1,975 / 5,730；1/0/0（F1 1.0）。
  - `moonshot/max`：19.446 s；3,695 / 1,123 / 1,009 / 4,818；1/0/0（F1 1.0）。
  - `moonshot/mean`：17.554 s；3,838 / 997 / 776 / 4,835；4/0/1（F1 0.8889）。
  - `moonshot/ones`：81.549 s；3,587 / 3,172 / 3,009 / 6,759；1/1/0（F1 0.6667）。
  - 汇总：8/8 HTTP 200 / stop / schema 合法 / 映射正确；总 51,028 tokens（prompt 29,287 / completion 21,741 / reasoning 20,604），延迟合计 356.965 s（均值 44.621 s、最大 82.471 s）；按 10/30/50 元每百万混合单价约 0.51/1.53/2.55 元。
- 汇总命令（不调用 API；修正 provider 列表后重建）：
  ```bash
  /d/Python312/python.exe scripts/llm_pilot_migrate.py \
    --output-dir results/llm_pilot_rerun_8_8192_20261226 --summarize-only \
    > results/llm_pilot_rerun_8_8192_20261226/summarize.log 2>&1
  ```
  结果：`SUMMARIZE_EXIT=0`，`summary.json` 的 `providers` 仅含实际 4 家（`deepseek`、`zhipu`、`ark`、`moonshot`）、`total_records=8`，8/8 schema 合法，51,028 tokens。
- 事后敏感度（只读汇总，不替换冻结主口径）：以本次 8 条新采样替换原 80 对中截断记录后，schema/映射 72/80→80/80，微平均需求 P/R/F1 0.8354/0.7765/0.8049→0.8065/0.8824/0.8427（TP/FP/FN 66/13/19→75/18/10）；逐模型 F1：deepseek 0.8824→0.8571、dashscope 0.8571 不变、zhipu 0.8824→0.8421、ark 0.8387→0.8750、moonshot 0.5333→0.7895。新采样 8 条为 TP 9/FP 5/FN 1，5 FP 与 1 FN 仍属参考标签边界族。
- 关键限制：`temperature=1.0` 下这是 8 次新随机采样，不是对原截断响应的续写；原 4096 记录均恰好写满 4096 completion/reasoning tokens，而本次 7/8 新采样 completion <4096（997–3,728），仅 `zhipu/zeros` 为 5,307。故只能报告“提高预算后新采样 8/8 完成且合法”，不能推断原截断轨迹只需略增预算，也不能把 8/8 合法当作重复采样下稳定截断率；不替换表 13 主口径、不改变 37 次 fuzzer 统计与“新确认 bug 数为 0”。
- 更新文档：`scripts/llm_pilot_migrate.py`、`notes/llm-pilot-protocol.md`、`notes/llm-followup-feasibility-and-cost.md`、`report/report.md`（5.8.4、8.2、8.3、10.2.10、10.3、0.1 等）、`README.md`、`notes/handoff.md`、本文件。未执行动作 B（官方 `api_matcher.py`），未提交 git。

## 2026-12-26 复核 #33824 并同步交接文档

- 只读复核命令：
  ```bash
  curl -sS --max-time 20 --resolve api.github.com:443:140.82.112.5 \
    -H 'Accept: application/vnd.github+json' \
    https://api.github.com/repos/numpy/numpy/issues/33824
  curl -sS --max-time 20 --resolve api.github.com:443:140.82.112.5 \
    -H 'Accept: application/vnd.github+json' \
    'https://api.github.com/repos/numpy/numpy/issues/33824/comments?per_page=100'
  ```
- 结果：`state=open`、`comments=2`、`labels=[]`、`updated_at=2026-12-25T11:29:01Z`；评论仍为 `ngoldbaum` 2026-12-24 质疑 AI 文本/缺影响分析，以及第三方 `yassinox-uz` 2026-12-25 同意维护者上述批评，无新评论、无维护者确认。
- 更新 `notes/handoff.md`：记录回复草稿已修订（`551e753`）并推送但未发布，修正“当前改动尚未提交 git”的过期表述；下一步是否发布回复仍待用户明确确认。
- 本次未发布 GitHub 公开评论、未调用 LLM API、未改代码、未提交/推送文档改动。
- 2026-12-26 用户决定暂不发布 #33824 回复；同步更新草稿状态、`triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md` 与 `notes/handoff.md`，保留本地草稿，仍未发布公开评论。

## 2026-12-26 官方 `api_matcher.py` 单 API 前置标定（离线 dry-run，无外部 LLM 调用）

- 范围：按用户“先做单 API 前置标定”检查官方脚本依赖、补齐 Octave 运行环境，并用本地离线 stub 跑通 `sin` 三阶段（映射、NumPy/Octave 等价代码执行与 `npy-matlab` 比较、可选参数提取），不发起外部 LLM API 请求、不修改官方 artifact/原镜像。`git status` 开始时仅工作区干净；新增文件位于 `scripts/`，输出写在 gitignored 的 `results/official_matcher_calib_20261226/`。
- 环境评估（一次性容器内 apt 干跑；默认 `deb.debian.org` 的 `apt-get update` 超时后改用清华镜像）：
  ```bash
  MSYS_NO_PATHCONV=1 docker run --rm --entrypoint sh arraydiff-numpy-222-1264:latest -c '
    cat > /etc/apt/sources.list <<"EOF"
  deb https://mirrors.tuna.tsinghua.edu.cn/debian/ bookworm main contrib non-free non-free-firmware
  deb https://mirrors.tuna.tsinghua.edu.cn/debian/ bookworm-updates main contrib non-free non-free-firmware
  deb https://mirrors.tuna.tsinghua.edu.cn/debian-security/ bookworm-security main contrib non-free non-free-firmware
  EOF
    rm -f /etc/apt/sources.list.d/debian.sources
    apt-get update -qq
    apt-get --print-uris --yes --no-install-recommends install octave 2>/dev/null | awk "/^\x27/ {s+=\$3} END {print s/1048576 \" MiB\"}"
  '
  ```
  结果：Octave 安装下载量约 `139.603 MiB`；`apt-get -s` 为 223 个包（9 升级、214 新装）。
- 新增 `scripts/octave_calib.Dockerfile` 并构建本地校准镜像（基于原镜像，不改原镜像）：
  ```bash
  docker build -f scripts/octave_calib.Dockerfile -t arraydiff-octave-calib:20261226 .
  docker run --rm --entrypoint sh arraydiff-octave-calib:20261226 -c \
    'command -v octave-cli; octave-cli --version | head -1; python -c "import sys,numpy,openai,yaml; print(sys.version.split()[0], numpy.__version__, openai.__version__, yaml.__version__)"'
  ```
  结果：构建成功；镜像 `arraydiff-octave-calib:20261226`（`4.89GB`）；容器内 `/usr/bin/octave-cli`、`GNU Octave, version 7.3.0`、Python 3.12.8、NumPy 2.2.6、openai 1.84.0、PyYAML 6.0.2。注意这是 Debian Octave 7.3.0，不是官方 `llm.Dockerfile` 源码编译的 Octave 10.1.0。
- 新增 `scripts/octave_matcher_stub.py`（仅本地 loopback，按 `sin` 阶段返回固定响应；记录请求中 `model/temperature/max_tokens/字符数`，不记录任何 key/Authorization）并运行未修改官方 `/run/api_matcher.py`：
  ```bash
  mkdir -p results/official_matcher_calib_20261226/run_path results/official_matcher_calib_20261226/output
  MSYS_NO_PATHCONV=1 docker run --rm --entrypoint sh \
    -v "D:/paper reproduction/arraydiff-l3/scripts:/calib_scripts:ro" \
    -v "D:/paper reproduction/arraydiff-l3/results/official_matcher_calib_20261226:/calib" \
    arraydiff-octave-calib:20261226 -c '
  set -e
  python /calib_scripts/octave_matcher_stub.py --host 127.0.0.1 --port 18080 --log /calib/stub_requests.jsonl > /calib/stub_server.log 2>&1 &
  STUB_PID=$!
  trap "kill $STUB_PID 2>/dev/null || true" EXIT
  python - <<"PY"
  import socket, time
  for _ in range(50):
      try:
          s = socket.create_connection(("127.0.0.1", 18080), 0.2); s.close(); break
      except OSError:
          time.sleep(0.1)
  else:
      raise SystemExit("stub did not start")
  PY
  cd /run
  OPENAI_API_KEY=offline-stub-key OPENAI_BASE_URL=http://127.0.0.1:18080/v1 python -u api_matcher.py \
    --run-path /calib/run_path \
    --npy-matlab-path /run/artifact/npy-matlab-master/npy-matlab \
    --output-dir /calib/output \
    --model-name stub-model \
    --temperature 1.0 \
    --octave-apis sin
  ' 2>&1 | tee results/official_matcher_calib_20261226/matcher_dryrun.log
  ```
  结果：退出码 0；日志含 `LLM selected numpy api: sin`、`The two APIs are proved to be equivalent`、`Octave API optional parameters: []`；生成 `output/sin.yaml`、仅表头的 `output/octave_api_not_handle.csv` 与 `output/octave_api_non_array.csv`；`run_path` 无残留临时目录。用 `diff` 比较 `results/official_matcher_calib_20261226/output/sin.yaml` 与 `artifact/extracted/array_diff_artifact/rq1/deepseek-chat/exp_1/sin.yaml`，结果完全一致。
- 只读核对 stub 请求（`results/official_matcher_calib_20261226/stub_requests.jsonl`）：3 条本地请求，`model=stub-model`、`temperature=1.0`、`max_tokens=None`、`stream=None`；三段 `prompt_chars` 为 13,843 / 3,417 / 994（合计 18,254），响应预览分别为 `sin`、`sin` 代码块、`[]`。0 次外部 LLM API 调用；`stub_server.log` 为空、`matcher_dryrun.log` 已保留。
- 离线估算（只读本地 YAML 与官方参考输出，不调用 API）：
  - 用官方模板/16 API YAML 复算基础 3 阶段 prompt：16×3=48 次调用共 `327,031` 字符（`sin` 复算 13,843/3,417/994 与 stub 实测完全一致）；按 3 字符/token ≤109,010 tokens，按冻结试点实际 4.24 字符/token 约 77,130 tokens。
  - 统计官方 `rq1/deepseek-chat/exp_1` 16 API 输出：20 个可选参数、17 条输出需求；当前 `optional_parameter_requirement.yaml` 对映射后 NumPy API 有 12 条需求（覆盖 11 个 API）。按官方脚本逻辑（仅非空可选参数进入需求循环）估算参考流程约 77 次/模型（48 基础 + 9 需求映射 + 9 参数证明 + 11 其余可选参数），prompt 约 `412,712` 字符（≈97,338 tokens @4.24 字符/token，≤137,571 tokens @3 字符/token）；不同模型可选参数数量不同，约 77–90 次/模型，含 20%–50% 重试约 92–135 次/模型，5 家约 460–675 次，理论上限约 1,155–1,350 次（5 家）。
- 更新文档：`scripts/octave_calib.Dockerfile`、`scripts/octave_matcher_stub.py`、`notes/llm-followup-feasibility-and-cost.md`（新增 2026-12-26 单 API 前置标定小节、细化调用量与费用区间、下一命令示例）、`report/report.md`（5.8、8.3、10.3 同步）、`README.md`（脚本表与 LLM 试点后说明）、`notes/handoff.md`、本文件。本轮未发起外部 LLM API 调用、未发布上游评论/PR、未提交 git。

## 2026-12-26 官方 `api_matcher.py` 真实单 API 标定（`deepseek-flash` × `sin`，3 次外部调用）

- 范围：用户明确批准真实单 API 标定；开始时工作区干净，最新已推送提交 `9fa1274`。预算边界为按官方 `sin` 三阶段流程最多 3 次外部 LLM 请求（映射、API 等价证明、可选参数提取），输出写入独立目录 `results/official_matcher_calib_20261226/real_sin/`（gitignored），不修改官方 artifact/镜像，不发布任何 GitHub 评论。
- 新增 `scripts/openai_usage_proxy.py`：仅监听回环的 OpenAI 兼容转发代理，将 `/v1/chat/completions` 原样转发到指定 upstream，记录请求元数据（model/temperature/max_tokens/stream/message 字符数）与响应 `usage`/`finish_reason`/延迟，不记录 Authorization 或 API key；支持 `--max-requests` 硬上限。先用本地 stub 测试：初始版本把请求计数写成实例属性导致第 2 次请求未被拦截，已改为类级计数后重测；`py_compile` 通过，测试中第 1 次返回 200、第 2 次返回 429、日志含 `usage` 且不含伪造 Authorization 值。
- 真实标定命令（`DEEPSEEK_API_KEY` 仅从主机环境变量传入容器 `OPENAI_API_KEY`，命令与日志均不落盘 key 值；容器内代理监听 `127.0.0.1:18083`，upstream 为 `https://api.deepseek.com/v1`，`--max-requests 3`）：

  ```bash
  REAL_DIR="results/official_matcher_calib_20261226/real_sin"
  mkdir -p "$REAL_DIR/run_path" "$REAL_DIR/output"
  OPENAI_API_KEY="${DEEPSEEK_API_KEY:?set DEEPSEEK_API_KEY}" \
  MSYS_NO_PATHCONV=1 docker run --rm --entrypoint sh \
    -e OPENAI_API_KEY \
    -e OPENAI_BASE_URL=http://127.0.0.1:18083/v1 \
    -v "D:/paper reproduction/arraydiff-l3/scripts:/calib_scripts:ro" \
    -v "D:/paper reproduction/arraydiff-l3/$REAL_DIR:/calib" \
    arraydiff-octave-calib:20261226 -c '
      python /calib_scripts/openai_usage_proxy.py --host 127.0.0.1 --port 18083 \
        --upstream https://api.deepseek.com/v1 --log /calib/llm_requests.jsonl --max-requests 3 &
      # 等待代理就绪后：
      cd /run
      python -u api_matcher.py \
        --run-path /calib/run_path \
        --npy-matlab-path /run/artifact/npy-matlab-master/npy-matlab \
        --output-dir /calib/output \
        --model-name deepseek-flash \
        --temperature 1.0 \
        --octave-apis sin > /calib/matcher.log 2>&1
    '
  ```
  实际执行时在容器内用 `trap` 清理代理并写出 `matcher_exit_code`，主机记录 `host_exit_code`；两者均为 `0`。
- 结果：3 次请求全部 `upstream_status=200`、`finish_reason=stop`、`max_tokens=None`、`temperature=1.0`、`blocked_by_max_requests` 均为空（第 4 次未发生）；逐次 prompt chars/tokens 为 13,843/3,193、3,417/1,040、994/254，completion tokens 20/145/67（reasoning 18/42/65），延迟 0.509/1.032/0.853 s；总计 prompt 4,487 + completion 232 = **4,719 tokens**。按 10/30/50 元每百万混合单价约 0.05/0.14/0.24 元（非平台账单）。`matcher.log` 含 `LLM selected numpy api: sin`、`The two APIs are proved to be equivalent`、`Octave API optional parameters: []`；`output/sin.yaml` 与官方 `rq1/deepseek-chat/exp_1/sin.yaml` `diff` 完全一致，`run_path` 无残留，`proxy_server.log` 为空；`llm_requests.jsonl` 不含 `authorization`/`bearer`/`api_key`/`sk-` 字符串。
- 文档更新：`notes/llm-followup-feasibility-and-cost.md`（新增真实标定结果、修订估算口径与下一步）、`report/report.md`（5.8、8.3、10.3 同步）、`README.md`（脚本表与 LLM 试点说明）、`notes/handoff.md`、本文件。5 模型 ×16 API 批量仍未执行、待用户另行批准；本轮未发布上游评论/PR，改动未提交 git。

## 2026-12-26 官方 `api_matcher.py` 单模型 16 API 批量标定（`deepseek-flash`，86 次外部调用）

- 范围：用户批准“先跑单模型”，在 `deepseek-flash` × `sin` 单 API 标定后，对同一 16 个 Octave API（`sum/mean/sort/conv/zeros/ones/diag/reshape/transpose/all/diff/trace/max/eye/inv/sin`）运行未修改官方 `/run/api_matcher.py`，`--temperature 1.0`，输出写入独立目录 `results/official_matcher_calib_20261226/real_16api/`（gitignored）。使用仅回环代理 `scripts/openai_usage_proxy.py` 转发到 `https://api.deepseek.com/v1`，设置 `--max-requests 270` 硬上限（事前估算 77–90 次/模型，含 20%–50% 重试约 92–135 次，270 为宽裕硬上限）；不修改官方 artifact/镜像，5 模型批量未执行，不发布 GitHub 评论。
- 配置与命令：`DEEPSEEK_API_KEY` 仅从主机环境变量映射为容器内 `OPENAI_API_KEY`（命令与日志不写 key 值）；运行配置记录在 `real_16api/run_config.json`（`model=deepseek-flash`、`temperature=1.0`、`max_requests=270`、`upstream=https://api.deepseek.com/v1`、`script=/run/api_matcher.py (official, unmodified)`、`image=arraydiff-octave-calib:20261226`、`octave=7.3.0`）。实际执行命令如下（容器内代理监听回环 `127.0.0.1:18084`，`trap` 清理代理并写出 `matcher_exit_code`，主机记录 `host_exit_code`，两者均为 `0`）：
  ```bash
  REAL_DIR="results/official_matcher_calib_20261226/real_16api"
  mkdir -p "$REAL_DIR/run_path" "$REAL_DIR/output"
  # 写入 run_config.json（字段见上）
  OPENAI_API_KEY="${DEEPSEEK_API_KEY:?set DEEPSEEK_API_KEY}" \
  MSYS_NO_PATHCONV=1 docker run --rm --entrypoint sh \
    -e OPENAI_API_KEY \
    -e OPENAI_BASE_URL=http://127.0.0.1:18084/v1 \
    -v "D:/paper reproduction/arraydiff-l3/scripts:/calib_scripts:ro" \
    -v "D:/paper reproduction/arraydiff-l3/$REAL_DIR:/calib" \
    arraydiff-octave-calib:20261226 -c '
  set -u
  python /calib_scripts/openai_usage_proxy.py --host 127.0.0.1 --port 18084 --upstream https://api.deepseek.com/v1 --log /calib/llm_requests.jsonl --max-requests 270 > /calib/proxy_server.log 2>&1 &
  PROXY_PID=$!
  trap "kill $PROXY_PID 2>/dev/null || true" EXIT
  # 循环等待 127.0.0.1:18084 可连接后：
  cd /run
  python -u api_matcher.py \
    --run-path /calib/run_path \
    --npy-matlab-path /run/artifact/npy-matlab-master/npy-matlab \
    --output-dir /calib/output \
    --model-name deepseek-flash \
    --temperature 1.0 \
    --octave-apis sum,mean,sort,conv,zeros,ones,diag,reshape,transpose,all,diff,trace,max,eye,inv,sin > /calib/matcher.log 2>&1
  STATUS=$?
  echo "$STATUS" > /calib/matcher_exit_code
  exit "$STATUS"
  '
  code=$?
  echo "$code" > "$REAL_DIR/host_exit_code"
  exit "$code"
  ```
- 结果：`llm_requests.jsonl` 共 86 条请求，0 次被上限拦截、86/86 `upstream_status=200`、86/86 `finish_reason=stop`、0 重试；调用构成 48 次基础（16 映射 + 16 API 等价证明 + 16 可选参数提取）+ 10 次 NumPy 参数需求映射 + 5 次参数证明 + 23 次其余 Octave 参数需求提取 = 86（落在事前 77–90 次区间内）。总 prompt 106,516 tokens / completion 76,190 tokens（其中 reasoning 73,465，占 completion 96.4%）/ 合计 **182,706 tokens**；prompt 字符合计 421,000；延迟合计 424.478 s、均值 4.936 s、最大 40.569 s；按 10/30/50 元每百万混合单价约 1.83/5.48/9.14 元（非平台账单）。逐 API 调用数/总 tokens：`sum` 6/12,514；`mean` 8/16,934；`sort` 6/8,622；`conv` 5/14,613；`zeros` 6/12,567；`ones` 7/21,251；`diag` 6/16,249；`reshape` 7/14,956；`transpose` 3/5,126；`all` 5/9,249；`diff` 5/8,571；`trace` 3/5,013；`max` 6/10,434；`eye` 7/15,858；`inv` 3/5,851；`sin` 3/4,898。
- 输出核对：`output/` 生成 16 个 YAML 与两个仅表头 CSV（`octave_api_not_handle.csv`、`octave_api_non_array.csv`）；`run_path` 为空、`proxy_server.log` 为空；16/16 `corresponding_numpy_api` 与官方 `rq1/deepseek-chat/exp_1` 参考一致（`conv→convolve`、`inv→linalg.inv`，其余同名），完整 YAML 完全一致 6/16（`conv/transpose/all/trace/inv/sin`），其余 10 个（`sum/mean/sort/zeros/ones/diag/reshape/diff/max/eye`）仅可选参数/需求列表不同。本批 `sin` 重采样为 4,898 tokens（prompt 4,487 / completion 411 / reasoning 304），与更早单 API `sin` 4,719 tokens（completion 232 / reasoning 125）prompt 一致而输出用量不同，体现 `temperature=1.0` 采样方差。
- 安全与边界：`llm_requests.jsonl` 不含 `authorization`/`bearer`/`api_key`/`sk-` 字符串；`matcher.log` 与 `proxy_server.log` 不含 key。该批为单模型、每 API 单次采样，不能替代 5 模型批量或论文 RQ1 全量复现；按单模型实测外推 5 模型约 430 次/0.91M tokens，考虑模型差异按约 460–675 次与 0.9–2.0M tokens 准备预算，仍需用户另行批准。
- 文档更新：`notes/llm-followup-feasibility-and-cost.md`（新增单模型 16 API 批量结果、更新下一步预算估算与结论）、`report/report.md`（5.8、5.8.4 边界、8.2、8.3、10.3 同步）、`README.md`（一页速览、LLM 标定说明、成本口径、脚本表）、`notes/handoff.md`、本文件。未提交 git。

## 2026-12-26 官方 `api_matcher.py` 5 模型 ×16 API 批量：首轮、502 排查与脚本校验修复

- 范围：用户已批准 5 模型 ×16 API 批量调用。新增 `scripts/run_official_matcher_5models.sh`，在本地校准镜像 `arraydiff-octave-calib:20261226`（Debian Octave 7.3.0，非官方 10.1.0）中对未修改官方 `/run/api_matcher.py` 依次运行 `deepseek-flash`、`qwen3.8-flash`、`glm-5.3-flash`、`doubao-seed-2-2-turbo-261215`、`kimi-k3`，固定 16 个 Octave API、`--temperature 1.0`；每家独立输出目录，代理 `--max-requests 270`、全局 `MAX_TOTAL_TOKENS=2000000`，API key 仅从主机环境变量映射为容器内 `OPENAI_API_KEY`，日志不含 key/Authorization。
- 执行命令：`bash scripts/run_official_matcher_5models.sh`（默认输出 `results/official_matcher_calib_20261226/real_5models_20261226/`，gitignored；不修改官方 artifact/镜像，不发布 GitHub 评论）。
- 实际结果（`batch.log` 与逐 provider JSONL）：DeepSeek 完整成功，87 次 HTTP 200/`stop`、219,367 tokens、16/16 YAML；DashScope 部分成功，211 条日志记录中 40 次 HTTP 200、171 次 HTTP 502，162,793 tokens、7/16 YAML；Zhipu、Ark、Moonshot 全部失败，各 288 条记录 = 270 次 HTTP 502 + 18 次被 `--max-requests 270` 拦截，0 tokens、0 YAML。首轮实际消耗 382,160 tokens。
- 失败发现：官方 `api_matcher.py` 在大量上游请求失败时仍退出 0，旧批量脚本因此整体 `exit 0`，但日志与 YAML 数已暴露不完整。代理错误摘要显示失败为容器/代理侧上游连接失败（`URLError`/`RemoteDisconnected`；首轮代理未记录详细原因，具体网络根因待确认）。失败结果保留不覆盖；随后主机/容器连通性核查与 4 家直接预检均成功（预检见下一节）。
- 脚本/代理修复：`scripts/run_official_matcher_5models.sh` 增加逐 provider 校验（`yaml_count != 16 || bad_status != 0 || blocked != 0` 时把 `verified_exit_code` 置 5，并让总批次失败）；`scripts/openai_usage_proxy.py` 增加详细 `upstream_error`/`upstream_status`/`response_chars` 日志（仍不记录 key/Authorization）。`bash -n scripts/run_official_matcher_5models.sh` 与 `python -m py_compile scripts/openai_usage_proxy.py` 通过。

## 2026-12-26 5 模型重试 4 家与 Moonshot RPM 429

- 范围：保留首轮失败目录，另起 `results/official_matcher_calib_20261226/real_5models_retry_20261226/`。重试前 4 家各 1 次直接请求预检均 HTTP 200，共 579 tokens（`preflight.json`：DashScope 106 / Zhipu 56 / Ark 72 / Moonshot 345）。
- 执行命令：`PROVIDERS=dashscope,zhipu,ark,moonshot OUT_BASE="D:/paper reproduction/arraydiff-l3/results/official_matcher_calib_20261226/real_5models_retry_20261226" bash scripts/run_official_matcher_5models.sh`。
- 结果：DashScope 81/81 HTTP 200/`stop`、305,118 tokens、16/16 YAML；Zhipu 83/83 200、416,110 tokens、16/16 YAML；Ark 79/79 200、139,526 tokens、16/16 YAML；三家 0 重试、0 拦截、`verified_exit_code=0`。Moonshot 270 条记录中 33 次 HTTP 200、237 次 HTTP 429（响应说明组织/用户 RPM 限制 3 次/分钟，当时未节流），71,826 tokens、8/16 YAML，脚本标记 `verified_exit_code=5`；429 响应不含 usage。重试批次实际消耗 932,580 tokens。

## 2026-12-26 Moonshot 21 秒节流重跑、余额失败与脱敏加固

- 代理改造：`scripts/openai_usage_proxy.py` 增加 `--min-interval` 串行节流（类级 `next_request_at` + 锁，记录 `rate_limit_wait_s`），`latency_s` 改为单次上游尝试耗时；增加 `redact_secrets()`，对 `bearer ...`、`sk-...`/`ak-...`、`org-...`/`proj-...` 等字符串脱敏，并改为对 HTTP `>=400` 响应体在解析、记录和返回客户端前统一脱敏。`py_compile` 与本地伪造 429 自测通过（响应体/JSONL 均为 `[REDACTED]`、仍为合法 JSON，输出 `SELFTEST_OK`）。
- 执行命令：`PROVIDERS=moonshot OUT_BASE="D:/paper reproduction/arraydiff-l3/results/official_matcher_calib_20261226/real_5models_rerun_moonshot_20261226" MIN_INTERVAL=21 MAX_TOTAL_TOKENS=600000 bash scripts/run_official_matcher_5models.sh`。首次启动因父输出目录尚未创建、shell 重定向失败，未发出任何 API 请求；`mkdir -p` 创建目录后重新启动。
- 结果：170 条日志记录中 61 次 HTTP 200/`stop`、26 次 HTTP 502（HTML `502 Bad Gateway`）、83 次 HTTP 429，0 次拦截；成功响应 163,750 tokens（prompt 79,152 / completion 84,598 / reasoning 82,042）；生成 11/16 YAML（`all/conv/diag/diff/mean/ones/reshape/sort/sum/transpose/zeros`，缺 `eye/inv/max/sin/trace`），`octave_api_not_handle.csv` 列出缺失 5 个 API，`octave_api_non_array.csv` 仅表头。成功请求时间 11:54:26–12:39:11 UTC；12:35 起出现 502，12:39 UTC 起 429 响应转为低余额/账户暂停（79 次 suspended + 4 次 low balance），随后官方脚本重试耗尽结束。`host_exit_code=0`、`matcher_exit_code=0`、`verified_exit_code=5`；不再要求重试，也不把 11/16 计为完整第 5 个模型。
- 脱敏与清理：Moonshot 错误响应中的账户标识和 token 样字符串曾原样进入 gitignored 的 JSONL 与 `matcher.log`；已就地脱敏（`matcher.log` 改动 1,157 字符），并在本地校准/试点结果目录扫描确认无残留。所有扫描均未记录原始标识值；环境变量 key 仅以布尔存在性和是否出现在结果文件中的计数检查（5 个 key 均设置，结果目录中出现次数均为 0）。
- 产物核对：Moonshot 11 个可用 YAML 的 `corresponding_numpy_api` 11/11 与官方参考一致；10 个可被 PyYAML 解析的文件中 3 个与官方 YAML 完全一致（`all/conv/transpose`）；`zeros.yaml` 的 `description` 含未加引号冒号导致 PyYAML `ScannerError`，原始映射文本仍匹配官方 `zeros`，原因待确认（不宣称 bug）。

## 2026-12-26 5 模型批量结果汇总、文档更新与最终校验

- 只读汇总（`python -I` 重算各目录 `llm_requests.jsonl` 的嵌套 `usage`/延迟、`yaml.safe_load` 与官方参考 `artifact/extracted/array_diff_artifact/rq1/deepseek-chat/exp_1` 对比）：4 个完整模型合计 330/330 HTTP 200/`stop`、64/64 YAML、映射 64/64 一致、YAML 完全一致 27/64（DeepSeek 6、DashScope 7、Zhipu 6、Ark 8）、1,080,121 tokens、延迟合计 8,271.778 s；两两完整 YAML 完全一致 5–7/16。Moonshot 部分 61 次 200、163,750 tokens、11/16 YAML、映射 11/11 一致、可解析文件完全一致 3/10。首轮消耗 382,160 + 预检 579 + 重试 932,580 + 节流重跑 163,750 = 自 5 模型批次批准以来累计 **1,479,069 tokens**；其中无效/重跑/预检 235,198 tokens；按 10/30/50 元每百万混合单价约 14.79/44.37/73.95 元（估计值，以平台账单为准）。连同单 API 4,719 与单模型 16 API 182,706，官方 `api_matcher.py` 累计 1,666,494 tokens。
- 文档更新：`notes/llm-followup-feasibility-and-cost.md`、`report/report.md`（新增 5.8.5 节、0.1/复现矩阵/5.8/8.2/8.3/9/10.3 同步）、`README.md`（边界、一页速览、标定小节与表、脚本表、成本口径）、`notes/handoff.md`、本文件。
- 最终校验命令与结果：只读扫描 `results/official_matcher_calib_20261226`、`results/llm_pilot_20261225`、`results/llm_pilot_rerun_8_8192_20261226` 共 312 个文本/结果文件，`sk-/ak-/bearer/org-/proj-` 模式命中 0；5 个 API key 环境变量值在上述目录出现 0 次；10 个相关 `llm_requests.jsonl` 全部行可解析为 JSON（0 坏行），状态计数与记录一致；4 个完整模型 `run_path` 为空、`octave_api_not_handle.csv`/`octave_api_non_array.csv` 均仅表头；`python -m py_compile scripts/openai_usage_proxy.py` 与 `bash -n scripts/run_official_matcher_5models.sh` 通过；文档/脚本扫描敏感模式 0 命中。
- 工作区状态：`README.md`、`notes/handoff.md`、`notes/llm-followup-feasibility-and-cost.md`、`report/report.md`、`scripts/openai_usage_proxy.py` 已修改，`scripts/run_official_matcher_5models.sh` 未跟踪；未提交、未推送；`#33824` 回复保持未发布；未再发起任何 LLM API 调用。

## 2026-12-26 Moonshot 充值后补齐缺失 5 个 API、合并 5 模型结果与文档更新

- 余额检查：用户充值并批准继续后，调用 Moonshot 余额接口查询（HTTP 200），可用/现金余额 9.8709 CNY、代金券 0，保存 `results/official_matcher_calib_20261226/real_5models_moonshot_fill_20261226/pre_run_balance.json`；补跑后再次查询仍为 9.8709 CNY（可能账单延迟，实际扣费以平台为准），保存 `post_run_balance.json`；未记录/输出 API key。
- 脚本更新：`scripts/run_official_matcher_5models.sh` 增加 `APIS` 环境变量（默认 16 API 列表）与 `EXPECTED_YAML_COUNT` 动态计算；配置生成接收 `$APIS` 并写入 `apis` 列表；`START` 日志记录 `expected_yamls`；校验改为 `status == 0 && (yaml_count != EXPECTED_YAML_COUNT || blocked != 0)` 时置 `verified_exit_code=5`，`bad_status` 仍记录在 `END` 日志但不强制失败（允许 502 重试恢复）。`bash -n scripts/run_official_matcher_5models.sh` 通过。
- 执行补齐命令：`PROVIDERS=moonshot APIS=eye,inv,max,sin,trace MIN_INTERVAL=21 MAX_REQUESTS=45 MAX_TOTAL_TOKENS=150000 OUT_BASE="D:/paper reproduction/arraydiff-l3/results/official_matcher_calib_20261226/real_5models_moonshot_fill_20261226" bash scripts/run_official_matcher_5models.sh`（在独立新目录运行，官方 artifact/matcher 未修改；本次仅调用缺失 5 个 API）。
- 补齐结果：`batch.log` 的 `START provider=moonshot model=kimi-k3 max_requests=45 expected_yamls=5 port=18094`、`END provider=moonshot exit=0 provider_tokens=42682 yamls=5 bad_status=1 blocked=0 cumulative_tokens=42682`、`BATCH_DONE overall_status=0 cumulative_tokens=42682`；`host_exit_code=0`、`matcher_exit_code=0`、`verified_exit_code=0`。请求 JSONL 20 条：19 次 HTTP 200/`stop`、1 次 HTTP 502（官方脚本重试后恢复，成功时间 14:20:43–14:29:21 UTC）、0 次 429、0 次被上限拦截；成功响应 42,682 tokens（prompt 28,563 / completion 14,119 / reasoning 13,262，缓存命中 12,544）；成功请求延迟合计 319.779 s、均值 16.830 s、最大 80.432 s。输出 5/5 YAML（`eye/inv/max/sin/trace`），两个 CSV 仅表头；映射 5/5 与官方参考一致；原始 YAML 完全一致 4/5（`inv/max/sin/trace`），`eye.yaml` 仅可选参数需求描述措辞不同。
- 合并与核对：只读合并（不改原始两阶段目录）生成 `.../real_5models_moonshot_fill_20261226/moonshot/combined_output/`（16 YAML = 节流重跑 11 + 补齐 5，另 2 个仅表头 CSV）与 `combined_manifest.json`（记录 phase、source、逐文件 SHA-256）。Moonshot 两阶段合并日志 190 条：80 次 HTTP 200/`stop`、27 次 502、83 次 429、0 拦截；成功响应 206,432 tokens（prompt 107,715 / completion 98,717 / reasoning 95,304；缓存 37,120），延迟合计 2,491.393 s、均值 31.142 s、最大 307.850 s；映射 16/16 一致，YAML 完全一致 7/16（`conv/transpose/all/trace/max/inv/sin`），`zeros.yaml` 因 `description` 未加引号冒号导致 PyYAML `ScannerError`（原始映射文本匹配官方 `zeros`，待确认，不宣称 bug）。5 模型汇总：520 条日志/410 次成功响应、80/80 YAML、映射 80/80 一致、YAML 完全一致 34/80（原 4 模型 27/64 + Moonshot 7/16）、成功响应 1,286,553 tokens、延迟合计 10,763.171 s；自 5 模型批次批准以来累计 1,521,751 tokens（含失败/重试/预检 235,198），按 10/30/50 元每百万约 15.22/45.65/76.09 元；连同此前单 API 与单模型 16 API 共 1,709,176 tokens（约 17.09/51.28/85.46 元）。
- 安全检查：对补齐目录 36 个文件做只读扫描，`sk-/ak-/bearer/org-/proj-` 模式 0 命中；5 个 API key 环境变量值出现 0 次；20 行 JSONL 全部合法且无鉴权字段；合并输出含 16 YAML + 2 CSV。结果目录均 gitignored。
- 文档更新：`notes/llm-followup-feasibility-and-cost.md`、`report/report.md`（5.8.5、0.1/复现矩阵/5.8/8.2/8.3/9/10.3 等）、`README.md`（边界、一页速览、标定小节与表、成本口径）、`notes/handoff.md`、本文件均更新为 5 个模型完整与 1,521,751 tokens 口径；README/report/handoff 扫描旧汇总数字命中 0。
- 最终校验：`bash -n scripts/run_official_matcher_5models.sh`、`python -m py_compile scripts/openai_usage_proxy.py`、`git diff --check` 均通过；工作区改动仍为未提交/未推送（`scripts/openai_usage_proxy.py`、`scripts/run_official_matcher_5models.sh` 及文档/笔记），`#33824` 回复保持未发布；本次补齐后未再发起其他 LLM API 调用。

## 2026-12-27 提交后收尾检查与 handoff 状态更新

- 背景：前一批改动已于 2026-12-26 提交并推送为 `0e78fd9`；`notes/handoff.md` 中“下一步”仍保留旧提交 `8463c9d` 与“工作区尚未提交”的过期描述，本次仅更新该状态为“截至 2026-12-27 最新已推送提交为 `0e78fd9`，工作区干净”。
- 校验：`git diff --check` 通过（仅 LF/CRLF 提示）；`bash -n scripts/run_official_matcher_5models.sh`、`/d/Python312/python.exe -m py_compile scripts/openai_usage_proxy.py` 通过；扫描 269 个已跟踪文本文件与官方标定结果文本文件，`sk-/Bearer/敏感字段赋值` 模式 0 命中，6 个 API key 环境变量值字面量出现 0 次；README、报告、handoff、成本笔记中的 80/80、34/80、1,286,553、1,521,751、1,709,176 口径一致，handoff 过期状态词已清除。首次扫描对 `scripts/llm_pilot_migrate.py:559` 的 `os.environ.get(cfg["key_env"], "")` 产生误报，人工确认是从环境变量读取、非密钥值后调整规则，复扫 0 命中。
- 安全与范围：未发起任何 LLM API 调用，未发布 `#33824` 回复，未生成 PPT；`notes/command-log.md` 仅追加本次记录，未改写历史条目。

## 2026-12-27 收尾提交推送与 handoff 措辞修正

- 提交与推送：收尾检查改动已提交为 `5030864`。默认 `git push origin main` 多次因连接 GitHub 失败（`Failed to connect to github.com:443` / `Connection was reset`）；诊断确认 `curl` 可访问、Git 默认 `schannel` 后端连接异常，改用一次性参数 `git -c http.sslBackend=openssl push origin main` 后推送成功，未修改全局 Git 配置。
- 措辞修正：推送后 handoff 中“最新已推送提交为 `0e78fd9`”会再次过期，因此改为不绑定具体哈希的“截至 2026-12-27，5 模型批量相关改动已提交并推送，工作区干净（最新提交以 `git log` 为准）”；本修正随下一次提交推送，避免哈希自引用。
- 验证：推送后 `git status --short` 为空、`HEAD` 与 `origin/main` 一致；未发起任何 LLM API 调用，未发布 `#33824` 回复，未生成 PPT。

## 2026-12-27 官方 `api_matcher.py` 5 模型输出字段级离线分析

- 新增 `scripts/analyze_official_matcher_fields.py`：读取 5 个模型现有 16 API 输出（80 个 YAML）与官方参考目录 `artifact/extracted/array_diff_artifact/rq1/deepseek-chat/exp_1`，使用 `yaml.safe_load` 只读比较；无网络/LLM 调用，不修改模型输出或 artifact。
- 执行命令：`/d/Python312/python.exe -I -m py_compile scripts/analyze_official_matcher_fields.py` 与 `PYTHONIOENCODING=utf-8 /d/Python312/python.exe -I scripts/analyze_official_matcher_fields.py`。输出写入 gitignored 的 `results/official_matcher_calib_20261226/field_level_analysis_20261227/`：`field_level_summary.json`、`field_level_records.json`、`field_level_per_model.csv`、`field_level_per_api.csv`、`field_level_report.md`。
- 总体结果：原始文本完全一致 **34/80**；原始文本中 `corresponding_numpy_api` 一致 **80/80**；PyYAML 可解析 **79/80**（仅 `moonshot:zeros` 因 description 中未加引号冒号导致 `ScannerError: mapping values are not allowed here`）；解析后字典完全一致 **34/79**（占可解析文件 43.04%；全部文件口径 42.5%）。分模型原始/解析后完全一致：deepseek-flash 6/16、qwen3.8-flash 7/16、glm-5.3-flash 6/16、doubao-seed-2-2-turbo-261215 8/16、kimi-k3 7/15（可解析 15/16）。
- 字段级一致数（可解析分母 79）：`name` 79/79、`html_filename` 79/79、`parameters` 79/79、`corresponding_numpy_api` 79/79；`optional_parameters` presence 76/79、集合 57/79、顺序 55/79；顶层键集合 72/79；`optional_parameter_requirements` presence 73/79、列表完全一致 39/79、名称集合 66/79、名称顺序 62/79。需求名称按配对累计：参考 84、模型 82、匹配 73、缺失 11、多出 9，micro P/R/F1 = 0.890244/0.869048/0.879518；匹配需求上 `type` 一致 71/73（97.26%，仅 `diff:k` 在 deepseek/zhipu 为 `static_range` vs 参考 `dynamic_range`）；`description` 精确一致 30/73（41.1%），空白规范化后仍 30/73，词面相似度均值 0.81013（仅措辞统计，非语义判定）。
- 主要字段差异：`mean` 5 个模型均缺可选参数/需求 `all`，dashscope/ark 另缺 `vecdim`（合计缺失需求 7）；`zeros`/`ones` 模型在 `like`/`class`/`var` 可选参数集合或顺序上不一致（ark 仅顺序颠倒，dashscope 完整）；`diag` 参考无需求，模型加 `m`/`n` 等可选参数，deepseek/dashscope/moonshot 另加需求；`reshape` 仅 zhipu/ark 原始完全一致，其余增加可选参数或需求；`eye`/`max` 部分模型增加可选参数；`diff` 参考有 `k`/`dim` 两个需求，deepseek/zhipu 类型不一致，dashscope/ark 缺 `k`，moonshot 缺整段需求；`sort` 需求名称/类型均一致但有 3 个模型需求顺序为 `dim,mode`（参考 `mode,dim`）；`sum`/`sort`/`conv` 的 `name`、`parameters` 和需求名称/类型一致，原始差异主要来自描述措辞或顺序。
- 校验：独立只读断言脚本通过（raw_exact=34、raw mapping=80、parse_ok=79、parsed_exact=34、per-model 合计一致、缺失/多出需求 11/9、CSV 分别 5/16 行）。`git status` 仅显示新增脚本，结果目录被 `.gitignore` 忽略；未发起 LLM API 调用，未发布 `#33824` 回复。

## 2026-12-27 报告与 README 增补字段级分析结果

- 更新 `report/report.md`：在 0.1 概览、5.8.6 字段级分析、资源与产物表增补字段级指标、表 13k/13l、模型差异及“词面相似度仅作措辞统计、不作语义判定”的边界说明；文档头部状态与日期标注 2026-12-27 增补。更新 `README.md`：边界说明、一页总览、已完成内容、脚本表及“字段级离线分析”小节同步。
- 校验：独立只读断言脚本通过——关键数值覆盖；报告表 13k（11 行）、表 13l（5 行 ×12 列）及 README 逐模型表（5 行 ×9 列）与 `field_level_summary.json` 一致；`git diff --check` 通过（仅 LF/CRLF 提示）；`git status --short` 仅显示 `M README.md` 与 `M report/report.md`。未发起 LLM API 调用，未发布 `#33824` 回复，未提交或推送文档改动。

## 2026-12-27 文档更新推送（SSH 443）

- 提交：文档与命令日志改动已提交为 `6300d37`（`Document field-level analysis results`，3 files changed）。
- 推送：HTTPS 推送三次失败（`github.com:443` 连接超时/重置）后，按用户指示改用 `git push ssh://git@ssh.github.com:443/wangVitaminC/arraydiff-l3.git main` 推送成功（`a9bbc18..6300d37 main -> main`）；未修改远端或全局 Git 配置。
- 范围：未发起 LLM API 调用，未发布 `#33824` 回复。

## 2026-12-27 官方 matcher 字段级差异定向实验设计（离线）

- 依据字段级分析结果新增 `notes/matcher-targeted-experiment-design.md`：设计同流程定向重采样（不修改官方 `api_matcher.py`/prompt/Octave 环境），聚焦 `mean`/`diff`/`diag`/`reshape` × `deepseek-flash`/`qwen3.8-flash` 共 8 个模型×API 组合，明确 H1 系统性 / H2 采样方差、运行与字段级成功标准、每 provider 60 次请求与 25 万 tokens 批次门槛，以及约 16–25 万 tokens（按 10/30/50 元每百万假定价约 1.6–2.5/4.9–7.5/8.1–12.5 元）的估算；待用户批准后才执行。
- 同步文档：`README.md` 资源表、`report/report.md` 5.8.6 与产物表、`notes/handoff.md` 下一步引用该设计；本轮仅离线设计与文档更新，未发起 LLM API 调用、未创建新的 results 目录、未改动官方 artifact 或基线结果。
- 校验：只读断言确认设计文档的 4 API 用量/成本算术、目标模型字段差异事实（对照 `field_level_records.json`）与 Markdown 表格结构；README/report/handoff 引用已同步；`git diff --check` 通过（仅 LF/CRLF 提示）。

## 2026-12-27 已知差异正对照基准：实现、探针与 pilot（离线）

- 新增/修改：`scripts/arraydiff_subset_hook/known_diff_semantics.py`（`ARRAYDIFF_KNOWN_DIFF_SEMANTICS=1` 时在内存中为 DiagFlat/Delete/Trunc 做 trigger-aware 重采样）、`scripts/arraydiff_subset_hook/sitecustomize.py`（新增已知差异开关与 `ARRAYDIFF_BENCH_TRACE_PATH` 候选事件 JSONL 追踪）、`scripts/known_diff_probe.py`（确定性 handler 采样探针）、`scripts/run_known_diff_positive_control.sh`（两臂离线串行 runner 与自动汇总）、`scripts/analyze_known_diff_positive_control.py`（按结构字段分类已知触发并汇总指标）；新增 `notes/known-diff-positive-control.md`（起草中）。
- 编译与语法：`/d/Python312/python.exe -m py_compile scripts/analyze_known_diff_positive_control.py scripts/known_diff_probe.py scripts/arraydiff_subset_hook/known_diff_semantics.py scripts/arraydiff_subset_hook/sitecustomize.py` 通过；`bash -n scripts/run_known_diff_positive_control.sh` 通过。
- 确定性探针（`--network none`，`--samples 200 --seed 20261225`，API 子集 `Delete,DiagFlat,Trunc,Max,Sum,Mean,PTP,Take,Absolute`）：`baseline` DiagFlat 16/200、Delete 16/200、Trunc 1/200；`trigger_aware` 三项均 200/200。基线探针首跑因脚本读取官方 `Trunc.out_dtype`（该字段不存在）报 `AttributeError`，改为读取 `out.dtype` 回退后重跑成功；非 fuzzer/patch 故障。
- Pilot 6 轮（seed `20261225`，`ARRAYDIFF_POSCTRL_OUT_DIR=results/known_diff_positive_control/pilot`，`ARRAYDIFF_POSCTRL_PROBE=0`）：baseline 56 tests 0 候选；trigger_aware 56 tests 2 候选（`delete`、`trunc`），无 `diagflat`。按 pilot 结果两臂统一改 12 轮（104 tests）复测同种子（`.../pilot_12r`）：baseline 104 tests 0 候选；trigger_aware 104 tests 13 候选、命中全部 3 类（首次 `trunc` 24 tests/43.05s、`delete` 48 tests/90.54s、`diagflat` 64 tests/118.51s）。
- 校验：pilot 两次运行均 `--network none`、退出码 0、`statistics.csv` round=6/12、invalid=0，日志含 hook 激活信息；`bench_events.jsonl` 中 `trigger_aware` 事件与 `bugs.csv` 行数一致；analyzer 生成 pilot `summary.json`/`summary.md` 无未分类目标 API 事件。
- 边界：未发起 LLM API 调用、未发布 `#33824` 回复、未修改官方 artifact/Docker 镜像；pilot 结果目录 gitignored，工作区改动尚未提交。

## 2026-12-27 已知差异正对照基准：5 种子 ×12 轮完整矩阵、汇总与文档更新（离线）

- 执行命令：`ARRAYDIFF_POSCTRL_MAX_ROUNDS=12 bash scripts/run_known_diff_positive_control.sh`（输出 `results/known_diff_positive_control/`，gitignored；`batch.log` 时间 `2026-12-27T11:15:39+08:00`–`11:47:24+08:00`，`failed=0`）。两臂 `baseline`/`trigger_aware` ×5 种子（`20261225`–`20261229`）×12 轮共 10 次，全部 `--network none`、`-b 600 -i 5 -m 8`、`ARRAYDIFF_COMPARE_FIX=1`、`PYTHONHASHSEED=0`；确定性探针（每 handler 200 样本、seed `20261225`）同时重跑并写入 `probes/`。
- 运行结果：10 次均退出码 0、完成 12 轮/104 tests/0 invalid、无 early-stop/error/traceback；每 arm 合计 520 tests，`statistics.csv` time 合计 baseline 1002.77 s、trigger_aware 884.64 s。baseline 候选事件 2.40 ± 1.52 [0–4]（合计 12），目标类命中 4/5 次，覆盖 `delete`/`diagflat` 两类（各 4/5 次、各 6 次事件；`trunc` 0/5）；首次目标事件耗时 126.53 ± 69.43 s / 64.00 ± 32.66 tests。`trigger_aware` 候选事件 12.20 ± 3.42 [8–17]（合计 61），命中 5/5 次，覆盖 `delete`/`diagflat`/`trunc` 三类（`delete` 3/5、14 次；`diagflat` 5/5、9 次；`trunc` 5/5、38 次），首次目标事件 50.90 ± 17.18 s / 28.80 ± 10.73 tests。`trigger_aware` 3/5 次运行同时覆盖全部 3 类，baseline 0/5；必须保留的反向结果：`trigger_aware` 的 `delete` 命中运行数 3/5 低于 baseline 4/5。两臂未分类目标 API 事件与非目标事件均为 0。
- 汇总产物：`scripts/analyze_known_diff_positive_control.py` 读取 10 个运行目录与 2 份探针 JSON，写入 `results/known_diff_positive_control/summary.json`/`summary.md`；逐运行 `bench_events.jsonl` 与 `bugs.csv` 行数一致。
- 校验命令与结果：`/d/Python312/python.exe -m py_compile scripts/analyze_known_diff_positive_control.py scripts/known_diff_probe.py scripts/arraydiff_subset_hook/known_diff_semantics.py scripts/arraydiff_subset_hook/sitecustomize.py` 通过；`bash -n scripts/run_known_diff_positive_control.sh` 通过；只读断言核对 `summary.json`（每 arm 5 次、12 轮/104 tests/0 invalid、合计 520 tests，事件合计 baseline 12 / trigger_aware 61，命中运行 4/5/5，唯一类 2/3，未分类与非目标均 0）及 README/report/note 关键数值通过；`git diff --check` 退出码 0（仅 LF/CRLF 提示）；新增脚本/笔记与已修改文档新增行敏感模式扫描 0 命中。
- 文档更新：`notes/known-diff-positive-control.md` 写入完整矩阵结果、逐类指标、限制与命令；`README.md`（已完成内容、新小节、脚本/笔记表与相关文档）、`report/report.md`（头部状态、0.1 速览表、摘要、5.9 节与表 13m/13n、仓库结构与 10.3 结果索引）、`notes/handoff.md`、本文件同步。未宣称新 bug（**新确认 bug 数仍为 0**），不计入 37 次主统计。
- 工作区状态：`README.md`、`report/report.md`、`notes/handoff.md`、`notes/command-log.md`、`scripts/arraydiff_subset_hook/sitecustomize.py` 已修改，`notes/known-diff-positive-control.md`、`scripts/known_diff_probe.py`、`scripts/run_known_diff_positive_control.sh`、`scripts/analyze_known_diff_positive_control.py`、`scripts/arraydiff_subset_hook/known_diff_semantics.py` 未跟踪；结果目录 gitignored；未提交、未推送；`#33824` 回复保持未发布；未发起任何 LLM API 调用。

## 2026-12-27 官方 matcher 定向重采样执行、离线字段分析与文档更新（经用户批准）

- 批准与范围：用户明确指示“批准定向重采样预算，按设计执行”，随后“继续等待批次完成并分析结果”。按 `notes/matcher-targeted-experiment-design.md` 执行，仅允许 50 次外部 LLM 请求；沿用校准镜像 `arraydiff-octave-calib:20261226`（Debian Octave 7.3.0，非官方 10.1.0）与未修改官方 `/run/api_matcher.py`/prompt，不改既有 80 输出基线与官方 artifact，不自动加预算或额外重试。
- 执行命令（精确记录；输出目录 `results/official_matcher_calib_20261226/targeted_4api_20261227/`，gitignored）：
```bash
cd "/d/paper reproduction/arraydiff-l3" && ROOT_W="$(cd "$(dirname scripts/run_official_matcher_5models.sh)/.." && pwd -W)" && OUT_BASE="$ROOT_W/results/official_matcher_calib_20261226/targeted_4api_20261227" && mkdir -p "$OUT_BASE" && APIS=mean,diff,diag,reshape PROVIDERS=deepseek,dashscope MAX_REQUESTS=60 MAX_TOTAL_TOKENS=250000 OUT_BASE="$OUT_BASE" bash scripts/run_official_matcher_5models.sh 2>&1 | tee "$OUT_BASE/batch.log"
```
- 批次结果：`batch.log` 记录两 provider 均 `exit=0, yamls=4, bad_status=0, blocked=0`，最终 `BATCH_DONE overall_status=0 cumulative_tokens=159878`；未触发 25 万 tokens 门槛（159,878 ≤ 250,000），0 次被 `MAX_REQUESTS` 拦截，无 429/502/鉴权失败。DeepSeek `deepseek-flash` 26 次请求全部 HTTP 200/`stop`，prompt 30,849 / completion 30,541 / reasoning 29,706 / total **61,390 tokens**，成功延迟合计/均值/最大 133.675/5.141/18.725 s，成功请求 03:55:38–03:57:51 UTC；DashScope `qwen3.8-flash` 24 次全部 HTTP 200/`stop`，prompt 31,559 / completion 66,929 / reasoning 66,070 / total **98,488 tokens**，延迟 798.546/33.273/116.393 s，成功请求 03:57:57–04:10:51 UTC。合计 **50 次请求、159,878 tokens**（按 10/30/50 元每百万约 **1.60/4.80/7.99 元**，以平台账单为准）；5 模型批次及本批累计 1,681,629 tokens，连同单 API/单模型官方 `api_matcher.py` 累计 1,869,054 tokens。两 provider `host_exit_code=matcher_exit_code=verified_exit_code=0`，8/8 YAML 可解析且 `corresponding_numpy_api` 8/8 与官方参考一致，原始/解析完全一致 0/8；两个 `octave_api_*.csv` 均仅表头。
- 新增离线分析脚本 `scripts/analyze_targeted_matcher_resampling.py`（只读，无网络/LLM 调用；复用既有字段级对比逻辑，`sys.path` 显式加入脚本目录以支持 `python -I`），执行命令：
```bash
cd "/d/paper reproduction/arraydiff-l3" && /d/Python312/python.exe -I scripts/analyze_targeted_matcher_resampling.py
```
  输出到 `results/official_matcher_calib_20261226/targeted_4api_20261227/field_level_analysis/`：`targeted_field_summary.json`、`targeted_field_records.json`、`targeted_field_per_combo.csv`、`targeted_field_report.md`。
- 字段级结果：`main_categories` 仅含结构性字段类别（`description` 措辞不计入）。8 组合中仅 **3/8** 复现基线全部主要结构类别（DeepSeek 3/4：`mean`/`diff`/`reshape`；DashScope 0/4），严格类别集合相同仅 **2/8**（DeepSeek `mean`/`reshape`）；未达到预注册 ≥6/8 的 H1 阈值，结果标签 `H2_sampling_variance_or_more_repeats_needed`，倾向 H2（采样方差，n=2 探索性，不作显著性结论）。逐组合：deepseek `mean` 稳定同集合；`diff` 复现 `req_type_mismatch:k` 并新增 `req_order_changed`（`dim,k` vs `k,dim`）；`diag` 的 `req_extra:k,m` 消失；`reshape` 稳定同集合；qwen `mean` 的 `vecdim` 缺失消失；`diff` 由缺 `k` 变为 `k` 类型 `static_range` 不匹配；`diag` 可选参数 `m,n` 多出消失但仍多需求 `k`；`reshape` 多出需求 `n,m` 消失、省略号由 ASCII `...` 变为 Unicode `…`。按字段名精确比较 `...` 与 `…` 为不同类别；即使合并省略号变体，复现全部类别仍不足 6/8，H2 倾向不变。`description` 精确一致/词面相似度仅作统计，不作语义判定。
- 校验与安全检查：`/d/Python312/python.exe -I -m py_compile scripts/analyze_targeted_matcher_resampling.py` 通过；`bash -n scripts/run_official_matcher_5models.sh` 通过；独立只读断言核对 summary JSON、逐组合类别集合、CSV 8 行与 `batch.log` 累计 tokens 159,878 ≤ 250,000 全部通过（`ASSERTIONS_OK`）；对结果目录 31 个文件扫描，JSONL 26+24 行全部合法且状态均 200/blocked=0，无鉴权类字段，敏感鉴权前缀/头字段模式 0 命中，`DEEPSEEK_API_KEY` 与 `DASHSCOPE_API_KEY` 环境变量值出现 0 次；既有基线 YAML mtime 未变（仍为 2026-12-26），官方 artifact/Docker 镜像未改动。
- 文档更新：`notes/matcher-targeted-experiment-design.md`（状态改为已执行并追加第 7 节执行结果）、`notes/llm-followup-feasibility-and-cost.md`（状态/累计 tokens/定向重采样结果）、`README.md`（边界、一页速览、已完成内容、校准小节、脚本/笔记表）、`report/report.md`（头部状态、0.1 速览、0 节边界、5.8.6 指针、新增 5.8.7 与表 13m/13n、原 5.9 表重编号为 13o/13p、8.1/8.2/8.3/9 节边界、仓库结构与 10.3 结果索引）、`notes/handoff.md`、本文件同步。未宣称新 bug（**新确认 bug 数仍为 0**），不修改 37 次主统计/既有 80 输出主口径，未发布 `#33824` 回复。
- 工作区状态：`README.md`、`report/report.md`、`notes/handoff.md`、`notes/command-log.md`、`notes/matcher-targeted-experiment-design.md`、`notes/llm-followup-feasibility-and-cost.md` 已修改，`scripts/analyze_targeted_matcher_resampling.py` 未跟踪；结果目录 gitignored；另有此前已知差异正对照基准的新增脚本/笔记与文档更新仍在工作区；未提交、未推送。

## 2026-12-27 定向重采样提交与推送

- 暂存并核对 7 个文件（6 个文档修改 + 新增 `scripts/analyze_targeted_matcher_resampling.py`），`git diff --cached --check` 通过。
- 提交：`c15cd64`（`Document targeted matcher resampling results`，7 files changed，894 insertions(+)，27 deletions(-)）。
- 推送：`git push` 成功（远端 `ssh://ssh.github.com:443/wangVitaminC/arraydiff-l3.git`，`ce8b928..c15cd64 main -> main`）；未发起 LLM API 调用，未修改官方 artifact 或结果基线，`#33824` 回复保持未发布。

## 2026-12-27 定向重采样追加两次重复至 n=4（经用户批准）

- 批准与预算：用户明确指示“再跑两次，凑到 n=4”；事前按约 32 万 tokens（按 10/30/50 元每百万混合单价约 3.20/9.60/15.98 元）估算并获批准，仅追加两次同流程、同上限串行运行；未批准任何额外 LLM 调用。
- 执行命令（精确记录；rep2/rep3 输出目录均 gitignored）：
```bash
cd "/d/paper reproduction/arraydiff-l3" && set -o pipefail && ROOT_W="$(cd "$(dirname scripts/run_official_matcher_5models.sh)/.." && pwd -W)" && OUT2="$ROOT_W/results/official_matcher_calib_20261226/targeted_4api_20261227_rep2" && OUT3="$ROOT_W/results/official_matcher_calib_20261226/targeted_4api_20261227_rep3" && mkdir -p "$OUT2" && echo "=== REP2 START $(date -u +%FT%TZ) ===" && APIS=mean,diff,diag,reshape PROVIDERS=deepseek,dashscope MAX_REQUESTS=60 MAX_TOTAL_TOKENS=250000 OUT_BASE="$OUT2" bash scripts/run_official_matcher_5models.sh 2>&1 | tee "$OUT2/batch.log" && echo "=== REP2 DONE $(date -u +%FT%TZ) ===" && mkdir -p "$OUT3" && echo "=== REP3 START $(date -u +%FT%TZ) ===" && APIS=mean,diff,diag,reshape PROVIDERS=deepseek,dashscope MAX_REQUESTS=60 MAX_TOTAL_TOKENS=250000 OUT_BASE="$OUT3" bash scripts/run_official_matcher_5models.sh 2>&1 | tee "$OUT3/batch.log" && echo "=== REP3 DONE $(date -u +%FT%TZ) ==="
```
- 批次时间线：rep2 `2026-12-27T04:25:01Z`–`04:38:20Z`；rep3 `04:38:20Z`–`04:53:18Z`；两次串行、均未改写既有基线。
- 批次结果：rep2 DeepSeek `deepseek-flash` 26 次请求全部 HTTP 200/`stop`、0 拦截，prompt 30,849 / completion 30,950 / reasoning 30,096 / total **61,799 tokens**，成功延迟合计/均值/最大 144.362/5.552/36.295 s，成功请求 04:25:06–04:27:22 UTC；rep2 DashScope `qwen3.8-flash` 23 次请求全部 HTTP 200/`stop`、0 拦截，prompt 30,776 / completion 52,818 / reasoning 51,921 / total **83,594 tokens**，延迟 637.536/27.719/193.407 s，成功请求 04:27:37–04:37:19 UTC；rep2 合计 49 次请求、145,393 tokens，`BATCH_DONE overall_status=0 cumulative_tokens=145393`。rep3 DeepSeek 27 次请求全部 HTTP 200/`stop`、0 拦截，32,507 / 34,803 / 33,898 / **67,310 tokens**，延迟 152.018/5.630/40.589 s，成功请求 04:38:22–04:40:55 UTC；rep3 DashScope 23 次请求全部 HTTP 200/`stop`、0 拦截，30,776 / 58,985 / 58,117 / **89,761 tokens**，延迟 732.800/31.861/135.644 s，成功请求 04:41:01–04:52:10 UTC；rep3 合计 50 次请求、157,071 tokens，`BATCH_DONE overall_status=0 cumulative_tokens=157071`。追加两次合计 **99 次请求、302,464 tokens**（prompt 124,908 / completion 177,556 / reasoning 174,032；延迟合计 1,666.716 s），略低于约 32 万事前估算，按 10/30/50 元每百万约 **3.02/9.07/15.12 元**（以平台账单为准）。三次定向重采样合计 149 次请求、462,342 tokens（约 4.62/13.87/23.12 元）；5 模型批次及全部定向重采样累计 1,984,093 tokens（约 19.84/59.52/99.20 元），连同单 API/单模型官方 `api_matcher.py` 累计 2,171,518 tokens（约 21.72/65.15/108.58 元）。两批各 provider `host_exit_code=matcher_exit_code=verified_exit_code=0`，各批 8/8 YAML 可解析且映射一致，`octave_api_*.csv` 均仅表头。
- 离线分析命令（无网络/LLM 调用）：
```bash
cd "/d/paper reproduction/arraydiff-l3" && /d/Python312/python.exe -I scripts/analyze_targeted_matcher_resampling.py --target-dir results/official_matcher_calib_20261226/targeted_4api_20261227_rep2 --output-dir results/official_matcher_calib_20261226/targeted_4api_20261227_rep2/field_level_analysis
/d/Python312/python.exe -I scripts/analyze_targeted_matcher_resampling.py --target-dir results/official_matcher_calib_20261226/targeted_4api_20261227_rep3 --output-dir results/official_matcher_calib_20261226/targeted_4api_20261227_rep3/field_level_analysis
/d/Python312/python.exe -I scripts/aggregate_targeted_matcher_n4.py
```
  单批结果：rep2 `combos=8 present=8 parse_ok=8 mapping_exact=8 reproduced_all=4 same_set=3 criterion=H2_sampling_variance_or_more_repeats_needed`；rep3 `combos=8 present=8 parse_ok=8 mapping_exact=8 reproduced_all=3 same_set=3 criterion=H2_sampling_variance_or_more_repeats_needed`。新增 `scripts/aggregate_targeted_matcher_n4.py`（只读汇总基线 + 三次重采样；输出 `results/official_matcher_calib_20261226/targeted_4api_n4_analysis_20261227/targeted_n4_{summary.json,per_combo.csv,sample_categories.csv,per_category.csv,report.md}`）：stdout 记录 `samples=3 combos=8 observations=32 per_sample_reproduced={'run1': 3, 'rep2': 4, 'rep3': 3} per_sample_same_set={'run1': 2, 'rep2': 3, 'rep3': 3} resample_obs_reproduced=10/24 resample_obs_same_set=8/24 strict_all=['deepseek:mean'] reproduce_all_all=['deepseek:mean', 'deepseek:reshape'] never=['deepseek:diag', 'dashscope:diag', 'dashscope:reshape'] criterion=H2_sampling_variance_or_more_repeats_needed`。
- n=4 关键结果：三次独立按预注册 ≥6/8 阈值均未达到 H1，均倾向 H2；三次重采样均严格同集合仅 `deepseek:mean`（1/8），三次均复现全部基线类别为 `deepseek:mean`、`deepseek:reshape`（2/8），部分复现为 `deepseek:diff`、`dashscope:mean`、`dashscope:diff`（3/8），三次均未复现完整基线为 `deepseek:diag`、`dashscope:diag`、`dashscope:reshape`（3/8）；三次重采样类别集合彼此完全相同仅 `deepseek:mean`、`dashscope:diag`，n=4 中 7/8 组合类别集合变化；分模型重采样观测 DeepSeek 复现全部 7/12、严格同集合 5/12，DashScope 3/12、3/12；省略号 `…`/`...` 归一化后复现全部 11/24、严格同集合 9/24，逐次复现全部 3/8、5/8、3/8，H2 不变。
- 校验与安全检查：`/d/Python312/python.exe -m py_compile scripts/aggregate_targeted_matcher_n4.py` 通过（`PY_COMPILE_OK`）；`git diff --check` 退出码 0（仅 LF/CRLF 提示）；rep2/rep3 各 31 个文件扫描，JSONL 26+23 与 27+23 行全部合法、均 HTTP 200/`blocked=0`、无鉴权类字段，敏感鉴权前缀/头字段模式 0 命中，`DEEPSEEK_API_KEY`/`DASHSCOPE_API_KEY` 环境变量值出现 0 次（`key_env` 仅为变量名元数据）；n=4 汇总目录 5 个文件敏感扫描 0 命中；exit code 文件均为 0；既有基线/官方参考 mtime 未变，官方 artifact/Docker 镜像未改动。
- 文档更新：`notes/matcher-targeted-experiment-design.md`（状态更新为 n=4，追加第 8 节追加重复执行/验证结果）、`notes/llm-followup-feasibility-and-cost.md`（标题/累计 tokens/成本/结论同步 n=4）、`README.md`（边界、速览、已完成内容、校准/成本、脚本/笔记表）、`report/report.md`（头部状态、0/0.1 边界与速览、5.8.6 指针、5.8.7 n=4 正文与表 13m–13p、原 5.9 表重编号 13q/13r、8.1/8.2/8.3/9 节、triage 段、仓库结构与 10.3 结果索引）、`notes/handoff.md`、本文件同步。未宣称新 bug（**新确认 bug 数仍为 0**），不修改 37 次主统计/既有 80 输出主口径，未发布 `#33824` 回复，复试 PPT 仍暂缓。
- 工作区状态：`README.md`、`report/report.md`、`notes/handoff.md`、`notes/command-log.md`、`notes/matcher-targeted-experiment-design.md`、`notes/llm-followup-feasibility-and-cost.md` 已修改，`scripts/aggregate_targeted_matcher_n4.py` 未跟踪；结果目录 gitignored；未提交、未推送。

## 2026-12-27 n=4 定向重采样结果提交与推送

- 暂存并核对 7 个文件（6 个文档修改 + 新增 `scripts/aggregate_targeted_matcher_n4.py`），`git diff --cached --check` 通过。
- 提交：`4d96b66`（`Document n=4 targeted matcher resampling results`，7 files changed，1210 insertions(+)，38 deletions(-)）。
- 推送：`git push` 成功（远端实际 `ssh://ssh.github.com:443/wangVitaminC/arraydiff-l3.git`，`b443761..4d96b66 main -> main`）；未发起 LLM API 调用，未修改官方 artifact 或结果基线，`#33824` 回复保持未发布，复试 PPT 仍暂缓。

## 2026-12-27 `#25536` 源码级归因、`#33824` 本地影响分析与两页 `SUMMARY.md`

- 性质与约束：本轮无 LLM API 调用、无 GPU、无新增外部项目数据；未修改官方 artifact 或 Docker 镜像；未发布 `#33824` 回复或任何 GitHub 评论；未提交、未推送。
- `#25536` 归因：通过 WebSearch 检索 NumPy PR `#25536` 与 NumPy 2.0.0 release notes（本环境 WebFetch/直接 curl 访问 GitHub/NumPy 受网络限制，未重新抓取 GitHub 最新 issue 状态），并结合本机 NumPy 1.26.4/2.x 安装包与 wrapper 只读对比：1.26.4 使用 `numpy/fft/_pocketfft.c`/`_pocketfft_internal`（`pfi.execute`），2.x 使用 `_pocketfft_umath`（`pfu.fft` 等支持 `out`）；PR `#25536`（2024-01-19 合并，merge commit `539dafa3…`，内部提交 `a62b581d…`）将旧 C `pocketfft.h` 替换为 C++ `pocketfft_hdronly.h` 并改用 gufunc；2.0–2.5.5 共享 submodule commit `33ae5dc9…`。在同一最小复现 `np.fft.fft([0,0,0,0,0,0,np.inf,0])` 上实跑 2.2.2/2.2.6/2.5.1/2.5.5/2.6.0rc1 均为 2.x 模式、1.26.4 不同；未找到针对性 NumPy 上游 issue，文档未保证 NaN/Inf 传播；未做逐调用 NaN 传播追踪。结论：37 次统计内 63 条及干净环境 2 条共 65 条 `np.inf` 候选更新为“已确认（已知上游实现变更/环境差异，非 bug）”，不提交 issue、不按 bug 计数；默认生成建议过滤或标记非有限输入。
- `#33824` 本地影响分析：新增确定性脚本 `scripts/fft_out_wrong_shape_impact_probe.py`（24 用例，含 14 个 API 的错误形状可广播主用例 + 10 个 dtype/多轴/非连续/只读/内存别名/控制用例），执行命令：
```bash
cd "/d/paper reproduction/arraydiff-l3"
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint bash \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  arraydiff-numpy-222-1264:latest -c \
  '/opt/conda/envs/py_310_numpy_222/bin/python /scripts/fft_out_wrong_shape_impact_probe.py' \
  > results/fft_out_contract/wrong_shape_impact_222.json
/d/Python312/python.exe -I scripts/fft_out_wrong_shape_impact_probe.py \
  > results/fft_out_contract/wrong_shape_impact_251.json
ARRAYDIFF_PROBE_NUMPY_PATH="C:/Users/Len/AppData/Local/Temp/arraydiff-numpy255" \
  /d/Python312/python.exe -I scripts/fft_out_wrong_shape_impact_probe.py \
  > results/fft_out_contract/wrong_shape_impact_255.json
ARRAYDIFF_PROBE_NUMPY_PATH="C:/Users/Len/AppData/Local/Temp/arraydiff-numpy260rc1" \
  /d/Python312/python.exe -I scripts/fft_out_wrong_shape_impact_probe.py \
  > results/fft_out_contract/wrong_shape_impact_260rc1.json
```
- 影响探测结果（结果文件 gitignored）：2.2.2 主 14 用例接受 11、忽略 `out` 3（#30909），11/11 接受用例与广播基线精确一致；2.5.1/2.5.5/2.6.0rc1 接受 14/14 且 14/14 精确一致（`max_abs_diff=0.0`）；四环境数值不一致 0、主用例输入被修改 0、哨兵残留 0（2.2.2 仅 3 个忽略 `out` 用例残留）。dtype 变体、多轴广播、非连续视图均一致且视图外未改；只读 `out`、错误变换轴、不可广播轴按预期抛错；共享内存别名用例结果正确但输入被覆盖（调用方显式别名，主 14 用例无此情况）。独立对照 `nontrivial_s_size1_axis_out_control` 在 2.2.2/2.5.1/2.5.5 `max_abs_diff=18.0`、2.6.0rc1 为 `0.0`（PR #32973，单独路径）。结论：主错误形状广播路径分类为 API 契约/形状校验问题（待上游确认），未观察到数值错误、越界写或内存破坏，不再表述为“疑似真实 bug”；`#33824` 保持已提交、open、待上游确认（截至 2026-12-26 记录，本轮未重新拉取 GitHub API），第三方 PR #33826/#33827 不计入贡献。
- 两页总结：新增 `SUMMARY.md`，分开列正结果（artifact/baseline、FFT 扩展、官方 matcher 标定与 n=4 重采样、正对照去重类别与首次命中时机）和负结果/限制（新确认 bug 0、37 次漏斗、`#25536` 归因、`#33824` 影响边界、LLM/机制实验非因果、未复现范围），并说明正对照仅验证管线、不作为方法优越性或扩种子主声明。
- 文档同步：更新 `README.md`（边界、一页速览、mermaid、已完成内容、校准/成本、triage 统计、脚本表与 `SUMMARY.md` 入口）、`report/report.md`（头部/摘要、0/0.1、4.4、5.2–5.3、5.8、5.9 对比、6.1/6.3/6.4、7.1/7.2、8.1–8.3、9、10.1/10.2.4/10.2.5、附录与术语）、`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`（状态/分类/历史注记/源码级归因章节/WebSearch 口径）、`triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`（状态/分类/历史注记/本地影响分析章节）、`notes/issue-draft-fft-out-wrong-shape-broadcast.md`、`notes/fft-experiment-summary.md`、`notes/fuzzer-mechanics.md`、`notes/handoff.md` 与本文件。
- 校验命令与结果：
```bash
cd "/d/paper reproduction/arraydiff-l3"
git status --short
/d/Python312/python.exe -m py_compile scripts/fft_out_wrong_shape_impact_probe.py
git diff --check
```
  `py_compile` 通过（`PY_COMPILE_OK`）；`git diff --check` 退出码 0（仅 LF/CRLF 提示）；`git status --short` 显示 8 个已修改文档 + 新增 `SUMMARY.md`、`scripts/fft_out_wrong_shape_impact_probe.py`；对 14 个改动/结果文件（含 4 个影响 JSON）扫描敏感 key/Bearer/Authorization 模式与相关环境变量值，`secret_hits=0`；将本日志纳入复扫后仅命中历史本地 stub 占位串 `OPENAI_API_KEY=offline-stub-key`（非真实凭据）；只读断言核对 4 个影响 JSON 的 `summary` 计数（24 用例、主 14 用例及各版本接受/忽略/精确匹配/数值不一致/输入修改/哨兵计数）通过（`IMPACT_ASSERTIONS_OK`）；全库 Markdown 搜索旧口径关键词后，仅余历史 command-log、标注“当时/不再表述为”及上述已更新说明，无当前状态冲突。
- 工作区状态与下一步：该次任务结束时改动尚未提交、未推送；后续已提交并推送（`57bed0b`）；下一步建议为等待 `#33824` 上游回应（未经批准不发布回复）、后续 fuzzer 过滤/标记非有限输入；若继续 LLM 需另行批准预算，不做 PPT/demo。

## 2026-12-27 FFT 非有限输入过滤/标记

- 目标：给 FFT fuzzer 加上 `np.inf`/`np.nan` 输入过滤或标记；不改官方 artifact/handler，不改变既有 37 次统计与 65 条归因口径。
- 代码改动（未提交）：
  - `scripts/arraydiff_subset_hook/fft_handlers.py`：新增 `ARRAYDIFF_FFT_NONFINITE_MODE=off|mark|filter`（默认 `mark`）、`fft_nonfinite_mode()`、静态创建代码检测 `_creation_has_nonfinite`（含 `CreateFixedMultipleArraysBase` 子数组按共享 `creation.o` 兄弟顺序解析）与 `FftNonFinitePolicyMixin`（`semantic_filter`/`get_code`）；四个 FFT `ExecTransformManipulation` 基类继承该 mixin。生成语句标记为行末注释 `# fft_nonfinite_input`。
  - `scripts/arraydiff_subset_hook/sitecustomize.py`：启用 FFT 时读取并打印 `[arraydiff-hook] FFT non-finite input policy: <mode>`，非法值启动报错。
  - `scripts/fft_nonfinite_input_probe.py`（新增）：确定性离线探测 `off`/`mark`/`filter`、默认 `mark`、非法值、1D/2D/N-D/shift、`Full`、`AtLeast2D` 固定多数组分支及标记注释。
- 探测命令与结果：
```bash
cd "D:/paper reproduction/arraydiff-l3"
MSYS_NO_PATHCONV=1 docker run --rm --network none \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 \
  --entrypoint bash arraydiff-numpy-222-1264:latest -c \
  'cd /run && /opt/conda/bin/python /scripts/fft_nonfinite_input_probe.py' \
  > /tmp/fft_nonfinite_probe.json
```
  首次误用 `/opt/conda/envs/py_310_numpy_222/bin/python` 报 `ModuleNotFoundError: No module named 'sympy'`（该 env 缺 sympy，无法导入 `chromosome.manipulation_array`），改用容器 `/opt/conda/bin/python` 后通过；最终 `checks=51`、`failures=[]`、`passed=true`，样例标记 `np.fft.fft2(a_bad, norm='ortho')  # fft_nonfinite_input`。
- mark pilot 1（固定种子 20261227，1 轮，`-b 240 -i 4 -m 8`，`--network none`，输出 `results/fft_nonfinite_mark_pilot/`，日志 `results/fft_nonfinite_mark_pilot_run.log`，gitignored）：
```bash
mkdir -p results/fft_nonfinite_mark_pilot
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-fft-nonfinite-mark-pilot \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_MAX_ROUNDS=1 -e ARRAYDIFF_SEED=20261227 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/fft_nonfinite_mark_pilot,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 240 -i 4 -m 8 -r /target \
  > results/fft_nonfinite_mark_pilot_run.log 2>&1
```
  结果：rc=0，`round=1,time=40.11,max_pop=8,budget=240,test_count=16,invalid_test_count=0`。检查发现误标：`ga_83WO8F8W/0/ch_id265H37/a/test_id265H37.py:5` 的 `a21 = np.fft.rfft(a13)  # fft_nonfinite_input`，但 `a13` 是 `np.atleast_2d([[0.0]], [[np.inf,...]], ...)` 的有限首个输出；原因是初始固定多数组子数组共享 wrapper 创建对象且 wrapper 代码含 `np.inf`。已修正为解析具体子数组创建代码，并补入探测。
- mark pilot 2（修正后同种子/参数，名称 `arraydiff-fft-nonfinite-mark-pilot2`，目录 `results/fft_nonfinite_mark_pilot2/`，日志 `results/fft_nonfinite_mark_pilot2_run.log`）：rc=0，`round=1,time=32.54,max_pop=8,budget=240,test_count=16,invalid_test_count=0`；`grep -R -n "fft_nonfinite_input" results/fft_nonfinite_mark_pilot2 --include='test_*.py'` 无命中（同种子未选中真实非有限输入）。
- filter pilot（修正后同种子/参数，`-e ARRAYDIFF_FFT_NONFINITE_MODE=filter`，名称 `arraydiff-fft-nonfinite-filter-pilot`，目录 `results/fft_nonfinite_filter_pilot/`，日志 `results/fft_nonfinite_filter_pilot_run.log`）：rc=0，日志含 policy `filter`，`round=1,time=30.41,max_pop=8,budget=240,test_count=16,invalid_test_count=0`；生成的 `rfft(a13)`、`fftshift(a23)`、`rfftn/fft2(a31)`、`ifft(a28)` 输入均为有限数组。
- 验证命令：`/d/Python312/python.exe -m py_compile scripts/arraydiff_subset_hook/fft_handlers.py scripts/arraydiff_subset_hook/sitecustomize.py scripts/fft_nonfinite_input_probe.py` 通过；`git diff --check` 退出码 0（仅 LF/CRLF 提示）。
- 文档同步：`notes/fuzzer-mechanics.md` 6.16、`README.md`、`report/report.md`、`notes/handoff.md`、`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md`、`SUMMARY.md`、`notes/fft-experiment-summary.md` 与本日志。边界：仅静态创建代码检测，不识别运行时派生非有限值；默认 `mark` 保留生成行为，`filter` 可选；未重跑主批次；新确认 bug 仍为 0，无 LLM/GPU 调用。
- 提交与推送（2026-12-27，经用户明确要求）：
```bash
cd "D:/paper reproduction/arraydiff-l3"
git add README.md SUMMARY.md notes/command-log.md notes/fft-experiment-summary.md notes/fuzzer-mechanics.md notes/handoff.md report/report.md scripts/arraydiff_subset_hook/fft_handlers.py scripts/arraydiff_subset_hook/sitecustomize.py triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md scripts/fft_nonfinite_input_probe.py
git commit -m "Add FFT non-finite input mark/filter policy"
git push origin main
```
  结果：提交 `4bd5ae7`（11 files changed, 387 insertions(+), 28 deletions(-)，新增 `scripts/fft_nonfinite_input_probe.py`）；`git push origin main` 成功（`57bed0b..4bd5ae7  main -> main`）。随后仅追加本提交/推送记录并再提交推送。

## 2026-12-27 FFT 非有限输入 filter 策略 b600 对照实验（脱网、CPU、0 LLM 调用）

- 目的：用 `ARRAYDIFF_FFT_NONFINITE_MODE=filter` 跑一轮 b600 对照；配置对齐 L3+ 统一比较器 b600 ×5（`ARRAYDIFF_COMPARE_FIX=1`），不是原始官方比较器主实验口径。运行前工作区干净，输出目录 `results/fft_nonfinite_filter_b600/` 为空目录新创建，D 盘空闲 237G；结果约 42MB（gitignored）。
```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/fft_nonfinite_filter_b600
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-fft-nonfinite-filter-b600 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_FFT_NONFINITE_MODE=filter \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/fft_nonfinite_filter_b600,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 600 -i 6 -m 16 -r /target \
  > results/fft_nonfinite_filter_b600_run.log 2>&1
```
- 运行结果：退出码 0；日志含 `non-finite array comparison fix enabled`、`FFT extension enabled (16 handlers)`、`FFT non-finite input policy: filter`、`API subset active: ['Fft']`，末尾 `doing report works...`，无 error/traceback 文件；`results/fft_nonfinite_filter_b600/ga_kCzmZQ0c/reports/statistics.csv`：`round=12, time=615.25, max_pop=16, budget=600, test_count=220, invalid_test_count=0`；日志文件 birth 13:47:41 至 mtime 13:57:58，墙钟约 616.7s。
- 测试与 API 覆盖（宿主 `/d/Python312/python.exe -I` 扫描 a-side，排除 reports）：a/b 各 220 个测试，440 个 `result.txt` 全部为 `1`，0 invalid；无 `reports/bugs/`、无候选差异。202/220 个测试含至少一个 `np.fft` 调用（91.8%）；覆盖 16/16 API：`fftn` 445、`ifft2` 420、`fftshift` 408、`irfft` 423、`ifftn` 343、`ifftshift` 313、`ifft` 309、`rfft` 302、`rfftfreq` 285、`fft` 251、`rfftn` 244、`fft2` 240、`rfft2` 238、`irfftn` 227、`irfft2` 151、`fftfreq` 133（按调用出现次数计，共 4732 次）。
- 与 L3+ 统一比较器 b600 ×5 基线（同配置、无 filter）相比：基线轮次 9.80±0.84、测试 182.60±14.22、候选 5/5（每次 1 条，全部为 `np.inf` 已知上游实现变更/环境差异）；本次单次 12 轮、220 tests、0 候选，方向一致但仅 n=1 无种子，不能作显著性/因果结论。
- 静态审计与 filter 边界：169/220 个测试含 `np.inf` 字面量（多数在非 FFT 输入数组中），0 个含 `np.nan`；AST 映射多变量 `np.atleast_*` 创建结果后，2/4732 个 FFT 调用仍使用静态直接非有限输入，均在同一测试 `results/fft_nonfinite_filter_b600/ga_kCzmZQ0c/5/ch_f2dcRDiY/a/test_f2dcRDiY.py`：`a41 = np.full((9, 1), np.inf, dtype="float64")`，随后 `a97 = np.fft.fftn(a41, axes=(0,), norm='backward')`、`a98 = np.fft.rfft(a41, axis=0, norm='forward')`。原因是 filter 只在 FFT handler 选择输入变量时调用 `semantic_filter`，后续变异仍可把已选数组的创建语句改写为含 `np.inf` 的 `Full`（与 `ChangeOperator.mutate_array_create_once` 可替换创建 handler 的路径一致，具体变异轨迹未逐日志记录）；该测试 a/b 结果一致且未产生候选。因此 filter 不是全量保证，若要严格排除需在生成后审计或约束创建语句变异。
- 统计口径：该次为策略验证性单次对照，不计入既有 37 次主统计/消融，不改变 65 条归因记录；新确认 bug 仍为 0。结果已同步到 `notes/fuzzer-mechanics.md` 6.16、`report/report.md` 8.4、`SUMMARY.md`、`README.md`、`notes/handoff.md`；该次任务结束时仅文档更新、尚未提交；后续已提交并推送（`cc123a1`；提交/推送日志另见后续提交）。

## 2026-12-27 FFT filter 生成后静态审计实现与验证（脱网、CPU、0 LLM 调用）

- 目的：为 `ARRAYDIFF_FFT_NONFINITE_MODE=filter` 增加生成后静态审计，堵住“选变量时过滤后，后续变异又将创建语句改回 `np.full(..., np.inf)`”的漏网测试。新增 `scripts/arraydiff_subset_hook/fft_static_audit.py`（AST 审计 14 个 FFT transform/shift API 输入）与 `scripts/fft_static_audit_probe.py`（runner 集成探针），修改 `scripts/arraydiff_subset_hook/sitecustomize.py`（仅 `ARRAYDIFF_ENABLE_FFT=1` 且 `filter` 时内存包装 `DifferentPythonRunner.run`/`run_batch`）和 `scripts/fft_nonfinite_input_probe.py`（新增 11 项审计检查）；官方 artifact 未改动。
- 语义：执行前审计生成代码，违规测试保留生成文件、不执行、不计 invalid（仍计入 GA 的 `test_count`）、不产生候选，向 `<run_dir>/fft_static_audit.jsonl` 写入违规详情并在 stderr 打印跳过信息；`dry_run=True` 不触发跳过。仅检测静态直接含 `np.inf`/`np.nan` 的创建/字面量输入，不识别运行时派生非有限值。
- 确定性探测（容器 `/opt/conda/bin/python`，`PYTHONPATH=/hook`、`ARRAYDIFF_ENABLE_FFT=1`、`ARRAYDIFF_FFT_NONFINITE_MODE=filter`）：
```bash
cd "D:/paper reproduction/arraydiff-l3"
MSYS_NO_PATHCONV=1 docker run --rm --network none \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_FFT_NONFINITE_MODE=filter \
  --entrypoint bash arraydiff-numpy-222-1264:latest -c \
  'cd /run && /opt/conda/bin/python /scripts/fft_nonfinite_input_probe.py' \
  > results/fft_nonfinite_probe_post_audit.json
```
  结果：`checks=62`、`passed=true`、`failures=[]`（原 51 项 + 11 项审计检查）。
- 既有 b600 结果只读重审（宿主 `-I`；只扫描生成测试，不改结果文件）：
```bash
/d/Python312/python.exe -I scripts/arraydiff_subset_hook/fft_static_audit.py \
  results/fft_nonfinite_filter_b600 > results/fft_static_audit_b600_recheck.json
```
  结果：退出码 1（存在违规）；`files_with_violations=2`、`violations=4`，仅命中 `ga_kCzmZQ0c/5/ch_f2dcRDiY/{a,b}/test_f2dcRDiY.py`，每侧 2 处（`fft.fftn`、`fft.rfft`，输入 `a41`，定义行 7 `a41 = np.full((9, 1), np.inf, dtype="float64")`，调用行 10/11）。
- runner 集成探针（容器内构造真实 `Chromosome`，在 filter 模式下模拟选变量后创建语句被改写，分别调用 `run_batch` 与 `run`）：
```bash
MSYS_NO_PATHCONV=1 docker run --rm --network none \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_FFT_NONFINITE_MODE=filter \
  --entrypoint bash arraydiff-numpy-222-1264:latest -c \
  'cd /run && /opt/conda/bin/python /scripts/fft_static_audit_probe.py' \
  > results/fft_static_audit_probe.json 2> results/fft_static_audit_probe.err
```
  结果：`INTEGRATION_PROBE_RC=0`、`passed=true`、`failures=[]`；生成 `a/test_AUDIT1.py`、`a/test_AUDIT2.py` 但无 `result.txt`，JSONL 2 条事件、1 个 `fft.fft`/`a_bad` 违规，stderr 两条 skipped 日志。
- 1 轮离线 filter pilot（固定种子 `20261227`、`ARRAYDIFF_MAX_ROUNDS=1`、`--network none`，输出 `results/fft_static_audit_filter_pilot/`，日志 `results/fft_static_audit_filter_pilot_run.log`）：
```bash
mkdir -p results/fft_static_audit_filter_pilot
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-fft-static-audit-pilot \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_FFT_NONFINITE_MODE=filter \
  -e ARRAYDIFF_MAX_ROUNDS=1 -e ARRAYDIFF_SEED=20261227 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/fft_static_audit_filter_pilot,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 240 -i 4 -m 8 -r /target \
  > results/fft_static_audit_filter_pilot_run.log 2>&1
```
  结果：退出码 0；启动日志含 `FFT non-finite input policy: filter` 与 `FFT post-generation static audit enabled`；`statistics.csv` 为 `round=1, time=37.2, max_pop=8, budget=240, test_count=16, invalid_test_count=0`；32 个生成测试文件、0 error/traceback、0 次审计跳过（无 `fft_static_audit.jsonl`）。
- 校验与文档：`py_compile` 通过、`git diff --check` 退出码 0；同步更新 `README.md`、`report/report.md`、`SUMMARY.md`、`notes/fft-experiment-summary.md`、`notes/fuzzer-mechanics.md`、`notes/handoff.md`、`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md` 与本日志。边界：仅静态直接非有限输入，不识别运行时派生值；加入审计后的 b600 未重跑；新确认 bug 仍为 0；无 LLM/GPU 调用。该次任务结束时改动尚未提交、尚未推送；后续已提交并推送（`89c77f0`），不计入既有 37 次统计。

## 2026-12-27 带生成后静态审计的 filter b600 对照实验（脱网、CPU、0 LLM 调用）

- 目的：按用户要求，用带生成后静态审计的 `ARRAYDIFF_FFT_NONFINITE_MODE=filter` 重跑一轮 b600 对照；配置与 8.4 节及 L3+ 统一比较器 b600 ×5 一致（`ARRAYDIFF_COMPARE_FIX=1`、`-b 600 -i 6 -m 16`、`--network none`）。运行前工作区干净（`89c77f0`），输出目录 `results/fft_static_audit_filter_b600/` 新创建，D 盘空闲 237G。
```bash
cd "D:/paper reproduction/arraydiff-l3"
mkdir -p results/fft_static_audit_filter_b600
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-fft-static-audit-filter-b600 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_FFT=1 -e ARRAYDIFF_API_SUBSET=Fft \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_FFT_NONFINITE_MODE=filter \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/fft_static_audit_filter_b600,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 600 -i 6 -m 16 -r /target \
  > results/fft_static_audit_filter_b600_run.log 2>&1
```
- 运行结果：退出码 0（`results/fft_static_audit_filter_b600.exit`=0）；日志含 `FFT non-finite input policy: filter`、`FFT post-generation static audit enabled`、`API subset active: ['Fft']`，末尾 `doing report works...`，无 error/traceback 文件；`results/fft_static_audit_filter_b600/ga_3vq7W5hZ/reports/statistics.csv`：`round=13, time=628.43, max_pop=16, budget=600, test_count=237, invalid_test_count=0`；日志 birth 14:06:55.889 至 mtime 14:17:25.667，墙钟约 629.8s；结果目录约 46MB（gitignored）。
- 审计跳过：日志 2 条 skipped 信息，对应 2 个 `<round>/fft_static_audit.jsonl` 事件（各 1 个违规）：第 10 轮 `ga_3vq7W5hZ/10/ch_dHD9otAP`（`test_dHD9otAP.py:25 np.fft.ifft2(a130, norm='backward', s=(4, 7))`，`a130` 第 11 行 `np.array([[... np.inf ...]])`）；第 11 轮 `ga_3vq7W5hZ/11/ch_gjRgP9fn`（`test_gjRgP9fn.py:41 np.fft.irfft2(a156, s=(6, 2))`，`a156` 第 36 行 `np.full((5, 6, 1), np.inf, dtype="float64", order="F")`）。两个测试的 a/b 生成文件均保留且无 `result.txt`（跳过不执行）。
- 测试与覆盖（宿主 `/d/Python312/python.exe -I` 扫描）：a/b 各 237 个测试文件（共 474）；跳过 2 个测试后实际执行 235 个，470 个 `result.txt` 全为 `1`，0 invalid、无 `reports/bugs/`、0 候选；执行测试中 222/235 含 FFT（94.5%），覆盖 16/16 API，共 5580 次 FFT 调用（含跳过测试为 224/237、5713 次）。独立重审命令：
```bash
/d/Python312/python.exe -I scripts/arraydiff_subset_hook/fft_static_audit.py \
  results/fft_static_audit_filter_b600 > results/fft_static_audit_filter_b600_reaudit.json
```
  退出码 1（存在预期违规），`files_with_violations=4`、`violations=4`，仅命中上述 2 个测试的 a/b 两侧（每文件 1 处），未发现其他静态直接非有限 FFT 输入。
- 与基线比较：未审计 filter b600 为 12 轮、220 tests、0 候选（1 个漏网测试）；L3+ 统一比较器 b600 ×5 为轮次 9.80±0.84、测试 182.60±14.22、候选 5/5；本次单次无种子，方向一致但不能作显著性/因果结论。
- 文档同步：`README.md`、`report/report.md` 8.5、`SUMMARY.md`、`notes/fft-experiment-summary.md` 8.2、`notes/fuzzer-mechanics.md` 6.16、`notes/handoff.md`、`triage/20261224-numpy-222-1264-fft-inf-nan-pattern.md` 与本日志；文档更新在该次任务结束时尚未提交/推送；后续已提交并推送（`2d82023`）。边界：仅静态直接非有限输入，不识别运行时派生值；被跳过测试仍计入 `test_count` 但不计 invalid/候选；新确认 bug 仍为 0；无 LLM/GPU 调用。


## 2026-12-27 提交与推送记录（静态审计与带审计 b600）

- `89c77f0` `Add post-generation static audit for FFT filter`：`git push origin main` 成功（`cc123a1..89c77f0`）。
- `2d82023` `Document audited FFT filter b600 run`：`git push origin main` 成功（`89c77f0..2d82023`）。
- 推送后工作区干净；随后修正文档中过期的提交状态表述（`notes/handoff.md`、`notes/llm-pilot-fuzzer-validation.md` 与本文件），提交 `b24881c` `Correct stale commit status notes`，`git push origin main` 成功（`2d82023..b24881c`）。


## 2026-12-27 文档收尾修正推送记录

- `6a4a77c` `Correct skipped result count wording`：修正 `report/report.md` 8.5 节 audited b600 跳过测试的 `result.txt` 缺少数表述（a/b 各缺 2 个）；首次推送因网络连接超时失败，重试 `git push origin main` 成功（`6454706..6a4a77c`）。


## 2026-12-27 #33824 只读复查与第三方评论表述修正

- 只读复查：GitHub API 请求超时；改用 `curl -4 -sS -L --max-time 25 https://github.com/numpy/numpy/issues/33824 -o ...` 获取 issue HTML（HTTP 200）并解析页面内嵌 JSON：`state=OPEN`、`labels=[]`、`comments=2`、`updated_at=2026-12-25T11:29:01Z`；评论为维护者 `ngoldbaum`（2026-12-24）质疑 AI 文本/缺影响分析，第三方用户 `yassinox-uz`（2026-12-25）“Indeed, well spotted.”；PR #33826/#33827 均 `CLOSED`；时间线第 3 条为本仓库 commit 引用（非上游新活动）。未发布任何 GitHub 评论。
- 表述修正：将 `README.md`、`SUMMARY.md`、`report/report.md`、`notes/handoff.md`、`notes/fft-experiment-summary.md`、`notes/issue-draft-fft-out-wrong-shape-broadcast.md`、`triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md` 与本文件中“第三方用户附议”之类含糊表述改为第三方用户同意维护者关于 AI 文本/缺影响分析的批评（非维护者确认，也不是对 issue 技术主张的支持）。
- 边界：仅文档表述修正，无 LLM/GPU 调用、无实验数据改动、未改官方 artifact；未修改上游 issue。
- 提交与推送：`c0eeba7` `Clarify #33824 third-party comment wording`，`git push origin main` 成功（`f2b8397..c0eeba7`）。


## 2026-12-27 发布 #33824 回复

- 依据：用户明确指示“发布 #33824 回复草稿”，仅发布该条回复；未执行其他外部写操作。
- 草稿核对：从 `notes/issue-draft-fft-out-wrong-shape-broadcast.md` 提取 markdown 草稿正文（1497 字符、7 行）。
- 发布前检查：`gh` CLI 未安装；通过 `git credential fill`（`protocol=https`、`host=github.com`，Git Credential Manager）读取凭据到进程内存，未输出或保存 token；直接 GitHub API GET `https://api.github.com/user` 返回 HTTP 200、login `wangVitaminC`（id 220807089）；GET `https://api.github.com/repos/numpy/numpy/issues/33824` 与 comments 返回 `state=open`、`labels=[]`、`comments=2`、`locked=false`，评论内容与 2026-12-27 只读复查一致。直接 `curl -4 https://api.github.com/rate_limit` 返回 HTTP 200（未使用 IP 固定）。
- 发布请求：`POST https://api.github.com/repos/numpy/numpy/issues/33824/comments`，请求体 `{"body": <本地草稿正文>}`，`Accept: application/vnd.github+json`、`X-GitHub-Api-Version: 2022-11-28`；返回 HTTP 201，comment id `8114234529`，`html_url=https://github.com/numpy/numpy/issues/33824#issuecomment-8114234529`，`created_at=2026-12-27T06:51:24Z`，user `wangVitaminC`，返回正文与本地草稿逐字一致（`body_matches_draft=True`）。响应摘要（不含凭据）保存到 gitignored 的 `results/issue_33824_comment_post_result.json`。
- 发布后复核：GET issue/comments 返回 `state=open`、`labels=[]`、`comments=3`、`updated_at=2026-12-27T06:51:24Z`、`locked=false`；第 3 条为本项目回复，尚无维护者后续回应。未宣称已确认新 bug（新确认 bug 数仍为 0）。
- 文档同步：`notes/issue-draft-fft-out-wrong-shape-broadcast.md`（标题/状态/发布记录）、`triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`、`notes/handoff.md`、`notes/fft-experiment-summary.md`、`notes/fuzzer-mechanics.md`、`report/report.md`、`README.md`、`SUMMARY.md` 与本日志；同步修正“回复未发布”的过期状态并保留历史复查快照说明。
- 校验：`git diff --check` 退出码 0；文档改动在任务结束时尚未提交、尚未推送。无 LLM/GPU 调用，未修改实验数据或官方 artifact。


## 2026-12-27 #33824 回复发布文档提交与推送

- `e670a5c` `Document #33824 reply publication`：`git push origin main` 成功（`97f815f..e670a5c`）。工作区随后干净。


## 2026-12-27 交付自检（只读核对与一处内部路径修正）

- 依据：用户要求“做交付自检”；未运行新实验、未调用 LLM API/GPU、未发布外部评论或修改实验数据；冻结版结论不变（新确认 bug 数仍为 0）。
- 仓库状态：`git status --short` 为空；`git rev-list --left-right --count origin/main...HEAD` 为 `0 0`；`git diff --check` 退出码 0；`HEAD=ae691a8`。`git ls-files` 共 59 个文件，最大 304,049 字节，无大文件；GitHub token/API key/Authorization 模式扫描 0 命中，API key 仅在代码/文档中作为环境变量名引用。
- 文档一致性：核对 `README.md`、`SUMMARY.md`、`report/report.md`、`notes/handoff.md`、`triage/` 等关键数字与状态；无残留“回复未发布”当前状态（仅历史记录/明确标注“当时”）；`#33824` 已发布回复草稿 sha256 与 `results/issue_33824_comment_post_result.json` 一致（1497 字符，`body_matches_draft=true`）；发布后状态快照为 open、labels=[]、comments=3、updated_at=2026-12-27T06:51:24Z。尝试一次只读 GitHub API 复查时 `curl` 20 秒超时，未获得新状态（沿用保存的发布后快照，不宣称有新回应）。
- 结果数字核对：由本地 `results/**/reports/statistics.csv` 与 `bugs.csv` 逐批重算 37 次有效运行，得 `runs=37、time=23792.05s、tests=9483、bugs.csv 候选行=69`，与表 12 各行及合计一致；默认 216 API 池 3 次候选 2/3/0 共 5、无种子消融 RANDOM/no_semantic/no_custom_fitness 候选 15/2/4、固定种子 15 次候选 20/3/11 均复现一致；FFT `out=` 契约 JSON 均 `case_count=178`，24 用例影响 JSON 计数字段与文档一致；静态审计 b600 结果 `round=13,time=628.43,test_count=237,invalid=0`、470 个 `result.txt`、2 个跳过测试各 1 条审计记录；62 项确定性探针 `passed=true`、`failures=[]`；5 模型官方 matcher 成功响应逐家计数 87/81/83/79/(61+19)=410、tokens 219,367/305,118/416,110/139,526/(163,750+42,682)=1,286,553；字段级摘要 `parse_ok=79/80、raw_exact=34/80、raw_corresponding_numpy_api=80/80、name_f1=0.879518`；n=4 摘要逐次复现全部 3/4/3、严格同集合 2/3/3、H2 标签，与文档一致。
- 可复现引用：23 个 Python 脚本 `ast.parse` 全部通过、4 个 shell 脚本 `bash -n` 全部通过；交付文档相对链接 161 条全部存在（`notes/artifact-readme-notes.md` 中指向 artifact 内部 README 的相对链接为引用文本，不算交付链接）；报告 10.2 节引用的 68 个本地脚本/结果路径均存在。
- 发现并修正：`report/report.md` 5.9 节把 `known_diff_semantics.py` 写成了 `scripts/known_diff_semantics.py`，实际为 `scripts/arraydiff_subset_hook/known_diff_semantics.py`，已改为实际路径；其余核对未发现统计口径或当前状态冲突（README 中 `results/.../targeted_4api_n4_analysis_20261227` 为省略写法，非断链）。
- 校验：`git diff --check` 退出码 0；本次仅修改 `report/report.md` 该路径与本日志，尚未提交/推送；无 LLM/GPU 调用，未改实验数据或官方 artifact。


## 2026-12-27 单次 10 小时运行成本评估（只读）

- 依据：用户要求“评估单次运行 10 小时的成本”；仅做只读数据核对与线性外推，未启动 Docker 实验、未调用 LLM API/GPU、未修改代码或实验数据。
- 宿主机只读检查：Python 读取 `os.cpu_count()`、`GlobalMemoryStatusEx`、`shutil.disk_usage('D:/')` 得 24 个逻辑 CPU、RAM 总量 16.9 GB（当前可用 6.1 GB）、D 盘可用 253.9 GB；官方默认池 b600 命令未设置 Docker `--cpus/--memory` 限制，也未使用 GPU 或 LLM API。
- 既有默认 216 API 池 b600 三次数据（`du -sh`、`find ... -type f | wc -l`、`reports/statistics.csv`）：测试数 271/322/271、墙钟 613.0/629.62/606.97 秒（均值 616.53 秒）、结果目录 48/56/45 MiB、文件数 3,274/3,909/3,269；换算测试速率 0.4421/0.5114/0.4465 tests/s（均值 0.4667 tests/s），即 10 小时约 15,915–18,411 个测试（均值约 16,800 个）；按每测试约 180,735 字节、12.1 个文件外推，10 小时结果约 2.6–3.1 GiB（均值约 2.8 GiB）、约 20.3 万个文件；按 b600 候选 5/864 tests 线性外推约 97 条候选（仅量级参考，未计去重/饱和，不作为预测结论）。
- 成本结论：单次 10 小时运行墙钟约 10.1–10.3 小时（预算 36,000 秒 + 启动/收尾开销，参考 b600 超额 1.2%–4.9%、b1800 超额 0.7%），需预留 ≥12 小时超时窗口；磁盘预留 5 GiB 以上；LLM token 成本 0；本地电费与人工 triage 时间未实测，triage 视候选数量可能需数小时至更久。注意 24 逻辑 CPU/16.9 GB RAM 下当前仅 6.1 GB 可用内存，峰值内存未记录、待运行前用 `docker stats` 确认。
- 本段仅追加日志，未提交/推送；无实验运行。


## 2026-12-27 默认 216 API 池 1800 秒缩放验证单次运行

- 依据：用户在“评估单次运行 10 小时的成本”后指示“先用现有默认池配置跑 1 次 1800 秒或 3600 秒的缩放验证；那先试试这个吧”；执行 1 次 1800 秒（未运行 3600 秒或 10 小时，无 LLM API/GPU 调用、无外部网络写操作）。
- 运行命令：`mkdir -p results/default_api_b1800 && MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-default_api_b1800 -e PYTHONPATH=/hook -e ARRAYDIFF_COMPARE_FIX=1 --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' --mount 'src=D:/paper reproduction/arraydiff-l3/results/default_api_b1800,target=/target,type=bind' arraydiff-numpy-222-1264 -b 1800 -i 6 -m 16 -r /target > results/default_api_b1800_run.log 2>&1`（与既有默认池 b600 相同配置：默认 216 API 池、统一比较器修复、未启用 FFT 扩展）。
- 运行结果：退出码 `0`；运行 ID `ga_Wi0ZKd1G`；`reports/statistics.csv` 为 `round=41, time=1809.25, max_pop=16, budget=1800, test_count=713, invalid_test_count=54`。结果目录 169 MiB、8,797 个文件；1,426 个 `result.txt` 中 `1`=1,315、`0`=111；54 个 invalid tests 中 52 个两侧错误消息相同（40 `Singular matrix`、4 `Series must have maximum degree of at least 1.`、4 `array must not contain infs or NaNs`、3 `All-NaN slice encountered`、1 `Integers to negative integer powers are not allowed.`），另 2 个两侧均报错但错误消息不同（`lcm` 类型循环 vs `Singular matrix`、`ediff1d` dtype 兼容 vs `Singular matrix`），均不是候选差异。
- API 覆盖：扫描 a-side 713 个 `test_*.py`，见到 208 个名称，覆盖官方清单 202/214（94.4%），清单外 6 个（`amax/amin/conjugate/less_equal/tri/unique`）；未覆盖 12 个（`bincount/corrcoef/divide/histogram/linalg.eig/linalg.svd/linalg.tensorinv/row_stack/sinc/split/swapaxes/tensordot`）。覆盖数处于既有 b600 三次 200/203/200（93.5%–94.9%）范围内。
- 候选差异：`reports/bugs/bugs.csv` 共 16 条候选，分类为 `diagflat` 7、`delete` 5、`trunc` 3、`reciprocal`（经 `np.ceil`）1；前 3 类与既有默认池 b600 的已知类别一致（`diagflat` 对应 #16477/#27783、`delete` 对应 #28824、`trunc` 对应 PR #26766），无新根因类别、不产生新确认 bug。第 4 类候选 `ch_3IVce73U`（round 27，`np.reciprocal(a2259)`，`a2259=np.ceil(np.argmax(a354))`）经 a/b `result_arrays.npz` 对比仅 `a2259/a4939/a4988` 三处 dtype 差异：2.2.2 为 `int64` 且 `np.reciprocal(0)` 得到 `-9223372036854775808`，1.26.4 为 `float64` 且得到 `inf`；容器内两环境复核 `np.ceil(np.argmax(...))` 在 2.2.2 保持 `int64`、1.26.4 返回 `float64`，归入与 `np.trunc` 相同的 NumPy 2.1 `floor/ceil/trunc` 整数输入循环/API 变更（PR #26766，非 bug）。
- 缩放对比（对照默认池 b600 三次均值 288 tests、616.53s、1.67 候选）：b1800 测试数 2.48 倍、轮次 2.56 倍、耗时 2.93 倍；测试速率 0.3941 tests/s 较 b600 均值 0.4671 tests/s 低约 15.6%（按 b600 速率线性预测 840.8 tests，实际 713，偏低约 15.2%），每测试结果占用约 0.237 MiB、12.34 个文件（b600 约 0.18 MiB/测试）。据此修正 10 小时线性外推约为 14,187 tests、816 轮、3.28 GiB、17.5 万文件、约 318 条原始候选（较此前按 b600 推得的 16,817 tests/约 97 候选偏低测试数、偏高候选数；候选高度重复于已知类别，实际 triage 量需按去重后类别计，不作预测结论）。
- 文档与状态：未修改实验主统计（37 次有效运行口径不变）、未改代码、未改官方 artifact；本次仅追加本日志，尚未提交/推送。


## 2026-12-28 默认 216 API 池 36000 秒（10 小时）单次运行启动

- 依据：用户执行“那开始 10 小时吧”；当前本地时间为 2026-12-28 08:42 +08:00。无 LLM API/GPU 调用、无外部网络写操作。
- 启动前状态：`git status --short` 仅显示既有 `M notes/command-log.md`；`results/default_api_b36000` 不存在；未发现同名容器。首次检查时 Docker Desktop 未运行，已用 `powershell.exe -NoProfile -Command "Start-Process 'C:\Program Files\Docker\Docker\Docker Desktop.exe'"` 启动并等待 `docker info` 就绪（Docker 29.10.2 Docker Desktop）。
- 运行命令（与 b600/b1800 默认池配置一致；使用 detached 方式且未加 `--rm`，便于运行后通过 `docker logs` 导出日志）：`mkdir -p results/default_api_b36000 && MSYS_NO_PATHCONV=1 docker run -d --name arraydiff-default-api_b36000 -e PYTHONPATH=/hook -e ARRAYDIFF_COMPARE_FIX=1 --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' --mount 'src=D:/paper reproduction/arraydiff-l3/results/default_api_b36000,target=/target,type=bind' arraydiff-numpy-222-1264 -b 36000 -i 6 -m 16 -r /target`。
- 启动结果：容器 ID `e49db7a7aa64`，镜像 `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`（`arraydiff-numpy-222-1264:latest`）；`docker inspect` 显示 `running`，StartedAt `2026-12-28T00:42:43.409442987Z`（即本地 08:42:43 +08:00）；运行目录 `results/default_api_b36000/ga_D20FRsiD`；日志确认 `budget: 36000 seconds`、`MOSA`、`input requirement aware: True`、`[arraydiff-hook] non-finite array comparison fix enabled`，已进入 `round 0`。
- 预计结束：按 36000 秒预算和既有 0.7%–4.9% 收尾超额估计，约在 2026-12-28 18:43–19:05 +08:00 结束；尚未完成，统计与候选结果待结束后汇总。本次仅追加本日志，尚未提交/推送。


## 2026-12-28 默认 216 API 池 36000 秒（10 小时）单次运行结果汇总

- 依据：用户执行“需要，继续汇总”；本次只做运行结果只读分析、Docker 两版本最小探针与文档/triage 更新，无新增长时间实验、无 LLM API/GPU 调用、无外部网络写操作。冻结的 37 次有效运行主统计、代码与官方 artifact 均未改动。
- 运行完成状态：容器 `arraydiff-default-api_b36000`（ID `e49db7a7aa64`）于 StartedAt `2026-12-28T00:42:43.409442987Z` 启动，本地 2026-12-28 18:43:17 +08:00 完成，退出码 `0`；`reports/statistics.csv` 为 `round=599, time=36031.78, max_pop=16, budget=36000, test_count=10199, invalid_test_count=1871`。日志已通过 `docker logs arraydiff-default-api_b36000 > results/default_api_b36000_run.log 2>&1` 导出（约 107 KiB），尾部为 `doing report works...`；容器为 detached 运行且未加 `--rm`，运行结束后导出了日志；用户随后要求清理容器，已执行 `docker rm arraydiff-default-api_b36000` 并确认移除。
- 结果规模：Python `os.walk` 统计 `results/default_api_b36000/` 共 126,857 个文件、4,460.2 MiB（4.36 GiB）；平均每测试约 0.448 MiB、12.44 个文件。`reports/bugs/` 约 9.6 MiB，各轮次目录约 2.5–3.0 MiB。
- 测试结果对分布（10,199 个测试）：`result.txt` 对 `(1,1)=8283`、`(0,0)=1871`（invalid tests）、`(1,0)=44`、`(0,1)=1`；单侧错误共 45 条，与候选表中 45 条 `error_trigger` 行完全对应（候选类型计数：`shape` 39、`array_data` 1、`error_trigger` 45，共 85 条）。
- Invalid tests（1,871）：1,705 条两侧错误消息完全相同，166 条两侧均报错但消息不同（38 种错误对）。两侧相同的主要为 `Singular matrix` 1,147、`Series must have maximum degree of at least 1.` 391、`array must not contain infs or NaNs` 113、`All-NaN slice encountered` 12、casting float64→int64 safe 11、negative integer powers 8、scalar safe casting 7、ufunc clip/maximum/minimum/invert casting 5/4/3/2 等；两侧不同的主要为 `Singular matrix`(A) vs `solve1` size 2 mismatch(B) 60、`Series...` vs `solve1` size 2 43、`Singular` vs trunc casting 18、`Singular` vs `solve` has 1 15、`array must not contain infs or NaNs` vs `solve1` 4、`Series` vs `solve` 3，另有 `solve1` size 3/5、trunc、gcd/lcm、ediff1d 等组合。所有 invalid tests 两侧均报错，按统一比较器口径不计为候选差异。
- 候选根因分类（`reports/bugs/bugs.csv` 85 条，全部有 `reports/bugs/ch_*_minimal/` 最小测试）：归为 5 个根因类别，均已对照最小测试和两版本行为复核；新确认 bug 数为 0，不新增新 bug triage，新增 1 份 API 变更 triage 记录（见下）。
  - `np.diagflat` 25 条：22 条直接 shape 差异，另有 3 条下游错误 `ch_ie6e9T2N`（`np.nanmean` axis 1 越界）、`ch_XIWMHMA3`（`np.std` axis 1 越界）、`ch_1k86JORA`（`np.cross` axisa axis 1 越界），根因均为 1.26.4 对标量输入返回 0-D 而 2.2.2 返回 `(2,2)`/`(3,3)`/`(4,4)`；已知上游 [numpy/numpy#16477](https://github.com/numpy/numpy/issues/16477) / [#27783](https://github.com/numpy/numpy/issues/27783)，2.x 已修复（PR #27807）。
  - `np.delete` 16 条：13 条直接 shape 差异，另有 3 条下游错误 `ch_IGHE2rU5`（`np.diff` 要求至少 1 维）、`ch_7XOYZ84b`（`np.matmul` operand 1 为 0 维）、`ch_ZBehSPUN`（`np.stack` 输入 shape 不一致），根因均为 1.26.4 对标量输入返回 0-D 而 2.2.2 返回空数组；已知上游 [numpy/numpy#28824](https://github.com/numpy/numpy/issues/28824)，2.x 已修复，1.x 不计划修复。
  - `np.trunc` 12 条：9 条直接 `error_trigger`（`np.trunc(a, out=int_out)`，1.26.4 float64→int64 casting 失败，含 1 条 `float16` 输入 `ch_TwxRijy9`；直接调用案例如 `ch_hm5S6hKM`），另有 3 条下游 `ch_KG44L531`（`np.left_shift`）、`ch_z85mgg6n`（`np.packbits`）、`ch_3OVvg558`（`np.gcd`）；根因为 NumPy 2.1 有意 API 变更 PR [#26766](https://github.com/numpy/numpy/pull/26766)（整数/布尔输入保持整数 dtype）。
  - `np.ceil` 2 条：`ch_IF5jSiG7` 为 `array_data` 差异（`np.remainder(a192164, a253858)`，`a253858=np.ceil(a189751)`；2.2.2 的 `ceil(int64)` 保持 int64，1.26.4 变 float64；两侧 `a253858` 分别 `int64 array(0)` vs `float64 array(0.)`，最终 `a1542596` 分别 `[[0,0,0,0]]` int64 vs `[[nan,nan,nan,nan]]` float64）；`ch_foTIlfZ2` 为 `error_trigger`（`np.ediff1d` 的 `to_begin` 为 float64；2.2.2 报 incompatible dtype，1.26.4 因 `ceil` 已将 `ary` 变 float64 而成功）。同样归入 PR `#26766`，非缺陷。
  - `np.linalg.solve` 30 条：22 条 `solve1` 单侧错误（如 `ch_88eQMfjk` 2.2.2 返回 `(1,1,4)`、1.26.4 报 `solve1` core dimension mismatch）、4 条 `solve` 维数单侧错误（如 `ch_n8n5AjuB` 2.2.2 返回 `(2,1)`、1.26.4 报 `solve` requires 2 dimensions）、4 条 shape 差异（如 `ch_yxF2yE0X` 2.2.2 返回 `(1,1,1)`、1.26.4 返回 `(1,1)`）；30 条均直接调用 `np.linalg.solve`，不依赖 diagflat/delete/trunc/ceil。两版本探针复核：`solve(ones((1,1,1)), ones((1,1)))` 得 `(1,1,1)` vs `(1,1)`；`solve(ones((1,1,1)), ones((1,4)))` 得 `(1,1,4)` vs `ValueError solve1 ... size 4 is different from 1`；`solve(ones((2,1,1)), ones((1,)))` 得 `(2,1)` vs `ValueError solve ... requires 2`；宿主 NumPy 2.5.1 亦为 `(1,1,1)/(1,1,4)/(2,1)`。根因为 NumPy 2.0 有意 API/广播变更 [numpy/numpy#25914](https://github.com/numpy/numpy/pull/25914)（发布说明 “Removed ambiguity when broadcasting in np.solve”；2.2.2 文档 `.. versionchanged:: 2.0` 明确：仅当 `b` 恰好 1-D 才按 `(M,)` 向量处理，否则按 `(M,K)` 矩阵栈）。
- API 覆盖：官方清单 `results/default_api_b600/official_numpy_functions_216.txt` 216 行、214 个唯一 API 名；扫描 a-side 全部 10,199 个 `test_*.py` 的 `np.*` 引用，见到 209 个名称，覆盖官方清单 203/214 = 94.9%；清单外 6 个为 `amax/amin/conjugate/less_equal/tri/unique`；未覆盖 11 个为 `bincount/corrcoef/divide/histogram/linalg.eig/linalg.svd/row_stack/sinc/split/swapaxes/tensordot`。覆盖数高于 b600 三次 200/203/200 与 b1800 的 202。
- 缩放对比：
  - 默认池 b600 ×3 均值：tests 288.0、time 616.53s、rounds 16.0、raw candidates 1.67、速率 0.4671 tests/s。
  - b1800：tests 713、time 1809.25s、rounds 41、raw candidates 16、速率 0.3941 tests/s、结果 169 MiB / 8,797 文件。
  - b36000：tests 10,199、time 36,031.78s、rounds 599、raw candidates 85、速率 0.28306 tests/s、结果 4,460.2 MiB / 126,857 文件。
  - b36000 相对 b1800：耗时 19.915×、测试数 14.304×、轮次 14.61×；测试速率由 0.3941 降至 0.28306 tests/s（-28.2%，相对 b600 均值 -39.4%）；按 b1800 速率线性预测约 14,187 tests，实际 10,199，低 28.1%。候选事件率 raw candidates/tests 为 0.833%（85/10,199），b1800 为 2.24%（16/713），b600 为 0.579%（5/864）；候选高度重复于 5 个根因类别，不作 bug 产出或线性外推结论。
- Triage 与文档更新：新增 `triage/20261228-numpy-222-1264-default-solve-broadcast.md`（30 条 `np.linalg.solve`，状态“已确认（有意 API 变更，非缺陷）”，未向上游提交 issue）；更新 `triage/20261225-numpy-222-1264-default-trunc-int-out.md` 追加 10 小时运行的 `trunc` 12 条与 `ceil` 2 条证据；本日志追加本节。未新增外部 issue/评论，未改上游 issue。
- 校验与状态：`git diff --check` 退出码 0；`git status --short` 显示既有 `M notes/command-log.md`、更新后的 `M triage/20261225-numpy-222-1264-default-trunc-int-out.md` 与新增 `?? triage/20261228-numpy-222-1264-default-solve-broadcast.md`；均尚未提交/推送。Docker 容器 `arraydiff-default-api_b36000` 已按用户指示通过 `docker rm arraydiff-default-api_b36000` 清理并确认移除；日志已导出且保留。


## 2026-12-28 10 小时结果同步进主报告与交接文档

- 依据：用户要求“把 10 小时结果同步进主报告和交接文档”；本次仅修改文档（`report/report.md`、`README.md`、`SUMMARY.md`、`notes/handoff.md`、本日志），未改代码、实验数据、37 次有效运行主统计或官方 artifact；无 LLM API/GPU 调用、无外部网络写操作。
- 同步内容：主报告更新顶部状态/日期、§0 边界与结果口径、§0.1 汇总表、§1.2 L3+ 目标、§4.6 运行配置与容器时间线、§5.4 结果表与脚注、新增 §5.6.1 完整 10 小时结果（10,199 tests、1,871 invalid、结果对 8283/1871/44/1、85 条 raw candidates = shape 39/array_data 1/error_trigger 45、invalid 1,705 同错 + 166 异错/38 种错误对、5 类根因 `diagflat` 25/`delete` 16/`trunc` 12/`ceil` 2/`solve` 30、新确认 bug 0、覆盖 203/214=94.9%、b1800/b36000 缩放对比与 triage 链接、明确非论文原 5 框架对/5 模型 10 小时全量复现）、§6.1/§8.2/§8.3/§9/§10.2.8/§10.3/附录 A/附录 B；`README.md` 更新边界、一页总表、已完成内容、默认池缩放小节与 triage 计数（10 条）；`SUMMARY.md` 更新日期、正反结论、矩阵行、§2.1/§3.1/§4；`notes/handoff.md` 更新 §9 标题为 2026-12-28、追加 10 小时结果与缩放进度、更新下一步。
- 关键数字口径核对：10 小时运行 ID `ga_D20FRsiD`（容器 `e49db7a7aa64`，2026-12-28 08:42:43–18:43:17 +08:00，退出码 0，`round=599, time=36031.78, max_pop=16, budget=36000, test_count=10199, invalid_test_count=1871`，126,857 文件/4,460.2 MiB）；b1800 运行 ID `ga_Wi0ZKd1G`（713 tests、41 rounds、54 invalid、16 raw candidates，8,797 文件/169 MiB）；b36000 相对 b1800 时间 19.915×、测试数 14.304×、轮次 14.61×、速率 -28.2%（相对 b600 均值 -39.4%）；上述数字与已提交的 `3fecd4f` 及本地结果一致。37 次有效运行主统计（9,483 tests、69 candidates）保持不变；默认 216 API 池 b600 三次均值仍为 288.0 tests/616.53s/1.67 candidates。
- 校验：`git diff --check` 退出码 0；残留旧口径关键词扫描（`9 条 triage`、`Triage 记录共 9 条`、`Triage 共形成 9 条`、`仅 b100/b600/b1800`、`默认 216 API 池 3 次`、`共 9 条`、`9 条记录`）在 `README.md`、`SUMMARY.md`、`report/report.md`、`notes/handoff.md` 中无命中；`b36000|ga_D20FRsiD|e49db7a7aa64` 在四份文档共 42 处；`git diff --stat` 为 4 个文档 114 insertions(+), 44 deletions(-)（不含本日志追加）。本次同步尚未提交/推送。


## 2026-12-28 默认 216 API 池 b1800 追加 3 次重复与结果汇总

- 依据：用户指示“先做 3 次 b1800 重复吧”；在既有默认池 b1800 原始 1 次（`results/default_api_b1800`，`ga_Wi0ZKd1G`）之后，按相同配置顺序追加 repeat2–repeat4；无 LLM API/GPU 调用、无外部网络写操作，未改官方 artifact、未改 37 次有效运行主统计。
- 运行命令（等价顺序循环；实际按 repeat2–4 逐个执行，状态日志记录 START/END/exit）：
```bash
cd "D:/paper reproduction/arraydiff-l3"
for tag in default_api_b1800_repeat2 default_api_b1800_repeat3 default_api_b1800_repeat4; do
  mkdir -p "results/$tag"
  echo "START $tag $(date --iso-8601=seconds)" >> results/default_api_b1800_repeats_run_status.log
  MSYS_NO_PATHCONV=1 docker run --rm --name "arraydiff-${tag}" \
    -e PYTHONPATH=/hook -e ARRAYDIFF_COMPARE_FIX=1 \
    --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
    --mount "src=D:/paper reproduction/arraydiff-l3/results/$tag,target=/target,type=bind" \
    arraydiff-numpy-222-1264 -b 1800 -i 6 -m 16 -r /target \
    > "results/${tag}_run.log" 2>&1
  code=$?
  echo "END $tag $(date --iso-8601=seconds) exit=$code" >> results/default_api_b1800_repeats_run_status.log
done
```
- 状态日志实际内容（`results/default_api_b1800_repeats_run_status.log`）：
```text
START repeat2 2026-12-28T19:00:10+08:00
END repeat2 2026-12-28T19:31:04+08:00 exit=0
START repeat3 2026-12-28T19:31:04+08:00
END repeat3 2026-12-28T20:07:14+08:00 exit=0
START repeat4 2026-12-28T20:07:14+08:00
END repeat4 2026-12-28T20:38:04+08:00 exit=0
```
- 运行结果（均退出码 0；容器均使用 `--rm`，批次结束后 `docker ps -a` 为空）：
  - repeat2 `ga_yuAT26EZ`：`round=36, time=1848.18, max_pop=16, budget=1800, test_count=628, invalid_test_count=56`；7,690 个文件 / 133.1 MiB；5 条 raw candidates（delete `ch_C6U77LKi`、`ch_AR5t7i85`、`ch_VjgNKMQY`、`ch_p78k1y78`；diagflat `ch_n6rPhMma`，`k=-1`）。
  - repeat3 `ga_9p2KQA3v`：`round=28, time=2168.30, max_pop=16, budget=1800, test_count=492, invalid_test_count=36`；6,011 个文件 / 81.7 MiB；4 条 raw candidates（delete `ch_1z8R1426`、下游 stack `error_trigger` `ch_33swfrO3`；diagflat `ch_t5737cL1`、`ch_Ym3r6B28`）。
  - repeat4 `ga_zz2MSh11`：`round=37, time=1848.03, max_pop=16, budget=1800, test_count=645, invalid_test_count=54`；7,907 个文件 / 111.6 MiB；7 条 raw candidates（delete `ch_eX10J3EU`、`ch_S6hX09el`；diagflat `ch_N6OlYGvl`，`k=1`；trunc 下游 lcm `ch_7QlZw4Jq`；solve `ch_BeSntXR5`、`ch_M5dNjTj7`；ldexp `ch_fqEwHQuB`）。
- 4 次 b1800 汇总（原始 1 次 + 3 次重复；样本标准差 `ddof=1`）：测试 619.50 ± 92.59（492–713）、墙钟 1918.44 ± 167.58 秒（1809.25–2168.30）、轮次 35.50 ± 5.45（28–41）、invalid 50.00 ± 9.38（36–56）、raw candidates 8.00 ± 5.48（4–16）、测试速率 0.32745 ± 0.07110 tests/s（CV 21.7%，范围 0.22691–0.39409）；合计 2,478 tests、142 rounds、200 invalid、32 raw candidates。逐次速率 0.39409 / 0.33979 / 0.22691 / 0.34902 tests/s；逐次 invalid 占比 7.57% / 8.92% / 7.32% / 8.37%。
- 结果对：原始 `(0,0)=54, (1,0)=3, (1,1)=656`；repeat2 `(0,0)=56, (1,1)=572`；repeat3 `(0,0)=36, (1,0)=1, (1,1)=455`；repeat4 `(0,0)=54, (1,0)=1, (1,1)=590`。invalid 合计 200 = 193 两侧同错 + 7 两侧不同错（各次同/异错：54=52+2、56=54+2、36=36+0、54=51+3）；同错主要为 `Singular matrix`（40/46/30/44）、`Series must have maximum degree of at least 1.`（4/5/5/5）、`array must not contain infs or NaNs`（4/2/1/0）、`All-NaN slice encountered`（3/0/0/1）；异错含 `Singular matrix` 对 lcm intern loop、`to_begin` dtype 对 `Singular matrix`、`Singular matrix` 对 solve 0 维/维度不足、`Series...` 对 `right_shift` unsupported 等；两侧均报错，均不计候选。
- 候选根因（4 次共 32 条，新确认 bug 0）：`np.delete` 13（5/4/2/2，#28824）、`np.diagflat` 11（7/1/2/1，#16477/#27783）、`np.trunc`/`np.ceil` 5（原始 4 = trunc 3 + ceil 1；repeat4 `ch_7QlZw4Jq` 为 trunc 下游 lcm；PR #26766 有意 API 变更）、`np.linalg.solve` 2（repeat4 `ch_BeSntXR5`：`a723=np.nanargmin(..., keepdims=True)`、`solve(a723,a237)`；`ch_M5dNjTj7`：`a724=np.invert(a723)`、`solve(a724,a2033)`；shape `(1,1,1)` vs `(1,1)`，PR #25914）、`np.ldexp` 1（repeat4 `ch_fqEwHQuB`，见下）。
- `np.ldexp` 核实：最小测试位于 `results/default_api_b1800_repeat4/ga_zz2MSh11/reports/bugs/ch_fqEwHQuB_minimal/{a,b}/test_fqEwHQuB_minimal.py`，原始 `result_arrays.npz` 位于 `.../17/ch_fqEwHQuB/{a,b}/`，`bugs.csv` 行为 `ch_fqEwHQuB,array_data,"np.sin(a814)","",936.58`。最小路径为 `a383=np.require(np.full((),-1,dtype="int64"))`、`a808=np.argsort(np.conjugate(np.logaddexp2(a383,a45)),axis=-1,kind="stable")`（全 0 int64 `(1,4,1)`）、`a814=np.ldexp(a383,a808)`、`a1927=np.sin(a814)`：2.2.2 的 `a814` 为 float64 `-1`、`a1927` 为 float64 `-0.84147098`，1.26.4 的 `a814` 为 float16 `-1`、`a1927` 为 float16 `-0.8413`；直接探针 0 维+1 维分别 float64/float16，0 维+0 维两侧均 float64；宿主 NumPy 2.5.1 与 2.2.2 一致（float64）。Docker 最小复现命令见 `triage/20261228-numpy-222-1264-default-ldexp-promotion.md`（2.2.2/1.26.4 环境 `--network none`）。归类为 NumPy 2.0 NEP 50 类型提升设计差异、非缺陷；1.26.4 选择 float16 循环的底层原因未逐行核对（待确认）；检索到 `numpy/numpy#29182`（“BUG: incorrect promotion for Python integer inputs in `ldexp`”）与 PR `#29597`，但仅来自 WebSearch 摘要（未直接访问 GitHub API 核实状态），输入形态为 Python 整数、与本候选不同，未提交上游 issue。
- API 覆盖（宿主只读扫描 a-side `* /ch_*/a/test_*.py`，正则 `\bnp\.([A-Za-z_][A-Za-z0-9_.]*)`，排除常量并对清单外点名回退首段）：逐次 202/214、203/214、202/214、202/214（均值 202.25 ± 0.50）；并集 203/214（94.9%），与 10 小时单次相同；4 次均未覆盖 11 个：`bincount`、`corrcoef`、`divide`、`histogram`、`linalg.eig`、`linalg.svd`、`row_stack`、`sinc`、`split`、`swapaxes`、`tensordot`（`linalg.tensorinv` 仅在 repeat2 出现）；清单外名称每次均为 `amax`/`amin`/`conjugate`/`less_equal`/`tri`/`unique`。
- 缩放对比更新：b600 3 次均值 288.00 tests、616.53 s、16.00 rounds、1.67 raw candidates/次、0.4671 tests/s；b1800 4 次均值 619.50 tests、1918.44 s、35.50 rounds、8.00 raw candidates/次、0.32745 ± 0.07110 tests/s；b36000 单次 10,199 tests、36,031.78 s、599 rounds、85 raw candidates、0.28306 tests/s。b36000 相对原始 b1800 耗时 19.915×、测试数 14.304×、轮次 14.61×、速率 -28.2%；相对 b1800 4 次均值耗时 18.782×、测试数 16.463×、轮次 16.873×、速率 -13.6%；相对 b600 均值 -39.4%。b36000 速率位于 b1800 4 次范围 0.22691–0.39409 内，b1800 自身方差较大，不能把原始单次 -28.2% 直接解读为确定的长预算减速；raw candidate 率 b1800 合计 1.291%、b36000 0.833%，均高度重复于已知根因。
- 文档与 triage 更新：新增 `triage/20261228-numpy-222-1264-default-ldexp-promotion.md`（11 条 triage 中已确认 6 条、已提交 1 条、非缺陷 1 条、待确认 3 条），更新 `triage/20261225-numpy-222-1264-default-delete-diagflat.md`、`triage/20261225-numpy-222-1264-default-trunc-int-out.md`、`triage/20261228-numpy-222-1264-default-solve-broadcast.md` 追加 b1800 重复证据；同步更新 `report/report.md`、`README.md`、`SUMMARY.md`、`notes/handoff.md` 与本日志（含 b1800 ×4 汇总、方差与缩放口径、32 条 raw candidates 根因、`np.ldexp` 记录）；未改动官方 artifact、代码或 37 次主统计。本次文档更新尚未提交/推送。
- 校验：四份 b1800 `statistics.csv` 与 `bugs.csv` 逐次重读确认 `round/time/test_count/invalid_test_count` 与候选行 16/5/4/7 一致；状态日志 START/END/exit 与文档一致；新 triage 文件引用的最小测试与原始 `result_arrays.npz` 路径存在；`git diff --check` 退出码 0；`git status --short` 显示 `M README.md`、`M SUMMARY.md`、`M notes/command-log.md`、`M notes/handoff.md`、`M report/report.md`、3 个既有 triage 文件修改与 `?? triage/20261228-numpy-222-1264-default-ldexp-promotion.md`；均尚未提交/推送。无 LLM/GPU 调用，未改代码/官方 artifact/37 次主统计。

## 2026-12-28 默认 216 API 池 b1800 再追加 2 次重复（repeat5、repeat6）

- 依据：用户指示“再跑 2 次 b1800 重复吧”；在原始 + repeat2–4（共 4 次完成并提交 `57c4343`）之后，按相同默认池配置顺序追加 repeat5、repeat6；无 LLM API/GPU 调用、无外部网络写操作，未改官方 artifact、未改代码、未改 37 次有效运行主统计。
- 运行命令（实际按 repeat5、repeat6 顺序循环执行；`--rm`，状态日志记录 START/END/exit）：
```bash
cd "D:/paper reproduction/arraydiff-l3"
for tag in default_api_b1800_repeat5 default_api_b1800_repeat6; do
  mkdir -p "results/$tag"
  echo "START $tag $(date --iso-8601=seconds)" >> results/default_api_b1800_repeats_run_status.log
  MSYS_NO_PATHCONV=1 docker run --rm --name "arraydiff-${tag}" \
    -e PYTHONPATH=/hook -e ARRAYDIFF_COMPARE_FIX=1 \
    --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
    --mount "src=D:/paper reproduction/arraydiff-l3/results/$tag,target=/target,type=bind" \
    arraydiff-numpy-222-1264 -b 1800 -i 6 -m 16 -r /target \
    > "results/${tag}_run.log" 2>&1
  code=$?
  echo "END $tag $(date --iso-8601=seconds) exit=$code" >> results/default_api_b1800_repeats_run_status.log
done
```
- 状态日志实际内容（`results/default_api_b1800_repeats_run_status.log` 末尾 4 行）：
```text
START default_api_b1800_repeat5 2026-12-28T21:17:59+08:00
END default_api_b1800_repeat5 2026-12-28T21:48:59+08:00 exit=0
START default_api_b1800_repeat6 2026-12-28T21:48:59+08:00
END default_api_b1800_repeat6 2026-12-28T22:19:41+08:00 exit=0
```
- 运行结果（均退出码 0；容器均 `--rm`，批次结束后 `docker ps -a` 为空）：
  - repeat5 `ga_cJNpzrbr`：`round=39, time=1851.43, max_pop=16, budget=1800, test_count=679, invalid_test_count=55`；149.8 MiB / 8,347 文件（`du -sk` 计算）；12 条 raw candidates。
  - repeat6 `ga_5z7ShD1a`：`round=33, time=1840.71, max_pop=16, budget=1800, test_count=577, invalid_test_count=46`；118.1 MiB / 7,075 文件；7 条 raw candidates。
- repeat5 计数差异：`statistics.csv` 记 `test_count=679`，但磁盘实际 678 对 `ch_*` 结果（678 对均有 a/b `result.txt`；round 0 有 33 个、round 2 有 16 个、其余 37 轮各 17 个，合计 678），差 1。阅读官方 `artifact/extracted/array_diff_artifact/code/ga/base.py`：在检查 `len(c1.statements.statements) != 0` / `c2` 之前先执行 `self.test_count += 2`，可能计入被丢弃/未执行的空语句染色体；与差 1 现象一致，但具体被丢弃染色体未追踪，标“待确认/官方计数口径”。汇总沿用 `statistics.csv` 统计，同时报告磁盘 678 对，不改官方代码。
- 6 次 b1800 汇总（原始 + repeat2–6；样本标准差 `ddof=1`）：测试 622.33 ± 78.76（492–713，合计 3,734）、墙钟 1894.32 ± 135.12 秒（1809.25–2168.30，合计 11,365.90）、轮次 35.67 ± 4.63（28–41）、invalid 50.17 ± 7.81（36–56，合计 301）、raw candidates 8.50 ± 4.59（4–16，合计 51）、测试速率 0.33167 ± 0.05797 tests/s（CV 17.5%，范围 0.22691–0.39409，合计口径 0.32853）。逐次速率 0.39409 / 0.33979 / 0.22691 / 0.34902 / 0.36674 / 0.31347 tests/s；逐次 invalid 占比 7.57% / 8.92% / 7.32% / 8.37% / 8.10% / 7.97%。
- 结果对：原始 `(0,0)=54,(1,0)=3,(1,1)=656`；repeat2 `(0,0)=56,(1,1)=572`；repeat3 `(0,0)=36,(1,0)=1,(1,1)=455`；repeat4 `(0,0)=54,(1,0)=1,(1,1)=590`；repeat5 统计 679 但存储 678：`(0,0)=55,(1,0)=3,(1,1)=620`；repeat6 `(0,0)=46,(1,0)=1,(1,1)=530`。存储合计 `(1,1)=3423,(1,0)=9,(0,0)=301` = 3,733 对；加 repeat5 统计计数但未存储的 1 个测试为 3,734。
- invalid 分布（仅 `(0,0)` 共 301 = 292 两侧同错 + 9 两侧不同错）：各次同/异错 52+2、54+2、36+0、51+3、54+1、45+1。292 条同错中 `Singular matrix` 221、`Series must have maximum degree of at least 1.` 52、`array must not contain infs or NaNs` 12、`All-NaN slice encountered` 4、负整数幂 1、`lcm` Int64/Float64 1、float64→int64 safe cast 1（逐次 Singular 40/46/30/44/28/33；Series 4/5/5/5/23/10；infs 4/2/1/0/3/2；All-NaN 3/0/0/1/0/0）。9 条异错含 `Singular matrix` 对 solve operand-1 not enough dimensions（2 条）、`Series...` 对 solve operand-1 not enough dimensions、`Singular matrix` 对 0 维数组、`Singular matrix` 对 trunc same_kind casting、`Singular matrix` 对 lcm Int64/Float64、`Singular matrix` 对 lcm Float64/Int64、`to_begin` dtype 对 `Singular matrix`、`Series...` 对 `right_shift` unsupported；repeat5 异错 1 条为 `Series...` 对 solve operand-1 not enough dimensions，repeat6 异错 1 条为 `Singular matrix` 对 trunc casting。两侧均报错，均不计候选。
- 候选根因（6 次共 51 条，新确认 bug 0）：`np.delete` 24（逐次 5/4/2/2/6/5，#28824；repeat5 直接 shape `ch_0j43TeLi`/`ch_FtbISCjY`/`ch_93DayEQu`/`ch_KtwffhL6`/`ch_wh10XM3Z` + 下游 `ch_6hSpwO6P`：`a595=np.log(np.dot(...))` 为 `np.float64(-inf)` 标量，`a1147=np.delete(a595,0)` 在 2.2.2 为 `(0,)`、1.26.4 为 0 维标量，下游 `np.dstack` 维度错误；repeat6 `ch_QYcixDp5`/`ch_JT22LZoH`/`ch_ZPqQM0Ew`/`ch_Qf7TAMQf`/`ch_a38qH2NP`）；`np.diagflat` 16（逐次 7/1/2/1/4/1，#16477/#27783；repeat5 `ch_P4spEQ1U` k=1、`ch_46BZxY9Z` k=-3、`ch_c5Pa339W` k=-1、`ch_CCy63r2y` k=1；repeat6 `ch_O6x3f8kJ` k=-2）；`np.trunc`/`np.ceil` 6（trunc 5 + ceil 1；repeat6 `ch_mXkN46MT` 为 `np.diagonal` int64 `(2,1)` 后 `np.trunc` 2.2.2 int64 vs 1.26.4 float64，下游 `np.invert` int64 vs TypeError；repeat5 0；#26766）；`np.linalg.solve` 4（repeat4 2 + repeat5 `ch_CA8Oxk1h`/`ch_jgV1v6VR`：a `(1,1,1)`、b `(1,)`，2.2.2 返回 `(1,1)` vs 1.26.4 operand-1 not enough dimensions；repeat6 0；PR #25914）；`np.ldexp` 1（仅 repeat4 `ch_fqEwHQuB`，repeat5/6 无新增；NEP 50 类型提升设计差异，非缺陷；总计口径不变）。
- Docker 探针（`--network none`，2.2.2 vs 1.26.4）：`np.delete(np.float64(-inf),0)` 返回 `(0,)` vs 0 维标量，下游 `np.dstack` 成功 vs 失败；`np.linalg.solve(ones((1,1,1),int64), array([0],int64))` 返回 `(1,1)` vs `ValueError` operand-1 not enough dimensions；`np.trunc(int64 数组)` 返回 int64 vs float64，`np.invert` int64 vs `TypeError`。
- API 覆盖（宿主只读扫描 a-side `*/ch_*/a/test_*.py`，正则与既有口径一致）：6 次分别 202/214、203/214、202/214、202/214、203/214、203/214（均值 202.50 ± 0.55，94.6% ± 0.26 个百分点），并集 203/214（94.9%）；6 次均未覆盖 11 个：`bincount`、`corrcoef`、`divide`、`histogram`、`linalg.eig`、`linalg.svd`、`row_stack`、`sinc`、`split`、`swapaxes`、`tensordot`（`linalg.tensorinv` 在 repeat2、repeat5、repeat6 出现，3/6）；清单外名称每次均为 `amax`/`amin`/`conjugate`/`less_equal`/`tri`/`unique`。
- 缩放对比更新：b600 3 次均值 288.00 tests、616.53 s、16.00 rounds、1.67 raw candidates/次、0.4671 tests/s；b1800 6 次均值 622.33 tests、1894.32 s、35.67 rounds、8.50 raw candidates/次、0.33167 ± 0.05797 tests/s；b36000 单次 10,199 tests、36,031.78 s、599 rounds、85 raw candidates、0.28306 tests/s。b36000 相对原始 b1800 耗时 19.915×、测试数 14.304×、轮次 14.61×、速率 -28.2%；相对 b1800 6 次均值耗时 19.021×、测试数 16.388×、轮次 16.794×、速率 -14.7%（按 6 次均值速率线性预测约 11,952 tests，实际 10,199 低 14.7%）；相对 b600 均值 -39.4%。b36000 速率仍位于 b1800 6 次范围 0.22691–0.39409 内（CV 17.5%），不宜解读为确定的长预算减速；raw candidate 率 b1800 6 次合计 1.366%（51/3,734）、b36000 0.833%，均高度重复于已知根因，不能当 bug 产出率或线性外推依据。
- 文档与 triage 更新：`report/report.md` 修正缩放预测算术（约 11,952 tests / 低 14.7%）并同步 repeat5/6 全部统计；更新 `README.md`、`SUMMARY.md`、`notes/handoff.md`（修正此前 commit 状态措辞并追加本条）与本日志；在 `triage/20261225-numpy-222-1264-default-delete-diagflat.md`、`triage/20261225-numpy-222-1264-default-trunc-int-out.md`、`triage/20261228-numpy-222-1264-default-solve-broadcast.md`、`triage/20261228-numpy-222-1264-default-ldexp-promotion.md` 追加 repeat5/6 证据；triage 状态均不变（11 条：已确认 6、已提交 1、非缺陷 1、待确认 3），新确认 bug 0。
- 校验（下一步执行）：重读 6 份 b1800 `statistics.csv`/`bugs.csv` 与文档数值；状态日志 START/END/exit；扫描文档过期 4 次/32 条/619.50/18.782/16.463/13.6% 等旧口径；`git diff --check`；`git status --short`。本次文档更新尚未提交/推送，未改代码/官方 artifact/37 次主统计，无 LLM/GPU 调用。

## 2026-12-28 repeat5/6 文档更新提交并推送

- 依据：用户指示“提交并推送这些文档更新、”。
- 提交前检查：`git status --short` 显示 9 个已修改文件（`README.md`、`SUMMARY.md`、`notes/command-log.md`、`notes/handoff.md`、`report/report.md` 与 4 份 triage）；`git diff --stat` 为 9 files changed, 132 insertions(+), 78 deletions(-)；`git diff --check` 退出码 0。
- 提交：将上述 9 个文件加入暂存区并提交，提交 `80eba5c`（`Document two more b1800 repeats and six-run scaling stats`）；提交后 `git status --short` 为空。
- 推送：`git push` 成功（`57c4343..80eba5c  main -> main`）；随后在 `notes/handoff.md` 将 repeat5/6 文档状态更新为已提交并推送 `80eba5c`，并在本日志追加本条记录（将另行提交并推送）。
- 边界：未改代码、官方 artifact、实验数据或 37 次主统计；无 LLM/GPU 调用。


## 2026-12-28 默认 216 API 池 b900 单次缩放运行

- 依据：用户指示“跑一次 b900 吧”（此前说明 7200 秒时间不够、询问 30 分钟内可做什么）；在默认 216 API 池、无 FFT 扩展配置下执行单次 900 秒预算 CPU 差分运行，不计入既有 37 次主统计或 b1800 6 次重复统计，无 LLM/GPU 调用。
- 实际执行命令（Git Bash）：
  ```bash
  cd "D:/paper reproduction/arraydiff-l3"
  mkdir -p results/default_api_b900
  echo "START default_api_b900 $(date --iso-8601=seconds)" >> results/default_api_b900_run_status.log
  MSYS_NO_PATHCONV=1 docker run --rm --name arraydiff-default-api_b900 \
    -e PYTHONPATH=/hook -e ARRAYDIFF_COMPARE_FIX=1 \
    --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
    --mount 'src=D:/paper reproduction/arraydiff-l3/results/default_api_b900,target=/target,type=bind' \
    arraydiff-numpy-222-1264 -b 900 -i 6 -m 16 -r /target \
    > results/default_api_b900_run.log 2>&1
  code=$?
  echo "END default_api_b900 $(date --iso-8601=seconds) exit=$code" >> results/default_api_b900_run_status.log
  ```
- 状态日志 `results/default_api_b900_run_status.log` 实际内容：
  ```text
  START default_api_b900 2026-12-28T22:31:52+08:00
  END default_api_b900 2026-12-28T22:48:00+08:00 exit=0
  ```
- 运行结果：`results/default_api_b900/ga_Qif3lo6w/reports/statistics.csv` 为 `round=14, time=958.7, max_pop=16, budget=900, test_count=254, invalid_test_count=5`；退出码 0，容器 `arraydiff-default-api_b900` 使用 `--rm`，运行后 `docker ps -a` 为空。磁盘 40.0 MiB（`du -sk` = 41,007 KiB）/3,059 文件；`reports/` 只有 `statistics.csv`，无 `reports/bugs/`（0 raw candidates）。
- 测试与结果对：磁盘 254 个 `ch_*` 测试（round 0 有 33 个、round 1–13 各 17 个，合计 254 与 `test_count` 一致）；结果对 `(1,1)=249, (0,0)=5`，无单侧错误或候选。5 条 invalid 均两侧同错：4 条 `Singular matrix`（`5/ch_Pu79U1rD`、`10/ch_QGyQTCsE`、`11/ch_8Ct3HrEo`、`13/ch_9ALlSOr1`）+ 1 条 `Series must have maximum degree of at least 1.`（`13/ch_LHtoO10c`）。
- API 覆盖（宿主只读扫描 a-side `*/ch_*/a/test_*.py`，口径同既有批次）：196/214（91.6%），未覆盖 18 个：`arcsin`、`bincount`、`corrcoef`、`cross`、`divide`、`dot`、`histogram`、`linalg.eig`、`linalg.svd`、`linalg.tensorinv`、`linalg.tensorsolve`、`mod`、`polynomial.polyutils.trimseq`、`row_stack`、`sinc`、`split`、`swapaxes`、`tensordot`；清单外仍为 `amax`/`amin`/`conjugate`/`less_equal`/`tri`/`unique`。
- 速率与缩放对比：254/958.7 = 0.26494 tests/s；相对 b600 3 次均值（288.0 tests、616.53 s、0.4671 tests/s）耗时 1.555×、测试数 0.882×、速率 -43.3%；相对 b1800 6 次均值（622.33 tests、1894.32 s、0.33167 tests/s）耗时 0.506×、测试数 0.408×、速率 -20.1%；该速率位于 b1800 6 次范围 0.22691–0.39409 内，单次且 0 候选，仅作探索性中间预算对照，不宣称长预算减速或 bug 产出率。
- 文档与 triage 更新：同步 `report/report.md`、`README.md`、`SUMMARY.md`、`notes/handoff.md` 与本日志；b900 无候选，未新增/修改 triage 条目（11 条状态不变，新确认 bug 0）。文档更新已提交并推送 `4e379a5`；未改代码、官方 artifact、实验数据或 37 次主统计，无 LLM/GPU 调用。


## 2026-12-28 b900 文档更新提交并推送

- 依据：用户指示“今天收尾，准备明天做”；将已校验的 b900 文档更新收尾。
- 提交前检查：`git status --short` 为 5 个已修改文档（`README.md`、`SUMMARY.md`、`notes/command-log.md`、`notes/handoff.md`、`report/report.md`），`git diff --stat` 为 5 files changed, 80 insertions(+), 26 deletions(-)，`git diff --check` 退出码 0。
- 提交与推送：提交 `4e379a5`（`Document b900 default-pool scaling run`），`git push` 成功（`757a745..4e379a5  main -> main`）；随后在 `notes/handoff.md`、本日志将 b900 文档状态更新为已提交并推送 `4e379a5`，该状态记录另行提交并推送。
- 收尾状态：工作区干净，无运行中容器；未改代码、官方 artifact、实验数据或 37 次主统计，无 LLM/GPU 调用。


## 2026-12-29 交付前冻结检查

- 范围：只读检查仓库卫生、敏感信息、关键实验数字、triage 状态、脚本语法、文档链接与复现入口；检查期间未修改任何文件。
- 起始状态：`git status --short` 为空，分支 `main`，HEAD `04e54b9`（`Log b900 documentation push`）；`git ls-files` 共 61 个跟踪文件，`artifact/` 与 `results/` 未跟踪（见 `.gitignore`）。
- 仓库卫生：跟踪文件最大为 `report/report.md` 346,499 字节；无大文件/二进制资产入库；历史路径检查未发现 `.env`、私钥或凭据类文件。
- 敏感信息扫描：对全部跟踪文件使用正则扫描 `sk-`、`AKIA`、GitHub token、Bearer 值、私钥头、password/secret 赋值、token/API key 赋值，全部 0 命中；历史路径中无 `.env` 或可疑凭据文件。
- 脚本语法：23 个 `scripts/**/*.py` 通过 `ast.parse`，无解析错误；`bash -n scripts/*.sh` 通过；6 个 `scripts/arraydiff_subset_hook/` 文件均被跟踪。
- 关键数字重算：37 次主统计由对应运行目录的 `statistics.csv` 与 `reports/bugs/*.csv` 重算为 runs=37、tests=9,483、time=23,792.05s、invalid=357、raw candidates=69，与文档一致；默认池 b600 ×3（288.00 ± 29.44 tests、616.53 ± 11.73s、16.00 ± 1.73 rounds、6.33 ± 3.79 invalid、5 raw candidates）、b900（254 tests、958.70s、5 invalid、0 候选）、b1800 ×6（622.33 ± 78.76 tests、合计 3,734 tests、51 raw）、b36000（10,199 tests、36,031.78s、85 raw）均与文档一致。
- 数值修订：冻结检查发现 b36000 速率此前按截断值记录；按 `10,199 / 36,031.78` 四舍五入到小数点后 5 位应为 `0.28306 tests/s`。按用户指示将 5 个文档中的 13 处旧值统一为 `0.28306`（`README.md` 1、`SUMMARY.md` 1、`notes/command-log.md` 4、`notes/handoff.md` 2、`report/report.md` 5），不影响结论或排名。
- triage 状态：11 条记录为已确认 6、已提交 1、非缺陷 1、待确认 3，与 `README.md` 和 `triage/README.md` 口径一致。
- 文档链接：核心文档（`README.md`、`SUMMARY.md`、`report/report.md`、`notes/handoff.md`）本地链接 190 个 0 断链；全部跟踪 Markdown 221 个本地链接中 29 个报告为缺失，均位于 `notes/artifact-readme-notes.md`，是官方 artifact README 语境的相对路径（如 `INSTALL.md`、`./rq1/...`），非仓库交付断链。
- 路径与过期措辞：核心文档内联仓库路径抽查 728 个，4 个提示缺项均为历史日志中的省略写法、容器内路径或已说明的旧路径纠正；核心文档未发现 `尚未提交|尚未推送|待校验|TODO|TBD|FIXME` 等过期占位措辞。
- 环境备注：`docker info` 连接失败（Docker Desktop 守护进程未启动），因此冻结检查未重跑容器；`artifact/array_diff_artifact.zip`（约 3.4 GB）与 `artifact/extracted/array_diff_artifact/arraydiff.tar`（约 1.9 GB）在位。检查后工作区仅含本次速率统一与本条日志更新；该批文档更新随后已提交并推送 `45d354a`（见下节）。


## 2026-12-29 速率统一与冻结检查文档提交并推送

- 依据：用户指示“提交并推送这些文档更新”。
- 提交前检查：`git status --short` 为 5 个已修改文档（`README.md`、`SUMMARY.md`、`notes/command-log.md`、`notes/handoff.md`、`report/report.md`）；`git diff --stat` 为 5 files changed, 28 insertions(+), 13 deletions(-)；`git diff --check` 退出码 0；原舍入值命中 0 处，`0.28306` 命中 15 处（13 处为本次替换，另 2 处为冻结检查记录说明）。
- 提交与推送：提交 `45d354a`（`Correct b36000 rate and record delivery freeze check`），`git push origin main` 成功（`04e54b9..45d354a  main -> main`）。
- 收尾状态：随后将本次提交与冻结检查状态同步到 `notes/handoff.md` 和本日志并另行提交推送；未改代码、官方 artifact、实验数据或 37 次主统计，无 LLM/GPU 调用。


## 2026-12-29 11-API 定向 pilot 实现与离线验证（脱网、CPU、0 LLM 调用）

- 背景与覆盖缺口：默认 216 API 池 b1800 6 次均未覆盖 11 个 API：`bincount`、`corrcoef`、`divide`、`histogram`、`linalg.eig`、`linalg.svd`、`row_stack`、`sinc`、`split`、`swapaxes`、`tensordot`。官方 artifact 只读核对：`BinCount(avm)` 在 active handler list 中被注释；`RowStack`、`SinC`、`SwapAxes` 类存在但未注册；`LDivide` 未注册且生成 `ldivide`/`minus` 而非 `divide`，`TrueDivide` 已注册但生成 `true_divide`；`corrcoef`、`histogram`、`linalg.eig`、`linalg.svd`、`split`、`tensordot` 无对应 handler 类。镜像 `arraydiff-numpy-222-1264:latest` 中主进程 NumPy 2.2.6、`py_310_numpy_222` 为 2.2.2、`py_310_numpy_1264` 为 1.26.4，三者均存在 `np.row_stack`。
- 实现：新增 `scripts/arraydiff_subset_hook/targeted_handlers.py`（11 个 `T11*` targeted handler；对返回 tuple/list 的 API 选择单个 component 并静态计算输出形状，全部为 NumPy-only、`support_octave=False`；`T11BinCount`/`T11RowStack`/`T11SinC`/`T11SwapAxes` 复用官方类并修复复制/名称/形状生成问题；`T11Divide`/`T11TensorDot` 关闭官方 `forbid_too_large=True` 的 `ARRAY_2_UNION_MAX_SIZE=10` 过滤并改用 targeted 上限 64）。修改 `scripts/arraydiff_subset_hook/sitecustomize.py`：仅在 `ARRAYDIFF_ENABLE_TARGETED11=1` 时加载并追加 11 个 handler，配合 `ARRAYDIFF_API_SUBSET=T11` 只保留 13 个创建器 + 11 个 targeted handler；未设置该开关时行为不变。新增确定性探针 `scripts/targeted11_probe.py`，官方 artifact 未修改。
- 探针命令与结果（容器 `/opt/conda/bin/python`，NumPy 2.2.6）：
```bash
cd "D:/paper reproduction/arraydiff-l3"
python -m py_compile scripts/arraydiff_subset_hook/targeted_handlers.py scripts/targeted11_probe.py
MSYS_NO_PATHCONV=1 docker run --rm --network none \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_TARGETED11=1 -e ARRAYDIFF_API_SUBSET=T11 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --entrypoint bash arraydiff-numpy-222-1264:latest -c \
  'cd /run && /opt/conda/bin/python /scripts/targeted11_probe.py' \
  > results/targeted11_probe.json 2> results/targeted11_probe.err
```
  结果：`TARGETED11_PROBE_RC=0`、`passed=true`、`failures=[]`；11 个目标 API 的样例生成代码均通过语法编译，除 `bincount`（官方语义 `shape_known=False`，仅验证代码/可执行）外均与运行时输出形状一致；额外验证 `split` 单段路径及 hook 选择结果 `handler_factory_count=24`（13 创建器 + 11 `T11*`）。首轮探针发现的参数/过滤问题（`TransformManipulation` 第二位置参数为 `opts` 不是 `name`；`T11TensorDot` 继承 `ARRAY_2_UNION_MAX_SIZE=10` 导致 (2,3)+(3,4) 被过滤；探针 `bincount` 输入 dtype 误用 float64）已修正并重测通过。
- 离线 pilot 1（固定种子 `20261229`、`ARRAYDIFF_MAX_ROUNDS=1`、`--network none`、预算 240 秒）：
```bash
mkdir -p results/targeted11_pilot_b240
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-targeted11-pilot-b240 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_TARGETED11=1 -e ARRAYDIFF_API_SUBSET=T11 \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_MAX_ROUNDS=1 -e ARRAYDIFF_SEED=20261229 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/targeted11_pilot_b240,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 240 -i 4 -m 8 -r /target \
  > results/targeted11_pilot_b240_run.log 2>&1
```
  结果：`START 2026-12-29T09:14:42+08:00`、`END 2026-12-29T09:15:44+08:00 exit=0`；`results/targeted11_pilot_b240/ga_MV4pLd2E/reports/statistics.csv` 为 `round=1, time=60.79, max_pop=8, budget=240, test_count=16, invalid_test_count=0`；16 对测试全部 `(1,1)`，0 候选/error/traceback，磁盘约 2.4MB；仅 2/11 API 被实际触发（`bincount` 2 测试、`split` 1 测试，另 13 测试为纯创建语句），说明 1 轮/小种群不足以覆盖目标 API。
- 离线 pilot 2（固定种子 `20261229`、`ARRAYDIFF_MAX_ROUNDS=4`、`--network none`、预算 480 秒）：
```bash
mkdir -p results/targeted11_pilot_b480_r4
MSYS_NO_PATHCONV=1 docker run --rm --network none --name arraydiff-targeted11-pilot-b480-r4 \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_TARGETED11=1 -e ARRAYDIFF_API_SUBSET=T11 \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_MAX_ROUNDS=4 -e ARRAYDIFF_SEED=20261229 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/results/targeted11_pilot_b480_r4,target=/target,type=bind' \
  arraydiff-numpy-222-1264 -b 480 -i 6 -m 12 -r /target \
  > results/targeted11_pilot_b480_r4_run.log 2>&1
```
  结果：`START 2026-12-29T09:16:16+08:00`、`END 2026-12-29T09:20:18+08:00 exit=0`；`results/targeted11_pilot_b480_r4/ga_MV4pLd2E/reports/statistics.csv` 为 `round=4, time=240.27, max_pop=12, budget=480, test_count=64, invalid_test_count=2`；磁盘 9.6MB / 773 文件，128 个测试文件、128 个 `result.txt`、0 候选、`reports/` 仅有 `statistics.csv`；64 对结果 `(1,1)=62`、`(0,0)=2`（无单侧错误）。2 条 invalid 均两侧同错：`0/ch_lUv0X2ML` `np.histogram(a68, bins=2)[0]` 对 `[1.0, inf]` 报 `ValueError: autodetected range of [1.0, inf] is not finite`；`3/ch_ZD8XW35t` `np.histogram(a16, bins=4)[0]` 对 `[-1.0, inf]` 报同型错误（2.2.2 与 1.26.4 同错，不计候选，无需 triage）。
- 覆盖扫描（宿主只读扫描 a-side `test_*.py`）：53/64 测试包含至少一个目标 API，共 169 次目标 API 调用；11/11 API 覆盖，按测试数：`bincount` 10、`corrcoef` 27、`divide` 5、`histogram` 28、`row_stack` 13、`sinc` 9、`split` 14、`swapaxes` 1、`tensordot` 10、`linalg.eig` 10、`linalg.svd` 19；按轮覆盖 round 0 9/11、round 1–3 各 11/11。无目标外下游 NumPy API（生成调用仅为创建器 + 11 API + `np.array`/常量）。
- 成本与边界：两次 pilot 均 `--network none`、CPU、无 LLM API 调用（API 成本 0、GPU 0），不计入既有 37 次主统计；仅单次固定种子小预算验证，不能宣称全面语义覆盖、跨版本无差异或 bug 产出率；新确认 bug 0。结果目录与日志均 gitignored。当前工作区未提交：修改 `scripts/arraydiff_subset_hook/sitecustomize.py`、`notes/command-log.md`、`notes/handoff.md`，新增 `scripts/arraydiff_subset_hook/targeted_handlers.py`、`scripts/targeted11_probe.py`；未提交/推送，无运行中容器。


## 2026-12-29 11-API 定向 pilot 提交与推送

- 提交：`065bb55` `Add targeted handlers for 11 uncovered NumPy APIs`（5 files changed, 718 insertions(+), 1 deletion(-)）。
- 推送：`git push` 成功（`ffc7a42..065bb55  main -> main`）。
- 状态：推送后 `git status --short` 为空；无运行中容器；无 LLM/GPU 调用。本日志与交接文档的推送状态同步随后另行提交并推送（最新提交以 `git log` 为准）。


## 2026-12-29 11-API 定向 pilot 追加 4 次固定种子重复

- 依据：用户指示“先把 T11 定向 pilot 再跑 4 次重复”；在既有 b480/r4 seed 20261229 之外，顺序追加 4 次离线 CPU 重复，seed 20261225–20261228，`--network none`，0 LLM/GPU 调用；未改官方 artifact、代码或既有结果。
- 运行命令：
```bash
cd "D:/paper reproduction/arraydiff-l3"
status="results/targeted11_pilot_b480_r4_repeats_run_status.log"
for seed in 20261225 20261226 20261227 20261228; do
  tag="targeted11_pilot_b480_r4_seed${seed}"
  mkdir -p "results/$tag"
  echo "START $tag $(date --iso-8601=seconds)" >> "$status"
  MSYS_NO_PATHCONV=1 docker run --rm --network none --name "arraydiff-${tag}" \
    -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_TARGETED11=1 -e ARRAYDIFF_API_SUBSET=T11 \
    -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_MAX_ROUNDS=4 -e ARRAYDIFF_SEED="$seed" \
    --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
    --mount "src=D:/paper reproduction/arraydiff-l3/results/$tag,target=/target,type=bind" \
    arraydiff-numpy-222-1264 -b 480 -i 6 -m 12 -r /target \
    > "results/${tag}_run.log" 2>&1
  code=$?
  echo "END $tag $(date --iso-8601=seconds) exit=$code" >> "$status"
done
```
- 运行状态：`results/targeted11_pilot_b480_r4_repeats_run_status.log` 记录 4 次均 `exit=0`（2026-12-29T10:13:39–10:22:19 +08:00）；每次运行后 `docker ps -a --filter name=arraydiff-targeted11` 为空（`--rm`）。各次结果目录与 `statistics.csv`：
  - seed20261225 `ga_259Ricc5`：`round=4, time=133.49, max_pop=12, budget=480, test_count=64, invalid_test_count=1`
  - seed20261226 `ga_8KZWuV7t`：`round=4, time=119.43, max_pop=12, budget=480, test_count=64, invalid_test_count=2`
  - seed20261227 `ga_83WO8F8W`：`round=4, time=138.89, max_pop=12, budget=480, test_count=64, invalid_test_count=4`
  - seed20261228 `ga_tB6zy3aQ`：`round=4, time=123.13, max_pop=12, budget=480, test_count=64, invalid_test_count=0`
- 只读分析命令：宿主 `python -I` 扫描 `results/targeted11_pilot_b480_r4/` 与 4 个新种子目录的 a/b `result.txt`、a-side `test_*.py`、`error.txt`/`traceback.txt` 与 `reports/`，汇总写入 `results/targeted11_pilot_b480_r4_repeats_summary.json`（gitignored）；未改官方 artifact 或实验数据。
- 结果（4 次新重复）：磁盘均 64 对，`reports/` 只有 `statistics.csv`，0 候选、0 单侧错误；invalid 分别为 1/2/4/0，全部两侧同错。连同原始 seed20261229（64 tests、2 invalid、0 候选）合计 5 种子 320 tests：结果对 `(1,1)=311`、`(0,0)=9`；`time` 均值±样本标准差 151.04 ± 50.49 秒（范围 119.43–240.27；原始 seed20261229 为 240.27，4 个新种子为 119.43–138.89）。9 条 invalid：6 条 `np.histogram` 非有限范围（含原始 2 条：`[1.0, inf]`、`[-1.0, inf]`；新 seed20261225 `2/ch_ta5gNs9w` `[-53.98, inf]`、seed20261226 `2/ch_lwonW8vN` `[0.5772156649015329, inf]`、seed20261227 `2/ch_CtV5kGg0` `[-80.9, inf]` 与 `3/ch_Xaxy4FMq` `[-1.0, inf]`）、2 条 `np.bincount` 负输入 `'list' argument must have no negative elements`（seed20261226 `3/ch_Un3do0I4`、seed20261227 `3/ch_8vM4en9L`）、1 条 `np.sinc(..., out=...)` `sinc() got an unexpected keyword argument 'out'`（seed20261227 `1/ch_T3PG53qZ`）；全部 2.2.2 与 1.26.4 同错，不计候选、无需 triage。
- 覆盖（按 seed20261229/25/26/27/28）：含目标 API 测试数 53/59/50/53/46，均值 52.2 ± 4.76，合计 261/320；目标 API 调用次数 169/160/134/122/97，均值 136.4 ± 29.09，合计 682；4/5 次覆盖 11/11 API，seed20261228 覆盖 10/11（缺 `bincount`），并集 11/11。按测试数均值±样本标准差：`bincount` 4.6±4.62（0–10，1 次缺）、`corrcoef` 13.8±8.76（4–27）、`divide` 6.6±4.16（2–11）、`histogram` 13.4±8.20（9–28）、`linalg.eig` 6.4±2.88（3–10）、`linalg.svd` 15.2±2.95（11–19）、`row_stack` 12.4±5.32（6–18）、`sinc` 10.6±7.23（2–22）、`split` 11.4±6.35（2–19）、`swapaxes` 14.0±9.59（1–23）、`tensordot` 7.0±2.83（4–10）。a-side 生成调用仅创建器、11 个目标 API、`np.array`/常量及 1 例 `np.empty`（SinC `out` 缓冲），无其他下游 NumPy 计算 API。
- 边界与状态：5 种子下均 0 候选、无单侧错误；`bincount`/`divide`/`linalg.eig` 覆盖仍偏低，且 `T11SinC` 的 `out` 选项会生成两侧同错 invalid（`np.sinc` 不接受 `out`），属定向 handler 可清理项而非候选 bug；`time` 差异受 seed 路径影响，仅作描述统计。不计入既有 37 次主统计，新确认 bug 仍为 0。结果目录/日志/汇总 JSON 均 gitignored；本次仅修改 `notes/handoff.md` 与本日志，尚未提交/推送。


## 2026-12-29 T11 handler 修复（T11SinC `out`、T11BinCount 负输入）与探针验证

- 依据：用户指示“先修复这两个 handler 问题”；针对 5 种子 T11 pilot 暴露的两条两侧同错 invalid：`np.sinc(..., out=...)` 报 `TypeError: sinc() got an unexpected keyword argument 'out'`，以及 `np.bincount` 负整数输入报 `ValueError: 'list' argument must have no negative elements`。
- 修复实现（`scripts/arraydiff_subset_hook/targeted_handlers.py`）：
  - `T11SinC.inner_handle` 在调用父类前设置 `self.support_out = False`，确保 `T11SinC` 初始化及复制路径不生成 `out=`；官方 `SinC`/artifact 未修改。
  - `T11BinCount.semantic_filter` 在官方 `super().semantic_filter(vs)`（已知形状 1D 整数变量）基础上，仅保留可静态证明非负的变量：`Ones`/`Zeros`/`Identity`/`Eye`/`Tri`/`Arange` 直接允许；`Full` 检查填充值；`CreateArray` 递归检查标量字面量；`Linspace` 要求起止非负；`AtLeast1D/2D/3D` 检查其整数子数组；并递归跟踪非负输出或保值变换的 `T11BinCount`（无 weights）、`T11Histogram`（component 0）、`T11RowStack`/`T11SwapAxes`/`T11Split`/`T11TensorDot`；未知或可能负值来源保守拒绝。官方 artifact 未修改。
- 探针扩展（`scripts/targeted11_probe.py`）：新增负值 `CreateArray` 整数 fixture，验证仅负值 AVM 下 `T11BinCount` 不满足、负值与 `Ones` 混合 AVM 下只选择非负变量并可执行；新增 `T11SinC` 在种子 20261200–20261499 共 300 次构造中 `support_out=False`、`out is None` 且代码不含 `out=`。
- 验证命令与结果：
```bash
cd "D:/paper reproduction/arraydiff-l3"
git status --short
python -m py_compile scripts/arraydiff_subset_hook/targeted_handlers.py scripts/arraydiff_subset_hook/sitecustomize.py scripts/targeted11_probe.py
MSYS_NO_PATHCONV=1 docker run --rm --network none \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_TARGETED11=1 -e ARRAYDIFF_API_SUBSET=T11 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --entrypoint bash arraydiff-numpy-222-1264:latest -c \
  'cd /run && /opt/conda/bin/python /scripts/targeted11_probe.py' \
  > results/targeted11_probe.json 2> results/targeted11_probe.err
```
  结果：`PY_COMPILE_OK`；容器退出码 0，`TARGETED11_PROBE_RC=0`、`passed=true`、`failures=[]`；样例 `bincount_negative_excluded={"satisfied": false}`，`bincount_nonnegative_mixed` 生成 `np.bincount(a_pos, minlength=6, weights=np.array([0.09, 0.24, 0.91, 0.4]))`（未选 `a_neg`，可执行，runtime_shape `[6]`），`sinc_no_out` 检查 300 个种子通过、sample code `np.sinc(a_sinc)`；既有 11 个 API 样例及 hook 选择验证仍通过（工厂数 24、11 个 `T11*` 名称一致）。`git diff --check` 退出码 0；`git status --short` 仅显示 `scripts/arraydiff_subset_hook/targeted_handlers.py` 与 `scripts/targeted11_probe.py` 已修改。无 LLM/GPU 调用，未改官方 artifact/实验数据，新确认 bug 0；本次修改后续已提交并推送 `7072a8f`。


## 2026-12-30 T11 handler 修复后 seed 20261227 离线回归（Docker 恢复与对比）

- 依据：用户指示“开始吧”后要求重启继续，执行修复后与修复前同配置（`ARRAYDIFF_ENABLE_TARGETED11=1`、`ARRAYDIFF_API_SUBSET=T11`、`ARRAYDIFF_COMPARE_FIX=1`、`ARRAYDIFF_MAX_ROUNDS=4`、`ARRAYDIFF_SEED=20261227`、`-b 480 -i 6 -m 12`、`--network none`）的离线 CPU 回归；针对代码为已提交并推送的 `7072a8f`（`T11SinC` 禁用 `out`、`T11BinCount` 过滤负输入）。
- Docker 故障与恢复：
  - 2026-12-30T10:27:46 首次运行 `targeted11_pilot_b480_r4_seed20261227_postfix` 退出码 1，日志保留为 `results/targeted11_pilot_b480_r4_seed20261227_postfix_run_failed_docker.log`：`failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine...`。
  - 诊断：WSL 启动 `docker-desktop` 报 `Wsl/Service/CreateInstance/CreateVm/HCS/HCS_E_HYPERV_NOT_INSTALLED`；`Get-CimInstance Win32_ComputerSystem` 显示 `HypervisorPresent=False`；管理员只读诊断（`results/docker_hypervisor_diag.txt`）显示 `bcdedit /enum {current}` 中 `hypervisorlaunchtype Off`，`VirtualMachinePlatform`/`HypervisorPlatform`/WSL 均为 Enabled。通过管理员 PowerShell 执行 `bcdedit /set {current} hypervisorlaunchtype auto`，输出“操作成功完成”，复查 `results/docker_hypervisor_fix.txt` 为 `hypervisorlaunchtype Auto`；用户再次重启后 `HypervisorPresent=True`，启动 Docker Desktop 后 `docker info` 返回 `ServerVersion=29.10.2`。
- 回归命令：
```bash
cd "D:/paper reproduction/arraydiff-l3"
tag="targeted11_pilot_b480_r4_seed20261227_postfix"
if [ -f "results/${tag}_run.log" ]; then mv "results/${tag}_run.log" "results/${tag}_run_failed_docker.log"; fi
echo "START $tag retry $(date --iso-8601=seconds)" >> "results/${tag}_run_status.log"
MSYS_NO_PATHCONV=1 docker run --rm --network none --name "arraydiff-${tag}" \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_TARGETED11=1 -e ARRAYDIFF_API_SUBSET=T11 \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_MAX_ROUNDS=4 -e ARRAYDIFF_SEED=20261227 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount "src=D:/paper reproduction/arraydiff-l3/results/$tag,target=/target,type=bind" \
  arraydiff-numpy-222-1264 -b 480 -i 6 -m 12 -r /target \
  > "results/${tag}_run.log" 2>&1
code=$?
echo "END $tag retry $(date --iso-8601=seconds) exit=$code" >> "results/${tag}_run_status.log"
```
- 结果：重试记录 `START 2026-12-30T10:53:27+08:00`、`END 2026-12-30T10:56:24+08:00 exit=0`；`results/targeted11_pilot_b480_r4_seed20261227_postfix/ga_83WO8F8W/reports/statistics.csv` 为 `round=4, time=175.74, max_pop=12, budget=480, test_count=64, invalid_test_count=1`；目录 9.7 MiB/771 文件，`reports/` 只有 `statistics.csv`（0 候选、无 `bugs/`）；64 对结果为 `(1,1)=63`、`(0,0)=1`，无单侧错误。唯一 invalid 为 `2/ch_416ZCXfm`：两侧同错 `np.linalg.eig(a56)[0]`，`a56` 为含 `np.inf` 的 4×4 float64 数组，2.2.2 与 1.26.4 均报 `numpy.linalg.LinAlgError: Array must not contain infs or NaNs`，不计候选。
- 与修复前同 seed（`results/targeted11_pilot_b480_r4_seed20261227/ga_83WO8F8W`）对比：修复前 `time=138.89, test_count=64, invalid_test_count=4`，`(1,1)=60`、`(0,0)=4`，4 条 invalid 为 2 条 `np.histogram` 非有限范围、1 条 `np.bincount` 负输入、1 条 `np.sinc(..., out=...)`；修复后 invalid 1，0 条 bincount 负输入、0 条 sinc out。修复后 3 个 bincount 测试（3 次调用，均为 `np.bincount(a27, minlength=9, weights=np.array([0.04]))`）与 19 个含 sinc 测试（22 次 `np.sinc`，调用均无 `out=`）结果均为 `(1,1)`。修复后测试轨迹因 `T11BinCount.semantic_filter` 改变而完全不同（与修复前 0/64 相同 `ch` 相对路径、0 个相同 a-side `test_*.py` 内容），且修复后 10 个 histogram 测试均 `(1,1)`；因此不能将 4→1 直接归因为 histogram 问题已修复，仅说明本次未出现修复针对的两类 invalid，剩余 invalid 为 eig 非有限输入。
- API 覆盖（宿主 `python -I` 扫描 a-side `test_*.py`；同一计数方法复现修复前 seed20261227 基线 53/64 测试、122 次调用）：修复后 11/11 API 覆盖，含目标 API 测试 50/64、目标 API 调用 163 次；按 API 测试数/调用数 pre→post：`bincount` 1/1→3/3、`corrcoef` 17/17→14/17、`divide` 4/7→8/9、`histogram` 11/12→10/10、`linalg.eig` 8/8→10/12、`linalg.svd` 16/18→16/18、`row_stack` 17/18→19/25、`sinc` 9/12→19/22、`split` 9/11→14/14、`swapaxes` 8/8→3/5、`tensordot` 10/10→25/28。
- 边界与状态：仅单次固定种子 `b480/r4` 小预算回归，受随机轨迹影响，不证明全面语义覆盖、无差异或性能变化；不计入既有 37 次主统计，新确认 bug 0。`docker ps -a --filter name=arraydiff-targeted11` 为空；结果目录/日志/状态文件与诊断输出均 gitignored；本次仅更新 `notes/command-log.md` 与 `notes/handoff.md`，后续已提交并推送。


## 2026-12-30 T11 修复后其余 4 个固定种子重复与 5 种子修复前后汇总

- 依据：用户指示“补跑 4 个修复后固定种子重复”；沿用 seed20261227 修复后回归配置（`ARRAYDIFF_ENABLE_TARGETED11=1`、`ARRAYDIFF_API_SUBSET=T11`、`ARRAYDIFF_COMPARE_FIX=1`、`ARRAYDIFF_MAX_ROUNDS=4`、`-b 480 -i 6 -m 12`、`--network none`），针对已提交并推送的 `7072a8f`，顺序补跑种子 `20261225`、`20261226`、`20261228`、`20261229`（与既有修复后 seed20261227 合成 5 种子）；运行命令复用上节 seed20261227 回归命令模板，仅替换 `tag`、`ARRAYDIFF_SEED` 与结果挂载目录，每次 `docker run --rm` 使用独立结果目录。无 LLM/GPU API 调用。
- 运行状态：`results/targeted11_pilot_b480_r4_postfix_repeats_run_status.log` 记录 4 次均 `exit=0`：seed20261225 `11:14:35–11:20:02+08:00`、seed20261226 `11:20:06–11:24:20`、seed20261228 `11:24:23–11:29:40`、seed20261229 `11:29:44–11:34:21`；4 份 run 日志均含 `targeted 11-API extension enabled (11 handlers)` 与 `API subset active: ['T11']`，且均完成 4 轮。`docker ps -a --filter name=arraydiff-targeted11` 为空。
- 新建 4 次结果（均 `round=4, max_pop=12, budget=480, test_count=64`，0 候选、0 单侧错误；`time` 为秒）：
  - seed20261225 `ga_259Ricc5`：`time=317.18, invalid_test_count=0`，结果对 `(1,1)=64, (0,0)=0`，含目标 API 测试 59/64，目标 API 调用 158 次，覆盖 11/11。
  - seed20261226 `ga_8KZWuV7t`：`time=251.73, invalid_test_count=2`，结果对 `(1,1)=62, (0,0)=2`，含目标 API 测试 58/64，目标 API 调用 135 次，覆盖 10/11（缺 `tensordot`）。
  - seed20261228 `ga_tB6zy3aQ`：`time=314.31, invalid_test_count=1`，结果对 `(1,1)=63, (0,0)=1`，含目标 API 测试 47/64，目标 API 调用 116 次，覆盖 10/11（缺 `bincount`）。
  - seed20261229 `ga_MV4pLd2E`：`time=274.86, invalid_test_count=1`，结果对 `(1,1)=63, (0,0)=1`，含目标 API 测试 53/64，目标 API 调用 178 次，覆盖 11/11。
- 修复后 5 种子合计（含既有 seed20261227 `ga_83WO8F8W`：`time=175.74, invalid_test_count=1`，结果对 `(1,1)=63, (0,0)=1`，含目标 API 测试 50/64，调用 163 次，覆盖 11/11）：320 tests，0 候选、0 单侧错误，结果对 `(1,1)=315, (0,0)=5`；`time` 均值±样本标准差 266.76 ± 57.83 秒（总和 1,333.82，范围 175.74–317.18）；含目标 API 测试 267/320（均值 53.4 ± 5.13）；目标 API 调用 750 次（均值 150.0 ± 24.48）；并集覆盖 11/11，按种子 20261225/26/27/28/29 覆盖数为 11/10/11/10/11（seed20261226 缺 `tensordot`、seed20261228 缺 `bincount`，其余 11/11）。
- 修复后 5 条 invalid（全部两侧错误消息相同，2.2.2 与 1.26.4 同错，不计候选）：
  - 2 条 `np.bincount` 负输入报 `ValueError: 'list' argument must have no negative elements`：seed20261226 `0/ch_3N51oqo4`（`a22=np.array([1, 1, -1, -11, 1, 1, -72, -51], dtype="int64", order="F")`，`np.bincount(a22, minlength=4, weights=...)`）与 `2/ch_wN7mbph6`（`a22=np.array([-99, -74, 1, 46, 1, -37, 100, 1], dtype="int64", order="F")`，`np.bincount(a22, minlength=4, weights=...)`）；两条结果均为 `(0,0)`。
  - 2 条 `np.histogram` 非有限范围报 `ValueError: autodetected range of [...] is not finite`：seed20261228 `1/ch_td81ov5r`（`[-1.0, inf]`）与 seed20261229 `0/ch_lUv0X2ML`（`[1.0, inf]`）。
  - 1 条 `np.linalg.eig` 非有限输入报 `LinAlgError: Array must not contain infs or NaNs`：seed20261227 `2/ch_416ZCXfm`（4×4 float64 含 `np.inf`）。
- 修复前后 5 种子对照（同口径，按种子集合 20261225–20261229；轨迹受随机性影响，仅作描述统计）：
  - 修复前：320 tests，0 候选，9 条两侧同错 invalid，结果对 `(1,1)=311, (0,0)=9`；`time` 151.04 ± 50.49 秒（总和 755.21，范围 119.43–240.27）；含目标 API 测试 261/320（均值 52.2 ± 4.76）；目标 API 调用 682 次（均值 136.4 ± 29.09）；并集覆盖 11/11，按种子 20261225/26/27/28/29 覆盖数为 11/11/11/10/11（seed20261228 缺 `bincount`）。invalid 分类：6 条 `histogram` 非有限范围、2 条 `bincount` 负输入、1 条 `sinc(..., out=...)` 的 `sinc() got an unexpected keyword argument 'out'`。
  - 修复后：320 tests，0 候选，5 条两侧同错 invalid，结果对 `(1,1)=315, (0,0)=5`；`time` 266.76 ± 57.83 秒；含目标 API 测试 267/320（均值 53.4 ± 5.13）；目标 API 调用 750 次（均值 150.0 ± 24.48）；并集覆盖 11/11，覆盖分布见上。invalid 分类：2 条 `histogram` 非有限范围、2 条 `bincount` 负输入、1 条 `linalg.eig` 非有限输入；`sinc(..., out=...)` 0 条。
  - `sinc`：修复后 5 种子共 76 个测试、91 次调用，调用均无 `out=`，全部 `(1,1)`；修复前 5 种子共 53 个测试、63 次调用，含 1 条 `out` invalid。`bincount`：修复后 21 个测试、22 次调用，结果对 `20 (1,1) / 2 (0,0)`，仍残留上述 2 条负输入 invalid；修复前 23 个测试、31 次调用，结果对 `27 (1,1) / 4 (0,0)`（其中 2 条测试的 invalid 直接为 `bincount` 负输入，另 1 条测试因同测试内 `histogram` 非有限提前失败）。总 invalid 9→5、`histogram` 6→2、`sinc out` 1→0 受随机轨迹变化影响，不能全部归因于仅有 `7072a8f` 的两处修改；`sinc out` 在修复后 91 次调用中未再出现，与 `support_out=False` 一致。
  - 修复后按 API 测试数（均值±样本标准差，合计；括号内为修复前对应值）：`bincount` 4.2±4.21（21；4.6±4.62，23）、`corrcoef` 11.8±7.46（59；13.8±8.76，69）、`divide` 8.6±2.61（43；6.6±4.16，33）、`histogram` 12.2±9.47（61；13.4±8.20，67）、`linalg.eig` 8.6±4.22（43；6.4±2.88，32）、`linalg.svd` 14.6±2.97（73；15.2±2.95，76）、`row_stack` 18.6±4.39（93；12.4±5.32，62）、`sinc` 15.2±7.46（76；10.6±7.23，53）、`split` 15.2±4.21（76；11.4±6.35，57）、`swapaxes` 12.2±7.16（61；14.0±9.59，70）、`tensordot` 8.4±9.86（42；7.0±2.83，35）。
- 残留 `bincount` invalid 的机制核对（代码检查推断，具体变异序列待确认）：两条测试最终 `a22` 均为负值 `CreateArray`（`np.array([...negative...], order="F")`），而 `scripts/targeted11_probe.py` 已验证 `T11BinCount.semantic_filter` 在选择时拒绝负值 `CreateArray`；官方 GA 在选定 handler 后仍可通过 `Chromosome.mutate` / `mutate_array_create_once` / `mutate_array_manipulation_once`（`artifact/extracted/array_diff_artifact/code/chromosome/base.py:1117-1204`、`1235-1265`；`ga/base.py:165-190`）替换上游变量的创建器，且不会重新校验下游 handler 的 `semantic_filter`。因此 `7072a8f` 的静态过滤只能覆盖选择时已知的负值，无法阻止后置变异改变输入；已落盘结果未保存逐代变异轨迹，具体触发变异步骤待确认。未在本轮修改代码；后续可参考 FFT 的生成后静态审计（或变异后重新校验）处理。
- 产物与状态：只读分析用宿主 `python -I` 扫描 10 个结果目录（修复前后各 5 个）的 a/b `result.txt`、a-side `test_*.py`、`error.txt`/`traceback.txt` 与 `reports/`，汇总写入 gitignored 的 `results/targeted11_pilot_b480_r4_postfix5_summary.json`；结果目录、运行日志、状态日志和下载/诊断输出均 gitignored；未改官方 artifact 或实验数据；不计入既有 37 次主统计，新确认 bug 仍为 0。本次仅更新 `notes/command-log.md` 与 `notes/handoff.md`，后续已提交并推送 `431a03d`。


## 2026-12-30 T11BinCount 变异后置校验修复与 seed20261226 回归

- 依据：用户指示“先推送 431a03d，再修复 T11BinCount 的后置校验”。
- 推送状态（当时未完成，后续已成功）：`git status --short` 当时为空；`HEAD=431a03da9db94c232beb639f20ed1605dc9ce303`，本地 `origin/main` 仍为 `dff457112ffb906efabdf3b25bd474f82122eaac`。多次执行 `git push origin main`（含 `git -c http.version=HTTP/1.1 push origin main`）均因网络连接失败：`fatal: unable to access ... Connection was reset`、`curl 28 Failed to connect to github.com:443 after 21133 ms: Could not connect to server`、`send-pack: unexpected disconnect while reading sideband packet`；写笔记后再次 `git push origin main` 仍报 `Recv failure: Connection was reset`（退出码 128）。`431a03d` 尚未推送到远端（后续已随 `5b6c255` 推送）。
- 修复实现（修改工作区，未提交）：
  - `scripts/arraydiff_subset_hook/targeted_handlers.py`：为 `T11BinCount` 增加 `chosen_input_valid()`，通过既有 `_is_known_nonnegative_variable` 校验已选输入。
  - `scripts/arraydiff_subset_hook/sitecustomize.py`：新增 `_install_t11_bincount_postcheck`，仅在 `ARRAYDIFF_ENABLE_TARGETED11=1` 时安装；包装官方 `ChangeOperator.mutate_array_create_once` 与 `mutate_array_manipulation_once`，变异前保存 `create_array`/`manipulation`/`rhs` 及受影响变量的 `creation.o`，变异后若任一 `satisfied` 的 `T11BinCount` 的 `chosen_input_valid()` 为假，则恢复原字段并输出 `[arraydiff-hook] T11BinCount post-mutation validation reverted ... mutation at statement ...`。官方 artifact 未修改。
  - `scripts/targeted11_probe.py`：新增两个确定性变异回归，分别强制 create 变异与 manipulation 变异把上游改为负值 `CreateArray`，验证回退且 `chosen_input_valid()` 为真。
- 探针与语法验证：
```bash
cd "D:/paper reproduction/arraydiff-l3"
python -m py_compile scripts/arraydiff_subset_hook/targeted_handlers.py scripts/arraydiff_subset_hook/sitecustomize.py scripts/targeted11_probe.py
MSYS_NO_PATHCONV=1 docker run --rm --network none \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_TARGETED11=1 -e ARRAYDIFF_API_SUBSET=T11 \
  -e PYTHONDONTWRITEBYTECODE=1 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/scripts,type=bind,readonly' \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --entrypoint bash arraydiff-numpy-222-1264:latest -c \
  'cd /run && /opt/conda/bin/python /scripts/targeted11_probe.py' \
  > results/targeted11_probe_postmutation.json 2> results/targeted11_probe_postmutation.err
```
  结果：`PY_COMPILE_OK`；容器退出码 0，`passed=true`、`failures=[]`、`TARGETED11_PROBE_RC=0`；`bincount_mutation_create={"reverted": true, "chosen_input_valid": true}`，`bincount_mutation_manipulation={"reverted": true, "chosen_input_valid": true}`；既有 bincount 负值排除、sinc 300-seed 无 out、11 API sample 与 hook 选择（24 个工厂、11 个 `T11*` 名称）均通过。stderr 记录两条 revert 日志。
- 受影响 seed20261226 离线回归（同一 b480/r4 配置，仅换 tag/seed/结果目录；`--network none`、CPU、0 LLM/GPU 调用）：
```bash
tag="targeted11_pilot_b480_r4_seed20261226_postmutationfix"
MSYS_NO_PATHCONV=1 docker run --rm --network none --name "arraydiff-${tag}" \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_TARGETED11=1 -e ARRAYDIFF_API_SUBSET=T11 \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_MAX_ROUNDS=4 -e ARRAYDIFF_SEED=20261226 \
  -e PYTHONDONTWRITEBYTECODE=1 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount "src=D:/paper reproduction/arraydiff-l3/results/$tag,target=/target,type=bind" \
  arraydiff-numpy-222-1264 -b 480 -i 6 -m 12 -r /target \
  > "results/${tag}_run.log" 2>&1
```
  结果：状态日志 `results/targeted11_pilot_b480_r4_seed20261226_postmutationfix_run_status.log` 记录 `START 2026-12-30T11:48:02+08:00`、`END 2026-12-30T11:52:15+08:00 exit=0`；`results/targeted11_pilot_b480_r4_seed20261226_postmutationfix/ga_8KZWuV7t/reports/statistics.csv` 为 `round=4, time=251.93, max_pop=12, budget=480, test_count=64, invalid_test_count=0`；0 候选、结果对 64 条全部 `(1,1)`、0 条 invalid。运行日志 round 0 出现 1 条 `[arraydiff-hook] T11BinCount post-mutation validation reverted manipulation mutation at statement 3`。a-side 扫描：含目标 API 测试 52/64、目标调用 122 次、并集覆盖 11/11（`bincount` 7 tests/7 calls、`corrcoef` 6/9、`divide` 12/12、`histogram` 2/2、`linalg.eig` 12/12、`linalg.svd` 11/11、`row_stack` 13/15、`sinc` 21/21、`split` 14/15、`swapaxes` 14/15、`tensordot` 3/3）。
- 与同 seed 修复前最新重复对照（`results/targeted11_pilot_b480_r4_seed20261226_postfix/ga_8KZWuV7t`：`time=251.73, test_count=64, invalid_test_count=2, pairs 62 (1,1)/2 (0,0)`）：新旧 25 个共同 `ch` 路径中 24 个 a-side 测试代码完全相同，唯一变化为 `0/ch_3N51oqo4`：旧 `a22 = np.array([1, 1, -1, -11, 1, 1, -72, -51], dtype="int64", order="F")` 导致 `np.bincount` 负输入两侧同错 (0,0)；新 `a22 = np.swapaxes(a21, -1, -1)`（`a21 = np.arange(6, 14, 1, dtype="int64")`）后 (1,1)。旧另一条 invalid 路径 `2/ch_wN7mbph6` 在新运行轨迹中未出现；因 GA 适应度/轨迹在 round 0 后发生分歧，其余 API 计数差异不能全部归因于本修复。汇总写入 gitignored 的 `results/targeted11_pilot_b480_r4_seed20261226_postmutationfix_summary.json`。
- 边界与状态：仅确定性探针 + 单个 seed 回归，不证明全面语义覆盖、跨版本无差异或性能变化；未改官方 artifact，不计入既有 37 次主统计，新确认 bug 0；结果与日志均 gitignored；修复涉及 `scripts/arraydiff_subset_hook/targeted_handlers.py`、`scripts/arraydiff_subset_hook/sitecustomize.py`、`scripts/targeted11_probe.py`、`notes/command-log.md`、`notes/handoff.md`，随本次修复一并本地提交；`431a03d` 与本次修复提交后续已随 `5b6c255` 推送。

## 2026-12-30 T11BinCount 后置校验 5 种子重复与汇总

- 推送重试（当时未完成，后续已成功）：再次执行 `git push origin main` 仍因 GitHub 网络连接失败，远端本地引用 `origin/main` 保持 `dff457112ffb906efabdf3b25bd474f82122eaac`；修复已本地提交为 `e03e7f7`，当时尚未推送（后续已随 `5b6c255` 推送）。
- 补跑其余 4 个固定种子（20261225、20261227、20261228、20261229；离线 CPU、`--network none`、0 LLM/GPU 调用，沿用 b480/r4 配置）：
```bash
cd "D:/paper reproduction/arraydiff-l3"
for seed in 20261225 20261227 20261228 20261229; do
  tag="targeted11_pilot_b480_r4_seed${seed}_postmutationfix"
  echo "START ${tag} $(date +%Y-%m-%dT%H:%M:%S%z)" >> "results/${tag}_run_status.log"
  MSYS_NO_PATHCONV=1 docker run --rm --network none --name "arraydiff-${tag}" \
    -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_TARGETED11=1 -e ARRAYDIFF_API_SUBSET=T11 \
    -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_MAX_ROUNDS=4 -e ARRAYDIFF_SEED="$seed" \
    -e PYTHONDONTWRITEBYTECODE=1 \
    --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
    --mount "src=D:/paper reproduction/arraydiff-l3/results/$tag,target=/target,type=bind" \
    arraydiff-numpy-222-1264 -b 480 -i 6 -m 12 -r /target \
    > "results/${tag}_run.log" 2>&1
  rc=$?
  echo "END ${tag} $(date +%Y-%m-%dT%H:%M:%S%z) exit=$rc" >> "results/${tag}_run_status.log"
done
```
  结果：4 次状态日志分别记录 START/END 及 `exit=0`（11:57:05–12:01:11、12:01:15–12:05:42、12:05:45–12:09:53、12:09:56–12:14:26 +08:00），运行日志均含 `[arraydiff-hook] targeted 11-API extension enabled (11 handlers)` 与 `API subset active: ['T11']`；仅 seed20261226 运行日志出现 1 次 revert（manipulation statement 3），其余 4 次 0 次 revert。`docker ps -a --filter name=arraydiff-targeted11` 无残留容器；`git status --short` 为空。
- 新增 4 次结果（`results/targeted11_pilot_b480_r4_seed<seed>_postmutationfix/ga_*/reports/statistics.csv`；均为 `round=4, max_pop=12, budget=480, test_count=64`、0 候选、0 单侧错误）：
  - seed20261225 `ga_259Ricc5`：`time=243.85`，invalid 0，结果对 64 `(1,1)`，含目标 API 测试 59/64、目标调用 158、覆盖 11/11；按测试数：`bincount`2、`corrcoef`5、`divide`8、`histogram`5、`linalg.eig`6、`linalg.svd`15、`row_stack`25、`sinc`25、`split`18、`swapaxes`18、`tensordot`7。
  - seed20261227 `ga_83WO8F8W`：`time=265.17`，invalid 1，结果对 63 `(1,1)`/1 `(0,0)`，含目标 API 测试 50/64、目标调用 163、覆盖 11/11；按测试数：`bincount`3、`corrcoef`14、`divide`8、`histogram`10、`linalg.eig`10、`linalg.svd`16、`row_stack`19、`sinc`19、`split`14、`swapaxes`3、`tensordot`25；唯一 invalid `2/ch_416ZCXfm` 两侧同错 `Array must not contain infs or NaNs`（`linalg.eig`）。
  - seed20261228 `ga_tB6zy3aQ`：`time=247.07`，invalid 1，结果对 63 `(1,1)`/1 `(0,0)`，含目标 API 测试 47/64、目标调用 116、覆盖 10/11（缺 `bincount`）；按测试数：`bincount`0、`corrcoef`12、`divide`13、`histogram`13、`linalg.eig`4、`linalg.svd`10、`row_stack`14、`sinc`6、`split`11、`swapaxes`18、`tensordot`2；唯一 invalid `1/ch_td81ov5r` 两侧同错 `autodetected range of [-1.0, inf] is not finite`（`histogram`）。
  - seed20261229 `ga_MV4pLd2E`：`time=268.60`，invalid 1，结果对 63 `(1,1)`/1 `(0,0)`，含目标 API 测试 53/64、目标调用 178、覆盖 11/11；按测试数：`bincount`11、`corrcoef`23、`divide`6、`histogram`28、`linalg.eig`8、`linalg.svd`18、`row_stack`15、`sinc`10、`split`12、`swapaxes`6、`tensordot`8；唯一 invalid `0/ch_lUv0X2ML` 两侧同错 `autodetected range of [1.0, inf] is not finite`（`histogram`）。
- 连同既有 seed20261226 后置校验回归（`time=251.93`，invalid 0，64/64 `(1,1)`，含目标 API 52/64、调用 122、覆盖 11/11），后置校验 5 种子合计：320 tests、invalid 3（全部两侧同错：1 `linalg.eig` 非有限 + 2 `histogram` 非有限；0 条 `bincount` 负输入）、结果对 `(1,1)=317`、`(0,0)=3`、0 单侧错误/候选、0 条 `sinc out`；`time` 均值±样本标准差 255.32±11.01 秒（合计 1276.62，范围 243.85–268.60），含目标 API 测试 261/320（均值 52.2±4.44），目标调用 737 次（均值 147.4±27.03），覆盖 `[11,11,11,10,11]`，并集 11/11；按测试数/调用数：`bincount`23/24、`corrcoef`60/78、`divide`47/56、`histogram`58/67、`linalg.eig`40/45、`linalg.svd`70/82、`row_stack`86/101、`sinc`81/94、`split`69/76、`swapaxes`59/66、`tensordot`45/48；其中 23 个含 `bincount` 测试均 `(1,1)`。
- 与同一 5 种子 `7072a8f` 后修复结果（`results/targeted11_pilot_b480_r4_postfix5_summary.json`）对照：invalid 5→3（2 条 `bincount` 负输入 + 2 `histogram` + 1 `linalg.eig` → 0 `bincount` + 2 `histogram` + 1 `linalg.eig`），结果对 `(1,1)/(0,0)` 315/5→317/3，覆盖 11/11 并集不变，覆盖次数 `[11,11,11,10,11]` 不变（seed20261228 仍缺 `bincount`）。seed20261225/27/28/29 与旧运行 a-side 测试代码 64/64 完全一致，说明后置校验在这 4 条轨迹上 0 次触发且未扰动 RNG/轨迹；仅 seed20261226 因 1 次回退后 GA 轨迹变化，与旧运行 25 个共同路径中 24 个代码相同（唯一变化为 `0/ch_3N51oqo4` 由负值 `CreateArray` 改为 `np.swapaxes(a21, -1, -1)`），旧另一条 invalid 路径 `2/ch_wN7mbph6` 在新轨迹未复现。新旧 5 种子墙钟均值/标准差 266.76±57.83→255.32±11.01 秒，但 4 条轨迹代码完全相同而墙钟仍明显波动，不能将差异解读为性能改善。汇总 JSON 写入 gitignored 的 `results/targeted11_pilot_b480_r4_postmutationfix5_summary.json`。
- 边界与状态：仅固定 5 种子小预算离线 CPU 验证，不证明全面语义覆盖或跨版本无差异；未改官方 artifact，不计入既有 37 次主统计，新确认 bug 0；结果/日志/汇总 JSON 均 gitignored；`e03e7f7` 及后续笔记汇总提交后续已随 `5b6c255` 推送。

## 2026-12-30 收尾推送与状态同步

- 推送重试（成功）：
```bash
cd "D:/paper reproduction/arraydiff-l3"
git push origin main
```
  结果：`To https://github.com/wangVitaminC/arraydiff-l3.git`、`dff4571..5b6c255  main -> main`，`PUSH_EXIT=0`；本地 `HEAD` 与远端 `origin/main` 均为 `5b6c25557ab3b0d5acaadd82ebf86ab4cd6441c7`，工作区干净。此前积压的 `431a03d`、`e03e7f7`、`5b6c255` 均已推送到远端。
- 文档状态同步：更新 `notes/handoff.md` 与 `notes/command-log.md` 中 T11 相关“待推送/尚未推送/网络恢复后推送”措辞为已推送 `5b6c255`，并在本日志追加本次收尾记录；未改代码、官方 artifact、实验结果或主统计，无 LLM/GPU 调用，新确认 bug 0。

## 2026-12-30 T11 b1800 长预算单次验证（seed 20261226）

- 配置：用户指示“先跑 1 次 b1800 的 T11 验证吧”；沿用 `e03e7f7` 后置校验 hook 及 b480/r4 配置，仅将预算提升至 1800 秒并移除 `ARRAYDIFF_MAX_ROUNDS` 上限（由 GA 时间预算停止），`--network none`、离线 CPU、0 LLM/GPU 调用：
```bash
cd "D:/paper reproduction/arraydiff-l3"
tag="targeted11_b1800_seed20261226_postmutationfix"
mkdir -p "results/$tag"
MSYS_NO_PATHCONV=1 docker run --rm --network none --name "arraydiff-${tag}" \
  -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_TARGETED11=1 -e ARRAYDIFF_API_SUBSET=T11 \
  -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_SEED=20261226 \
  -e PYTHONDONTWRITEBYTECODE=1 \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
  --mount "src=D:/paper reproduction/arraydiff-l3/results/$tag,target=/target,type=bind" \
  arraydiff-numpy-222-1264 -b 1800 -i 6 -m 12 -r /target \
  > "results/${tag}_run.log" 2>&1
```
- 运行状态：`results/targeted11_b1800_seed20261226_postmutationfix_run_status.log` 记录 `START targeted11_b1800_seed20261226_postmutationfix 2026-12-30T12:24:35+0800 seed=20261226 budget=1800 max_rounds=unset`、`END ... 2026-12-30T12:56:08+0800 exit=0`；容器已由 `--rm` 清理，`docker ps -a` 无残留。运行日志含 `[arraydiff-hook] targeted 11-API extension enabled (11 handlers)` 与 `API subset active: ['T11']`，未出现固定轮数上限日志。
- 结果：`results/targeted11_b1800_seed20261226_postmutationfix/ga_8KZWuV7t/reports/statistics.csv` 为 `round=26, time=1890.77, max_pop=12, budget=1800, test_count=350, invalid_test_count=41`；目录 111,491 KiB（约 108.9 MiB）/3,583 文件，`reports/` 仅有 `statistics.csv`，无 `bugs` 候选、无单侧错误。磁盘实际 350 对（round 0 为 25 对，round 1–25 各 13 对）：`(1,1)=309`、`(0,0)=41`、0 `(1,0)`/`(0,1)`；41 条 invalid 全部两侧错误消息相同：36 条 `np.histogram` 非有限范围（`autodetected range of [...] is not finite`）、3 条 `np.linalg.eig` 非有限（`Array must not contain infs or NaNs`）、2 条 `np.linalg.svd` 不收敛（`SVD did not converge`）；全部 82 个 `error.txt` 中 0 条 `negative elements` 错误，0 个 `np.sinc(..., out=...)` 调用。
- 覆盖与调用（a-side 测试代码正则统计）：覆盖 11/11；326/350 测试含目标 API（93.1%），目标 API 调用合计 39,448 次（后段交叉产生较长测试，a-side 测试行数中位 108、最大 2465）；按测试数/调用数：`bincount`213/3900、`corrcoef`227/2442、`divide`259/2957、`histogram`233/3301、`linalg.eig`240/4488、`linalg.svd`238/3341、`row_stack`245/3211、`sinc`263/3539、`split`236/3872、`swapaxes`252/4393、`tensordot`241/4004。213 个含 `bincount` 的测试中 39 个整体 invalid，但错误均为上述 histogram/eig/svd 两侧同错，不是 `bincount` 负输入错误。
- 后置校验与轨迹对照：运行日志共 4 条 `[arraydiff-hook] T11BinCount post-mutation validation reverted ...`（manipulation statement 3、52、253；create statement 563）。与同 seed b480/r4 后置校验回归（`results/targeted11_pilot_b480_r4_seed20261226_postmutationfix/ga_8KZWuV7t`：4 轮、time 251.93、64 tests、invalid 0、`(1,1)=64`）对照，前 4 轮 64 个路径的 a-side 测试代码 64/64 完全一致（共同路径 64、旧/新独有 0），说明移除轮数上限后延续同一确定性轨迹；新增 round 4–25 共 286 tests（245 `(1,1)` + 41 `(0,0)`），invalid 全部在后续轮次。
- 产物与边界：汇总写入 gitignored 的 `results/targeted11_b1800_seed20261226_postmutationfix_summary.json`；结果目录/日志/状态文件均 gitignored，未改代码、官方 artifact 或主统计；仅单次固定种子长预算离线验证，不证明全面语义覆盖、跨版本无差异或稳定候选/失败率；新确认 bug 0，无 LLM/GPU 调用。

## 2026-12-30 T11 b1800 长预算追加 2 个固定种子（seed 20261227、20261225）

- 配置：用户指示“再跑 2 个固定种子的 b1800 吧”；沿用 seed20261226 的后置校验 hook 和相同离线 CPU 配置（`ARRAYDIFF_ENABLE_TARGETED11=1`、`ARRAYDIFF_API_SUBSET=T11`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 1800 -i 6 -m 12 -r /target`、不设 `ARRAYDIFF_MAX_ROUNDS`、`--network none`、`--rm`、0 LLM/GPU 调用），仅替换 seed 与结果 tag，按顺序执行 seed20261227、seed20261225：
```bash
cd "D:/paper reproduction/arraydiff-l3"
for seed in 20261227 20261225; do
  tag="targeted11_b1800_seed${seed}_postmutationfix"
  mkdir -p "results/$tag"
  MSYS_NO_PATHCONV=1 docker run --rm --network none --name "arraydiff-${tag}" \
    -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_TARGETED11=1 -e ARRAYDIFF_API_SUBSET=T11 \
    -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_SEED="$seed" \
    -e PYTHONDONTWRITEBYTECODE=1 \
    --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
    --mount "src=D:/paper reproduction/arraydiff-l3/results/$tag,target=/target,type=bind" \
    arraydiff-numpy-222-1264 -b 1800 -i 6 -m 12 -r /target \
    > "results/${tag}_run.log" 2>&1
done
```
- 运行状态：`results/targeted11_b1800_seed20261227_postmutationfix_run_status.log` 记录 `START ... 2026-12-30T12:59:17+0800 seed=20261227 budget=1800 max_rounds=unset`、`END ... 2026-12-30T13:29:50+0800 exit=0`；`results/targeted11_b1800_seed20261225_postmutationfix_run_status.log` 记录 `START ... 2026-12-30T13:29:50+0800 seed=20261225 budget=1800 max_rounds=unset`、`END ... 2026-12-30T14:00:13+0800 exit=0`。两次日志均显示 T11 hook 启用，无固定轮数上限；`docker ps -a --filter name=arraydiff-targeted11` 为空。
- seed20261227 结果：`results/targeted11_b1800_seed20261227_postmutationfix/ga_83WO8F8W/reports/statistics.csv` 为 `round=32, time=1830.4, max_pop=12, budget=1800, test_count=428, invalid_test_count=20`；结果目录 67.02 MiB，磁盘实际 428 对（round 0 为 25 对，round 1–31 各 13 对）：`(1,1)=408`、`(0,0)=20`、0 单侧错误。20 条 invalid 全部两侧错误消息相同：14 条 `np.histogram` 非有限范围（`autodetected range of [...] is not finite`）+ 6 条 `np.linalg.eig` 非有限（`Array must not contain infs or NaNs`）；全部 `error.txt` 中 0 条 `negative elements`，0 个 `np.sinc(..., out=...)` 调用。覆盖 11/11；390/428 测试含目标 API（91.1%），目标 API 调用 7,972 次，测试行数中位 43/最大 272；按测试数/调用数：`bincount`181/589、`corrcoef`186/528、`divide`222/778、`histogram`282/911、`linalg.eig`176/551、`linalg.svd`191/927、`row_stack`233/761、`sinc`283/782、`split`287/710、`swapaxes`251/902、`tensordot`192/533。日志 1 条 revert：`T11BinCount post-mutation validation reverted create mutation at statement 15`。`reports/bugs/bugs.csv` 4 条 raw candidates，均 `array_data`：`9/ch_Cg5VWAYN` `np.linalg.svd(a603, compute_uv=True, full_matrices=True)[0]`、`9/ch_Di8D0m96` `np.linalg.svd(a849, compute_uv=True, full_matrices=True)[2]`、`12/ch_KP1U8M4B` `np.linalg.eig(a1361)[0]`、`16/ch_5A69dIEo` `np.linalg.svd(a1832, compute_uv=True, full_matrices=True)[0]`；4 条原始测试两侧均 `result.txt=1`、无 `error.txt`，对应最小复现位于 `reports/bugs/<ch>_minimal/`。与同 seed b480/r4 后置校验结果（`results/targeted11_pilot_b480_r4_seed20261227_postmutationfix/ga_83WO8F8W`）对照，前 4 轮 64/64 路径 a-side 测试代码完全一致（旧/新独有 0）。
- seed20261225 结果：`results/targeted11_b1800_seed20261225_postmutationfix/ga_259Ricc5/reports/statistics.csv` 为 `round=31, time=1820.48, max_pop=12, budget=1800, test_count=415, invalid_test_count=16`；结果目录 67.36 MiB，磁盘实际 415 对（round 0 为 25 对，round 1–30 各 13 对）：`(1,1)=399`、`(0,0)=16`、0 单侧错误。16 条 invalid 全部两侧错误消息相同：14 条 `np.histogram` 非有限范围 + 2 条 `np.linalg.svd` 不收敛（`SVD did not converge`）；全部 `error.txt` 中 0 条 `negative elements`，0 个 `np.sinc(..., out=...)` 调用。覆盖 11/11；365/415 测试含目标 API（88.0%），目标 API 调用 6,755 次，测试行数中位 35/最大 367；按测试数/调用数：`bincount`113/283、`corrcoef`134/299、`divide`162/688、`histogram`148/370、`linalg.eig`148/662、`linalg.svd`191/789、`row_stack`269/954、`sinc`196/497、`split`232/974、`swapaxes`210/655、`tensordot`155/584。日志 1 条 revert：`T11BinCount post-mutation validation reverted manipulation mutation at statement 77`。`reports/bugs/bugs.csv` 2 条 raw candidates，均 `array_data`：`14/ch_bCeqCm6u` `np.linalg.svd(a190, compute_uv=True, full_matrices=False)[2]`、`15/ch_pW8SvQ0y` `np.linalg.svd(a548, compute_uv=True, full_matrices=True)[0]`；2 条原始测试两侧均 `result.txt=1`、无 `error.txt`，对应最小复现位于 `reports/bugs/<ch>_minimal/`。与同 seed b480/r4 后置校验结果（`results/targeted11_pilot_b480_r4_seed20261225_postmutationfix/ga_259Ricc5`）对照，前 4 轮 64/64 路径 a-side 测试代码完全一致（旧/新独有 0）。
- 6 条 raw candidates 只读对照（宿主 NumPy 2.5.1 读取容器 `a/b/result_arrays.npz`）：差异均出现在 `linalg.svd`/`linalg.eig` 输出，最小复现分别为 `ones((6,5))`→SVD U（`ch_Cg5VWAYN`，max_abs 1.414）、`tri(5,k=3)`→SVD Vh（`ch_Di8D0m96`，1.600）、行向量 `[[0,1,-1,-1,1]]`→SVD Vh→`swapaxes`→`eig` 特征值（`ch_KP1U8M4B`，顺序/微小数值差异，max_abs 2.0）、`tri(8,k=6)`→SVD U（`ch_5A69dIEo`，1.304）、`ones((1,7))`→两次 SVD 的 Vh（`ch_bCeqCm6u`，1.174）、同一 Vh→`corrcoef`（差异 2.03e-17）→`divide`→SVD U（`ch_pW8SvQ0y`，1.252）。初步观察对应退化/重复奇异值矩阵的奇异向量/特征向量基选择非唯一或微小数值传播；**均为待确认**，尚未在 2.2.2/1.26.4 容器内重跑最小复现并完成上游版本/issue 核实，不计入已确认 bug，新确认 bug 0。
- 3 seed 汇总（含 seed20261226）：1,193 tests、`(1,1)/(0,0)=1,116/77`、77 invalid 全部两侧同错（64 histogram + 9 eig + 4 svd）、6 条 raw candidates（均在新增 2 seed，seed20261226 为 0）、0 单侧错误；3 次均值±样本标准差：测试 397.67±41.79、墙钟 1847.22±38.04 秒、轮次 29.67±3.21、invalid 25.67±13.43、raw candidates 2.00±2.00、含目标 API 测试 360.33±32.25、目标调用 18,058.33±18,533.99（seed20261226 39,448 次受后段长测试膨胀影响，最大 2465 行；新增 2 seed 最大 272/367 行）、速率 0.21563±0.02660 tests/s，覆盖均 11/11；507 个含 `bincount` 测试中 68 个整体 invalid，均为 histogram/eig/svd 两侧同错，0 条 bincount 负输入错误。汇总 JSON 为 `results/targeted11_b1800_seed20261227_postmutationfix_summary.json` 与 `results/targeted11_b1800_seed20261225_postmutationfix_summary.json`（gitignored）；未改代码、官方 artifact 或主统计，无 LLM/GPU 调用。

## 2026-12-30 T11 线性代数 6 条候选 triage（2.2.2/1.26.4 容器与宿主 2.5.1/2.6.0）

- 配置：用户指示“按你说的做”；针对 T11 b1800 seed20261227（`ga_83WO8F8W`）4 条与 seed20261225（`ga_259Ricc5`）2 条 `array_data` raw candidates，新增 `scripts/t11_linalg_degenerate_probe.py`，在宿主与 Docker 镜像 `arraydiff-numpy-222-1264` 内重跑最小 NumPy 片段；容器运行均 `--rm --network none`、只读挂载 `scripts/`，0 LLM/GPU 调用，官方 artifact 未修改。
```bash
cd "D:/paper reproduction/arraydiff-l3"
python -m py_compile scripts/t11_linalg_degenerate_probe.py
mkdir -p results/triage_t11_linalg_degenerate_probe
python -I scripts/t11_linalg_degenerate_probe.py > results/triage_t11_linalg_degenerate_probe/host_numpy_251.json
MSYS_NO_PATHCONV=1 docker run --rm --network none \
  --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/probe,type=bind,readonly' \
  arraydiff-numpy-222-1264 /probe/t11_linalg_degenerate_probe.py \
  > results/triage_t11_linalg_degenerate_probe/numpy_222.json
MSYS_NO_PATHCONV=1 docker run --rm --network none \
  --entrypoint /opt/conda/envs/py_310_numpy_1264/bin/python \
  --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/probe,type=bind,readonly' \
  arraydiff-numpy-222-1264 /probe/t11_linalg_degenerate_probe.py \
  > results/triage_t11_linalg_degenerate_probe/numpy_1264.json
```
- 容器复核与重复性：重复运行分别写入 `numpy_222_repeat2.json`、`numpy_1264_repeat2.json`，两次 `cmp -s` 均与首次输出逐字节一致；`docker image inspect --format '{{.Id}}' arraydiff-numpy-222-1264` 为 `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`；`--rm` 后无残留容器。宿主探针记录 NumPy 2.5.1 / Python 3.12.9 / win32 AMD64；容器记录 2.2.2（Python 3.10.16）与 1.26.4（Python 3.10.18），均 Linux x86_64。
- 隔离安装最新版 NumPy 2.6.0 并运行宿主探针（结果 `host_numpy_260.json`，安装日志 `pip_numpy260.log`）：
```bash
cd "D:/paper reproduction/arraydiff-l3"
python -m pip install --disable-pip-version-check --no-cache-dir \
  --target results/triage_t11_linalg_degenerate_probe/numpy_260 numpy==2.6.0 \
  > results/triage_t11_linalg_degenerate_probe/pip_numpy260.log 2>&1
python -I -c "import sys, runpy; sys.path.insert(0, r'D:/paper reproduction/arraydiff-l3/results/triage_t11_linalg_degenerate_probe/numpy_260'); runpy.run_path(r'D:/paper reproduction/arraydiff-l3/scripts/t11_linalg_degenerate_probe.py', run_name='__main__')" \
  > results/triage_t11_linalg_degenerate_probe/host_numpy_260.json
```
- 上游核实（只读检索）：PyPI 最新 NumPy 版本为 2.6.0（安装成功，`host_numpy_260.json` 实际运行）；`numpy.linalg.eig` 文档明确特征值不保证有序、重复特征值按重数返回；`numpy/numpy#12341`（closed completed，2018-11-06）已解释退化/重复奇异值下 SVD 基不唯一；`numpy/numpy#29000`（closed completed，2026-03-06）解释 2.5.1/2.6.0 `eig` 返回 `complex128`（虚部为 0）。未发现匹配的开放上游缺陷，未提交 issue。
- 关键结果：6 条候选均为 `非缺陷`（SVD 零空间/重奇异值正交基选择非唯一或 `eig` 特征值顺序差异）；2.2.2 vs 1.26.4 输出最大绝对差分别为 `ch_Cg5VWAYN` 1.414、`ch_Di8D0m96` 1.600、`ch_KP1U8M4B` 原始 2.0（排序后特征值多重集差 ≤5.55e-16、残差 ≤6.66e-16）、`ch_5A69dIEo` 1.304、`ch_bCeqCm6u` 1.174、`ch_pW8SvQ0y` 1.252（中间量 `corrcoef` 差 2.03e-17）；重建/正交/特征方程残差 ≤ 约 `1e-15`；宿主 2.5.1/2.6.0 仍给不同等价 SVD 基（差约 1.19–1.73，重建 ≤1.32e-15、正交 ≤7.77e-16），`eig` 在 2.5.1/2.6.0 返回 `complex128`（排序后差 ≤6.66e-16、残差 ≤3.33e-16）。写入 `triage/20261230-numpy-222-1264-t11-svd-eig-degenerate-basis.md`，并同步 `report/report.md`、`README.md`、`SUMMARY.md`、`notes/handoff.md`；原始 `reports/bugs/bugs.csv` 未修改，结果目录 gitignored；新确认 bug 仍为 0。
- 工作区检查：`python -m py_compile scripts/t11_linalg_degenerate_probe.py`、`git diff --check`、`git status`。

## 2026-12-30 T11 b1800 长预算再追加 2 个固定种子（seed 20261228、20261229）及 eig 顺序候选 triage

- 配置：用户指示“补跑 2 个固定种子的 T11 b1800 吧”；沿用此前 T11 b1800 的后置校验 hook 和相同离线 CPU 配置（`ARRAYDIFF_ENABLE_TARGETED11=1`、`ARRAYDIFF_API_SUBSET=T11`、`ARRAYDIFF_COMPARE_FIX=1`、`-b 1800 -i 6 -m 12 -r /target`、不设 `ARRAYDIFF_MAX_ROUNDS`、`--network none`、`--rm`、0 LLM/GPU 调用），仅替换 seed 与结果 tag，按顺序执行 seed20261228、seed20261229：
```bash
cd "D:/paper reproduction/arraydiff-l3" && for seed in 20261228 20261229; do
  tag="targeted11_b1800_seed${seed}_postmutationfix"
  mkdir -p "results/$tag"
  status="results/${tag}_run_status.log"
  echo "START $tag $(date +%Y-%m-%dT%H:%M:%S%z) seed=$seed budget=1800 max_rounds=unset" >> "$status"
  MSYS_NO_PATHCONV=1 docker run --rm --network none --name "arraydiff-${tag}" \
    -e PYTHONPATH=/hook -e ARRAYDIFF_ENABLE_TARGETED11=1 -e ARRAYDIFF_API_SUBSET=T11 \
    -e ARRAYDIFF_COMPARE_FIX=1 -e ARRAYDIFF_SEED="$seed" \
    -e PYTHONDONTWRITEBYTECODE=1 \
    --mount 'src=D:/paper reproduction/arraydiff-l3/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly' \
    --mount "src=D:/paper reproduction/arraydiff-l3/results/$tag,target=/target,type=bind" \
    arraydiff-numpy-222-1264 -b 1800 -i 6 -m 12 -r /target \
    > "results/${tag}_run.log" 2>&1
  rc=$?
  echo "END $tag $(date +%Y-%m-%dT%H:%M:%S%z) exit=$rc" >> "$status"
  if [ "$rc" -ne 0 ]; then exit "$rc"; fi
done
```
- 运行状态：`results/targeted11_b1800_seed20261228_postmutationfix_run_status.log` 记录 `START ... 2026-12-30T14:18:51+0800 seed=20261228 budget=1800 max_rounds=unset`、`END ... 2026-12-30T14:49:08+0800 exit=0`；`results/targeted11_b1800_seed20261229_postmutationfix_run_status.log` 记录 `START ... 2026-12-30T14:49:08+0800 seed=20261229 budget=1800 max_rounds=unset`、`END ... 2026-12-30T15:20:16+0800 exit=0`。两次日志均显示 T11 hook 启用，无固定轮数上限；`docker ps` 无残留容器。
- seed20261228 结果：`results/targeted11_b1800_seed20261228_postmutationfix/ga_tB6zy3aQ/reports/statistics.csv` 为 `round=23, time=1813.62, max_pop=12, budget=1800, test_count=311, invalid_test_count=34`；结果目录 80,366 KiB（约 78.48 MiB），磁盘实际 311 对：`(1,1)=277`、`(0,0)=34`、0 单侧错误。34 条 invalid 全部两侧错误消息相同：28 条 `np.histogram` 非有限范围 + 3 条 `np.linalg.svd` 不收敛 + 2 条 `np.linalg.eig` 非有限 + 1 条 `np.bincount` 负输入（`'list' argument must have no negative elements`，两侧同报同错，非缺陷）；0 个 `np.sinc(..., out=...)` 调用。覆盖 11/11；277/311 测试含目标 API（89.1%），目标 API 调用 21,544 次，测试行数中位 95/最大 1318；按测试数/调用数：`bincount`176/2569、`corrcoef`200/2086、`divide`213/2036、`histogram`224/2102、`linalg.eig`190/1794、`linalg.svd`200/1662、`row_stack`207/1543、`sinc`204/1567、`split`205/1922、`swapaxes`214/2313、`tensordot`181/1950。日志 0 条 `T11BinCount post-mutation validation reverted`。`reports/bugs/bugs.csv` 1 条 raw candidate：`19/ch_6p5qAr37` `np.linalg.eig(a1272)[0]`（`array_data`）。
- seed20261229 结果：`results/targeted11_b1800_seed20261229_postmutationfix/ga_MV4pLd2E/reports/statistics.csv` 为 `round=36, time=1865.31, max_pop=12, budget=1800, test_count=480, invalid_test_count=32`；结果目录 95,586 KiB（约 93.35 MiB），磁盘实际 480 对：`(1,1)=448`、`(0,0)=32`、0 单侧错误。32 条 invalid 全部两侧错误消息相同：28 条 `np.histogram` 非有限范围 + 2 条 `np.linalg.eig` 非有限 + 2 条 `np.linalg.svd` 不收敛；0 条 `negative elements` 错误，0 个 `np.sinc(..., out=...)` 调用。覆盖 11/11；430/480 测试含目标 API（89.6%），目标 API 调用 10,255 次，测试行数中位 43/最大 602；按测试数/调用数：`bincount`169/523、`corrcoef`299/924、`divide`291/1399、`histogram`262/729、`linalg.eig`226/684、`linalg.svd`340/1369、`row_stack`285/1233、`sinc`220/778、`split`239/840、`swapaxes`268/983、`tensordot`249/793。日志 0 条 revert。`reports/bugs/bugs.csv` 1 条 raw candidate：`9/ch_G3zk4gNg` `np.linalg.eig(a104)[0]`（`array_data`）。
- 前 4 轮轨迹对照：两 seed 前 4 轮各 64 个路径的 a-side 测试代码均与各自 b480/r4 后置校验结果（`results/targeted11_pilot_b480_r4_seed20261228_postmutationfix/ga_tB6zy3aQ`、`results/targeted11_pilot_b480_r4_seed20261229_postmutationfix/ga_MV4pLd2E`）64/64 完全一致。
- 5 种子汇总（含既有 seed20261226、20261227、20261225）：合计 1,984 tests、`(1,1)/(0,0)=1,841/143`、0 单侧错误；143 条 invalid 全部两侧同错（120 histogram 非有限范围 + 13 eig 非有限 + 9 svd 不收敛 + 1 bincount 负输入两侧同错）；8 条 raw candidates（按 seed 20261225/26/27/28/29 为 2/0/4/1/1）；5 次均值±样本标准差：测试 396.80±66.67、墙钟 1844.12±32.80 秒、轮次 29.60±5.13、invalid 28.60±10.33、raw candidates 1.60±1.52、含目标 API 测试 357.60±58.82（1,788/1,984，90.2±2.01%）、目标调用 17,194.80±13,750.73（合计 85,974）、速率 0.21514±0.03571 tests/s，覆盖均 11/11、均 0 个 `sinc out`。汇总 JSON 为 `results/targeted11_b1800_seed<seed>_postmutationfix_summary.json`（gitignored）；未改代码、官方 artifact 或主统计，无 LLM/GPU 调用。
- 2 条 eig 候选 triage：新增 `scripts/t11_eig_order_probe.py`，在宿主与 Docker 镜像 `arraydiff-numpy-222-1264` 内重跑最小 NumPy 片段，容器运行均 `--rm --network none`、只读挂载 `scripts/`，0 LLM/GPU 调用，官方 artifact 未修改：
```bash
cd "D:/paper reproduction/arraydiff-l3" && python -m py_compile scripts/t11_eig_order_probe.py && mkdir -p results/triage_t11_eig_order_probe && python -I scripts/t11_eig_order_probe.py > results/triage_t11_eig_order_probe/host_numpy_251.json && MSYS_NO_PATHCONV=1 docker run --rm --network none --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/probe,type=bind,readonly' arraydiff-numpy-222-1264 /probe/t11_eig_order_probe.py > results/triage_t11_eig_order_probe/numpy_222.json && MSYS_NO_PATHCONV=1 docker run --rm --network none --entrypoint /opt/conda/envs/py_310_numpy_1264/bin/python --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/probe,type=bind,readonly' arraydiff-numpy-222-1264 /probe/t11_eig_order_probe.py > results/triage_t11_eig_order_probe/numpy_1264.json && MSYS_NO_PATHCONV=1 docker run --rm --network none --entrypoint /opt/conda/envs/py_310_numpy_222/bin/python --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/probe,type=bind,readonly' arraydiff-numpy-222-1264 /probe/t11_eig_order_probe.py > results/triage_t11_eig_order_probe/numpy_222_repeat2.json && MSYS_NO_PATHCONV=1 docker run --rm --network none --entrypoint /opt/conda/envs/py_310_numpy_1264/bin/python --mount 'src=D:/paper reproduction/arraydiff-l3/scripts,target=/probe,type=bind,readonly' arraydiff-numpy-222-1264 /probe/t11_eig_order_probe.py > results/triage_t11_eig_order_probe/numpy_1264_repeat2.json && python -I -c "import sys, runpy; sys.path.insert(0, r'D:/paper reproduction/arraydiff-l3/results/triage_t11_linalg_degenerate_probe/numpy_260'); runpy.run_path(r'D:/paper reproduction/arraydiff-l3/scripts/t11_eig_order_probe.py', run_name='__main__')" > results/triage_t11_eig_order_probe/host_numpy_260.json && cmp -s results/triage_t11_eig_order_probe/numpy_222.json results/triage_t11_eig_order_probe/numpy_222_repeat2.json && echo "222 repeat identical" && cmp -s results/triage_t11_eig_order_probe/numpy_1264.json results/triage_t11_eig_order_probe/numpy_1264_repeat2.json && echo "1264 repeat identical" && ls -la results/triage_t11_eig_order_probe
```
- 容器复核与重复性：重复运行写入 `numpy_222_repeat2.json`、`numpy_1264_repeat2.json`，两次 `cmp -s` 均与首次输出逐字节一致；`docker image inspect --format '{{.Id}}' arraydiff-numpy-222-1264` 为 `sha256:3c6611a3032d7ba0b3b0e26096a6c32332d8550a1c857a3c273f2c546037c338`；`--rm` 后无残留容器。宿主探针记录 NumPy 2.5.1 / Python 3.12.9 / win32 AMD64；容器记录 2.2.2（Python 3.10.16）与 1.26.4（Python 3.10.18），均 Linux x86_64；隔离 2.6.0 复用此前 `results/triage_t11_linalg_degenerate_probe/numpy_260`。
- 上游核实（只读检索）：PyPI 最新 NumPy 版本为 2.6.0（安装成功，`host_numpy_260.json` 实际运行）；`numpy.linalg.eig` 文档明确特征值不保证有序、重复特征值按重数返回；`numpy/numpy#12341`（closed completed，2018-11-06）已解释退化/重复奇异值下 SVD 基不唯一；`numpy/numpy#29000`（closed completed，2026-03-06）解释 2.5.1/2.6.0 `eig` 返回 `complex128`（虚部为 0）。未发现匹配的开放上游缺陷，未提交 issue。
- 关键结果：2 条候选均为 `非缺陷`（`eig` 特征值顺序非保证 + 重复零特征值舍入）；`ch_6p5qAr37` 最小复现 `a118 = np.array([[1,-1,69,0,-7],[1,0,-1,1,-1]], dtype="int64", order="F"); a1272=np.corrcoef(a118); np.linalg.eig(a1272)[0]`，原始两侧输出 `[1.479664112956566, 0.520335887043434]` 与 `[0.520335887043434, 1.479664112956566]`，输入 `a1272` 差 1.1102230246251565e-16，原始 `eig` 差 0.9593282259131319，排序后差 0.0，特征方程残差 ≤2.22e-16；`ch_G3zk4gNg` 最小复现 `a104=np.tri(5, M=None, k=3, dtype="int64"); np.linalg.eig(a104)[0]`，原始两侧输出 `[0.20871215252207964, 4.7912878474779195, 5.551115123125782e-17, 6.162975822039155e-33, 0.0]` 与 `[4.791287847477918, 0.2087121525220804, -2.2204460492503091e-16, 0.0, 0.0]`，原始差 4.582575694955839，排序后差 1.7763568394002505e-15，残差 ≤1.55e-15；两条均 `result=1` 无错误。宿主 NumPy 2.5.1 与隔离 2.6.0 返回 `complex128`（虚部 0，与 numpy/numpy#29000 一致），排序后差 0.0 / ≤5.55e-17、残差 ≤3.89e-16。写入 `triage/20261230-numpy-222-1264-t11-eig-order.md`，并同步 `report/report.md`、`README.md`、`SUMMARY.md`、`notes/handoff.md` 与 `notes/command-log.md`；triage 总数 13 条（6 已确认/1 已提交/3 非缺陷/3 待确认），新确认 bug 0。
- 工作区检查：`python -m py_compile scripts/t11_eig_order_probe.py`、`git diff --check`、`git status`。

## 2026-12-30 复核 3 条待确认 FFT triage 记录（NumPy 2.5.1 / 2.6.0 与上游核实）

- 目的：复核 `triage/20261224-numpy-222-1264-fft-freq-device-parameter.md`、`triage/20261224-numpy-222-1264-fft-out-parameter.md`、`triage/20261224-numpy-222-255-fft-empty-axes-out.md` 的“待确认”状态；离线 CPU，无 LLM/GPU 调用，官方 artifact 未修改，未新建上游 issue。
- 探测命令（Git Bash，结果位于 gitignored `results/triage_fft_pending_recheck/`）：

```bash
cd "D:/paper reproduction/arraydiff-l3" && mkdir -p results/triage_fft_pending_recheck
python -I scripts/fft_param_diff_probe.py > results/triage_fft_pending_recheck/fft_param_host_numpy_251.json
python -I -c "import sys, runpy; sys.path.insert(0, r'D:/paper reproduction/arraydiff-l3/results/triage_t11_linalg_degenerate_probe/numpy_260'); runpy.run_path(r'D:/paper reproduction/arraydiff-l3/scripts/fft_param_diff_probe.py', run_name='__main__')" > results/triage_fft_pending_recheck/fft_param_numpy_260.json
python -I scripts/fft_out_contract_probe.py > results/triage_fft_pending_recheck/fft_out_contract_host_numpy_251.json
ARRAYDIFF_PROBE_NUMPY_PATH="D:/paper reproduction/arraydiff-l3/results/triage_t11_linalg_degenerate_probe/numpy_260" python -I scripts/fft_out_contract_probe.py > results/triage_fft_pending_recheck/fft_out_contract_numpy_260.json
```

- 结果摘要：宿主 NumPy 2.5.1 与隔离 NumPy 2.6.0 的 `fft_param_diff_probe.py` 均 15 用例，`device_fftfreq`/`device_rfftfreq` 均 `ok` 且返回值与 2.2.2 相同（`[0.0, 0.25, -0.5, -0.25]` / `[0.0, 0.25, 0.5]`），12 个 `out_*` 均 `returned_is_out=True`、`shares_memory=True`、`out_changed=True`（含 2.2.2 曾忽略 `out` 的 `ifft2`/`irfft2`，#30909 已 2.5.0 修复），`out_fft_wrong_shape` 仍抛 `ValueError: output array has wrong shape.`。`fft_out_contract_probe.py` 两版本各 178 用例：2.5.1 保留旧的空 axes 行为；2.6.0 上 `fft2/ifft2/rfft2/fftn/ifftn/rfftn` 三种空 axes 用例均 `ok` + `DeprecationWarning: N-D transforms with no axes to transform are deprecated and will raise a ValueError in a future version of NumPy. (Deprecated NumPy 2.6)`，仍 `returned_is_input=True`、`returned_is_out=False`、返回 dtype `float64`、带 `out` 时 `out_changed=False`；`irfft2/irfftn` 三种空 axes 用例均 `error`/`ValueError: N-D transforms need at least one axis to transform.`，无 warning。
- 源码/发布说明证据：NumPy 2.0.0 release notes（保存于 `results/triage_fft_pending_recheck/numpy_200_release_notes.rst`）记录 `gh-25233`（`device`/`to_device` 等，仅 `device="cpu"`）与 `gh-25536`（全部 FFT 例程新增 `out`）；隔离 2.6.0 的 `numpy/fft/_helper.py` 中 `fftfreq`/`rfftfreq` 签名含 `device=None`，docstring 标注 `.. versionadded:: 2.0.0` 与仅 Array-API interoperability。
- 上游核实命令（本地 shallow clone `results/triage_fft_pending_recheck/numpy_main_git`，`main` HEAD `552d2031`，2026-12-30；PyPI JSON 查询超时，2.6.0 以隔离已安装版本与 GitHub tag `v2.6.0` 为准）：

```bash
git clone --quiet --filter=blob:none --no-checkout --depth=200 https://github.com/numpy/numpy.git results/triage_fft_pending_recheck/numpy_main_git
git -C results/triage_fft_pending_recheck/numpy_main_git log --all --grep='33654' --oneline
git -C results/triage_fft_pending_recheck/numpy_main_git show -s --format='%H%n%cI%n%s' 9c81814df74626f0dd72cee360e391de1d2baa3b 3af239aae0a96ad94da114504d3235f853743ccb 58ae584403051dcd2056843dab10787c4647df74
git -C results/triage_fft_pending_recheck/numpy_main_git diff 9c81814d 3af239aa -- numpy/fft/_pocketfft.py
```

- 上游结果：PR #33654 合并提交 `9c81814d`（2026-12-24T21:10:56-05:00，`BUG: fft: return a copy and honor out for empty axes (#33654)`）在 `main`；tag `v2.6.0` `58ae5844`（2026-12-28）通过 PR #33840 的回移植 `3af239aa`（合并 `847be6b8`，2026-12-25）包含同一 FFT diff（`git diff 9c81814d 3af239aa -- numpy/fft/_pocketfft.py` 无输出）；最终 diff 仅加 `allow_empty_axes=False`（弃用警告 / `irfft*` `ValueError`），未实现标题所称 copy/`out` 写入。
- 状态与文档：`fft-freq-device-parameter`、`fft-out-parameter` 更新为 `已确认（有意 API 变更，非缺陷）`；`fft-empty-axes-out` 更新为 `已确认（已知上游问题...）`（2.6.0 弃用警告/`ValueError`，不重复提交）；triage 分布 13 条 = 9 已确认/1 已提交/3 非缺陷/0 待确认；同步 3 条记录、`report/report.md`、`README.md`、`SUMMARY.md`、`notes/fuzzer-mechanics.md`、`notes/fft-experiment-summary.md`、`notes/handoff.md` 与本日志。
- 工作区检查：`git diff --check`、`git status`。

## 2026-12-30 复核 `#33824` 最新状态并清理临时文件 `ssS`

- 目的：确认 `numpy/numpy#33824` 在 2026-12-27 本项目回复后的最新上游状态；检查并清理仓库根目录 untracked 临时文件 `ssS`。只读查询 GitHub，无 LLM/GPU/API 凭据写入，未修改官方 artifact 或实验数据。
- 状态复核：`gh` 不可用；直接 `api.github.com` 连接超时，改用 GitHub issue HTML 页面内嵌 JSON 只读解析（未发布评论或修改 issue）。结果：`OPEN` / `Backlog`，无 labels、assignees、milestone，`totalCommentsCount=5`，`updated_at=2026-12-27T17:05:32Z`，`locked=false`；除此前 3 条评论外，新增 2026-12-27T13:01:49Z 维护者 `ngoldbaum` 评论 “Don't copy/paste from an LLM. Use your own words.”（comment 8120933396）及 2026-12-27T17:05:32Z 第三方用户 `yassinox-uz` 回复同意（comment 8125763432，非技术确认）；无新的技术结论、标签、里程碑或修复 PR 进展。
- `ssS` 检查与删除：`git status --short` 显示 `?? ssS`；`ls -l ssS` 为 5,402 字节、mtime 2026-12-30 15:29:30 +0800；`sha256sum ssS` 为 `6919dd0edda03c9fe66291d87ee4136ef7cb2e856594c670fade77fd409bb5f2`；只读解析确认其为 PR #33654 的公开 GitHub API JSON 元数据（非 #33824；无 API 凭据/令牌；仓库内无 `ssS` 引用）。经用户确认后执行：

```bash
cd "D:/paper reproduction/arraydiff-l3" && git status --short && ls -l ssS && sha256sum ssS && rm -- ssS && git status --short
```

- 文档同步：`README.md`、`SUMMARY.md`、`report/report.md`、`triage/20261224-numpy-222-255-fft-out-wrong-shape-broadcast.md`、`notes/issue-draft-fft-out-wrong-shape-broadcast.md`、`notes/fft-experiment-summary.md`、`notes/fuzzer-mechanics.md`、`notes/handoff.md` 与本日志；triage 保持 13 条 = 9 已确认/1 已提交/3 非缺陷/0 待确认，新确认 bug 0。
- 工作区检查：`git diff --check`、`git status --short`（`ssS` 已删除，仅剩上述 8 个文档修改，未提交/推送）。
