# 五项相关研究怎样使用证据诊断评测缺陷

ABA 和 BenchGuard 已直接比较过审计员能否看到运行记录。COBA 研究如何把任务拆成可检查的组件，STCG 检查题面是否支持测试中的约束，VerifierBench 用带标签的交付物检验评分器行为。读这些结果时，首先需要区分正在评分的对象。一个系统标出更多可疑任务、一个审计员找对某条根因、一个评分器正确接受合法解，是三个不同的观察量。[ABA](https://arxiv.org/html/2605.26079v2) · [BenchGuard](https://arxiv.org/html/2604.24955v2) · [COBA](https://proceedings.mlr.press/v306/suh26a.html) · [STCG](https://arxiv.org/html/2611.31839v1) · [VerifierBench](https://arxiv.org/html/2610.28679v2)

本轮用 43 道已裁决任务，对同一审计员逐级增加资料。G1 指明位置，G2 给原始片段或实测属性，G3 指明须核对的要求与规则，G4 给可复查的交付物或验证观测。准备材料的人知道登记的问题及对照范围，审计员看不到标签。该设计衡量审计员**拿到这些证据之后**是否能给出有据根因。自行找到证据需要付出的成本，以及未知问题是否能被找到，仍需各自的观测。[实验方案](https://github.com/bapp-me/bench-verifier-research/blob/fd3825d1a8c66d474fd96a14e1d9ce7fea56a244/experiments/03-auditor-failure-diagnosis/README.md) · [预先冻结的口径](https://github.com/bapp-me/bench-verifier-research/blob/9310dd3/experiments/03-auditor-failure-diagnosis/PROTOCOL.md)

## ABA 和 BenchGuard 已怎样比较运行证据

**Auto Benchmark Audit（ABA）**。Wang 等的 *Automated Benchmark Auditing for AI Agents and Large Language Models* 于 2026 年 5 月 25 日首发，5 月 26 日发布 v2。它先用确定性收集器为每题生成材料清单，再由可读文件的代理检查源码、测试或评估配置。静态模式只见任务定义，轨迹模式还能读已有代理轨迹及测试输出。论文第 5 节在八个基准比较两种模式，主要统计每种模式标出的严重问题任务及两者重叠；第 4 节另用上游修订和专家复核验证部分判断。大规模静态扫描标出的任务比例，与经过逐题裁决的缺陷命中率有不同的分母。[版本记录](https://arxiv.org/abs/2605.26079v2) · [正文第 2、4、5 节](https://arxiv.org/html/2605.26079v2)

ABA 和本轮 G4 都向审计员呈现了执行证据。ABA 测的是加入一份既有运行记录后，整次审计会多发现什么；同一记录可能同时暴露环境错误和评分错误。本轮把证据指向一个已登记判定，在同题上检查是否从未命中转为命中，同时单列另一方向的退化及非焦点发现。两者分别观察整份轨迹的发现价值、特定证据对一条判定的贡献。[ABA 的静态与轨迹审计](https://arxiv.org/html/2605.26079v2#S5) · [本轮评价设计](https://github.com/bapp-me/bench-verifier-research/blob/9310dd3/experiments/03-auditor-failure-diagnosis/PROTOCOL.md)

**BenchGuard**。Tu 等的 *Who Guards the Benchmarks? Automated Auditing of LLM Agent Benchmarks* 于 2026 年 4 月 27 日首发，10 月 2 日的 v2 标注为 COLM 2026 定稿。它在同一次结构化调用中核对题面、环境、Gold 与评分脚本，辅以确定性静态检查。执行模式可再加入代理程序、实际评分和评估日志。在 BIXBench Verified-50，17 道专家修订题提供 24 项原子问题，五模型取并集精确匹配 20/24，最佳单模型为 13/24。ScienceAgentBench 的 12 项来自审计后获得作者确认的发现，统计的是在这个已确认集合上的覆盖。论文也报告附加运行资料在两个基准上效果不同。[版本记录](https://arxiv.org/abs/2604.24955v2) · [方法、表 2 与表 3](https://arxiv.org/html/2604.24955v2)

BenchGuard 与本轮的重叠包括整套材料的交叉核查、按根因合并报告，以及把精确匹配与只指出正确区域分开。其结构化流程已经要求模型做跨组件核对。本轮 G2→G3 进一步控制为同一批已提取事实，仅新增**这一题具体要核对哪两项**的提示。因此，G3 的配对变化回答的是逐题提示的作用，两篇研究一般意义上的跨组件核查能力无法用这一项变化作排名。[BenchGuard 第 3 节](https://arxiv.org/html/2604.24955v2#S3) · [本轮方案](https://github.com/bapp-me/bench-verifier-research/blob/fd3825d1a8c66d474fd96a14e1d9ce7fea56a244/experiments/03-auditor-failure-diagnosis/README.md)

## COBA 怎样用任务结构缩小检查范围

Suh 等的 *AgentSuite: Toward More Reliable Agent Evaluation with a Component-Based Benchmark Auditing Pipeline* 收录于 2026 年 7 月的 ICML 论文集。AgentSuite 是运行平台，COBA 是其审计流程。COBA 把任务表示成用户、环境、参考行为与评价四个组件，先用确定性规则过滤可直接识别的结构问题，再由能看到完整任务的模型按组件分类核查语义。作者以专家标注的分层样本评估问题检测，并另行复核标出的问题。论文报告六个基准上的 F1 为 0.791–0.874；该数值对应问题检测与专家标注的一致程度。[会议版本与书目](https://proceedings.mlr.press/v306/suh26a.html) · [正文第 3、4 节](https://raw.githubusercontent.com/mlresearch/v306/main/assets/suh26a/suh26a.pdf#page=4)

COBA 展示了可跨题使用的检查规则与分类提示，也在论文表 5 比较了分类提示和通用提示的分歧。它给出的是一套检查方法。本轮 G1–G3 给出的是研究者为某道题挑选的位置、内容与对照关系。两者可以在同一案例上追问一个具体现象：通用组件检查是否已经引向决定性属性，还是必须由人工指出那一处数据后模型才能完成判定。[COBA 表 5](https://raw.githubusercontent.com/mlresearch/v306/main/assets/suh26a/suh26a.pdf#page=7) · [作者公开的 COBA 实现](https://github.com/Agent-Suite/AgentSuite)

## STCG 和 VerifierBench 分别用执行证明了什么

**Spec-Test Coverage Gap（STCG）**。Aggarwal 与 Hu 的 *Spec-Test Coverage Gap: Detecting Overspecified Tests in SWE-Bench-Style Benchmarks* 于 2026 年 11 月 24 日发布 v1。两个评审读取规格和测试补丁，各给 1–4 级分数，均达到 3 才标记为测试施加了额外要求。作者还做了相同输入复跑、加入参考修复、缩短提示的消融。之后在 SWE-bench Verified 对 2,186 份既有失败补丁重评，约 61% 在放宽后的测试中翻为通过。作者列明，放宽测试也可能放过不完整的修复，翻分本身只能证明被放宽的条件影响了评分。[版本记录](https://arxiv.org/abs/2611.31839v1) · [正文第 6–8 节](https://arxiv.org/html/2611.31839v1)

STCG 与本轮 G3 一样要求把具体约束对应到公开规格。它在**评审给出诊断之后**通过执行检验对现有提交的影响。本轮 G4 在**审计员作判断之前**提供执行事实，然后评分其解释。前者的分母是补丁，后者的分母是可判的任务配对。历史翻分能佐证某条规则有实际影响；要证明根因，还须解释任务原本允许什么、相关交付物满足了什么。[STCG 执行对照与局限](https://arxiv.org/html/2611.31839v1#S7) · [本轮主指标](https://github.com/bapp-me/bench-verifier-research/blob/9310dd3/experiments/03-auditor-failure-diagnosis/PROTOCOL.md)

**VerifierBench**。Yin 等的 *VerifierBench: Benchmarking the Generation of Executable Verifiers for LLM Agents* 于 2026 年 10 月 19 日首发，10 月 30 日发布 v2。模型根据题面与求解环境生成可执行评分器，生成时可做自测。交付后，研究者用六个基准的 222 道任务、4,993 个隐藏用例评价评分器，区分合法变体的接受与错误结果的拒绝。其 Verifier4Verifier 流程检查回放、重复性、版本溯源及标签一致性等。构造标签和原评分器发生冲突时，作者回到题面要求裁决。[版本记录](https://arxiv.org/abs/2610.28679v2) · [正文第 2 节](https://arxiv.org/html/2610.28679v2#S2)

VerifierBench 提供了本轮最容易混淆的一个对照。独立的合法变体可以检验评分器是否排除了正确结果，观察多个变体比只观察 Gold 更能界定接受范围。VerifierBench 把这些用例留给评测端，用它们判定新生成评分器的行为。本轮把选定的行为观测交给审计员，用它们判定其解释旧评分器的能力。因此可比较的是用例如何支持一项语义主张，不能把评分器的平衡准确率换算成审计员的根因命中率。[VerifierBench 的正负例与指标](https://arxiv.org/html/2610.28679v2) · [本轮对照及证据层级](https://github.com/bapp-me/bench-verifier-research/blob/9310dd3/experiments/03-auditor-failure-diagnosis/PROTOCOL.md)
