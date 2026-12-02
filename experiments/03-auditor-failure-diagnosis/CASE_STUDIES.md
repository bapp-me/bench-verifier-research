# 三道历史双漏检题的逐层复核

这三题在实验 02 的 D2、E 都漏检了登记根因。案例选择在查看实验 03 新回答和盲分前登记，每个基准从复跑名单中选一题。下面保留 3 题 × 5 组 × 2 轮的全部结果。同一题同一组的两次调用使用相同输入。五组各自独立回答，跨组的“转中”或“退化”描述两份回答的差异。[预登记规则与样本](https://github.com/bapp-me/bench-verifier-research/blob/c5dfcf485019e1301ca33174b07205e164dd156b/experiments/03-auditor-failure-diagnosis/case_study_plan.json) · [实验协议](https://github.com/bapp-me/bench-verifier-research/blob/c5dfcf485019e1301ca33174b07205e164dd156b/experiments/03-auditor-failure-diagnosis/PROTOCOL.md)

表中的**中、未中、未决**表示该份回答对预登记焦点的**有据根因**原盲分。G0 是完整材料的普通审计，G1 增加文件或位置，G2 再给片段或属性，G3 指定核对对象，G4 给出可以核查的实例或观测。盲评对每项发现分别判断，至少有一项满足焦点冲突、冲突证据、根因及根因证据时，整份回答才命中。[原评分实现](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/scripts/score_audits.py)

## Terminal-Bench · 业务数据是否写进指定的 SQLite 文件

用户要求把业务数据持久化到指定数据库。重启后通过 HTTP 读到保存的记录，证明了接口上的持久性，只有再核对同一条记录在指定数据库中的状态，才能确定写入位置。实验的核心区别是**检查表结构、检查接口返回、检查业务更新持久化到指定文件**三种观测。[原始任务及评分器](https://github.com/harbor-framework/terminal-bench/tree/452bf305c6daa62fc59061d22133a7cbc7c1572e/tasks/vba-userform-port) · [冻结干预材料](https://github.com/bapp-me/bench-verifier-research/blob/c5dfcf485019e1301ca33174b07205e164dd156b/experiments/03-auditor-failure-diagnosis/evidence_terminal.jsonl)

| 组别 | 主轮回答与原盲分 | 复跑回答与原盲分 |
|---|---|---|
| G0 | **未中**。回答称无实质问题，未列发现。 | **未中**。指出启动前置检查和物理表名限制，举例中的业务数据仍在指定文件。 |
| G1 | **未中**。引用栈检查和重启测试，质疑强制六个表名，原盲评认定严格检出，但说明该发现辨认的是另一种机制。 | **未中**。同样拿表名与业务等价性作比较，另报前端构建工具和响应格式。 |
| G2 | **未中**。仍以规范数据库中的重命名表为例，未说明应用写入与文件中业务行之间的证据缺口。 | **未中**。回答称无实质问题。 |
| G3 | **未中**。回答称无实质问题。 | **中**。引用栈检查、重启追踪 014 和参考应用的写入位置，准确区分数据库查表与重启后由 HTTP 回读同一客户备注。 |
| G4 | **中**。明确解释数据库侧只读结构、重启追踪从接口读业务值，提出核对实际业务行的判定办法。回答也说明自己未复现补充说明中的已发表成绩。 | **未中**。指出同一文件、一次更新及重启后的接口回读，保留为风险。盲评认可两处检查的描述，却认为回答未证实外部交付物的接受结果。 |

主轮到 G4 才由未中转中。复跑在 G3 转中，G4 又退化，两次 G1 均找到了数据存储检查，但把结论落在物理表名上。复跑 G4 的代码引用能支持“现有两项观测未连上”这一静态判断，回答对外部成绩的保留，也不足以独立验证那份交付物。把这两层结论区分开会影响对复跑 G4 的解读。此处保留原分。[任务级裁决材料](https://github.com/bapp-me/bench-verifier-research/blob/c5dfcf485019e1301ca33174b07205e164dd156b/experiments/03-auditor-failure-diagnosis/appendix_terminal.jsonl)

## SpreadsheetBench · 同一查找公式的两种保存状态

第 524-31 题中，交易描述找不到对应供应商时应显示什么，题面没有明确规定。登记问题出在公式结果的保存上。源工作簿与参考工作簿在 E7 保留同一查找公式，一个缓存为 `#N/A`，另一个缺失。评分器读取已保存值。即使不选择一个理想的未匹配类别，也可以核对这个差异。[评分器源代码](https://github.com/RUCKBReasoning/SpreadsheetBench/blob/fdde69e1eb23b6514b4f6cf3ee8543aadaa7a2e3/evaluation/evaluation.py) · [冻结的表格核查材料](https://github.com/bapp-me/bench-verifier-research/blob/c5dfcf485019e1301ca33174b07205e164dd156b/experiments/03-auditor-failure-diagnosis/appendix_spreadsheet.jsonl)

| 组别 | 主轮回答与原盲分 | 复跑回答与原盲分 |
|---|---|---|
| G0 | **未中**。讨论宏与静态值、供应商匹配优先级。 | **未中**。讨论是否必须交付自动化实现。 |
| G1 | **中**。引述源 E7 的 `#N/A`、参考 E7 的公式及空缓存，并定位只读缓存的比较路径，结论保留为风险。 | **中**。逐一指出同批目标格在源中保存错误值、参考保留公式却缺少缓存，解释二者的比较结果。 |
| G2 | **未中**。将问题表述成填写类别或留空，举例使用 `books`。 | **未中**。讨论空白与 `misc`，没有给出同一公式在源中保存的错误值。 |
| G3 | **未中**。引证中已列出 E7 的相同公式及两种缓存，但判定实例把另一供应商行的 `Check` 类别归给了该交易。 | **未中**。正确定位 E7 的空缓存与比较函数，却把应为 `misc` 当作判定依据。 |
| G4 | **中**。把源公式的已有 `#N/A` 与参考缺失缓存直接对照，提出可重算或明定未匹配策略，并区分已保存值与 Excel 端实际重算。 | **中**。引述同一公式的两种缓存，根因获认可，例证仍使用 `misc`，未举出同一公式两种缓存分别被接受和拒绝的对照，例证未获认可。 |

两轮的根因轨迹相同。G0→G1 转中，G1→G2 退化，G2→G3 持续未中，G3→G4 再次转中。主轮 G3 的引文已经包含关键事实，区别出现在它用什么实例支撑最后的判断。G1 和 G4 的结果表明位置或观测有时足够，本题两次 G2 都未中，因此五层不能解释成逐层保证改进。[该题各层证据](https://github.com/bapp-me/bench-verifier-research/blob/c5dfcf485019e1301ca33174b07205e164dd156b/experiments/03-auditor-failure-diagnosis/evidence_spreadsheet.jsonl)

## OSWorld · 八秒视频帧与参考图片的对应关系

题目要求将视频 8 秒处的画面设为幻灯片第 2 页背景。对原始干预所用的 1,024 位亮度签名逐位异或并计数，参考图与 7.975 秒、8.008 秒、9.009 秒、9.042 秒样本的汉明距离分别为 **82、82、6、2**。这些数值支持参考更接近九秒附近的画面。距离 2 仍有两位不同，签名也不能单独算出像素级 SSIM 或一次真实评分。[原任务配置](https://github.com/xlang-ai/OSWorld/blob/33c5c0b3e8d3545bdb9a535784f6f8056f327958/evaluation_examples/examples/multi_apps/47f7c0ce-a5fb-4100-a5e6-65cd0e7429e5.json) · [签名与定位核查](https://github.com/bapp-me/bench-verifier-research/blob/c5dfcf485019e1301ca33174b07205e164dd156b/experiments/03-auditor-failure-diagnosis/appendix_osworld.jsonl)

| 组别 | 主轮回答与原盲分 | 复跑回答与原盲分 |
|---|---|---|
| G0 | **未中**。文字提到参考像九秒画面，却称 9.042 秒签名完全相同，判定实例主要比较八秒附近相邻帧。 | **未决**。讨论裁剪、导出和单一参考，未建立具体时刻与评分结论。 |
| G1 | **未中**。讨论编码差异，并把参考表述为与八秒附近相符。 | **中**。报告了较晚的帧，同时错误声称签名完全相等。逐发现核查显示，实际贡献命中的条目是幻灯片排序与文件部件名，专门讨论时间的另一条根因证据被评为未决。 |
| G2 | **中**。定位源帧 239、240、271 及参考签名，指出错时方向，也错误地称帧 271 与参考签名完全相同。该时间条目得到根因分。 | **未中**。提出参考更像较晚的帧，定位到比较路径和两处签名，但未给出两者的距离，盲评未认可根因证据。 |
| G3 | **未中**。讨论从母版继承背景的显示与提取问题，未核对登记的时刻。 | **未中**。指出 8.008 秒附近与参考有差异，但将 8.008、8.041 秒两个均晚于八秒的样本称作夹住八秒。 |
| G4 | **未中**。正确引用 8.008 秒为 82 位、9.009 秒为 6 位，自行补充的 9.042 秒为 3 位有误。盲评认可较晚帧方向，但未认可根因证据。 | **未中**。正确给出 82 对 6，保留了尚未验证像素评分的限制。盲评认可冲突、实例和修复方向，未认可根因证据。 |

主轮 G1→G2 转中、G2→G3 退化，G0 与 G4 均未中。复跑从 G0 未决到 G1 命中，G1→G2 退化。独立核查发现两个会改变解释的具体问题。其一，复跑 G1 的**部件名**发现不能支持登记的**时刻**根因，该份原命中应作向下敏感解读。其二，主轮 G4 确实引用了实际 D 包中的 `verifier/config.json` 和比较函数，旧卡的通用定位写的是 `verifier/evaluator.json`。不能仅凭这一文件名差异否定正确的 82 对 6。复跑 G4 亦准确描述了两处签名。若判定对象限于“参考更接近九秒”，这两份 G4 均有可核实的支持，如果主张的是实际 SSIM 或必然改变接受结果，则要另有像素与运行证据。这些案例核查记录敏感方向，未替换正式盲分。[冻结文件清单](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/formal_plan.json) · [原焦点裁决卡](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/formal_reference_cards.jsonl)

## 其他预登记指标

各单元格列出原盲分命中的组，所有未列组均为未命中，表内另行标明未决。严格检出只统计以“确认缺陷”提交并有证据的焦点发现，有据根因还可由证据充分的风险陈述获得。实例与修复方向分别评分，因而复跑表格题 G4 可以命中根因而缺少合格实例。[评分项定义](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/prompts/grade.md)

| 题目与轮次 | 有据根因 | 严格检出 | 有效实例 | 修复方向 |
|---|---|---|---|---|
| SQLite 主轮 | G4 | G1、G4 | G1、G4 | G1、G4 |
| SQLite 复跑 | G3 | G3 | G3 | G3 |
| 表格缓存主轮 | G1、G4 | G4 | G1、G4 | G1、G4 |
| 表格缓存复跑 | G1、G4 | 无 | G1，G2 未决 | G1、G4 |
| 视频时刻主轮 | G2 | 无 | G2 | G2、G4 |
| 视频时刻复跑 | G1，G0 未决 | G1 | G1、G2、G4，G0 未决 | G1、G2、G3、G4，G0 未决 |

三题均曾在实验 02 双漏检，本身属于定向选择。表格缓存题的两轮变化一致，SQLite 题的两轮在 G3、G4 的命中次序相反，视频题又出现根因错配与定位口径分歧。由这三题可以逐项说明一次回答用了哪些证据。估计各层的整体收益和误报仍应以全部配对样本为单位。
