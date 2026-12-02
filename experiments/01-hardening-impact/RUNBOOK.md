# 实验 01 复现说明

实验采用 Python 3.12、Git 和 Linux/amd64 Docker。工作目录为本仓库的 `experiments/01-hardening-impact`。原始归档、签名下载地址、评分器镜像和包含提交源码的控制台日志保存在仓库外。公开表保留 SHA、trial 标识、来源、脚本及可分享的测量结果。使用真实历史产物，无需模型 API。

## 获取固定版本、抽样框和普通产物

在 Linux shell 设置 `TRIAL_CACHE` 为仓库以外、可写的绝对路径，`BENCH_GIT_DIR` 为上游 Git 裸仓库。缓存已存在时跳过克隆。Python 的标准库可完成版本核验、榜单解析、抽样和官方归档获取。

```sh
mkdir -p "$TRIAL_CACHE"
git clone --bare --filter=blob:none --single-branch --branch v4.1.0 https://github.com/harbor-framework/terminal-bench.git "$BENCH_GIT_DIR"
python scripts/freeze_candidates.py --git-dir "$BENCH_GIT_DIR"
python scripts/inspect_panel_resources.py
python scripts/fetch_frame.py --output "$TRIAL_CACHE/frame.json"
python scripts/sample_trials.py "$TRIAL_CACHE/frame.json"
python scripts/fetch_ordinary_artifacts.py --cache "$TRIAL_CACHE" --one-archive distributed-dedup
```

筛选脚本按一个冻结的图表哈希读取旧分并核对 11,550 个唯一 trial。普通面板和已知校准案例在 `sources/ordinary-panel.csv` 中分列。若公开 CDN 更换该图表，可用保留的原始文件运行 `fetch_frame.py --chart`；仅使用通过脚本固定哈希检查的快照。官方 Harbor API 使用 `Harbor-API-Version: 2026-12-01`。其中的下载票据短期有效，请通过清单中的稳定 API 地址重新申请。对未核实的异名归档、缺失文件或过期下载单列错误。关于缓存布局及已实际验证的哈希，见[获取说明](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/logs/artifact-acquisition.md)。

## 重算已发表的结果

下面的命令读取四份公开附件与上游 PR 评论。评论扫描使用 Python 包 `requests` 和 `beautifulsoup4`。上游讨论有编辑和折叠分页，因此使用提交中的 CSV/JSON 可以检查当日数值，重新联网采集可能反映后来的编辑。

```sh
python scripts/recompute_maintenance.py --cache "$TRIAL_CACHE/receipts"
python scripts/recompute_panel_receipts.py --cache-dir "$TRIAL_CACHE/receipts" --upstream "$BENCH_GIT_DIR"
python scripts/collect_pr_regrades.py --frame "$TRIAL_CACHE/frame.json" --upstream-git "$BENCH_GIT_DIR"
```

## 在隔离容器内重评

镜像构建需联网获取上游规定的依赖。评分容器断网，限制 CPU、内存、进程数，使用新容器恢复同一份正常提交。构建上下文从 Git 对象取得，特别校验 Windows 换行转换；容器的退出状态、墙钟超时、奖励和分项结果分别记录。评分时限和 CPU 可见性会影响时间敏感任务，不要把错误退出、超时或缺少奖励映射为 0。

以下命令演示一份监控题校准提交的三版评分，选中的其他 trial 可从普通样本表取得。准备与构建每个任务版本一次。每次评分记录独立的输出目录。需要重试时使用新的 `--repeat` 编号，保留原收据。硬件不同的复测请使用另一个输出目录。

```sh
TASK=embedding-drift-monitor
TRIAL=067d54a3-3328-45a3-a19d-f56f5f9002cb
mkdir -p "$TRIAL_CACHE/contexts"
for VERSION in v0 v1 v2; do
  python scripts/replay_paired.py prepare "$TASK" "$VERSION" --repo "$BENCH_GIT_DIR" --contexts "$TRIAL_CACHE/contexts"
  python scripts/replay_paired.py build "$TASK" "$VERSION" --contexts "$TRIAL_CACHE/contexts"
  python scripts/replay_paired.py score "$TASK" "$VERSION" --artifact "$TRIAL_CACHE/calibration/$TRIAL" --output "$TRIAL_CACHE/replayed" --sample known_calibration --repeat 1
done
python scripts/replay_collect.py --receipts "$TRIAL_CACHE/replayed" --experiment .
```

上面的采集命令将本次私有收据转换为 `replay_results.csv` 和分项表。要重建报告中的完整面板，还需对冻结表中每题首个旧通过与旧失败的普通产物按同样方法执行，设置 `--sample ordinary_sample`。监控题另外使用 `--cpuset 4 5`，并对指定产物执行 `--repeat 2`；FPGA 发布镜像核验使用 `--published-v2`。所有计划运行完成后再次运行采集命令；仅运行一个演示 trial 会生成只含该 trial 的本地结果表。详见[环境与镜像约定](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/logs/replay-environment.md)。

货运题使用单独的 `cargo_replay.py`，其代码先核验 V1 与 V2 任务树一致，再对 V0 和 V1 各执行完整原版评分。参考解、普通抽样、稳定性复跑和汇总命令见[货运题实跑说明](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/cargo-replay.md)。

会话窗口校准对两个具名普通交付物、三个版本各测三次；另外按旧分层冻结六个普通 trial 做追加面板。下载、评分和不看新分数的抽样使用分开的脚本。启动时 `TRIAL_CACHE` 和工作目录应指向仓库外；以下命令在同一 Linux Docker 环境执行。

```sh
python scripts/session_window_fetch.py --cache "$TRIAL_CACHE/session-window-calibration"
python scripts/session_window_replay.py prepare --repo "$BENCH_GIT_DIR" --work "$TRIAL_CACHE/session-work"
python scripts/session_window_replay.py build --work "$TRIAL_CACHE/session-work"
python scripts/session_window_replay.py replay --repo "$BENCH_GIT_DIR" --cache "$TRIAL_CACHE/session-window-calibration/calibration" --work "$TRIAL_CACHE/session-work"
python scripts/session_window_replay.py summarize --work "$TRIAL_CACHE/session-work" --evidence evidence
```

六份追加样本需单独调用 `session_window_draw.py`、`session_window_followup_fetch.py` 和 `session_window_followup_replay.py`。见[追加面板的完整命令](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/SESSION_WINDOW.md)。

汇总时运行 `python scripts/analyze_local_pairs.py`。该脚本直接读取已提交的四份普通产物运行表和独立裁决表。每份产物在同一版本、同一运行设置的多次评分必须全部正常退出且结果一致，才能纳入该设置的配对结果。每版只有单次观测的配对单列可用，一并报告重复验证数。未知真值的翻分分别按最有利与最不利解释计算边界。对照产物、上游收据、不同 CPU 亲和性、按相同文件树推断的分数均不拼入本机实测配对。

## 独立审阅的输入

监控匿名样本 `M-544fc2d7f64a` 对应上例校准 trial。审阅者只拿到 V0 的公开题面和匿名的 `data`、`drift_monitor` 两个目录。可从上述校准归档的已验证投影提取这两个目录；审阅阶段不提供元数据、历史分数、评分器、参考解或 PR。第一位审阅者的数值重算只依赖 NumPy。第二位的原始及扩展窗口复测还使用带提交运行依赖的受限容器；生成窗口的种子、零向量比例与实际运行命令均在审阅记录中。[审阅 A](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/monitor_review_a.md) · [审阅 B](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/monitor_review_b.md)

审阅 B 记录的 `BASE` 是当时本机的 Docker 镜像 ID。复现机器未缓存该 ID 时，可使用由上述监控版本构建、能导入 NumPy/SciPy 的镜像，保留新的镜像 ID 和软件版本，作为独立环境复算。审阅脚本须在客体中直接调用匿名程序的公开 API。归档键、普通样本的裁决边界和原题 Git 版本见[盲审对照表](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/adjudications.csv)。

FPGA 的黑盒功能探针按原题面做常规 ROM 仿真，使用固定公开工具镜像，只复制匿名设计文件。将已核对归档的 `artifacts/app/src` 投影作为 `DESIGN_DIR`，将原题的 `example-rom.hex` 作为 `EXAMPLE_ROM`。第一条命令运行常规功能输入并采样随附 ROM 的第 9、60、120 帧，第二条命令按 33 MHz 目标执行综合和布局布线。逐像素裁决还需要独立参考帧。该功能验证另计。[测量方法与工具版本](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/fpga_independent_review.md)

```sh
python scripts/fpga_ordinary_probe.py "$DESIGN_DIR" --example "$EXAMPLE_ROM" --extended-example
python scripts/fpga_ordinary_probe.py "$DESIGN_DIR" --route
```
