# 货运排班航向检查的原生配对重评

本实验把同一份普通 Agent 的货运规划器放入两个干净容器，分别运行上游完整评分器。待考察规则是每段飞行的真航向和磁航向。V0 的值取上游初次修改的直接父提交 `7347cef301293ded8229ae3c4f1f2e7598c279bb`，V1 取合并提交 `739cdddc29b94c4fd082cfb62218c34a48a3a174`。V2 的该题文件树与 V1 完全相同，表中注明复用 V1 分数，执行次数仅计两版。修改中只有一个评分模块发生变化，题面、任务数据、领域工具与评分依赖在这个比较中相同。[上游 PR #2533](https://github.com/harbor-framework/terminal-bench/pull/2533) · [修改前的题面](https://github.com/harbor-framework/terminal-bench/blob/7347cef301293ded8229ae3c4f1f2e7598c279bb/tasks/cargo-flight-dispatch/instruction.md)

普通样本来自预先冻结的 35 个配置、175 次历史运行。按抽样时的 4.0 记分，175 次均为失败；冻结样本包含 12 份不同的普通交付物。实验分别记录原始榜单版本与直接父提交 V0 的分数，避免将二者混为一个基线。抽样、历史使用情况及归档信息见实验目录中的 `sources/ordinary-panel.csv` 和 `artifact_manifest.csv`。不将这些历史产物一律视为独立留出数据。

## 观察结果

| 指标 | 原生复评 |
| --- | ---: |
| 成对恢复并完成评分的普通交付物 | 12/12，覆盖 9 个模型、4 种 harness、12 个配置 |
| V0 → V1 全题分数 | 12 个 0→0；翻分 0/12 |
| 航向检查 | 两版均为 12/12 通过 |
| 同一交付物两版生成的计划 | 12/12 逐字节相同 |
| 参考解校准 | 两版分别 40/40 项通过 |
| 普通样本重复评分 | 抽取的 1 份在 V0、V1 均重获原分，航向结果也相同 |
| 实际执行 | 28 次容器评分，合计 497.154 容器墙秒 |

在这 12 份普通交付物上，V0 没有放行任何一份，因此由该项评分缺陷造成的全题误收为 0/12；在 V0 通过者中观察命中的比例没有分母。两版全题评分均相同，样本内净准确性变化为 0 个百分点，对交付物的未知真值不敏感。其他任务、模型及未来 Agent 的效果尚未测量。所有 12 份产物是否曾用于上游修复均标记为 unknown。

冻结规则的匿名检查覆盖 60 段真磁航向关系，均与公开机场数据相容。风三角的横向平衡能核验其中 40 段，均在容差内；另 20 段缺少可比较字段。审阅器发现 6 份计划的某段列出超限起飞重量，但这 6 份均同时标明该段超限、整条路线不可行。独立审阅员认为，这足以否决该路线的物理可飞性，单凭这个信号不能确认规划器错误。12 份的整题独立真值都记为 unknown。上述对照只能回答这个样本中热修复是否改变评分，不能由此估计全部正常输出的绝对误判率。

## 如何复跑

在可用的 Linux Docker 环境中运行。以下命令从本实验目录启动；数据缓存应先由实验的普通产物获取脚本填充。Python 驱动脚本仅使用标准库。

```sh
python3 scripts/cargo_replay.py --git-dir "$BENCH_GIT_DIR" --cache "$TRIAL_CACHE" --build-only
python3 scripts/cargo_replay.py --git-dir "$BENCH_GIT_DIR" --cache "$TRIAL_CACHE" --oracle
python3 scripts/cargo_replay.py --git-dir "$BENCH_GIT_DIR" --cache "$TRIAL_CACHE" --jobs 2
python3 scripts/cargo_replay.py --git-dir "$BENCH_GIT_DIR" --cache "$TRIAL_CACHE" --trial 4bf760d0-a57d-4b92-aeb7-cfd10da5e5b2 --repeat 2
python3 scripts/cargo_summarize.py --git-dir "$BENCH_GIT_DIR" --cache "$TRIAL_CACHE"
```

- 从 V0 的 Git blob 逐字节导出官方 Dockerfile 和已锁依赖，保留原换行；构建使用原始 Python、uv 镜像 digest 及上游依赖锁。上游 Dockerfile 安装的系统软件包仍依构建时仓库解析。每次评分向容器复制相应版本的原始 `test_outputs.py` 和任务声明归档的三个 Python 文件及可用的依赖清单，复用同一镜像 ID。实际评价由上游 `/tests/test.sh` 和 RewardKit 完成。
- Docker 评分容器断网、限制 2 核和 4 GiB，无宿主挂载和凭据。上游隔离 worker 按其原有方式执行提交代码。时长是本地容器启动到退出的一次观测，包含评分和等待，不代表维护团队的人力或账单。每次创建新容器，保留执行日志、奖励、CTRF 测试结果和生成的航班计划至本地缓存。
- 在两版上独立执行题目提供的正常参考解，用于功能校准。稳定性抽查选取固定哈希键 `SHA256("cargo-repeat-20261202:" + trial_id)` 最小的一份，双版本重跑。
- `cargo-replay-runs.csv` 一行一次原生执行，提供容器退出码、检查点数量、未通过项、输入关联、报告哈希、程序生成计划哈希和墙钟时间。`cargo-replay-pairs.csv` 一行一份普通产物。`cargo-blind-findings.json` 是预先冻结、仅从题面设计的单侧匿名复核，含可确认的矛盾及导航检查的可辨识性。独立审阅方法不能确认整份规划器对任意输入均正确。
