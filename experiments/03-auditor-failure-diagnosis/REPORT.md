# Benchmark 审计员为什么漏检，什么证据能帮上忙

**同一批任务上，审计员能从可验证的证据获益，评分员也需要能定位审计员的引文。** 在共同可判的 26 题中，完整证据干预让 7 题由漏检转为命中，1 题反向变化。紧凑材料相对完整材料＋证据仍有差距，但是加入逐行引文登记后，固定 21 道共同可判题上的差距从 11 题缩到 5 题。允许按需读回原件能恢复大部分表现，代价是 43/43 道题均发起文件请求，输入 token 只节约 9.5%。[实验方案](https://github.com/bapp-me/bench-verifier-research/blob/fd3825d1a8c66d474fd96a14e1d9ce7fea56a244/experiments/03-auditor-failure-diagnosis/README.md) · [逐级干预](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/INTERVENTION.md) · [效率实验及测量敏感性](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/EFFICIENCY.md)

43 道题来自 Terminal-Bench、SpreadsheetBench 和 OSWorld，包含 29 道确认缺陷、2 道整题对照和 12 道局部对照。“有据根因”要求最终回答识别登记的语义或验收冲突，指出因果机制，并用实际引用支持这两项判断。全文按题配对，可判分母单列，未决保留。新审计和模型评分均通过 Codex CLI 调用 `gpt-6.2-sol` 的 `high` 配置。原参考真值沿用实验 02 已封存的 Terra 和 Sol 双审阅结果。[预注册](https://github.com/bapp-me/bench-verifier-research/blob/9310dd3/experiments/03-auditor-failure-diagnosis/PROTOCOL.md) · [原始裁决卡](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/formal_reference_cards.jsonl)

## RQ1　有多少漏检来自审计，有多少来自评价

查源复核覆盖历史 D2、E 的 86 份最终回答及对应前置笔记。D2 在两次都看全材料的条件下命中 14/29，E 在先独立分析任务语义的条件下命中 13/29。原先可判的 31 次漏检有 4 次上调，原先 23 次命中也有 4 次下调，另有 4 次原未决被确认为命中。原判的双向误差值得重视，但重新查源后仍有 12 道题两组都漏检。[历史失败诊断与逐例依据](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/DIAGNOSIS.md)

25/29 道缺陷的决定性语义证据可以从当时实际呈现的材料中取得。在这 25 道题的两组共 50 份回答中，仍有 25 份漏检。全部 31 份复核后漏检的回答中，20 份有证据表明没有把要求、规则或数据关联起来，13 份遗漏了决定性属性，两个计数可重叠。原审计没有文件访问轨迹，因而无法量出模型实际读到哪一行。另有 16/31 份漏检报告发现了其他可确认的缺陷。全部 86 份历史答卷合计确认 49 个不同的非焦点问题。[材料充分性](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/sufficiency.jsonl) · [开放发现与去重口径](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/diagnosis_results.json)

用本轮事实附录对相同的 86 份答卷独立再盲评，D2、E 在共同可判的 28 道题中各命中 11 道。研究侧查源复核与这次新盲评在共同可判的 57 份缺陷回答中有 50 项一致。具体题的归因对评分过程敏感，三种判法下都留有大量未命中。[原分、查源复核与独立盲复评](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/history-rescore.json)

## RQ2　哪一级额外信息改善了根因命中

每道题分别进行五次独立单轮审计。G0 读完整材料，G1 增加位置，G2 增加片段和属性，G3 指明要互相核对的要求与规则，G4 再提供可独立检验的输入、交付物或观测。对照题收到同样形式的材料。干预信息的累计长度中位数分别为 21、55、80、122 个英文空格分词。[逐题干预及事实附录](https://github.com/bapp-me/bench-verifier-research/tree/48eebf7/experiments/03-auditor-failure-diagnosis)

| 同题条件 | G0 | G1 | G2 | G3 | G4 |
|---|---:|---:|---:|---:|---:|
| 有据根因／可判缺陷 | 11/29 | 12/28 | 10/28 | 15/29 | 17/26 |
| 严格检出／可判缺陷 | 9/29 | 10/29 | 6/29 | 13/29 | 13/29 |

在 G0、G4 **共同可判的 26 题**中，两组分别命中 11 道和 17 道，净差 **+23.1 个百分点**。配对 bootstrap 95% 区间为 +3.8 至 +42.3 个百分点，双侧精确 McNemar 检验 `p=0.0703`，依据的是 8 个不一致配对。相邻层中，G2→G3 净增 4/28，G3→G4 净增 3/26，两项区间均包含零。数据支持继续检验“核对对象加可验证事实”的组合，现有样本难以排出各层的稳定贡献顺序。[配对统计、退化题号与重复轮](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/INTERVENTION.md)

![五个预登记比较的配对效应](https://raw.githubusercontent.com/bapp-me/bench-verifier-research/main/experiments/03-auditor-failure-diagnosis/figures/paired_root_effects.png)

G4 是唯一通过事前启动门槛的条件。三个基准分别净增 1、3、2 道，主轮的两道整题对照均可判且无新增误报。8 题重复轮中有 6 道缺陷，G0→G4 在其中 5 道可判配对上净增 1 道。事前选定的 15 份查源抽查中，10 份与盲分一致；按其余 5 项的独立判定做敏感性分析，仍选中 G4。[启动决定](https://github.com/bapp-me/bench-verifier-research/blob/c5dfcf4/experiments/03-auditor-failure-diagnosis/gate_decision.json) · [抽查与评分分歧](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/spot_check_results.json)

## RQ3　关键证据能否支撑低成本审计

| 同题方法 | 有据根因／可判缺陷 | 43 题审计调用 | 实测输入 token | 其他确认问题，题内去重 |
|---|---:|---:|---:|---:|
| 完整材料 | 11/29 | 43 | 2,541,938 | 19 |
| 完整材料＋G4 证据 | 17/26 | 43 | 2,553,874 | 23 |
| 仅紧凑材料＋G4 证据 | 3/26 | 43 | 395,411 | 6 |
| 先读紧凑材料，再按需取原件 | 19/27 | 86 | 2,311,380 | 13 |

相对完整材料＋G4，紧凑组的输入减少 **84.5%**。在共同可判的 23 题中，12 道由命中退化为漏检，没有新命中。按需组在共同可判的 24 题中，两边都命中 17 道，4 道转入、4 道转出；净差的 95% 区间为 −20.8 至 +25.0 个百分点。按需组每题都请求原件，合计取回 247 个文件，37/43 份最终回答直接点名了至少一个取回的文件。与完整材料＋G4 相比，输入少 9.5%，累计审计调用时间多 15.2%，开放确认的问题也较少。完整方法和按需方法是否非劣，仍需预先设定可接受的损失界并增加样本。[四组逐题结果与实际用量](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/EFFICIENCY.md)

### 引文能否被定位，改变了多少分数

紧凑组有 20/28 道根因方向正确，正式盲评给出 3/26 道有据命中。三道预登记案例中，紧凑回答都指出了冲突，其中两份的判词明确提到匿名引文难以定位。对此另做了**事后、全样本**检查。给每题的四组评分员同一份逐行来源表，重新盲评相同的 172 份答卷，四种方法的有据根因分别为 **8/27、20/28、12/25、20/29**。紧凑组相对完整材料＋证据仍落后，差距缩小；紧凑组相对普通完整材料的排序则发生反转。按需与完整材料＋证据的配对差从 0/24 变为少 1/28。登记前后的模型调用各自可能波动，额外证据的出现不能解释全部分差。[逐行登记的逐答结果、别名分层与共同分母](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/locator-sensitivity.json)

## 对研究方向的判断

优先检验**能为具体要求找出可核查原件、精确定位和必要验证结果的证据获取方法**。预选的表格案例很说明问题，两份原工作簿 E7 的公式完全相同，而缓存的错误值和空值不同。能把这项差别连到评分器实际读取的保存值，才足以解释为什么两份交付会被区别对待。视频案例同时暴露了评分风险：感知签名能定位帧，实际图像比较使用另一种度量，两者需要分别举证。[三道预登记案例的两轮逐项核查](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/CASE_STUDIES.md)

已有 ABA 和 BenchGuard 研究过执行记录能给审计增加什么，COBA 已用组件检查组织审计，STCG 和 VerifierBench 也用实际交付或测试验证评分行为。本研究给出了同题逐层增加证据的观察量，并未建立一种新审计方法。下一步有判别力的比较，是在未参与证据选择的新题上，计算自动定位、核查和最终审计的端到端成本，并同时衡量焦点命中和其他有效发现。整题误报目前只有两道对照，仍需扩大。[五项一手研究的逐项比较](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/RELATED_WORK.md) · [全部自主决定、理由和可能影响](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/DECISIONS.md)

## 我作出的决定、理由和影响

| 决定 | 为什么这样做 | 读数受什么影响 |
|---|---|---|
| 纳入全部 43 道冻结题，把整题与局部对照分开。历史研究侧查源和重新盲评分别保留 | 避免只挑已知失败例，同时检验原评分口径 | 样本偏向已知案例；静态确认的机制也可能缺乏历史翻分记录，单次盲评分与查源判断均可能出错 |
| 新跑同配置 G0，五层都使用一次静态审计。每题补充的证据由已知裁决辅助选取，对照同样提供 | 保证组间的模型、提示、权限和审计次数可以比较 | 同一层同时改变了信息、长度和注意力导向。没有同长度无关证据组，无法分别估计三者贡献 |
| 给所有盲评员同一事实附录，按最终回答自身引用评分；对匿名引文不易定位的问题另做全样本事后敏感性分析 | 避免遗漏旧裁决卡没有记下的真值，也检验严格引用口径是否压低紧凑组成绩 | 同模型独立会话仍有共同偏好与运行波动。两种复评都不能替代专家判断或改写冻结主分 |
| 在新审计前冻结继续实验三的阈值，取跨两个基准、净增至少 3 题且两道整题对照均可判、无新增误报的最佳层 | 用可复算的门槛决定是否继续投入，避免看完结果选规则 | 此批题上择优有选择偏差。有限整题对照也可能因一次未决影响是否进入后续实验 |
| 在 8 道题上重复全部五组，另按规则固定 15 份抽查和 3 个案例。开放发现按题内机制去重，必要时按真实索引重做结构不完整的复核 | 衡量同材复跑波动、审计答案的实际价值，并让每个原始发现都有明确归属 | 小样本适合诊断具体分歧。去重粒度、引用门槛和开放核查会话的波动会影响其他发现计数 |
| 实验三复用两组完整材料基线。按需组先请求文件、再审计，计入两次调用。分别披露审计和研究侧评分成本 | 避免重复计费，让按需取原件的代价和所得一并可见 | 每题均用到请求轮，模型输入节省不能直接换算成钱或时间；挑选、提取及核验证据的完整端到端费用未计量 |

每项取舍的适用范围、执行中遇到的故障及恢复方式均有记录。[完整决策账本](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/DECISIONS.md) · [可复算的运行说明](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/RUNBOOK.md)

## 执行总量

| 工作 | 正式模型调用尝试，含恢复 |
|---|---:|
| 实验二的首轮、重复轮、焦点及开放核查 | 590 |
| 实验三新增的按需请求、审计、焦点及开放核查 | 294 |
| 历史 86 份答案的独立盲复评 | 89 |
| 172 份答案的引文定位敏感性盲评 | 176 |
| **合计** | **1,149** |

其中 1,077 个调用结果进入研究的相应环节，1,145 次尝试返回了 token 用量，合计 **36,252,491 个输入 token、1,222,945 个输出 token**。另有一次使用独立材料的连通性检查，不计入表内。失败或结构不完整的原始收据完整保留，账本公开时间、用途、是否采用、材料与答案哈希及用量。总费用还取决于供应商定价、缓存与未返回用量的尝试，研究侧编制证据的端到端成本也未计量。[逐次调用账本](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/receipts.jsonl)
