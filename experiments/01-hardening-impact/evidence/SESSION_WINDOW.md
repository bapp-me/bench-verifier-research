# 普通会话窗口提交的配对重放与独立裁决

本子实验比较 `session-window-debug` 针对多源事件时间与会话保留条件的一次评分修订。两个普通产物由上游 PR 的历史翻分记录指定，作为校准面板；另一个面板只用原始 4.0 分数分层抽样。两者分别计数。[评分改动](https://github.com/harbor-framework/terminal-bench/pull/2455) · [历史重评](https://github.com/harbor-framework/terminal-bench/pull/2455#issuecomment-6596694746)

| 版本 | 冻结 Git SHA | 含义 |
| --- | --- | --- |
| V0 | `93b2dc579e04b7ac2cc46c90830ffd665966db29` | 初次修复的第一父提交 |
| V1 | `fe49f7094fbd179911d4b3701c37efada7d05cea` | 合入初次修复 |
| V2 | `4070d6cef56a7d20cb5dc98d5e10ada88a6b9440` | 4.1.0。还含 #2137 对评分规则和校验方式的改动，不能将 V0→V2 的全部变化归给 #2455 |

## 配对结果

| 面板 | 普通提交数 | V0→V1 | V2 | 评分变化解释 |
| --- | ---: | --- | --- | --- |
| 上游具名校准 | 2 | 两份均 1→0，两个版本分别三次重复全同 | 两份均为 0，三次重复全同 | 按 I0 的字面水位规则，两个旧 FP 被纠正。两份均只有同一条新增的多源最小水位检查失败。因已知翻分才选择，不能据此估自然命中率。 |
| 额外分层普通样本 | 6 | 3 份 1→1，3 份 0→0 | 无翻分，按设计不测 | 两条新增检查在六份提交上全部通过。原先未通过的样本均仍有旧检查失败。该固定样本两版二元判分相同，准确性变化为 0 个百分点，绝对正确性与绝对 FN/FP 率未测。 |

两面板共涉及 8 份不同普通提交。具名面板的 18 次普通评分生成 150 条逐检查结果，墙钟时间累计 230.861 秒。另有每版一份 Oracle 和一份空操作，共六个有效控制。额外面板共执行 16 次普通评分，墙钟时间累计 213.090 秒；抽中复查的普通提交 `a80c8207` 在 V0/V1 各三次均为 0。六份额外普通提交全部取得完整产物。两个面板的选取依据不同，分别保留分母。

## 正常产物与事实来源

本任务的业务问题是多路输入推进速度不同时何时才能输出会话结果。原始设计要求水位取各来源的最小值。[题面](https://github.com/harbor-framework/terminal-bench/blob/93b2dc579e04b7ac2cc46c90830ffd665966db29/tasks/session-window-debug/instruction.md) · [指定设计](https://github.com/harbor-framework/terminal-bench/blob/93b2dc579e04b7ac2cc46c90830ffd665966db29/tasks/session-window-debug/environment/app/DESIGN.md)

获取脚本交叉匹配公开 Hub 作业、原始 archive UUID、任务摘要、名称和开始时间。普通产物的归档和完整运行日志在私有缓存。仅复制任务声明的 `/app/app` 产物，评分时禁网，容器无宿主挂载，使用 2 个 CPU、4096 MiB、512 个 PID 的上限；上游评分器由容器内 root 启动，并按其实现隔离被评程序。评分运行不要求任何模型 API。脚本及 CSV 记录归档和实际输入的哈希。

两个已知校准提交用匿名标识 S-41、S-17 审阅。两次隔离的同系列 AI 审阅只看 V0 题面、指定设计和普通输出的匿名源代码，未收到 PR、评分、参考解或新测试。第二位审阅者手工定义四条正常事件，预测两个程序在最终水位应为 102 时都将使用 108。独立的非 root 离线 Python 容器执行该场景，观察到两者提前发出会话，符合静态推导。证据保存在 `session_window_blind_rubric.md`、两份审阅说明与 `session_window_semantic_probe.json`。按题面明示的最小水位解释，两份均为 U=0。在第一位审阅者列出的另一种产品约定下，真值记为不确定。尚无人类领域专家裁决。

## 复核方式

以下命令从本实验目录运行。R 是包含全部冻结提交的上游 Git 仓库，C 是仓库之外的私有缓存目录，W 是本次重放的工作目录。获取步骤无需 Docker。构建和评分用 Linux Docker，主机端不执行试验归档里的代码。

```sh
python scripts/session_window_fetch.py --cache "$C"
python scripts/session_window_replay.py prepare --repo "$R" --work "$W"
python scripts/session_window_replay.py build --work "$W"
python scripts/session_window_replay.py replay --repo "$R" --cache "$C/calibration" --work "$W"
python scripts/session_window_replay.py summarize --work "$W" --evidence evidence
python scripts/session_window_semantics.py --cache "$C/calibration" --output evidence/session_window_semantic_probe.json
```

六份补充普通样本的抽样框只暴露原始分数和普通作业元数据。175 个位置中原通过 29 个、原失败 146 个。每层按固定种子与 UUID 的哈希排序后选取 3 个不同的模型/harness 组合，名单在读取新版判决前冻结。获取后与两个具名校准提交分别按 Hub ID、归档 ID 和产物指纹交叉去重。维护者此前是否使用过这些普通产物仍记为 unknown。各层抽样概率和候补顺序保存在 `sources/session_window_followup_draw.json`。先在 V0 和 V1 各评一次，所有翻分与哈希选中的一份未翻分产物分别在每版再评两次；翻分产物另在 V2 评分三次。此面板限用逻辑核 2、3，以避开其他计时校准使用的核。

```sh
python scripts/fetch_frame.py --output "$C/original-frame.json"
python scripts/session_window_draw.py "$C/original-frame.json"
python scripts/session_window_followup_fetch.py --cache "$C"
python scripts/session_window_followup_replay.py --cache "$C/ordinary" --work "$W/followup" --evidence evidence
```

V0、V1、V2 均使用原始测试目录的普通 Git blob 构建，并核对全部对象和目录成员。初次 Windows 导出改变 shell 换行，导致两次 V0 Oracle 启动退出 2。第二次保留了错误日志，见 `logs/session_window_crlf_failure.log`。两次属于基础设施诊断，均无有效分数。后续构建固定 LF 并逐文件比对 Git blob。Oracle 控制以题目自带的三个源文件覆盖初始应用，操作与该任务简短的上游 Oracle 拷贝脚本相同；空操作保留原始应用。控制与普通试验分别计数。评分墙钟时间含本机并行工作影响，不能换算为生产维护人时。
