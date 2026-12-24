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
