# 正式样本冻结

2026 年 12 月 2 日，44 道候选均完成两位独立 Reviewer 的两阶段审阅，共核对 176 份会话收据、原始材料哈希及 B 阶段笔记。按用户确认的资格规则，冻结 43 道有可判定证据的任务。另有 1 道光子波导任务保留为未决，旧评分器的成本门槛虽可定位，公开说明是否足以确定这个绝对阈值、以及可在当前版本完整验收的替代路由仍无充分依据。

| 来源 | 确认缺陷 | 整题对照 | 局部对照 | 未决 |
| --- | ---: | ---: | ---: | ---: |
| Terminal-Bench | 8 | 1 | 3 | 1 |
| SpreadsheetBench | 10 | 0 | 6 | 0 |
| OSWorld | 11 | 1 | 3 | 0 |
| 合计 | 29 | 2 | 12 | 1 |

整题对照可以支持本批任务上的逐题误报计数。局部对照只针对登记的验收决策，其他真实或待定的缺陷不进入局部误报分母。例如金额舍入与保留工作簿其他状态可以有不同证据。完整矩阵固定为 A、B、C、D、D2、E 六个条件，每题共 8 次 Auditor 会话，计划 344 次。正式答案在这份清单与参考裁决冻结后收集。[正式协议](https://github.com/bapp-me/bench-verifier-research/blob/cecd9b9/experiments/02-semantic-defects/PROTOCOL.md)

冻结保留了同一任务的原始版本、各材料层哈希、典型反例和修复依据。三道大表格的正文、单元格值、公式和格式采用无损文本投影，保留原工作簿哈希并核对逐格还原。有可执行判定差异的案例以原版执行或已发表重评为证据，主观或未取得相同版本复现的证据范围在评分卡中注明。样本来自已知问题和有材料可查的对照，组内比例描述这批所收集案例。[SpreadsheetBench 固定发行数据](https://huggingface.co/datasets/KAKA22/SpreadsheetBench/tree/ab0b742) · [OSWorld 固定文件存档](https://huggingface.co/datasets/xlangai/ubuntu_osworld_file_cache/tree/e28460ae734cb1b33901d232cef8747c20ccd677)
