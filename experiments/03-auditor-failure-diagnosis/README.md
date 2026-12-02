# 实验 03：Benchmark Auditor 的失败归因与证据干预

前置实验：[语义缺陷根因分析](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/EXPERIMENT1.md) · [审计信息条件实验](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/EXPERIMENT2.md)

## 1. 研究目的

实验 02 没有发现独立语义分析相对于完整材料二次审查的稳定优势，也没有充分支持 Gold 导致语义锚定的假设。本轮不再围绕这两个方向开展方法研究。

新的问题是：**为什么在关键证据已经存在于任务材料中的情况下，强 Auditor 仍然无法可靠发现 Benchmark 缺陷？**

实验 02 中，完整材料二次审查组 D2 只在 27 道可评分缺陷中命中 13 道有据根因。另一方面，许多未命中登记缺陷的回答又被评价为存在其他有依据的发现。因此，首先需要判断低命中率究竟源于 Auditor 的能力瓶颈，还是焦点缺陷评价方式本身。

本轮回答三个问题：

- **RQ1：** Auditor 的漏检究竟发生在哪个环节？有多少所谓漏检属于评价口径问题？
- **RQ2：** 逐步提供关键证据的位置、内容、关联关系和执行结果，能够缓解哪些失败？
- **RQ3：** 能否只依靠少量高质量证据获得更准确、低成本的审计结果？证据获取与验证效率是否值得作为下一阶段的研究方向？

## 2. 实验一：已有 Auditor 的失败诊断

### 2.1 实验对象

优先复用实验 02 的 29 道确认缺陷、14 道整题或局部对照任务，以及各组已有的模型回答、工具调用记录、材料、参考裁决和评分结果。重点分析 D2 和 E 的未命中案例，同时保留已命中案例作为比较。

可直接利用：

- [逐题实验结果](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/formal_results.json)
- [逐题证据可见性](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/evidence_visibility.csv)
- [证据可见性说明](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/EVIDENCE_VISIBILITY.md)
- [参考裁决](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/formal_reference_cards.jsonl)

注意区分实验 02 中的严格缺陷检出、有据根因以及更宽松的根因判断等不同指标。原主指标仍采用有据根因命中，保证与前一轮结果可比。

### 2.2 首先复核评价标准

对没有命中预先登记缺陷的 Auditor 输出重新审查，区分以下情况：

| 情况 | 含义 |
| --- | --- |
| 焦点缺陷确实未被发现 | 真正的焦点漏检 |
| 已指出焦点缺陷，但论述或证据未达到评分标准 | 进一步区分验证不足与评分误判 |
| 发现了其他真实缺陷 | 焦点仍然漏检，但不代表整次审计没有价值 |
| 仅发现合理风险 | 尚不能确认缺陷，需要进一步证据 |
| 提出了无依据的缺陷 | 误报 |

对其他发现进行独立核查，必要时查看源码、执行局部测试或复核实际交付物。不能直接把上一轮的 extra_supported 标记视为已确认的新缺陷。

保留原焦点指标，同时补充开放式审计评价：实际确认的不同缺陷数、发现的有效风险、无依据的断言，以及同一缺陷的重复报告。其他发现是否有效与是否命中焦点分别计分。不要将目前尚未穷尽的缺陷集合视为完整真值，也不要据此宣称得到了开放式审计的真实召回率。

### 2.3 失败根因分析

结合任务材料、关键证据、Agent 的可观察执行记录和最终回答，分析失败可能发生在哪个环节。

| 失败类型 | 含义 |
| --- | --- |
| Evidence Availability | 关键证据实际上没有提供，或材料投影丢失了重要信息 |
| Evidence Search | 关键证据可访问，但 Auditor 未定位到相关文件、规则或数据 |
| Evidence Extraction | 找到了相关材料，却没有提取真正决定判定的属性或代码 |
| Evidence Association | 掌握了相关证据，但未建立任务要求、环境、Gold 和 Verifier 之间的关联 |
| Reasoning | 已建立必要关联，但未正确推导出语义冲突或评分缺陷 |
| Verification | 提出了正确的怀疑，却没有完成足够的测试、计算或反例验证 |
| Prioritization / Reporting | 发现其他问题，或已有焦点缺陷的证据，却没有在最终报告中充分呈现 |
| Evaluation | Auditor 的发现实际上有充分依据，但参考裁决或盲评未正确认可 |

分类可根据真实失败模式调整。一个案例可以涉及多个环节。

重点区分证据已提供、Agent 实际读取了证据、Agent 正确理解了证据这三件事。只依据可观察记录和回答判断，不能从最终输出直接推断模型内部推理过程。如果缺少原始轨迹，可以补充运行或将原因保留为未确定。

### 2.4 分析目标

- 复核后，实验 02 的低焦点命中率是否仍然存在？
- Auditor 的失败是否集中于少数可识别的环节？
- 证据已充分提供但未被正确利用的案例有多少？
- 不同 Benchmark 是否具有共通的失败机制？
- 哪些失败能够通过更好的证据组织解决，哪些依赖执行验证，哪些主要属于评价问题？

## 3. 实验二：逐级证据干预

### 3.1 实验设计

使用实验 02 已确认的缺陷任务，尤其关注 D2 或 E 未命中、但关键证据可以确定的案例。条件允许时覆盖全部 29 道缺陷，同时加入已命中任务及正常对照，避免只在已知失败案例上估计方法收益。

对同一道任务，比较以下信息条件：

| 组别 | Auditor 输入 |
| --- | --- |
| G0 | 完整任务材料，普通审计 |
| G1 | G0 + 相关证据所在文件、代码位置或数据位置 |
| G2 | G1 + 提取后的关键证据片段、属性或数据 |
| G3 | G2 + 指明需要相互核对的任务要求与评分规则 |
| G4 | G3 + 可验证的候选交付物、局部测试输入或实际执行结果 |

这里的完整材料沿用实验 02 的 Instruction、Environment、Verifier 和 Gold。G0 应使用与干预组相同的模型、审计流程和工具条件；原 D2 结果作为历史参考，不能把更换模型、提示、调用次数或审计流程带来的收益直接归因于证据干预。

### 3.2 如何准备干预证据

利用实验一的根因分析与参考材料，为每个任务准备逐级证据。

例如，任务要求按多个活跃数据源中的最小水位推进窗口，旧测试没有覆盖活跃来源之间的水位差：

- G1：提供任务设计文档和有关测试的位置。
- G2：提供原始水位定义与相关测试的代码片段。
- G3：要求核对多源水位定义与测试所覆盖的输入场景。
- G4：提供两个活跃来源具有不同水位时的候选输入、独立观测结果及相关评分行为。

不要直接告知 Auditor 缺陷标签、最终结论或正确修复方式。G4 可以提供验证事实，但仍需 Auditor 根据证据独立判断是否存在缺陷。

对照任务也要提供形式相近的相关证据、比较目标与有效验证结果，不能让是否收到特定提示本身暴露任务是否有缺陷。必要时加入与焦点无关但形式、长度相近的证据提示，检查收益究竟来自真正相关的证据，还是来自额外注意力、计算量或暗示。

这些组属于 Oracle-assisted 诊断实验：证据由已知案例辅助准备，不代表实际部署时 Auditor 可以自动获得同样的信息。

### 3.3 评价方法

尽量使用相同模型和审计目标进行同题配对比较，并采用独立于干预答案的参考裁决。对关键案例进行必要的重复运行，观察结果是否稳定。

主要评价：

- 严格焦点检出率、有据根因命中率、有效判定实例与修复方向。
- 已确认的其他缺陷、误报和不确定结论。
- 从未命中转为命中、从命中退化为未命中的具体案例。
- 不同证据层级带来的 Token、模型调用及执行成本。

重点分析各级干预的边际收益：

| 比较 | 待检验的假设 |
| --- | --- |
| G0 → G1 | 缺陷难以发现是否主要因为证据定位困难 |
| G1 → G2 | 提取关键证据是否比仅提供位置更有效 |
| G2 → G3 | 主要困难是否在于建立跨组件语义关联 |
| G3 → G4 | 主要困难是否在于构造反例与执行验证 |
| G0 → G4 | 提供充分证据后，Auditor 是否仍存在推理或判断瓶颈 |

某个干预改善结果，只能说明该信息有帮助，不自动证明原来的失败由唯一对应环节造成。结合实验一的可观察失败证据做解释，并关注干预是否在正常任务上引入误报。

## 4. 实验三：关键证据与审计效率

如果实验二发现一层或多层证据干预具有明显价值，则进一步研究是否必须让 Auditor 阅读完整任务材料。

### 4.1 实验组

| 方法 | 审计条件 |
| --- | --- |
| Full | 完整材料，普通审计 |
| Full + Evidence | 完整材料 + 实验二中有效的证据辅助 |
| Evidence-only | 仅提供足以核查目标问题的关键证据与必要上下文 |
| Evidence-first | 先提供关键证据，允许按需查询完整材料或执行验证 |

关键证据可以沿用实验二准备的证据。对正常任务使用同等标准准备材料。Evidence-only 如果缺少足以确定任务语义的上下文，应允许报告材料不足，而不是强行判断。

在相近的模型能力与审计流程下，比较正确性、误报率、其他缺陷发现能力、实际 Token 和执行开销。如果 Evidence-first 可行，进一步观察 Auditor 何时需要返回完整材料，以及额外查询是否真正补足了证据。

### 4.2 分析目标

- 关键证据能否在降低上下文长度的同时提高焦点缺陷命中率？
- 对完整材料的按需查询，是否比一次性输入所有材料更有效？
- 压缩上下文是否牺牲了发现其他未知缺陷的能力？
- 获取这些证据本身是否需要大量模型推理或执行成本？

本阶段主要检验关键证据的潜在价值。人工或参考裁决辅助选出的证据属于 Oracle 条件，其审计成本不能直接视为实际系统的端到端成本。若进一步尝试自动证据获取，需将提取、搜索、执行和审计的成本一起计算，并在未参与证据策略设计的新任务上检验泛化。

## 5. 如何根据实验结果决定研究方向

| 实验发现 | 下一步动作 |
| --- | --- |
| 大量所谓漏检实际上是其他有效发现或评分误判 | 优先研究审计评价体系；不以原命中率直接论证 Auditor 能力不足 |
| G1/G2 带来稳定且较大的收益 | 调研并研究面向 Benchmark 缺陷的证据定位与提取 |
| G3 的增益最明显 | 重点研究跨组件证据关联及任务要求与评分规则的对齐 |
| G4 的增益最明显 | 重点研究可执行证据获取、局部反例验证与主动诊断 |
| 紧凑证据或按需访问能保持准确性并降低成本 | 研究证据驱动的低成本审计，进一步验证自动获取证据的端到端收益 |
| 提供充分证据后依然无法可靠判断 | 重新检查参考真值、领域知识、推理能力和评价标准 |
| 各级干预收益很小，或现有方法已经充分解决 | 暂停该方向，避免为了方法创新制造研究问题 |

本轮结束后，应形成基于真实失败案例和控制实验的判断：Auditor 的主要瓶颈究竟是什么，它是否普遍存在，是否具有可改善的空间。

若确实发现新的瓶颈，再针对该瓶颈深入比较 ABA、BenchGuard、AgentSuite、STCG 等已有工作，确认创新性后决定是否开发新方法。实验 02 的任务可用于发现问题与探索，但最终的方法效果需要在新的任务上验证。

## 6. 相关研究

- [Automated Benchmark Auditing](https://arxiv.org/abs/2605.26079)
- [BenchGuard](https://arxiv.org/abs/2604.24955)
- [AgentSuite / COBA](https://proceedings.mlr.press/v306/suh26a.html)
- [Spec-Test Coverage Gap](https://arxiv.org/abs/2611.31839)
- [VerifierBench](https://arxiv.org/abs/2610.28679)

这些工作是后续评估方法创新性的参考。本轮先确定值得解决的真实问题，不预设需要设计新的 Evidence Collector、Auditor 或多 Agent 框架。

## 实验报告与结果

本轮覆盖三项实验。[总报告](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/REPORT.md) · [历史审计失败诊断](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/DIAGNOSIS.md) · [逐级证据干预](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/INTERVENTION.md) · [紧凑与按需审计](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/EFFICIENCY.md)

研究决定和复核依据见[决策、理由与影响](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/DECISIONS.md)、[运行及复算说明](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/RUNBOOK.md)以及[预登记案例核查](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/CASE_STUDIES.md)。
