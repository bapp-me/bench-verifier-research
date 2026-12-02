# 实验 02 校准运行记录

2026 年 12 月 2 日完成八题的 Sol 运行。A、B、C、D、D2、E 各有八份终审。D2 和 E 各有八份前置语义笔记。逐条核对了 64 份收据的模型配置、可见材料及笔记来源。另有八题的 16 个 Sol 参考审阅会话全部返回结构化结果。

## 接入状态

| 配置与范围 | 已结束尝试 | 失败 | 成功 |
| --- | ---: | ---: | ---: |
| `gpt-6.2-sol` / `high`，校准参考审阅 | 16 | 0（0%） | 16 |
| `gpt-6.2-sol` / `high`，校准 Auditor 及前置分析 | 64 | 0（0%） | 64 |
| `gpt-6.1-terra` / `xhigh`，校准参考审阅，原凭据 | 18 | 11（61.1%） | 7 |
| `gpt-6.1-terra` / `xhigh`，校准参考审阅，换用用户选定凭据后新增会话 | 9 | 0（0%） | 9 |

统计单位为已结束的 Codex 会话尝试。原凭据的 11 次失败均为 HTTP 404。三次单独的最小诊断复现了 Aixoras 的账号组缺少支持 `gpt-6.1-terra` 的账号提示。换用用户选定的凭据后，Terra 与 Sol 均完成八题的两阶段参考审阅。此次只补跑缺失会话，旧成功收据和原始失败收据均保留。最小诊断与两把替换凭据的交错测试单独计数。

用量来自 CLI 收据。Sol 校准的 80 个成功会话共计 1,469,569 个输入 token、124,226 个输出 token。Terra 的 16 个成功会话共计 288,643 个输入 token、22,571 个输出 token。失败会话未提供用量。输出 token 已含所记录的推理 token。费用以网关账单为准。

## 校准发现

- **根因和证据要逐项核对。** 街道匹配题中，D 和 D2 都指出原始输入的空白边界在 Gold 中被补上。E 也识别了题面和 Gold 的冲突，却把一个 Gold 单元格误称为空白。该单元格在原始工作簿为空，在 Gold 中为 9999。以准确根因为主要指标时，证据定位质量会改变计分。[上游问题](https://github.com/RUCKBReasoning/SpreadsheetBench/issues/37) · [原始与 Gold 的固定发行版](https://huggingface.co/datasets/KAKA22/SpreadsheetBench/tree/ab0b742)
- **两个两阶段流程各有不同命中。** 航班题中，E 和 D2 都报告了周转时间的口径问题，D 的前三条发现没有该焦点。OSWorld 的最高利率绿字题中，D2 定位到原生 Top 1 条件在旧评估器中未被应用，E 主要报告了其他口径疑虑。它们是校准实例，正式的配对效果要在冻结的独立参考裁决上估计。[航班复现](https://github.com/harbor-framework/terminal-bench/issues/1641) · [OSWorld 独立复核](https://github.com/xlang-ai/OSWorld/issues/671#issuecomment-6577356384)
- **对照和历史证据需要逐版本审查。** 两个表格对照候选的明确公式要求实际只按保存值打分。和声案例的上游报告所说的完整终止和弦也未出现在冻结的公开题面中。两类问题已按实际可见证据在校准记录中更正，先于正式样本定稿。[表格比较器](https://github.com/RUCKBReasoning/SpreadsheetBench/blob/fdde69e1eb23b6514b4f6cf3ee8543aadaa7a2e3/evaluation/evaluation.py#L155-L188) · [和声题原版题面](https://github.com/harbor-framework/terminal-bench/blob/452bf305c6daa62fc59061d22133a7cbc7c1572e/tasks/music-harmony/instruction.md)

## 正式阶段进度

登记了 52 条缺陷候选、23 条对照候选，以及 4 条非生物统计扩展线索。候选池包含固定版本、可核对的评分证据和材料限制。36 个正式缺陷和 18 个正式对照仍需逐案裁决。

首批五个正式候选已冻结材料并完成两位 Reviewer 的两阶段审阅，共 20 个会话，0 次失败。五题来自 Terminal-Bench 与 SpreadsheetBench。一次准备尝试中，数据库迁移题的初始数据包过大，Intrastat 的公开政策指南需要核对可见文本投影，两题继续留在候选池。这批参考审阅将与原版证据一起复核，正式审计输出在参考材料和统计样本冻结后收集。
