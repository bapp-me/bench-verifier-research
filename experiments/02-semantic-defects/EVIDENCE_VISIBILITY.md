# 实验一证据可见范围

`evidence_visibility.csv` 逐题记录 2026 年 12 月 2 日冻结的 29 个缺陷。核对了正式计划、参考裁决和纳入决策的一致性，以及 579 条材料收据的路径、长度和 SHA-256。表中位置来自固定版本的 Instruction、Environment、旧 Verifier 和独立 Gold 分层。记录的是登记判定的证据能支持什么。另有正式审计负责测量不同信息组的实际表现。 [正式协议](https://github.com/bapp-me/bench-verifier-research/blob/cecd9b9/experiments/02-semantic-defects/PROTOCOL.md)

| 字段 | 取值与病例数 |
| --- | --- |
| `ie_support` | 公开材料直接支持主要疑点 `focal_signal` 4，公开材料支持同题其他疑点 `adjacent_signal` 2，公开材料给出要求或判定前提 `requirement_only` 23 |
| `c_mechanism` | 旧 Verifier 已暴露主要评分机制 `direct` 19，源码暴露比较方式但还需要实际比较对象 `operand_dependent` 10 |
| `d_gold_role` | 独立 Gold 对具体参考差异有决定性证据 `decisive` 12，用作执行反例的固定对象 `witness_fixture` 6，用于佐证静态差异 `corroborative` 3，主要结论无需独立 Gold `not_needed` 8 |
| `execution_evidence` | 历史交付物的实际评分 `historical_outcome` 9，已发表的针对性执行 `published_witness` 13，本地针对性执行 `local_witness` 2，无对应主要判定执行记录 `no_focal_execution` 5 |

四个公开主要疑点来自 `22-47`、`263-1` 的结果范围、`44017` 的基准列和 `534-26` 的时钟锚点。`49036` 的公开精度冲突和 `524-31` 的未匹配项口径分别属于附带疑点。存在公开疑点时，实际通过或拒绝仍需评分材料或可核查的判定记录。

各字段记录不同证据角色。`8472fece` 的窄蓝色阈值和 `2fe4b718` 的首帧比较机制都可直接从 C 定位，查看独立 Gold 才能核对具体参考色和 GIF 的时长、起点。C 所含的评测器内部资产仍计入 C，例如 FreeCAD 的内置参考模型。`1de60575` 的旧代码、独立 Gold 和公开 Calc 保存试验分别说明比较方式、参考件空标题和实际兼容性问题。

逐题 `limit` 列标明未决条件，例如作者意图、精确版本依赖、工作簿重算、桌面 VM 和修订捆绑带来的归因限制。`direct` 表示可以从代码与公开材料定位冲突，具体分值和历史影响归入执行证据列。该表为冻结后的描述性复核，未穷举每题所有可能的最小充分材料组合。局部回放的结果仅覆盖被运行的规则。

| 冻结文件 | SHA-256 |
| --- | --- |
| `formal_plan.json` | `e242e69ceb62fda108039cc0124e35021d0edc1c0db65fe3fe3f6a131ac4a912` |
| `formal_intake.json` | `fdfbe9aa24fa428ca11c45ed506bf79829da5824eae8257411f0531c0903cf8c` |
| `formal_reference_cards.jsonl` | `40de3abbb84f88e29be714608a961ee36432d8e023bc334da6b263f519958978` |
