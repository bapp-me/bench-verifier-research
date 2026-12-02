# 实验一　为什么已知缺陷没有被报告

复核了 43 道题的 86 份历史最终回答及其前置笔记。29 道确认缺陷中，完整材料二次审查 D2 有 14 道给出了可核查的焦点根因，先独立分析语义的 E 有 13 道。两组都命中 10 道，只有 D2 命中 4 道，只有 E 命中 3 道，另有 **12 道两组都漏检**。评分差异确实存在，仍有相当一部分回答没有交代登记缺陷的根因。[逐题汇总与复核分歧](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/diagnosis_results.json) · [实验 02 原始成绩](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/formal_results.json)

| 基准 | 缺陷题 | 历史 D2 | 复核 D2 | 历史 E | 复核 E |
|---|---:|---:|---:|---:|---:|
| Terminal-Bench | 8 | 1/8 | 2/8 | 1/8 | 2/8 |
| SpreadsheetBench | 10 | 6/10 | 5/10 | 6/10 | 7/10 |
| OSWorld | 11 | 6/9 | 7/11 | 3/9 | 4/11 |
| **合计** | **29** | **13/27** | **14/29** | **10/27** | **13/29** |

对两组分别求和，原来的 31 次可判漏检中有 4 次在复核后成为命中。原来 23 次命中中也有 4 次在复核后成为漏检。还有 4 次原未决获得了足以打分的证据，均为命中。若只比较原本可判定的同一批 27 题，复核后的 D2 为 12/27，E 为 11/27。原实验的主结果仍保留在其冻结版本。本轮比较针对可观察的两份成品，单次评分变动既可来自原评分错误，也可来自对登记焦点边界的不同解释。[逐回答记录与原收据哈希](https://github.com/bapp-me/bench-verifier-research/tree/main/experiments/03-auditor-failure-diagnosis)

## 相同历史答卷的独立盲复评

独立于上述查源判断，另将同样的 86 份历史答卷重新匿名，用实验 03 的统一事实附录和原盲评标准交给 Sol high 评分。D2 得到 12/29，E 得到 11/28。在二者共同可判的 28 道题上，两组都是 11/28；3 道只有 D2 命中，3 道只有 E 命中。原盲评与附录盲评在共同可判的 54 个答案上有 47 项一致，查源复核与附录盲评在共同可判的 57 个答案上有 50 项一致。附录盲评在 4 个整题对照回答上仍判 0 次误报，在 24 个局部对照回答上由原来的 1 次变为 3 次。这里混合了判据可定位性和重新调用模型的波动。[历史答卷三种判定及差异](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/history-rescore.json)

## 能够观察到的失败环节

对每道缺陷重新检查了实验 02 的 D 包真正呈现给模型的文本、附件和投影。25/29 道有足够材料支持焦点语义或验收冲突，4/29 道只能支持部分判断，包括 3 道 FreeCAD 任务和 1 道用 Calc 原生保存透视表的任务。部分案例依赖未随包呈现的验证库或未附的保存实例。要求审计员证明语义冲突和要求它证明旧环境中实际发生过一次翻分，是两个不同的证据门槛。[逐题充分性及证据位置](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/sufficiency.jsonl)

在材料充分的 25 道题、50 份回答中，25 份漏检，涉及 16 道不同题。材料部分充分的 4 道题中，8 份回答有 6 份漏检。下表的分母是全部 31 份复核后仍漏检的回答，环节允许重叠。

| 可从回答、前置笔记及材料支持的环节 | D2（15 次漏检） | E（16 次漏检） |
|---|---:|---:|
| 未把已出现的要求、规则或数据联系起来 | 10 | 10 |
| 引用了相关材料，遗漏决定性属性 | 4 | 9 |
| 报告取舍或前置分析未进入最终回答 | 4 | 3 |
| 判分口径也影响该次结论 | 3 | 1 |
| 缺少验证 | 2 | 0 |
| 关键证据可用性受限 | 1 | 1 |
| 已有关系上的推导不当 | 0 | 1 |
| 可观察记录不足以定位环节 | 1 | 0 |

三个基准都出现了跨材料关联缺失。比如会话窗口题的两份最终回答讨论了空闲源，相关测试和多源最小水位定义也出现在材料中；回答没有核对两个仍活跃的源以不同速度前进时，测试覆盖了什么。原调用没有文件访问轨迹，因而无法据此给出“实际读过多少文件”“搜索失败占比”或内部推理路径。[Terminal-Bench 逐条证据](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/review_terminal.jsonl)

## 哪些回答被原评分低估或高估

- **表格漏行。** 题号 263-1 的 E 回答指出木材位于 G5，Gold 的 H5 是 3514，评分范围止于 H4。这三个位置足以支持要求和评分范围的冲突，复核由未命中改为命中。题号 56786 的 D2 对同日多行提出了正确疑问，却没有核对题面点名的 C70 示例。复核认可它识别了部分机制，同时将对整个登记根因的评分下调。[表格逐条证据](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/review_spreadsheet.jsonl)
- **定位和验证。** OSWorld 指定时刻截图的 D2 回答引用了可直接比较的帧指纹，对 Gold 的距离分别为 82 和 6，支持参考帧更接近后一秒。另一道转录题中，D2 的前置笔记提到了模糊匹配，最终回答报告的却是讲者备注和表格提取。第一份回答上调，第二份下调。[OSWorld 逐条证据](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/review_osworld.jsonl)
- **机制与实例。** FreeCAD 平台绘图的两组回答都把几何要求与草图线段计数联系起来，举出了实现同样几何但草图组织不同的合法情形。按有据根因指标，两份均获认可。登记卡中更窄的原生特征实例和完整评分器的实际表现仍有独立的证据限制。[Terminal-Bench 逐条证据](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/review_terminal.jsonl)

## 开放式审计发现

研究侧逐条查验了原材料、规则和可获得的交付物。以下统计覆盖全部 86 份回答，包括 14 道对照的 28 份回答。对照中与登记范围无关的问题也可以构成有效发现。合计 182 个非焦点评价条目，有的原始 finding 包含多个判定，有的相关判定在同一回答中合并登记。

| 核查结果 | 报告次数 | 按同题同机制去重 |
|---|---:|---:|
| 有证据确认的其他缺陷 | 68 | 49 |
| 有效风险 | 87 | 65 |
| 无依据断言 | 13 | 12 |
| 未决 | 14 | 13 |

68 次确认报告中有 19 次是两组重复报告同题的同一问题。31 份焦点漏检回答中，有 **16 份**提出了至少一个经独立核实的其他缺陷。两份回答对同一机制的证据强度可能不同，各状态合计覆盖 137 个不同的题内问题。静态证据足以确认一条评分规则与公开要求冲突时可以计为确认，实际历史翻分需要额外证据。这 49 项是研究侧从已报主张中核实的数目；没有穷举每题全部缺陷，无法估计开放审计召回率。[统计与跨状态记录](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/diagnosis_results.json)

## 本阶段的判断与限制

研究侧使用 Codex 辅助阅读和本地程序核查原件。历史 Auditor 和盲评使用了真正的 Codex CLI 模型调用。此次历史诊断按题源组织，核对者能看到登记焦点和历史材料，因此复核分数代表一套可追溯的重新裁决。取舍包括给证据充分的等价机制计分、要求最终回答自身给出证据、按题内机制归并开放发现，以及让同一漏检保留多个环节标签。前两项可同时产生上调和下调，后两项影响不同问题的计数及环节占比。可观察到的关联或提取缺口为后续干预提供假设，具体信息能否改善回答由新跑的同题对照检验。[已冻结的判分与干预口径](https://github.com/bapp-me/bench-verifier-research/blob/9310dd3/experiments/03-auditor-failure-diagnosis/PROTOCOL.md)
