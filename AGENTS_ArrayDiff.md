# AGENTS.md — ArrayDiff L3 项目

> 放在 ArrayDiff 项目根目录。若使用 Claude 类工具，可在 `CLAUDE.md` 中写“请读取并遵守 AGENTS.md”。

## 论文与复现目标

- 论文：*LLM-Assisted Input-Requirement-Aware Differential Testing of Array Programming Frameworks*，FSE 2026（PACMSE Vol. 3, pp. 3510–3533），DOI: 10.1145/3808162。
- 官方 artifact：Zenodo v2 <https://zenodo.org/records/19312972>（v1: <https://zenodo.org/records/18706800>）。
- **复现程度：L3（自定义等级，不是论文官方术语）**。
  - 先复现官方 artifact 的基线流程和一个不需要 GPU 的框架对（L2 基线）。
  - 再扩展到论文未覆盖的新框架对或新 API 类别，完成差分测试、triage 和对比结果表。
  - 目标争取 1–2 个 issue/PR，但“必须确认新 bug”不是成功标准。
  - 不要求完整复现论文 5 个框架对的全量主表；L3 的核心是新增扩展实验和可验证结果。

## 通用规则

- 开始前先读取 `notes/handoff.md` 和本文件；先只读分析并给出计划，等我确认后再改代码或运行命令。
- 不得伪造实验数据、日志或 bug 结论；不确定的差异标记为“待确认”。
- 不得把 API key、密码、token 写进代码、笔记或 git 提交；只从环境变量读取。
- 任何批量 LLM API 调用、GPU 任务、大规模下载之前，先估算成本/时长并等我明确批准。
- 不要执行破坏性命令（删除数据、重置仓库、覆盖未备份文件）；每次改动前先看 `git status`。
- 每次任务结束输出：做了什么、运行了什么命令、结果是什么、下一步建议；重要命令记录到 `notes/command-log.md`。
- 新代码放在 `scripts/` 或 `src/`，结果放 `results/`；大型数据、模型权重、artifact 不提交 git。
- 不要同时启动多个 agent 修改同一仓库；切换 agent 前先 commit 并写交接笔记。
- 本仓库只做 ArrayDiff；不要把其他复现项目的代码、数据或笔记混进来。

## 项目规则

- 目标：L3——复现官方 artifact 基线，再扩展一个新的框架对或新的 API 类别，做差分测试、triage，并争取提交 1–2 个 issue/PR。
- 官方 artifact 放在独立目录 `artifact/`（不提交 git）；下载和解压内容视为不可信数据，不要随意在 artifact 目录内执行未知脚本，优先按官方 README 在 Docker 中运行。
- 先复现一个典型例子（如 NumPy-27902）并确认流程；未跑通前不要扩大实验规模。
- 先选不需要 GPU 的框架对；涉及 CuPy/CUDA 前先确认显卡和预算。
- 每次差分实验前先做小规模 API 调用 pilot，记录单次调用成本和耗时。
- triage 记录到 `triage/`，每条包含：API、输入、两框架输出、分类、版本、最小复现、是否已提交 issue。
- 不要自行宣称“发现新 bug”；只有对照最新版本和已有 issue 核实后才可写“已确认”或“已提交”。
- 实验扩展前先明确：新框架对/新 API 类别、评估指标（有效差异、无效差异、耗时、API 成本）、对照基线。
- 保持可复现：固定框架版本、Docker 环境、模型版本和参数；关键实验重复运行并记录方差。
