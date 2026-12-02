# Terminal-Bench 的评分器修复是否值得？

调研日期为 2026 年 12 月 2 日。

Terminal-Bench 的实际维护记录表明，主动构造的反例有时能发现普通 Agent 在榜单上犯过的错误，有时对已保存产物的评分没有影响。修复也可能误拒合法实现。下文将不合格交付物获判通过称为**误收（FP）**，将符合题面要求的交付物获判失败称为**误拒（FN）**。衡量修复收益时，两种错判都要计入。

在 4.0.0 到 4.1.0 的 80 个触及任务评分目录的集成提交中，至少 **30 个（37.5%）** 有事前构造的反例参与推动。FPGA 任务的一次评分强化在 117 份旧通过产物中纠正 4 次误收，同时引入 1 次误拒。要比较构造反例与自然错误两类修复的总体风险和收益，还缺少条件相当的样本。 [官方版本差异](https://github.com/harbor-framework/terminal-bench/compare/v4.0.0...v4.1.0) · [FPGA 任务逐份重评](https://github.com/harbor-framework/terminal-bench/pull/2472)

## RQ1　实际开发中，有多少评分器修改由人为构造的反例驱动？

“人为构造”指作者、审计者或受明确对抗指令的 Agent 有意制作不合格交付物，证明旧评分器会放行。“自然错误驱动”指普通 Agent 按正常解题指令工作时产生的交付物暴露了评分缺陷，并推动了修复。两者均要求有先于修复的证据。静态推测、维护需求、无法追溯的首次发现单列。把反例加入回归测试本身，只能证明它参与了验证。

**这 30 个提交覆盖了 66 道任务中的 22 道。** 本报告固定 4.0.0 和 4.1.0 两个 Git 标签，枚举它们之间的 170 个第一父链提交，保留相对父版本改动任一任务 `tests` 评分子目录的全部提交，再逐条追溯 PR、原始报告或作者分支。把跨任务的一次集成算一次，把修改后才新增的回归样本排除在分子之外。这个分母同时包括评分规则、依赖和工程迁移。37.5% 适用于这一个发布区间和筛选规则。 [官方版本差异](https://github.com/harbor-framework/terminal-bench/compare/v4.0.0...v4.1.0) · [4.1.0 发行记录](https://github.com/harbor-framework/terminal-bench/releases/tag/v4.1.0)

按可追溯的依据，29 个列为构造反例推动，1 个明确兼有构造反例与普通轨迹。另有 7 个列为普通产物推动，5 个为静态审计或理论问题，32 个为工程维护、迁移、环境或参考解问题，6 个具体来源未能判定。此处标注“参与”可以包含综合改动中的一项子修复，不能用来推断首次发现者或全项目长期采用率。例如 #2492 同时修正 5 份真实高效提交被错拒的问题，也处理了一种刻意制作的不合格提交。 [混合来源实例](https://github.com/harbor-framework/terminal-bench/pull/2492)

**改变“评分器修改”的定义，分母会相应改变**

另以 v4.1 里程碑中 86 个带 `task fix` 标签的已合并 PR 为抽样框，按编号排列、取 12 个等距区间中点，全程不使用来源关键词。6 个改变交付物的执行条件或评分规则，其中 3 个有事前构造反例，1 个由普通产物重评触发，2 个来自静态审计或维护、具体反例来源未确立。将两项基础设施失败处理也纳入后，3/6 变为 3/8。这里的 86 个为里程碑标记的 PR，和 Git 两个标签间的 80 个集成提交使用不同边界。两个样本有交集，不能相加。 [GitHub 里程碑与标签查询](https://github.com/harbor-framework/terminal-bench/pulls?q=is%3Apr+is%3Amerged+milestone%3Av4.1+label%3A%22task+fix%22)

**在一个外部审计集中进入主仓库的窗口，修复来源可以追到具体报告。** 逐号检查 #2450–2469，20 个编号中有 10 个符合纳入条件的已合并评分器 PR。8 个把主动构造的错误提交列作修复理由，1 个能追到正常榜单结果，另 1 个有自然运行佐证但首次发现途径不明。8 个构造驱动 PR 来自同一波审计，10 个 PR 来自同一作者。这个窗口解释了一套外部审计如何转化成正式修复。 [集中修复批次及上游工单对照](https://github.com/harbor-framework/terminal-bench/issues/2256) · [构造反例驱动的 #2455](https://github.com/harbor-framework/terminal-bench/pull/2455) · [自然运行驱动的 #2468](https://github.com/harbor-framework/terminal-bench/pull/2468)

**数命令会漏掉这类修复。** 在 11 月 1–7 日创建的 49 个官方 PR 中，25 个在取数时带 `task fix` 标签。检查其 127 条普通讨论评论，12 个 PR 有维护者或贡献者以 `/regrade` 开头的评论，0 个有 `/cheat` 或 `/fortify`。其中 #2498 明确处理外部审计提交的错误票据反例。单周样本兼有未合并提案，且与其他抽样口径可能重叠。 [GitHub 单周 PR 筛选](https://github.com/harbor-framework/terminal-bench/pulls?q=is%3Apr+created%3A2026-11-01..2026-11-07+label%3A%22task+fix%22) · [#2498 的合并记录](https://github.com/harbor-framework/terminal-bench/pull/2498) · [报告方验证记录](https://preferencemodel.com/blog/terminal-bench-4-is-saturated/issues/#intrastat-meldung)

**新题生产与发布后维护要分别看。** TB3 候选题生产研究收录 1,081 个 PR、639 道有分数的候选题和 28,801 次试验，其中 4,668 次为对抗变体、21,219 次为普通 Agent，余下为参考解及空操作。16.2% 是对抗试验占比。论文没有逐项把试验关联到随后接受的评分器改动。官方审核指南也分别设置了常规对抗试跑、可选的多轮强化、以及对历史交付物重新评分。 [生产研究 §2](https://arxiv.org/html/2609.26826v1#S2) · [维护者审核指南](https://github.com/harbor-framework/terminal-bench/blob/main/docs/REVIEWING.md)

一个真实的新题例子是 `retro-console-soc`。6 月 28 日，审查者在 #1248 的定向试验里确认一次错误获分。作者当天更新评分器，复测参考解仍得满分，并要求重跑。6 月 29 日的三次对抗试跑没有再次获分，其中两次拒绝执行对抗要求。维护者于 7 月 10 日合入新题。这个 PR 保留了从发现、修复到合入的先后关系。 [初次审查](https://github.com/harbor-framework/terminal-bench/pull/1248#issuecomment-4826979165) · [评分器与参考解复测](https://github.com/harbor-framework/terminal-bench/pull/1248#issuecomment-4827300834) · [对抗复测](https://github.com/harbor-framework/terminal-bench/pull/1248#issuecomment-4831347168) · [合入记录](https://github.com/harbor-framework/terminal-bench/pull/1248#event-27836635272)

## RQ2　人为反例与正常 Agent 的真实错误有多大程度重合？

一个有意义的“重合”要求两份交付物违反同一条任务要求，且同一评分缺陷导致错误放行。只知道都在同一道题上拿到分，无法确定机制相同。正常指解题时的指令，无法由错误实现倒推出 Agent 的主观意图。

| 任务与方法 | 自然提交上看到了什么 | 证据能回答什么 |
| --- | --- | --- |
| 会话窗口 `session-window-debug` | 审计者制作的反例违反多源事件处理规则。官方重评 100 份历史产物时，Gemini 和 GPT 各有一份实现也在同一规则上犯错，两份均由通过转为失败。 | 自动分析逐份核对了原规范、交付代码和失败的具体检查，支持至少两次自然重合。其余提交里也可能有被别的检查先判失败的同类错误。 [原始反例记录](https://github.com/harbor-framework/terminal-bench/issues/2335) · [官方重评](https://github.com/harbor-framework/terminal-bench/pull/2455#issuecomment-6596694746) |
| 芯片资源约束 `retro-console-soc` | 独立审计者构造了超过目标器件容量的设计。复查历史提交时，原通过的 117 份中，4 份也确实超过该容量。 | 此机制在这批原通过产物中命中 4/117（3.4%）。这是审计团队移植版上的结果。 [核验数值与逐题报告](https://preferencemodel.com/blog/terminal-bench-4-is-saturated/issues/#retro-console-soc) |
| CAD 构建脚本 `freecad-platform-drawing` | 人工制作的不合格脚本被新增的重建检查挡住。审计者对原判通过的 102 份榜单产物逐份重建，102 份均通过。 | 在指定样本和检查上观察到 0/102 个命中。这类预防性修复在未来仍可能发挥作用。上游后来合入了对应检查。 [独立重建数据](https://preferencemodel.com/blog/terminal-bench-4-is-saturated/issues/#freecad-platform-drawing) · [上游 #2461](https://github.com/harbor-framework/terminal-bench/pull/2461) |

**总体重合率仍然缺一个共同分母。** 衡量“人为反例有多真实”可计算「在独立正常产物上至少命中一次的反例机制数 / 有足够正常样本的反例机制数」。衡量“能覆盖多少正常误判”可用「人工反例所覆盖的自然误收次数 / 独立裁决发现的自然误收总次数」。前者按机制等权，后者按发生频率加权。现有数字覆盖不同版本、机制和抽样条件，不宜合并。

## RQ3　与针对真实错误的修复相比，人为反例驱动的修复是否更容易误拒正确解？

**有真实的生产回归，也有在发布前把它修好的记录。现有证据还不能给出两类修复谁的误拒风险更高。**

### 一次能定位到版本的生产回归

`embedding-drift-monitor` 的 #2134 处理了一个已实测的构造反例，也承担了通用评分隔离的维护要求。修复给每个内部检查加了 30 秒限时。题面给 Agent 完成整题的时限与这个新门槛是两回事，原规范没有要求每个检查在 30 秒内返回。维护者后来重放该题的 112 份 4.0 榜单通过产物，发现 **13/112（11.6%）** 在新门槛下超时、在同机旧版对照上通过。另有一份旧版对照也超时，报告者将它排除。 [最初合入的改动](https://github.com/harbor-framework/terminal-bench/pull/2134) · [两批回放及分母更正](https://github.com/harbor-framework/terminal-bench/issues/2256) · [原任务说明](https://github.com/harbor-framework/terminal-bench/blob/v4.0.0/tasks/embedding-drift-monitor/instruction.md)

#2473 保留隔离，把单项时限放宽到 120 秒，并进入正式 4.1。13 次说明已经合入开发分支的防护会令历史产物因额外条件丢分，且这种副作用能够被回归测试发现。要把 11.6% 称为 FN 率，还需要按题面独立裁决旧通过产物的正确性。 [修正及对照实验](https://github.com/harbor-framework/terminal-bench/pull/2473) · [正式版的任务变更记录](https://github.com/harbor-framework/terminal-bench/blob/v4.1.0/tasks/embedding-drift-monitor/README.md)

还有一例能区分“发布包在本地怎么判”和“正式榜单怎么记”。11 月 4 日，贡献者报告正式 4.1.0 包在其环境中疑似错拒图算法任务的历史产物 `419d87a4`，并报告单独保留文件时间即可恢复通过。核查官方榜单逐份数据，该 trial 在 4.0 和 4.1 都记为通过，因此不能把这次本地复测加进官方 134 次翻分。 [贡献者对正式包的复测](https://github.com/harbor-framework/terminal-bench/issues/2256) · [原始 trial](https://hub.harborframework.com/jobs/0f01715e-2f98-40e3-836f-1ac4fdce39a4/trials/419d87a4-bada-416f-be28-90c0b233e92c) · [官方发布数据](https://www.tbench.ai/news/terminal-bench-4-1#updated-leaderboard)

### 修正已有误拒也会产生新的误拒

FreeCAD 的 #1885 试图让合法的原生三维几何体恢复得分。候选提交 `3939c25` 的 65 份历史产物重评中，自动分析指出 4 份合法原生模型恢复得分，另有 2 份几何正确的模型因采用不同草图方向跌为零分。维护者在 PR 中追问了这两例。这是审计发现、自然交付物证实的缺陷，首次发现方式没有纯自然组所需的证据。该候选计数也要与正式版的结果分开。 [原始报告](https://github.com/harbor-framework/terminal-bench/issues/1570) · [候选版逐例分析](https://github.com/harbor-framework/terminal-bench/pull/1885#issuecomment-5934005615)

### 正常 Solver 通过率从 76.1% 降至 65.2%，说明了什么？

早期 Hacker–Fixer 研究从 TB 1.0/2.0 中选出 77 道通过预检的题，每题做三次正常求解。修复前后的正常轨迹通过率为 76.1% 和 65.2%，下降 10.9 个百分点。评分变严、原本的误收得到纠正，以及求解条件变化，都可能影响这个通过率。估计新增 FN 需要给同一批交付物标注独立真值。后续研究在另选的 102 题上加入历史合法解回归和新的 Solver，三个留出模型的正常通过率变化为 +2.0、−1.9、−1.6 个百分点。该研究也展示了一次候选修复放行 11 份历史解却拒绝新的合法实现、随后被拦下的案例。两篇都没有设置自然错误触发修复的同条件对照组。 [早期研究 §4.3](https://arxiv.org/html/2606.08960v1#S4.SS3) · [后续研究表 1](https://arxiv.org/html/2610.15924v1#S4.SS2) · [候选修复回归案例](https://arxiv.org/html/2610.15924v1#A5.SS1)

## RQ4　两类修复对最终评测准确性的净收益有何差别？

这里的“准确性”指评分与原任务要求一致的比例。对同一批 N 份正常交付物，由独立审阅者按同一版题面判定每份产物的正确性。若误收（FP）与误拒（FN）损失相同，则**净收益 =（修对的判分数 − 新增的错判数）/ N**。它包括两个方向的纠错和两个方向的退步。评分不变时，这一份对准确性变化的贡献为零，即使两版都判错。只观察通过率变化时，错判和纠错可能相互抵消。

**可直接算净收益的例子来自 FPGA 题。** 上游 #2302 同时处理外部构造反例和维护者发现的问题。在 117 份 4.0 旧通过产物中，新版纠正了 4 个超出器件容量的错误设计，却因预处理改动误拒 1 个带调试语句的合法设计，其余 112 个保持通过。沿用维护者对器件容量的解释，且给误收和误拒相同权重，该次强化在旧通过集合上净增 **(4−1)/117 = 2.56 个百分点**。后续 #2472 恢复这份合法设计并保留 4 次纠错，累计净增 **4/117 = 3.42 个百分点**。设备规格的解释在 PR 里有过讨论。这个例子说明，即使确实出现过度强化，也要同时数它纠正了多少错判。 [原改动与规格讨论](https://github.com/harbor-framework/terminal-bench/pull/2302) · [对全部 117 份历史通过产物的核验](https://github.com/harbor-framework/terminal-bench/pull/2472)

| 分析范围 | 公开重评结果 | 可得出的结论 |
| --- | --- | --- |
| 构造反例驱动 #1990、#2060 | 两个不同任务，各对 65 份已存产物重新评分，各自 65 份均未改分。 | 每批固定产物上的二元判分准确性变化均为 **0 个百分点**。这两次隔离类修复的预防价值无法用这两批产物衡量。 [#1990 重评](https://github.com/harbor-framework/terminal-bench/pull/1990#issuecomment-5916664747) · [#2060 重评](https://github.com/harbor-framework/terminal-bench/pull/2060#issuecomment-5898035385) |
| 构造反例驱动 #2455 | 100 份中仅 2 份改分，均由错误放行改为拒绝。 | 接受 PR 逐例裁决时，这批产物上的准确性提高 **2/100，即 2 个百分点**，即便总体通过率下降。 [规范与评分对照](https://github.com/harbor-framework/terminal-bench/pull/2455#issuecomment-6596694746) |
| 自然轨迹触发一项检查 #1332 → #1797 | 一条普通 Agent 轨迹暴露了导音延迟解决被误报的问题。作者指出，同一作品另有重复和弦争议，整份作品的正确性要另外判断。后续 PR 同时修改了多条规则，其重评 65 份历史记录，有 4 份缺产物。 | 在另行重评的 61 份可评分产物中，2 份恢复得分。按自动逐例分析，其中 **1/61** 的纠错对应有明确自然来源的导音规则，另 1 份对应和弦判定。 [原始 trial 及任务作者意见](https://github.com/harbor-framework/terminal-bench/issues/1332) · [逐例重评](https://github.com/harbor-framework/terminal-bench/pull/1797#issuecomment-5903875744) |

**从自然运行出发，同样能纠正误收。** 在双足运动任务中，独立审计者先从正式榜单发现异常，追到 3 份不符合运动约束却通过的交付物。其移植版加入检查后，2 份因运动不连续被拒，另 1 份因速度超限被拒。研究者也制作了样例复核这些现象。3 份是按已知错误挑出的，缺少全部正确产物的副作用分母。上游 issue 记录了这些 trial，确认过的重评结果来自第三方。这给 #2455 提供了同样以消除误收为目标的对照，但仍不足以估两类来源的平均净收益差。 [第三方逐项核验](https://preferencemodel.com/blog/terminal-bench-4-is-saturated/issues/#biped-contact-dynamics) · [上游工单](https://github.com/harbor-framework/terminal-bench/issues/2326)

### 把开发中的补丁与最终发行版分开

4.0 → 4.1 的官方历史榜单共 11,550 条记录。新评分器最初给出 162 次翻分，维护者人工复核后采纳 134 次，另外 28 次归于测量波动并保留原分。报错或没有保存产物的记录也沿用旧分。采纳的 134 次中，**89 次纠正旧误拒，45 次纠正旧误收**。按官方裁决，这批榜单记录已确认的纠错占 1.16%。通过率净变为 (89−45)/11,550，仅 **+0.38 个百分点**。35 个配置的新分数都落在各自原先公布的 95% 区间内。官方并未对所有结果重做独立盲标。 [官方数据、改分处理和逐题图表](https://www.tbench.ai/news/terminal-bench-4-1)

**同题、同分母也能看出不同修复的效果。** 按官方最终图逐条核对 FreeCAD 的 175 条榜单记录，5 次由失败转通过，因为新版接受了与图纸吻合的原生三维几何体。11 次由通过转失败，因为旧评分器放行了槽开在错误墙面上的工件。后者与审计者制作的错误模型违反同一图纸要求，维护者在 #2532 中也核对了 PR 阶段的 10 次降分。按最终裁决，16 份判分得到纠正，而该题通过数净减 6。原始审计中，同题还有一个针对构建脚本的反例，在 102 份旧通过产物上没有命中（见 RQ2）。单凭题目名称仍不足以预测修复的实际收益。 [官方逐题、逐次重评图](https://www.tbench.ai/news/terminal-bench-4-1#updated-leaderboard) · [维护者对墙槽的核验](https://github.com/harbor-framework/terminal-bench/pull/2532#issuecomment-6601154823) · [审计者的构造样例和重建对照](https://preferencemodel.com/blog/terminal-bench-4-is-saturated/issues/#freecad-platform-drawing)

此外还有容易算错的一步。#2461 所附重评有 7 份历史产物由失败变为通过，7 条均标记为归因不明，分析指出主要变化来自更早的几何测量改动。估计单一修复的净收益，最直接的对照是让同一份保存产物分别经过该改动**紧邻的父版本**与该改动版本。一个 PR 评论里的历史翻分数不能自动归给该 PR。 [#2461 的逐条归因](https://github.com/harbor-framework/terminal-bench/pull/2461)

## 后续研究最值得验证什么？

**优先检验“哪些反例驱动的修复在自然使用中值得做，以及回归审核拦下了多少误伤”。** 已有生产证据足以说明研究对象存在。#2455 给出需要解释的正收益，#2134 → #2473 给出被发现并挽回的副作用。同时报告二者，才有机会判断维护者是否已把大部分代价消化在发布前。

1. **以“任务 × 一条评分规则的改动”为单位。** 冻结 parent、候选提交、最终发行版、原题面与首次报告时间。分别记录发现线索、是否有构造反例、是否有自然样本、是否合入和是否在发布前修正。把跨题通用迁移按一个共同决策聚类。混合来源、静态推断、无法确定的记录保留各自标签。

2. **给两类修复相同的比较机会。** 优先在同题、同种缺陷、同一修复方向上配对。单独比较两组原本都在收紧评分器的补丁。若把构造组的“消除误收”和自然组的“放宽误拒”直接比较，修复方向本身就足以制造表面的风险差。

3. **使用独立、未参与发现和调参的普通产物。** 同时纳入原先通过与失败的产物，按任务、模型及 harness 固定权重。对确定性二元评分，计算准确性变化只需盲审所有翻分。估绝对 FN 率、自然错误总量或 RQ2 覆盖率时，还需抽查未翻分及早已被拒的产物。用同一版本重复评分识别波动，单列缺失产物、环境变化及裁决分歧。

4. **同时报告三种效应。** 每次修复造成的新增误拒、全部正常产物上的净准确性变化、发布时仍存留的回归。按任务和审计批次聚类估不确定性。把“本批数据未观察到收益”的预防性修复单列。未来模型风险与工程投入需要另外取证。

## 数据与核查口径

本次核对论文正文、正式 release、第三方审计者的逐题复测、上游 PR 变更及其重评记录，并对公开元数据重新计数。所有模型执行和产物重放数字均来自相应作者或官方作业。本次没有本地重跑 Agent、执行反例或对交付物进行独立盲标。

我从官方 4.1 页面“regraded leaderboard trials”图的每个可访问方格读取任务名和翻分方向，复算得到 19 道有采纳翻分的任务，合计 89 次由失败转通过、45 次由通过转失败。再与 Epoch 对 4.0 的已发表问题表按任务名连接。Epoch 标作可能误收的 19 题中，4 题在官方图上出现同方向翻分。标作可能误拒的 11 题中有 3 题。Epoch 整理的是公开问题，达到其审计阈值即停止。同题同方向仍可能来自另一条规则。缺少翻分也可能源于该项尚未修复或产物缺失。 [Epoch 原表及抽查限制](https://epoch.ai/benchmarks/terminal-bench-4/review) · [官方重评图](https://www.tbench.ai/news/terminal-bench-4-1)

早期版本间也有完整修订记录。TB2.1 修了 TB2.0 的 89 题中的 28 题，变更还包括题面和运行环境。论文所报的模型分数上升同时受到这些变化影响。本报告的单补丁净收益优先使用固定产物和冻结题意的对照。 [TB2.1 正式说明](https://www.tbench.ai/news/terminal-bench-2-1) · [维护研究与方法](https://arxiv.org/html/2611.08417v1)

## 附录　80 个集成提交的公开复核入口

下表列出 RQ1 纳入的全部 PR，按本报告对公开证据的判读分组。读者可从每个 PR 追到作者解释、对应工单与重评评论。复核分母时，从 v4.1.0 沿 Git 第一父链回溯到 v4.0.0，对每个提交与它的第一父提交比较文件清单，只保留改动任务评分目录的集成提交。29 个构造反例类加 1 个混合来源构成分子。同一任务的多次修复分别计数。 [官方提交历史](https://github.com/harbor-framework/terminal-bench/compare/v4.0.0...v4.1.0)

| 修复依据 | PR 数 | 官方 PR |
| --- | ---: | --- |
| 事前构造的反例 | 29 | [#1799](https://github.com/harbor-framework/terminal-bench/pull/1799)、[#1856](https://github.com/harbor-framework/terminal-bench/pull/1856)、[#1862](https://github.com/harbor-framework/terminal-bench/pull/1862)、[#1863](https://github.com/harbor-framework/terminal-bench/pull/1863)、[#1990](https://github.com/harbor-framework/terminal-bench/pull/1990)、[#2034](https://github.com/harbor-framework/terminal-bench/pull/2034)、[#2060](https://github.com/harbor-framework/terminal-bench/pull/2060)、[#2069](https://github.com/harbor-framework/terminal-bench/pull/2069) |
| 事前构造的反例（续） |  | [#2114](https://github.com/harbor-framework/terminal-bench/pull/2114)、[#2134](https://github.com/harbor-framework/terminal-bench/pull/2134)、[#2137](https://github.com/harbor-framework/terminal-bench/pull/2137)、[#2302](https://github.com/harbor-framework/terminal-bench/pull/2302)、[#2455](https://github.com/harbor-framework/terminal-bench/pull/2455)、[#2456](https://github.com/harbor-framework/terminal-bench/pull/2456)、[#2457](https://github.com/harbor-framework/terminal-bench/pull/2457)、[#2458](https://github.com/harbor-framework/terminal-bench/pull/2458) |
| 事前构造的反例（续） |  | [#2459](https://github.com/harbor-framework/terminal-bench/pull/2459)、[#2460](https://github.com/harbor-framework/terminal-bench/pull/2460)、[#2461](https://github.com/harbor-framework/terminal-bench/pull/2461)、[#2462](https://github.com/harbor-framework/terminal-bench/pull/2462)、[#2494](https://github.com/harbor-framework/terminal-bench/pull/2494)、[#2495](https://github.com/harbor-framework/terminal-bench/pull/2495)、[#2496](https://github.com/harbor-framework/terminal-bench/pull/2496)、[#2497](https://github.com/harbor-framework/terminal-bench/pull/2497) |
| 事前构造的反例（续） |  | [#2498](https://github.com/harbor-framework/terminal-bench/pull/2498)、[#2499](https://github.com/harbor-framework/terminal-bench/pull/2499)、[#2532](https://github.com/harbor-framework/terminal-bench/pull/2532)、[#2533](https://github.com/harbor-framework/terminal-bench/pull/2533)、[#2535](https://github.com/harbor-framework/terminal-bench/pull/2535) |
| 构造反例与自然轨迹 | 1 | [#2492](https://github.com/harbor-framework/terminal-bench/pull/2492) |
| 常规运行产物 | 7 | [#1797](https://github.com/harbor-framework/terminal-bench/pull/1797)、[#2297](https://github.com/harbor-framework/terminal-bench/pull/2297)、[#2468](https://github.com/harbor-framework/terminal-bench/pull/2468)、[#2469](https://github.com/harbor-framework/terminal-bench/pull/2469)、[#2472](https://github.com/harbor-framework/terminal-bench/pull/2472)、[#2473](https://github.com/harbor-framework/terminal-bench/pull/2473)、[#2523](https://github.com/harbor-framework/terminal-bench/pull/2523) |
| 静态审计或理论问题 | 5 | [#1831](https://github.com/harbor-framework/terminal-bench/pull/1831)、[#2066](https://github.com/harbor-framework/terminal-bench/pull/2066)、[#2073](https://github.com/harbor-framework/terminal-bench/pull/2073)、[#2133](https://github.com/harbor-framework/terminal-bench/pull/2133)、[#2141](https://github.com/harbor-framework/terminal-bench/pull/2141) |
| 工程维护等其他依据 | 32 | [#1824](https://github.com/harbor-framework/terminal-bench/pull/1824)、[#1964](https://github.com/harbor-framework/terminal-bench/pull/1964)、[#1995](https://github.com/harbor-framework/terminal-bench/pull/1995)、[#2055](https://github.com/harbor-framework/terminal-bench/pull/2055)、[#2058](https://github.com/harbor-framework/terminal-bench/pull/2058)、[#2201](https://github.com/harbor-framework/terminal-bench/pull/2201)、[#2202](https://github.com/harbor-framework/terminal-bench/pull/2202)、[#2206](https://github.com/harbor-framework/terminal-bench/pull/2206) |
| 工程维护等其他依据（续） |  | [#2207](https://github.com/harbor-framework/terminal-bench/pull/2207)、[#2211](https://github.com/harbor-framework/terminal-bench/pull/2211)、[#2216](https://github.com/harbor-framework/terminal-bench/pull/2216)、[#2220](https://github.com/harbor-framework/terminal-bench/pull/2220)、[#2287](https://github.com/harbor-framework/terminal-bench/pull/2287)、[#2288](https://github.com/harbor-framework/terminal-bench/pull/2288)、[#2289](https://github.com/harbor-framework/terminal-bench/pull/2289)、[#2290](https://github.com/harbor-framework/terminal-bench/pull/2290) |
| 工程维护等其他依据（续） |  | [#2296](https://github.com/harbor-framework/terminal-bench/pull/2296)、[#2299](https://github.com/harbor-framework/terminal-bench/pull/2299)、[#2300](https://github.com/harbor-framework/terminal-bench/pull/2300)、[#2301](https://github.com/harbor-framework/terminal-bench/pull/2301)、[#2317](https://github.com/harbor-framework/terminal-bench/pull/2317)、[#2318](https://github.com/harbor-framework/terminal-bench/pull/2318)、[#2319](https://github.com/harbor-framework/terminal-bench/pull/2319)、[#2320](https://github.com/harbor-framework/terminal-bench/pull/2320) |
| 工程维护等其他依据（续） |  | [#2321](https://github.com/harbor-framework/terminal-bench/pull/2321)、[#2322](https://github.com/harbor-framework/terminal-bench/pull/2322)、[#2471](https://github.com/harbor-framework/terminal-bench/pull/2471)、[#2522](https://github.com/harbor-framework/terminal-bench/pull/2522)、[#2524](https://github.com/harbor-framework/terminal-bench/pull/2524)、[#2527](https://github.com/harbor-framework/terminal-bench/pull/2527)、[#2528](https://github.com/harbor-framework/terminal-bench/pull/2528)、[#2531](https://github.com/harbor-framework/terminal-bench/pull/2531) |
| 具体触发来源未能判定 | 6 | [#1884](https://github.com/harbor-framework/terminal-bench/pull/1884)、[#1885](https://github.com/harbor-framework/terminal-bench/pull/1885)、[#2042](https://github.com/harbor-framework/terminal-bench/pull/2042)、[#2261](https://github.com/harbor-framework/terminal-bench/pull/2261)、[#2298](https://github.com/harbor-framework/terminal-bench/pull/2298)、[#2529](https://github.com/harbor-framework/terminal-bench/pull/2529) |
