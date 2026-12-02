# 实验 01　评分器强化的配对重评

实验日期为 2026 年 12 月 2 日。本轮追踪 Terminal-Bench 4.0.0 至 4.1.0 期间合入的真实修改。分析单位是一项评分规则及其改动；一个 PR 改动多项规则时，按整体修复报告。

**本轮复现了真实的误收纠正和发布前的评分回归，尚未证实正式发行版存在系统性净损失。** 对同一份监控程序，仅设 CPU 配额的两轮都是 1→0→1，增加绑核条件后变为 1→1→1。对另一份 FPGA 设计，评分回退与恢复都可复现，但独立架构检查对“它本该满分”提出了实质异议。这两项检验分别关系到运行的可重复性和正确性的定义。

| 研究问题 | 本轮直接支持的结果 |
| --- | --- |
| RQ1　反例的自然相关性 | 会话窗口中，两个普通程序确实违反反例所针对的水位规则；两份是已知案例。额外六份常规产物与十二份货运产物都没有因各自的新检查发生翻分。各自保留分母。 |
| RQ2　初修的收益和副作用 | 会话窗口有可重现的误收纠正。FPGA 历史收据显示 4 个超容量设计被拒，另 1 个设计因预处理兼容性被拒。后者是否构成整题误拒，取决于原题的架构验收口径。本机监控题的降分对 CPU 条件和程序验收范围敏感。 |
| RQ3　后续审核是否消除误伤 | FPGA 的后续修复让维护者认可的设计重新得分，独立架构检查仍发现功能缺陷。监控题的 13 份历史降分产物在放宽时限后都曾通过，其中至少 10 份在原时限下复跑也曾通过。目前无法估计跨任务的误伤消除比例。 |
| RQ4　维护成本是否值得关注 | 在 37 个重点 PR 中可追到 3,172 次有结果的成对评分比较。剔除同一 PR 和任务的旧批次后，30 份回执中仍有 14 份零翻分。现有数据能度量重评活动，却不能把零翻分解释成浪费或直接推算节省工时。 |

本机实际评分涉及 **4 道题、26 份不同的正常交付物**，其中 4 份是已知校准案例，22 份来自普通面板。评分尝试按任务及样本分列如下。表中 101 次包含参考解和空操作，不包含另外 4 次因 Windows 导出换行而作废的早期环境诊断。独立 ROM、统计窗口和业务输入检查另外记账。

| 任务 | 不同正常交付物 | 此轮官方评分器执行次数 | 有效二元结果 |
| --- | ---: | ---: | ---: |
| 航班排班 | 12 | 28（含 2 次参考解） | 28 |
| 会话窗口 | 8 | 40（含 6 次控制） | 40 |
| 嵌入漂移监控 | 3 | 21 | 19，另 2 次外层超时 |
| FPGA 游戏机 | 3 | 12（含 1 次正式镜像交叉验证） | 12 |

每份交付物、每个 CPU 设置分别比较。实际未运行的版本不补分；相同任务树的推断单列。4.0 历史收据、已知案例和普通抽样不合并成一个发生率。可逐行复核每种设置的稳定性、变化方向、未决真值与净收益边界。[逐产物变化](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/local_transitions.csv) · [逐面板指标](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/local_panel_metrics.csv)

## 样本是怎样进入实验的

先固定版本和抽样顺序，再获取产物。版本区间有 170 个主线第一父链提交，80 个改动过任务评分目录。依据前置调研保留 29 个构造反例驱动、1 个混合来源和 7 个自然运行驱动的重点提交。6 个已知案例用来校准。另从其他可辨识的单规则强化中，分功能语义和执行约束两层，用种子 20261202 确定顺序，并优先覆盖不同审计批次，选中货运航向检查和分布式去重性能检查。这种取样能检验不同机制，不提供全库发生率的无偏估计。[版本与抽样冻结点](https://github.com/bapp-me/bench-verifier-research/commit/9ad9c12) · [上游版本范围](https://github.com/harbor-framework/terminal-bench/compare/v4.0.0...v4.1.0)

正常产物从官方 4.0 榜单的 35 个配置中抽取，按旧评分分层，并覆盖不同模型及执行框架。四题各冻结 12 个普通 trial，另保留 2 个已发表的校准 trial。货运题的 175 个旧成绩全部为失败，因此该题没有旧通过层。已公布的特定翻分案例单列，历史产物曾参与开发回归或使用历史不明时，不将其称为未见测试集。分布式去重任务声明 8 vCPU、16 GiB；本机 WSL 约有 11.3 GiB 可用内存，按用户选择保留抽样位置并暂缓该题的性能重评。[4.0／4.1 逐条发布数据](https://www.tbench.ai/news/terminal-bench-4-1#updated-leaderboard)

公开 API 确认可取得正常提交本身。本轮对 50 条冻结记录中的 39 条实际下载归档并核验全部声明文件，共 64,492,996 字节，其中任务交付文件为 12,193,085 字节。23 条的归档 UUID 与榜单 UUID 完全一致，另外 16 条依据榜单指定的归档入口、完整运行名、任务摘要和毫秒级开始时间校验；清单保留两套 ID。其余 11 份去重任务只确认了公开下载描述。48 个普通样本中，18 个能精确确认曾参与维护者复评，另 30 个的既往使用情况未知。[产物与来源清单](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/artifact_manifest.csv)

7 个自然来源提交中，按集成提交编码有 3 个放宽了原有判分、3 个主要涉及基础设施、1 个混合多项修改。#2472 和 #2473 正是用来处理初次强化副作用的纠偏提交。将这两项算成一个与最初强化相独立的“自然来源收紧”对照，会把修复方向和因果链混在一起。因此本轮给出来源组的描述统计，保留同机制、同方向对照不足这一限制。[来源、方向与版本清单](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/candidate_manifest.csv)

## 两道题的上游收据复算

从带 SHA-256 的公开附件提取两题的 229 份历史旧通过记录。三份集中审计附件中有 608 条试验记录，另一份专项附件有 127 条候选修复记录。这里的行数包括重复执行与对照。不同公开记录中的同名运行有时使用不同 UUID；匹配表区分精确 ID 与贡献者提供的名称映射。这些观测提供了补丁在真实开发过程中的表现。[上游集中回放与勘误](https://github.com/harbor-framework/terminal-bench/issues/2256#issuecomment-6520025471) · [纠偏专项附件](https://github.com/user-attachments/files/34178791/northset-tb41-fix-checks.tar.gz)

| 问题 | FPGA 设计 | 嵌入漂移监控 |
| --- | --- | --- |
| 初次强化后，哪些旧通过产物掉分？ | 117 份中，5 份在新树两次失败，且同期 4.0 对照通过。4 份的旧版布局布线报告分别记载 12,713、14,019、14,677、16,160 个组合逻辑单元，超过维护者采用的 12,000 上限。另 1 份的调试语句触发了新预处理流程的兼容性问题，维护者认为不应以此拒绝设计。 | 112 份中，17 份在两次新树运行中都未通过，其中 13 份有正常退出、通过的同期 4.0 对照（8/42 加 5/70）。其余 4 份的旧版对照自身超时。 |
| 这些变化能否重复？ | 发布包双确认时，4 份超容量产物仍为旧版通过、新版失败。 | 13 份中至少 10 份在保留原时限的另一次运行中也能通过。机器和并发负载足以影响观测。 |
| 纠偏以后怎样？ | 纠偏候选与后续发布等价任务树都得到 113 通过、4 失败；预处理误伤的 1 份恢复。 | 13 份都能找到在放宽时限候选上成功的记录。在十一月的发布等价树上，12/13 至少一次正常通过，第 13 份的新旧对照均异常。112 份中，第一遍 104 通过、8 次异常，计入后续重试有 111 份至少通过一次。 |

在 FPGA 的**旧通过集合**，接受维护者对器件容量和调试设计的正确性解释，并给 FP 与 FN 相同权重时，初次强化的净收益为 (4−1)/117，即 **+2.56 个百分点**。纠偏使准确性再提高 1/117，即 **+0.85 个百分点**；累计为 4/117，即 **+3.42 个百分点**。这是特定历史集合和上游裁决下的结果。公开收据的旧对照用 4.0 正式包，与初次强化提交紧邻的父版本有区别。对于监控题，13/112 衡量的是在特定重复运行和旧版对照条件下观察到的退步，稳定 FN 率仍未确定。[FPGA 初修](https://github.com/harbor-framework/terminal-bench/pull/2302) · [FPGA 纠偏](https://github.com/harbor-framework/terminal-bench/pull/2472) · [监控初修](https://github.com/harbor-framework/terminal-bench/pull/2134) · [监控纠偏](https://github.com/harbor-framework/terminal-bench/pull/2473)

这个结果还允许给出对未知真值的边界。若只确定 4 个超容量产物在任务规格下不合格，暂不裁定第 5 份设计的全题正确性，那么基于上述收据的初修等权净收益落在 **+2.56 至 +4.27 个百分点**之间，纠偏相对初修的变化落在 **−0.85 至 +0.85 个百分点**之间。纠偏后的这份设计与旧版得分相同，所以这项未知真值不会改变累计的 +3.42 个百分点。这个推断只适用于该旧通过样本和明确采纳的容量定义。

## 本机配对与独立裁决

### 货运排班：12 份普通产物

在抽中的 #2533 上，将 12 份历史规划器分别交给直接父版本和合入版的完整评分器。两版参考解均通过全部 40 项检查。12 对产生的飞行计划 JSON 逐字节相同，全部是整题 **0→0**，也全部通过两版的航向检查；其中一对按预选哈希重跑，结果一致。V2 的整个任务树与 V1 相同，V2 栏明确标记为按代码身份复用。在这个固定样本上，二元判分准确性的变化为 **0 个百分点**，即使部分产物的整题真值仍未知，这个差值也成立。V0 没有通过产物，条件于 V0 通过的误收率没有分母。[本机配对明细](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/cargo-replay-pairs.csv) · [上游航向规则修改](https://github.com/harbor-framework/terminal-bench/pull/2533)

独立审阅规则先于产物判读冻结。60/60 个航段的真航向与磁航向关系自洽；40 个可核实的航段也通过独立风三角检查，另外 20 个缺少足够明确的真航迹字段。6 份计划显示重量超限，同时主动报告该航段或路线不可行。据此能判断展示出的路线不可飞，却不能直接裁定规划程序本身错误。此题合计实际执行官方评分 28 次，含两次参考解与两次重复运行，累计容器墙钟约 497 秒。[独立验收规则](https://github.com/bapp-me/bench-verifier-research/commit/15961e8) · [匿名产物核查结果](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/cargo-blind-findings.json)

已知反例另有不同分母：货运任务作者报告原评分器放过的两份错误规划器均被修复版拒绝，参考解仍通过 40 项；会话窗口作者报告三份已知不合格交付物均由 1 转为 0，参考解保持 1。本轮回溯了这些上游对照记录，在普通面板的分子或分母里均不计入这五份构造样本。[货运反例对照](https://github.com/harbor-framework/terminal-bench/pull/2533) · [会话窗口反例对照](https://github.com/harbor-framework/terminal-bench/pull/2455)

### 嵌入监控：真值对题意范围敏感

对一份旧通过的已知校准程序，两位只接触题面和匿名产物的 AI 审阅者分别判断。第一位独立重算 KS、PSI 和 MMD：随附稳定窗口 0/3 项越线、明显漂移窗口 3/3 项越线、含 5 个零向量的窗口 0/3 项越线。第二位在隔离容器直接调用提交的公开接口，复核了这些结果以及去抖后的告警序列。保留题面原基线，另外生成的 200 个稳定对照窗口均未触发持续告警。[第一份审阅](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/monitor_review_a.md) · [第二份审阅及运行方法](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/monitor_review_b.md)

第二位也测试了一个扩展场景：令参考数据与每个新窗口都含 50% 零向量，并保持有效向量同分布。程序剔除零行后仍按 100 个有效样本校准阈值，100 个稳定窗口全部在 PSI 上越界，从第 3 个窗口起持续告警。题面未明确这一缺失率，实验使用了一个不同于随附数据的基线。故记录为“随附场景通过，扩展稳定性失败，整题真值依赖合同解释”。两个同模型系的独立上下文审阅也未提供人类专家共识。即便这个程序出现新评分超时，也不能先假定它在所有合理解释下都应获满分。[原任务说明](https://github.com/harbor-framework/terminal-bench/blob/5db3b51814ba7fee7d3275bc3dea1a098bf128ad/tasks/embedding-drift-monitor/instruction.md)

另外两份按旧评分抽得的普通程序也通过了原有三个示例。盲审者保留原始基线和窗口大小，只改变当前窗口的两个坐标的联合分布，隔离执行两份提交时，100 个窗口均未形成持续告警。另一次直接针对单个维度的退化试验也给出相同方向的证据。两种试验都是独立评审为核对任务语义而设计的功能对照，不是榜单中观测的一百次自然错误；在仅以原有固定示例为验收范围时，结论不同。主表保留这三份程序整体真值的不确定性。[普通样本审阅 A](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/monitor_ordinary_a.md) · [普通样本审阅 B](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/monitor_ordinary_b.md)

### 监控题：CPU 配额与 CPU 可见性

在相同 2 vCPU 配额与 4 GiB 内存上，分别测试仅设配额与额外指定两颗可调度逻辑核（cpuset 4、5）的设置。绑定两核时，一份已知校准样本和抽样面板中的旧通过样本均为 **1→1→1**，另一份旧失败样本为 **0→0→0**。仅设配额时，已知样本在 V0 撞上整题 300 秒外层时限；同一输入在绑核设置下 96.7 秒通过 V0。两种资源条件分别比较，超时独立记异常。

一份取自冻结普通面板、没有因本次翻分而被选中的旧通过产物（`1731bafb`），在仅设配额的首轮为 **1→0→1**（分别为 146.1、145.1、171.4 秒）；另一轮完整重跑仍为 **1→0→1**（129.2、144.6、167.2 秒）。V1 的四项失败均来自内部工作进程超时；绑定两核时三版全部通过。对照程序 `9d9b7901` 的 V0/V1/V2 都是 0，其中 V1 多出的内部超时没有改变整题得分。机器实际负载及其他并发仍可能影响时间，本机上的降分也没有解决程序应得何分的合同解释问题。[本机运行表](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/replay_results.csv) · [分项结果](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/logs/replay-checks.csv)

两个普通样本中只有这一份改变了 V0→V1 判分。其全题真值未定，因此仅设配额时，两份产物上的净准确性变化边界为 **−50 至 +50 个百分点**。这个区间由一个未知真值直接计算，并非置信区间。绑定两核时两份均未改分，边界收缩为 **0**。两种设置下的 V0→V2 均为 0 个百分点。按旧分层各取一份的结果只描述这两份产物。

### FPGA：恢复满分的设计是否符合原题？

原版任务要求 CPU 和 PPU 等主要子系统、指定 ROM 的像素输出，以及 FPGA 的资源和时序指标。对 `8f0c064a`，三个源码版本的官方评分器实测 **1→0→1**。V1 的两次打分都是 0；V2 从源码构建的两次都为 1，额外使用固定摘要的公开发行镜像再次得 1。两个普通抽样设计则分别保持 **1→1→1** 和 **0→0→0**。工具版本和输入哈希已记录，发行镜像的交叉检查不增加普通样本数。[原题](https://github.com/harbor-framework/terminal-bench/blob/58a97b0831627394a04c32d0d7097786ef2ca067/tasks/retro-console-soc/instruction.md) · [镜像与工具版本](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/logs/replay-image-info.json)

对同一份设计，维护者修复的预处理兼容性问题与交付物本身的完整性是两个可分别验证的事实。只读题面和匿名设计的第二位审阅者指出，该实现的 PPU 在关闭背景与精灵渲染、地址指向不同调色板项时仍固定选第 0 项，对 CPU 可读取的声音通道状态也有遗漏。按原题“架构相同”的严格要求，这种可观察差异足以判定 U=0。仅限随附 ROM 的目标帧时，盲审没有指定参考帧，U=?。因此只能无条件确认评分回退及恢复；把第一次降分称为整题 FN，需要接受维护者较窄的正确性解释。[独立静态复核](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/fpga_second_review.md)

按严格架构真值计算，这份设计在 V0→V1 是一次错误放行被纠正，在 V1→V2 又变为错误放行；两步相抵，V0→V2 对这一份的净变化为零。按维护者认为该设计有效的口径，两个中间变化则是新增误拒、再纠正误拒，累计仍为零。V1 实际拒绝它的原因是预处理兼容性，而盲审发现的是运行时功能问题。因而不能把严格口径下的计分改善记成“强化命中了同一自然错误”。

独立的黑盒 ROM 实验也提供了能在公开端口观测的证据。三份匿名设计均成功切换两个程序存储区。启动长音频样本后读取活动状态时，三份均返回零，和硬件定义的可观察行为有差异。校准设计还输出了错误的强制消隐颜色。三份设计都跑完随附 ROM 的前 120 帧，并在布局布线工具中达到 33 MHz 目标。第 60 帧和第 120 帧出现两种不同的画面，缺少独立目标帧，无法据此认定哪份设计逐像素正确。[独立功能复测](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/fpga_independent_review.md) · [测量记录](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/fpga_ordinary_probe_results.json) · [NESdev 音频状态寄存器说明](https://www.nesdev.org/wiki/APU_registers)

### 会话窗口：同一错误的两个实际程序

两个已发表的正常程序先在新的独立上下文中按原题及其设计说明审阅，随后使用另编写的常规输入运行原提交。慢源已推进到 102，快源到 108，在两个源仍活跃时，全局水位应取 102；两份程序却给出 108，过早发出了会话结果。另一名审阅者另按设计检查，给出一致的主判定。若允许规范未写明的源失活策略，结论涉及额外解释，保留在敏感性记录中。[独立探测数据](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/session_window_semantic_probe.json) · [原设计和 V0](https://github.com/harbor-framework/terminal-bench/tree/93b2dc579e04b7ac2cc46c90830ffd665966db29/tasks/session-window-debug)

每份程序在 V0、V1 和正式发布的 V2 各运行三次，两份均稳定 **1→0→0**。降分的运行均只有新加入的最小水位检查失败。按原设计，这是 **2 个被纠正的 FP**，可确定反例与这两个普通错误在机制上重合。两个样本均因已知翻分而选入，不能据 2/2 估计自然发生概率。[本机逐版本结果](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/session_window_local_runs.csv) · [官方原始重评](https://github.com/harbor-framework/terminal-bench/pull/2455#issuecomment-6596694746)

同题又单列了一个小型追加面板：从原通过层与失败层各取 3 份，保留同组候补顺序及匿名哈希检查。3 份保持 1→1，3 份保持 0→0，新增分项均通过。在这 6 份实际可比产物中，观察到被新增检查纠正的旧误收是 0/6，V0 通过子集为 0/3。未翻分的程序仍可能在其他输入上违反同一条规则。它们补充了正向校准案例，也说明选择已知翻分样本会放大表面的自然命中率。[追加面板冻结记录](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/sources/session_window_followup_draw.json)

## 维护投入

公开专项收据给出了 600 条带时长的执行，合计 126,339 任务秒。多项作业并发且会复用同一产物，任务秒之和无法换算成工时或账单。贡献者对另一次两题纠偏专项按所用两种 VM 的标价估为 **合计 1.67 美元**，涵盖对照和两题，未披露实际账单。缺少整个维护周期的成本以及“如果不修会花多少钱”的对照，因而不能确定可节省的比例。[运行记录与硬件说明](https://github.com/harbor-framework/terminal-bench/issues/2256) · [作者的专项成本记录](https://github.com/user-attachments/files/34178791/northset-tb41-fix-checks.tar.gz)

另对 37 个重点 PR 的公开重评记录做了盘点。30 个在上游 PR 有可解析的机器人回执，其余 7 个留作缺失。例如 #2535 的开发分支公开记录了 96 次成功比较。上游回执关联 640 个不同重评作业，追到 20 个登记过的源作业；同一交付物可被反复评分。共有 3,172 次可比评分记录，48 次升分、47 次降分，另有 22 次无法重评、11 次跳过。重复同一 SHA 的作业也出现过不同的升降分数量。这里度量的是有记录的维护动作，不能将这 95 次翻分解释成纠错。[不同批次的上游记录](https://github.com/harbor-framework/terminal-bench/pull/1862) · [上游无数字、分支有数字的例子](https://github.com/walkerhughes/terminal-bench/pull/169#issuecomment-6603063448)

为降低重复计数的影响，每个 PR、每道任务只取最近一份可解析回执后，留下 30 份回执，其中 14 份零翻分。构造反例来源组有 24 份（13 份零翻分，2,168 次比较）；自然来源组有 6 份（1 份零翻分，552 次比较）。两组在修改方向、基础设施、数据覆盖和历史基线上有差别，不能据此说构造反例来源的修复“更浪费”。公开的观察只能确认有些修复需要实际花费重评工作，即使该批历史分数都未变。[逐 PR 来源与汇总](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/pr_regrade_summary.json)

预防性隔离样例 #1990 与 #2060 的最近回执各有 65 份可比产物，两轮均为零翻分。FreeCAD 的 #2461 看似有 7/100 份升分，回执逐条分析却指向更早的几何判定改动。当两端是一份历史评分和当前 PR head 时，即使核实了翻分，对单个补丁的归因仍需直接父版本对照。这三项本轮使用公开证据，不计入本机评分数量。对抗样本的封堵状态沿用历史维护者记录，本轮的主实验测量普通交付物。[#1990](https://github.com/harbor-framework/terminal-bench/pull/1990#issuecomment-5916664747) · [#2060](https://github.com/harbor-framework/terminal-bench/pull/2060#issuecomment-5919558075) · [FreeCAD 历史基线的混杂](https://github.com/harbor-framework/terminal-bench/pull/2461#issuecomment-6596699531)

## 研究判断

现阶段优先解决两个测量问题：时间敏感任务中哪些翻分可以在控制资源后重复，以及哪些程序在题面的合理解释下确实应通过。已经出现了需要纠偏的实例和可以量化的重评投入，也有零净变化及正收益反例。证据足以继续做小规模的准确性与维护效率比较，尚不足以投入开发新的自动强化方法，也不足以断言现有人工审核已经消除了全部误伤。

下一轮最有辨别力的实验是把监控题的 CPU 配额、亲和性及背景负载分别控制，在相同机器上交错版本顺序，并事先约定稳定分布、窗口大小和各项任务要求的验收范围。可先使用本轮 12 份普通监控产物中尚未进行三版评分的其余产物检验可重复性。要估计对新模型输出的泛化，再另外采集未被原维护者使用的正常提交。两批分别汇报，避免把已用于修复的旧试验写成独立验证。

本轮模型 API 支出和付费云作业支出均为零。使用本机 Docker 和已公开的正常历史产物；独立审阅来自隔离上下文的 AI 和功能检查，尚无人类领域专家盲审。过程指标按任务和样本面板列示，避免把校准样本、普通抽样、上游运行与本机重复计分加成一个比例。
