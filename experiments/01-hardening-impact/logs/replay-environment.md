# 普通产物的 Docker 配对重评

本地试验将官方评分源码和历史产物作为两个独立输入。每次评分从新的 Linux/amd64 容器开始。历史任务运行于上游托管环境；本机重建的评分镜像与上游机器和历史系统包解析时间可能不同。

## 版本和输入

| 任务 | V0 | V1 | V2 |
| --- | --- | --- | --- |
| embedding-drift-monitor | #2134 第一父提交 `5db3b51814ba` | #2134 合入 `fb107622e773` | #2473 纠偏合入 `2daf480276b2` |
| retro-console-soc | #2302 第一父提交 `58a97b083162` | #2302 合入 `7dcecbd7e542` | #2472 纠偏合入 `2794f06ad44a` |

在各版上保持相同的归档与文件哈希。每题使用一个历史校准样本，以及冻结的普通面板中第一份原通过、第一份原失败的样本。样本顺序取自实验的 `artifact_manifest.csv`。校准样本曾用于上游调查。每个单元对应整个集成提交的评分结果，包含其中合并的其他规则和依赖变化。包内旧 UUID 与当前 Hub ID 不同时复核相同 trial 名、任务 digest、毫秒级起始时间及归档来源记录。

## 运行方法

先运行实验的数据提取工具得到 `archive.tar.gz`、提取清单和需要的别名证据，再使用下面的命令。只需要 Python 3.11+ 标准库、Git 及 Linux Docker CLI。命令中 `$UPSTREAM` 为含两个标签历史的 Terminal-Bench Git 库，`$DATA` 为实验缓存。构建允许联网安装上游 Dockerfile 声明的依赖。评分禁网，使用默认 Docker seccomp、no-new-privileges、有限的容器内用户切换等 capabilities，且不挂载宿主目录、设备或 Docker socket。

```sh
for v in v0 v1 v2; do
  python3 scripts/replay_paired.py prepare embedding-drift-monitor "$v" --repo "$UPSTREAM" --contexts "$DATA/contexts"
  python3 scripts/replay_paired.py build embedding-drift-monitor "$v" --contexts "$DATA/contexts"
  python3 scripts/replay_paired.py score embedding-drift-monitor "$v" --artifact "$DATA/ordinary/$TRIAL" --output "$DATA/replayed" --sample ordinary_sample
done
python3 scripts/replay_collect.py --receipts "$DATA/replayed" --experiment .
```

已知案例改为 `--sample known_calibration` 并指向其实际目录。重跑用不同的 `--repeat` 值，以保留原收据。可见 CPU 敏感性条件额外指定 `--cpuset 4 5`，按单独条件输出。FPGA 使用相同命令，把任务名称换为 `retro-console-soc`。

FPGA 的另一次 V2 校准使用 Harbor Hub 官方发布的 linux/amd64 镜像，压缩层 604 MiB，OCI digest 为 `sha256:359a891415a23f45a852e36096fb2aa8f8dccb399cef27ff440ae73b6b70e81a`。Docker Registry 回传 digest 与发布记录相同。运行前从未启动的容器中读出整棵评分文件树，逐文件 SHA-256 与冻结 V2 的 Git 副本核对。要复跑这条交叉验证，先拉取该 digest，再给 `score` 额外传入 `--published-v2 --contexts "$DATA/contexts"`。结果以 `image_source` 区分。官方任务包版本列表覆盖大版本发布，V0 和 V1 对应的两个中间评分树均与发布包不同。[官方任务版本列表](https://hub.harborframework.com/orgs/terminal-bench/tasks/retro-console-soc/latest/versions) · [4.1 包的评分镜像配置](https://hub.harborframework.com/orgs/terminal-bench/tasks/retro-console-soc/5/files/task.toml)

## 条件与异常

- 任务配置指定 2 个 CPU、4096 MiB，embedding 的评分时限为 300 秒，FPGA 为 1200 秒。Docker 采用等量 CPU quota、4096 MiB 内存及 512 PID 上限。主条件支持调度到 WSL 的 16 个可见逻辑 CPU；基准机器实际对 BLAS 暴露的 CPU 数量未知。机器不独占，另有构建及容器使用同一主机。墙钟包含启动和等待，轻微超出截止点的数值包括终止容器的时间。
- 两核 affinity 条件来自运行时诊断。quota-only 容器在约 200% CPU 使用率下出现 33 个 PID。将可见性限制为 2 个逻辑核后，已知样本在同一 V0 的结果由外层超时变为通过。这是对运行环境敏感性的测量，不对 CPU 计数和共享负载之间的影响作单因素因果断言。
- 在导出评分源码的首次试跑中，Git for Windows 的默认设置将 shell 脚本转换为 CRLF。embedding 的 V0 在 301.599 秒外层超时，V1 用 0.839 秒退出并报 Bash 选项错误。两次均归入环境排错，未纳入版本配对。正式构建使用固定 LF 的 Git archive，并逐个核对文件内容的 Git blob ID。构建上下文仅包含选定版本的官方评分文件。
- 恢复产物时仅从归档读取任务声明的文件树，核对逐文件 SHA-256，保留文件权限和基本修改时间，容器副本归 root 所有。容器不接受链接或特殊文件。私有缓存保存原始日志；版本库发布奖励、运行状态、逐检查名称和结果及日志摘要哈希。外层超时、非零退出或缺少正式奖励均没有可用二元评分。
