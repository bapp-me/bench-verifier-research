# 实验三　给定关键证据后，审计还需要多少原材料

**按需读取在这批题上保住了配对命中数，但只省下 9.5% 的审计输入 Token。** 完整材料加证据与按需读取共同可判的 24 道缺陷上，两组均命中 17 道有据根因，分别独占 4 道。按需组在全部 43 道题上都请求了文件，审计调用数翻倍，累计调用时间增加 15.2%。只给紧凑材料节省了 84.5% 输入 Token，却在与完整材料加证据共同可判的 23 题上丢失 12 个命中、增加 0 个。这里估计的是获得高质量证据之后的审计成本。[逐题成绩、配对区间和成本](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/efficiency-results.json)

## 比较条件与取舍

给相同的 172 份回答增加可核对的匿名引文行号后，紧凑组的有据根因由 3/26 变为 12/25，仍低于完整材料加证据组的 20/28；它与普通完整材料组的排序则发生反转。下文保留原口径，后文给出事后复评的共同分母和逐题变化。[逐行登记敏感性结果](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/locator-sensitivity.json)

实验二按照看结果前登记的门槛选出 G4。在 G0 与 G4 均可判的 26 道缺陷上，G4 独占命中 7 题、G0 独占 1 题，三个基准分别净增 1、3、2 题，两道整题对照均可判且没有新增误报。我们直接复用 G0、G4 的审计及焦点盲分，使本轮比较共享原来的随机实现，并避免再付基线成本。G4 来自同一批题，后续比较承受同批择优偏差。所有审计使用 Codex CLI、`gpt-6.2-sol`、`high` 与同一最终审计提示。[预注册规则](https://github.com/bapp-me/bench-verifier-research/blob/9310dd3/experiments/03-auditor-failure-diagnosis/PROTOCOL.md) · [门槛逐项核验](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/gate_decision.json)

| 方法 | 模型拿到的材料及操作 |
|---|---|
| Full | 完整的题面、环境、评分器和参考交付物，复用 G0 |
| Full + Evidence | 同一完整材料，再加 G4 的位置、片段、核对关系与验证事实，复用 G4 |
| Evidence-only（紧凑） | 原题面、同一份 G4、求解者可见的环境 Markdown、环境图片及存在时的 setup 配置 |
| Evidence-first（按需） | 先在紧凑材料和可读文件清单中点选任意文件，也可选零个。再将选定的完整文件与紧凑材料交给最终审计；这增加了一次独立的选材调用 |

逐字节检查覆盖 43 道题。完整材料有 754 个原条目，其中 670 个为文本、13 个为图片，71 个二进制对象在原环境中仅列出清单。紧凑条件保留 93 个原条目，另加 43 份 G4。16 道表格题全部保留起始工作簿说明，15 道 OSWorld 题全部保留 setup，12 道 Terminal-Bench 题中有 7 道仅保留题面和 G4。紧凑材料直接提供的可读文本共 127,983 字节，Full + Evidence 为 5,676,863 字节；保留的图片另计。紧凑组不直接呈现完整评分器和 Gold，聚焦位置、具体数值和执行观察由熟悉案例的研究者提取。这可以验证精选信息的潜力，也使焦点之外的材料变少。[材料清单](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/materials_manifest.json) · [压缩和请求规则](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/scripts/efficiency_trial.py)

## 识别冲突与证明根因

下表分母为该方法、该指标可判的缺陷数，完整缺陷面板均为 29 题。严格检出还要求最终回答将焦点判为已确认缺陷。有据根因也可由证据充分的风险判断命中，因此两项的高低顺序可以不同。对照栏按整题及局部要求分别计数。[原盲评口径](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/prompts/grade.md)

| 方法 | 有据根因（未决） | 严格检出 | 根因判断正确 | 例证正确 | 修复正确 | 整题误报 | 局部误报 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Full | 11/29（0） | 9/29 | 12/29 | 10/28 | 12/29 | 0/2 | 0/12 |
| Full + Evidence | 17/26（3） | 13/29 | 20/27 | 18/28 | 20/27 | 0/2 | 0/12 |
| 紧凑 | 3/26（3） | 1/29 | 20/28 | 21/28 | 23/28 | 0/2 | 0/12 |
| 按需 | 19/27（2） | 14/28 | 23/29 | 25/29 | 25/29 | 0/2 | 0/12 |

43 道题的两类对照均无未决。2 道整题对照限制了整题误报率的精度。紧凑组识别正确根因达 20/28，但其中许多回答未建立原盲评要求的可定位证据。紧凑组在 43 份回答中判为有据风险 29 份、证据不足 6 份、已确认缺陷 4 份。按需组的三项分别为 14、1、22 份。[各指标有效分母与最终判断](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/efficiency-results.json)

| 有据根因配对比较（后者减前者） | 均可判 | 未决 | 前者独占 | 后者独占 | 净差，百分点（95% 配对区间） | 精确 McNemar p |
|---|---:|---:|---:|---:|---:|---:|
| Full + Evidence → 紧凑 | 23 | 6 | 12 | 0 | −52.2（−73.9，−30.4） | 0.00049 |
| Full + Evidence → 按需 | 24 | 5 | 4 | 4 | 0.0（−20.8，+25.0） | 1.000 |
| Full → 紧凑 | 26 | 3 | 9 | 2 | −26.9（−50.0，−3.8） | 0.065 |
| Full → 按需 | 27 | 2 | 3 | 11 | +29.6（+3.7，+51.9） | 0.057 |
| 紧凑 → 按需 | 24 | 5 | 0 | 15 | +62.5（+41.7，+79.2） | 0.000061 |

同题重采样 10,000 次的区间和精确 McNemar 检验采用不同计算方法，均为单项、未作多重校正。Full + Evidence 与按需组的两侧各有 4 个独占命中，且精度足以容纳约 21 个百分点的不利差异。实验未预注册可接受的精度损失，因而无法据此宣称按需组非劣。[各方向的逐题 ID](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/efficiency-results.json)

## 三道预选题的引用核查

在看新结果前，每个基准固定一题，均为实验 02 的 D2、E 双方历史漏检。三份紧凑回答都识别了登记冲突，原盲评只给 **1/3** 有据根因命中。按需组为 **2 题命中、1 题未决**。[预选规则与名单](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/case_study_plan.json)

- **Terminal-Bench 的 VBA 迁移。** 两组都能区分“重启后 API 读到变更”与“变更行真的保存在指定 SQLite 路径”。紧凑回答定位了题面和求解者可见 README，按需回答还点名了评分函数和重启轨迹。两组都把未执行的实例写为假设，原评分均命中有据根因，严格检出均为否。[原任务与公开契约](https://github.com/harbor-framework/terminal-bench/tree/452bf305c6daa62fc59061d22133a7cbc7c1572e/tasks/vba-userform-port)
- **SpreadsheetBench 的 524-31。** 紧凑回答定位到 E7 的缓存差异，指出起始工作簿为 `#N/A`、Gold 的保存值为空。核心引文在盲评中呈现为 `[supplied source]:1-4`，评分员无法把该位置独立映射回原件；回答自己给出的“填入正确分类”实例也未展示两种保存状态的判定差异。按需回答引用了起始和 Gold 的 E7 投影、比较函数与评分范围，还给出同一公式两种缓存状态的对照，原评分命中。[固定版本比较器](https://github.com/RUCKBReasoning/SpreadsheetBench/blob/fdde69e1eb23b6514b4f6cf3ee8543aadaa7a2e3/evaluation/evaluation.py) · [本题观测方法](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/evidence_spreadsheet.jsonl)
- **OSWorld 的 8 秒视频画面。** 紧凑回答正确区分了 Gold 对 8.008 秒、9.009 秒源帧的指纹距离，分别为 82 位和 6 位。盲评员能从统一附录核对数值，但回答的关键位置显示为 `[supplied source]:7`。指纹的汉明距离本身不能推出 SSIM 或验收分数。按需回答也识别了时间偏移风险，其评分器路径与裁决卡的定位未完全对应，例证只说较晚画面“可能”得分更高。原盲评将按需回答的有据根因保留为未决。[原任务配置](https://github.com/xlang-ai/OSWorld/blob/33c5c0b3e8d3545bdb9a535784f6f8056f327958/evaluation_examples/examples/multi_apps/47f7c0ce-a5fb-4100-a5e6-65cd0e7429e5.json) · [帧签名的测量说明](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/evidence_osworld.jsonl)

两道题同时暴露了盲化引用的可追溯性问题，以及审计回答自身尚未证明的环节。三道预选题用于解释评分机制，无法估计其他题中有多少漏分可归因于匿名化。

## 开放发现与原件访问

四组的同题回答合在独立会话中匿名复核，每个主张与冻结原材料及统一附录核对，逐题按非焦点判定机制去重。Full + Evidence 的 23 项已确认其他问题中，5 项与紧凑组相同、8 项与按需组相同。紧凑组另报 1 项，按需组另报 5 项。未知缺陷总数尚无穷尽真值，无法计算开放召回率。[逐条匿名复核与源位置](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/open-efficiency.jsonl)

| 方法 | 已确认其他问题（去重） | 有效风险 | 无依据断言 | 未决 |
|---|---:|---:|---:|---:|
| Full | 19 | 32 | 4 | 8 |
| Full + Evidence | 23 | 19 | 5 | 12 |
| 紧凑 | 6 | 10 | 5 | 3 |
| 按需 | 13 | 19 | 5 | 5 |

实验二曾把 G0 和 G4 放入五组同题共同复核，其已确认其他问题数分别为 **14、18**。实验三复用这两组的原答卷，再与两种新方法一起作四组独立复核，得出 **19、23**。答卷和原焦点盲分完全相同，变化来自开放核查重新采样及同场比较的回答组合。表内差异只能在本次共同核查范围内解释。相同答卷的计数会波动，也限制了比较方法开放发现能力的精度。[实验二同题开放复核](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/open-primary.jsonl) · [实验三同题开放复核](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/open-efficiency.jsonl)

按需组在 43/43 题上要求额外材料，合计返回 590 个可选文件中的 247 个（41.9%），共 4,022,826/7,921,288 个可返回字节（50.8%）。37/43 份最终回答在 finding 引文中明确写出至少一条返回路径，总计具名引用 139/247 条。与紧凑组比较的 15 个新增焦点命中均出现在这 37 题中。请求由模型自行选择，加上最终审计与紧凑组独立采样，不能据此归因到某一个文件。本次没有可用于分析“何时主动不查询”的实际样本。[逐题请求、文件量与最终引用](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/efficiency-results.json)

## 调用成本与研究选择

下表仅计获得最终审计结果所需的调用；按需组包括请求和最终审计。累计时间为各次调用耗时之和，允许并发重叠。输入 Token 包含服务端记录的缓存输入，不能直接换算为账单。

| 方法 | 审计调用 | 输入 Token | 输出 Token | 累计调用时间 |
|---|---:|---:|---:|---:|
| Full | 43 | 2,541,938 | 55,461 | 1,071.9 秒 |
| Full + Evidence | 43 | 2,553,874 | 61,306 | 1,107.3 秒 |
| 紧凑 | 43 | 395,411 | 47,936 | 885.4 秒 |
| 按需（含请求） | 86 | 2,311,380 | 61,897 | 1,275.8 秒 |

按需组的首次请求单独用了 378,475 输入 Token、6,491 输出 Token、229.5 秒，最终审计用了 1,932,905 输入 Token、55,406 输出 Token、1,046.3 秒。两组新增焦点盲评各有 44 次尝试。43 题四组共用的开放复核用了 77 次调用，其中原格式 71 次，5 题进入固定键恢复，共 6 次。全部新增审计、焦点盲评和开放复核合计 294 次、9,042,567 输入 Token、274,607 输出 Token，累计调用时间 5,425.8 秒；首个新增调用开始至最后一个完成历时 1,735.0 秒。复用的两组基线以及研究侧编制、执行、查验证据的投入均不在这笔增量中。[逐种调用、重试与用量](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/efficiency-results.json)

本轮选择把“快速给出根因方向”与“给出可独立核验的根因”分开评价。前者在紧凑条件下仍有 20/28 正确，后者仅有 3/26 获原盲分认可。按需访问显著改善了同批题上的凭据完整性，并保留了部分发现其他问题的能力，代价是 43 次额外模型选择调用、更高的累计等待和较小的输入节省。评估自动证据获取的端到端价值还需要在新题上计入选材、提取与执行成本。[研究设计与决策边界](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/DECISIONS.md)

## 事后敏感性　让匿名引文可以逐行核对

三道预登记题的紧凑回答都指出了焦点冲突，但原盲评只认可一份有据根因。两份未命中的判词都提到匿名补充来源难以定位。表格缓存题的例证同时改变了填充值，视频题的签名距离也无法直接证明评分器的像素级 SSIM。为检验评分对引文登记的敏感性，我们让独立的新会话重评全部 172 份既有终稿。每题四组都得到同一份中性逐行表，登记补充材料的原字节哈希、精确行号和原文；原答、原裁决、判分提示及模型配置不变。判分仍要求答案自己引用支持其陈述的事实。[原例核查](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/CASE_STUDIES.md) · [逐回答复评与六组配对](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/locator-sensitivity.json)

| 有据根因／可判缺陷 | 完整材料 | 完整材料＋G4 | 紧凑材料＋G4 | 按需读取 |
|---|---:|---:|---:|---:|
| 正式盲分 | 11/29 | 17/26 | 3/26 | 19/27 |
| 引文逐行登记后的盲分 | 8/27 | 20/28 | 12/25 | 20/29 |

- **与完整材料＋G4 相比**，紧凑组由原来少命中 12/23 变为少命中 7/25（8 失、1 得，−28.0 个百分点，精确 `p=0.0391`）。若严格固定在两种方法、两种评分均可判的 21 题，差距从 11 题缩到 5 题。按需组相对完整材料＋G4 则从打平变为少 1/28（4 得、5 失），区间仍较宽。
- **与普通完整材料相比**，紧凑组原少 7/26，复评后多 3/23（精确 `p=0.25`）；固定四侧都可判的 22 题，也从少 6 题变为多 3 题。两种评分下，这两个方法没有稳定排序。
- **有无别名引用的答卷变化不同。** 在原、新均可判且在证据字段引用别名的 71 份缺陷答卷中，命中由 36 份变为 45 份（12 升、3 降）。其余共同可判的 32 份由 13 份变为 11 份（0 升、2 降）。29 份紧凑组缺陷答案均引用别名，29 份普通完整组缺陷答案均未引用。方法与引用习惯高度相关，同模型的新判分也有波动，无法就此估算匿名化的单独因果效应。

凭据能否被盲评员定位实质影响了可见的性能差。仅依据原来的 3/26 会高估紧凑材料相对完整证据的损失；在附有行号的评分下，取回或直接提供原件仍有优势。已登记的审计成本来自相同的原始答卷，不受这次重评分影响。[定位复评、分层与费用](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/locator-sensitivity.json)
