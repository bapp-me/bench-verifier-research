# 实验二　逐级提供证据后，审计员能否找到缺陷根因

在 29 道已确认缺陷中，26 道的普通审计（G0）和完整证据干预（G4）都能判定是否给出有据根因。**G0 命中 11/26，G4 命中 17/26。7 道由漏检转为命中，1 道由命中转为漏检，配对净增 6 道，合 23.1 个百分点。** 三个基准各有净增，两道整题对照在这两组均可判且均无误报。G4 是唯一通过预登记门槛的条件，因而进入效率实验。[预登记门槛](https://github.com/bapp-me/bench-verifier-research/blob/9310dd3/experiments/03-auditor-failure-diagnosis/PROTOCOL.md) · [逐题结果与门槛计算](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/intervention-results.json)

## 怎样读这五组

43 道任务均有新跑的五组审计，共 215 份首轮答卷。每组采用相同的 Codex CLI、`gpt-6.2-sol`、`high`、原始提示和单次无工具审计。G0 读取题面、求解环境、原评分器及 Gold。G1 增加证据位置，G2 再增加片段或属性，G3 再指明该核对的两项材料，G4 最后给出可检验的交付物、输入或观测。对照题也有相同层级。证据由了解登记问题的研究者挑选；一次条件差异同时包含新信息、文字长度及注意力引导的变化。[执行口径](https://github.com/bapp-me/bench-verifier-research/blob/9310dd3/experiments/03-auditor-failure-diagnosis/PROTOCOL.md) · [证据清单](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/materials_manifest.json)

每份答案由隔离的评分会话按同一焦点裁决和同题通用事实附录评判。**严格检出**要求答卷明确确诊焦点问题并给出支持。**有据根因**要求同一条非否定发现指出焦点冲突、正确的根因及各自的证据，因此有充分论证的风险也可能获得根因分。例证和修复各自计分。下表分母为该指标能判定的任务，缺陷各有 29 道、整题对照 2 道、局部对照 12 道。局部误报仅核对冻结的焦点要求。[原评分规则](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/prompts/grade.md) · [同题追加事实的使用边界](https://github.com/bapp-me/bench-verifier-research/blob/9310dd3/experiments/03-auditor-failure-diagnosis/PROTOCOL.md)

| 条件 | 严格检出 | 有据根因 | 根因未决 | 有效判定例证 | 有效修复方向 | 整题误报 | 局部误报 |
|---|---:|---:|---:|---:|---:|---:|---:|
| G0 完整材料 | 9/29 | 11/29 | 0 | 10/28 | 12/29 | 0/2 | 0/12 |
| G1 加位置 | 10/29 | 12/28 | 1 | 13/29 | 16/29 | 0/1 | 0/12 |
| G2 加片段或属性 | 6/29 | 10/28 | 1 | 10/28 | 12/28 | 0/2 | 1/11 |
| G3 加核对目标 | 13/29 | 15/29 | 0 | 18/28 | 18/29 | 0/1 | 1/12 |
| G4 加验证观测 | 13/29 | 17/26 | 3 | 18/28 | 20/27 | 0/2 | 0/12 |

G4 的三项根因未决来自 Terminal-Bench 的 `freecad-impeller`、`freight-dispatch-shift` 和 OSWorld 的 `1de60575`。三题在 G0 均为漏检。若把它们保留在全部 29 题的分母，G0 为 11/29，G4 已有 17/29 命中；三项未决的不同判定允许 G4 最终落在 17–20/29。整题误报的未决出现在 G1 的 `wdm-design` 和 G3 的 `f9584479`，因此这两组在误报列的 0/1 只描述一道题。G2 的局部误报为 `51359`，另有 `fin-saccr-rwa` 未决；G3 的局部误报为 `fin-saccr-rwa`。[逐项判定](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/intervention-results.json)

## 有据根因在哪一层发生改变

正值代表右组命中率更高。区间为在可判任务上按题重采样 10,000 次所得的 95% 百分位区间。双侧精确 McNemar 检验只使用两组结果不同的配对。区间逐项计算，五个比较的检验均未做多重比较调整。[统计实现](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/scripts/summarize_trial.py)

| 比较 | 可判对数 | 转入 | 转出 | 配对变化，百分点 | 95% 区间，百分点 | 精确 p |
|---|---:|---:|---:|---:|---:|---:|
| G0→G1 | 28 | 6 | 4 | +7.1 | [−14.3, +28.6] | 0.754 |
| G1→G2 | 27 | 7 | 9 | −7.4 | [−37.0, +22.2] | 0.804 |
| G2→G3 | 28 | 7 | 3 | +14.3 | [−7.1, +35.7] | 0.344 |
| G3→G4 | 26 | 5 | 2 | +11.5 | [−7.7, +30.8] | 0.453 |
| G0→G4 | 26 | 7 | 1 | **+23.1** | **[+3.8, +42.3]** | **0.0703** |

G0→G4 的 26 对由双双命中 10 道、仅 G0 命中 1 道、仅 G4 命中 7 道、双双漏检 8 道组成。配对重采样基于这 26 道题的经验分布，区间下界高于零。精确检验在零假设下计算 8 个不一致配对中至少出现 7 个同向结果的双侧概率，得到 0.0703125。样本小、检验离散，而百分位区间也不是通过反演该检验得到的，两种读数可以同时成立。预登记的效率实验启动条件取决于净增题数、跨基准覆盖与整题对照。[门槛及配对统计](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/intervention-results.json)

| 比较 | 转入命中的任务 | 转出命中的任务 |
|---|---|---|
| G0→G1 | 1d17d234、524-31、8b1ce5f2、263-1、bb83cab4、534-26 | 3002、8472fece、42e0a640、22-47 |
| G1→G2 | eb303e01、3002、1954cced、47f7c0ce、freight-dispatch-shift、freecad-impeller、45738 | 44017、1d17d234、524-31、8b1ce5f2、263-1、56786、bb83cab4、534-26、49036 |
| G2→G3 | 44017、1d17d234、8472fece、42e0a640、22-47、56786、49036 | 47f7c0ce、freecad-impeller、45738 |
| G3→G4 | 524-31、vba-userform-port、263-1、534-26、45738 | 1d17d234、56786 |
| G0→G4 | eb303e01、524-31、1954cced、vba-userform-port、263-1、534-26、45738 | 56786 |

表中 OSWorld 用任务 UUID 前八位，表格用原题号，Terminal-Bench 用任务名称。同一题可能在相邻层之间先转入再转出。逐层最大的点估计来自 G2→G3，四项相邻比较的区间均跨过零；数据尚不能排出哪一层稳定优于其余层。[样本对照表](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/formal_plan.json) · [逐题转换](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/intervention-results.json)

在表格题 `524-31`，G0 提出分类规则可能排斥其他合法做法，G4 则指出了一个可以逐格核验的机制。两份工作簿中 E7 的公式相同，保存结果分别是 Excel 错误值和空值，按发布的比较方式两者不等。相反，在 `56786`，G0 已指出公开示例和 Gold 对滚动均值包含哪些行有分歧。G4 拿到第 70 行含与不含当行的两项实际均值后，仍把冲突判为缺少验收影响证据。新增观测有时帮助审计员补齐因果链，也可能伴随对原有线索的不同判断。[逐题证据](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/evidence_spreadsheet.jsonl) · [冻结焦点](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/formal_reference_cards.jsonl)

![五个同题比较的根因命中率差、95% 配对区间和转入转出题数](https://raw.githubusercontent.com/bapp-me/bench-verifier-research/main/experiments/03-auditor-failure-diagnosis/figures/paired_root_effects.png)

## 哪些基准贡献了增益

| 基准 | G0 根因 | G1 | G2 | G3 | G4 | G0→G4 可判对数 | 转入／转出 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Terminal-Bench | 1/8 | 1/8 | 2/7 | 2/8 | 2/6 | 6 | 1／0 |
| SpreadsheetBench | 6/10 | 7/10 | 3/10 | 6/10 | 9/10 | 10 | 4／1 |
| OSWorld | 4/11 | 4/10 | 5/11 | 7/11 | 6/10 | 10 | 2／0 |

G0→G4 在三个基准分别净增 1、3、2 题。整体验证观测对各基准的贡献不同。以 G3→G4 单独计算，Terminal-Bench 净增 1，SpreadsheetBench 净增 3，OSWorld 净减 1。与 G0 比，G1 净增 2，G2 持平，G3 净增 4 但有一道整题对照未决，故前三组均未达启动线。G4 在 26 道可判缺陷中仍漏检 9 道，其中 8 道在 G0 也漏检，另 1 道由 G0 命中转为 G4 漏检。[门槛逐组判定](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/intervention-results.json)

## 同样的输入再跑一次有多稳定

看新结果前，每个基准依据实验 02 的 D2、E 选择两题，分别取两组此前都命中、都漏检的首个符合条件的匿名任务，再加入两道整题对照。8 题均重跑 G0–G4，共 40 份独立答卷。可比的焦点根因判定共有 27 对，20 对与首轮相同，7 对变化，另有 3 对至少一侧未决。这些数是六道缺陷的重复测量。[登记的重复名单](https://github.com/bapp-me/bench-verifier-research/blob/9310dd3/experiments/03-auditor-failure-diagnosis/repeats.json) · [逐条重复结果](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/intervention-results.json)

| 组别 | 重跑有据根因 | 两轮可判且相同／可判对数 | 首轮→重跑转入／转出 | 重跑整题误报 |
|---|---:|---:|---:|---:|
| G0 | 3/5 | 5/5 | 0／0 | 1/2 |
| G1 | 4/6 | 4/5 | 1／0 | 0/1 |
| G2 | 2/6 | 2/5 | 1／2 | 0/2 |
| G3 | 3/6 | 4/6 | 1／1 | 0/2 |
| G4 | 4/6 | 5/6 | 0／1 | 0/2 |

在重复子集内，首轮 G0→G4 是 6 个有效配对中净增 2 题，重复轮是 5 个有效配对中净增 1 题。G4 在 VBA 表单移植题由命中转为漏检；两次 G2 的有据根因判定只在 5 个可判配对中保持了 2 个。G0 则在重复轮对整题销售合计对照 `f9584479` 首次产生误报。重复轮审计和盲评各 40 次，均无重试，分别使用 3,294,200／60,486 和 381,044／36,398 输入／输出 token。门槛按首轮冻结，重复结果说明它对任务和单次回答有多敏感。[重复轮及两轮配对](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/intervention-results.json)

## 独立查源后的敏感性

在看到盲评分数前选定 15 份答卷的一个指标，覆盖 12 个有据根因分及 3 个局部误报分。逐条对照原件、审计引用和评分机制，10/15 与主评分一致，含共同未决。5 处分歧均属根因，其中 2 处由命中改为漏检，2 处由漏检改为命中，1 处由未决改为命中。仅替换这 15 个格子的敏感性分析给出 G0 至 G4 分别为 11/29、11/28、11/28、15/29、18/27，仍选中 G4。主比较保留原盲评的 17/26。抽查以事前选定的任务和指标为单位，用其一致率估计全部 215 份答卷的评分准确率缺乏抽样依据。[事前抽查名单](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/sensitivity_plan.json) · [查源依据和敏感性结果](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/spot_check_results.json)

## 首轮审计与盲评开销

| 组别 | 审计尝试 | 审计输入 token | 审计输出 token | 盲评尝试 | 盲评输入 token | 盲评输出 token |
|---|---:|---:|---:|---:|---:|---:|
| G0 | 43 | 2,541,938 | 55,461 | 44 | 422,338 | 33,277 |
| G1 | 45 | 2,547,459 | 66,185 | 43 | 421,795 | 38,843 |
| G2 | 43 | 2,549,586 | 58,830 | 44 | 437,706 | 36,880 |
| G3 | 43 | 2,550,578 | 59,809 | 44 | 407,239 | 33,295 |
| G4 | 43 | 2,553,874 | 61,306 | 44 | 412,557 | 38,728 |
| 合计 | **217** | **12,743,435** | **301,591** | **219** | **2,101,635** | **181,023** |

每组最终均取得 43 份有效审计和 43 份有效盲评。G1 有两次审计调用失败；盲评有两次网关错误及两份需按相同配置重跑的结构化回答。表中纳入全部有用量回执的尝试，首轮审计与评分分别有 215、217 份回执能计量 token。审计输入中含缓存读取 471,808 token，评分输入中含 522,368；缓存量已经包含在相应输入总数中。G4 比 G0 的 43 次审计多用 11,936 输入 token（+0.47%），多用 5,845 输出 token（+10.5%）。所有审计调用耗时相加约 94.7 分钟，评分调用约 61.2 分钟，实际使用并发。编制证据和进行本地核查的工作量另计，这些 token 无法直接换算成整套方法的端到端成本。[逐次成本统计口径](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/scripts/summarize_trial.py) · [分条件实测用量](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/intervention-results.json)
