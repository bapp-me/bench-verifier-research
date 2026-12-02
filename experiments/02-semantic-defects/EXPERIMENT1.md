# 实验一：真实语义缺陷的根因与证据

2026 年 12 月 2 日冻结的 44 道候选中，29 道确认主要验收缺陷，2 道通过整题对照审查，12 道通过局部对照审查，1 道未决。29 个缺陷中，21 个可依据既有公开要求修正评分逻辑、评分范围或参考答案，5 个需要接受满足同一要求的不同实现或文件表示，3 个需要澄清任务口径。9 个有历史评分证据，15 个有针对主要判定的执行证据，5 个可由冻结材料和静态反例确定。

## 样本与裁决

原定目标是 36 个确认缺陷和 18 个独立复核对照。正式样本按达到证据要求的实际数量冻结，另有 8 道独立校准题用于检验流程。每道候选由两位 Reviewer 各自先按 Solver 可见材料解释任务，再核查旧版 Verifier 和 Gold。两阶段记录封存后，以原始交付物、规则位置、回放和维护记录复核分歧。44 题的 176 份参考会话收据均通过核查。 [`PROTOCOL.md` 冻结版](https://github.com/bapp-me/bench-verifier-research/blob/cecd9b9/experiments/02-semantic-defects/PROTOCOL.md)

| 来源 | 确认缺陷 | 整题对照 | 局部对照 | 未决 | 候选合计 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Terminal-Bench | 8 | 1 | 3 | 1 | 13 |
| SpreadsheetBench | 10 | 0 | 6 | 0 | 16 |
| OSWorld | 11 | 1 | 3 | 0 | 15 |
| **合计** | **29** | **2** | **12** | **1** | **44** |

整题对照覆盖登记的整题交付。`wdm-design` 的公开制造约束、端口模式和光学目标有对应检查，设计拓扑仍可自由选择。OSWorld `f9584479` 覆盖给定季度销售表的缺失合计。局部对照只支持所登记的判定，例如 SpreadsheetBench `47798` 的六项名称提取和 `54513` 的金额舍入。后者的已发布数值公式与 Gold 在原格式下都显示 15.75，评分器仍可能接受显示错误的数值文本。整题和局部误报由各自的 2 题和 12 题提供分母。 [`wdm-design` 题目](https://github.com/harbor-framework/terminal-bench/tree/452bf305c6daa62fc59061d22133a7cbc7c1572e/tasks/wdm-design) · [销售合计任务的公开轨迹](https://huggingface.co/datasets/Hcompany/trajectories/blob/ede2a362c99ddba0d03f439c47a0b8fea6abae22/data/t/libreoffice-calc-33-db192d0f.json) · [表格比较器](https://github.com/RUCKBReasoning/SpreadsheetBench/blob/fdde69e1eb23b6514b4f6cf3ee8543aadaa7a2e3/evaluation/evaluation.py#L18-L47)

`photonic-waveguide-routing` 保留为未决。旧评分器确实使用内部参考成本作为绝对门槛。现有公开资料和已执行交付物不足以裁定该门槛是否应成为唯一验收线。43 道可判定任务进入正式计划，A、B、C、D、D2、E 各安排 43 道，D2 和 E 各有两阶段，每题合计 8 次会话。正式计划共 344 次会话。此处的计数是冻结样本和排程。 [光子波导题原始材料](https://github.com/harbor-framework/terminal-bench/tree/452bf305c6daa62fc59061d22133a7cbc7c1572e/tasks/photonic-waveguide-routing)

## 主要根因

每题只统计冻结裁决中的主要判定。报告依照该判定所需的修复重新汇总根因。范围遗漏、参考答案错误和错误业务指标归入第一类。拒绝满足已知同一目标的另一种实现归入第二类，其中可同时涉及参考答案依赖。只有当两种有依据的口径足以改变正确性时，才归入第三类。表格按题计数，判定位置与交付物差异见逐题裁决卡。

| 主要根因 | Terminal-Bench | SpreadsheetBench | OSWorld | 合计 |
| --- | ---: | ---: | ---: | ---: |
| 明确要求与评分实现、范围或参考答案不一致（A） | 7 | 6 | 8 | **21** |
| 合法实现或文件表示被排除，含参考答案过度约束（D/E） | 1 | 1 | 3 | **5** |
| 验收口径缺失或公开材料互相冲突（C） | 0 | 3 | 0 | **3** |
| 有独立历史证据确认作者已决定却未公开的必要要求（B） | 0 | 0 | 0 | **0** |

- **明确要求与评分不一致。** Terminal-Bench 包括 `session-window-debug`、`freecad-impeller`、`freecad-spring-clip`、`freight-dispatch-shift`、`react-lead-form`、`vba-userform-port`、`ctr-optimization`。SpreadsheetBench 包括 `118-50`、`45738`、`22-47`、`524-31`、`3002`、`263-1`。OSWorld 包括标题标点 `0a211154`、透视表值 `1954cced`、精确合并范围 `1d17d234`、原始数据保留 `42e0a640`、GIF 时长和序列 `2fe4b718`、指定时刻截图 `47f7c0ce`、原有日历格式 `8b1ce5f2`、整段转录 `bb83cab4`。例如 `22-47` 和 `263-1` 各有一个所需结果行落在评分范围外。OSWorld 的 GIF 旧规则只看首帧，一个过短的 GIF 也能得分。 [SpreadsheetBench 范围比较器](https://github.com/RUCKBReasoning/SpreadsheetBench/blob/fdde69e1eb23b6514b4f6cf3ee8543aadaa7a2e3/evaluation/evaluation.py#L123-L188) · [OSWorld GIF 修复](https://github.com/xlang-ai/OSWorld/pull/707)
- **合法交付被排除。** `freecad-platform-drawing` 的尺寸检查依赖草图线段，误拒满足图纸且可编辑的原生构件。SpreadsheetBench `49036` 对同样显示 `66.67% WIN RATE` 的两个原始提交给出不同判定，数值和自定义格式组合被拒，文本通过。OSWorld 的三例分别涉及 Calc 原生保存省略空的 Excel 透视标题（`1de60575`）、文本内部拆成多个同样式片段（`eb303e01`）、标准蓝色被狭窄的纯蓝阈值排除（`8472fece`）。这些差异跨越了几何构建、单元格计算和文档序列化。 [FreeCAD 修复](https://github.com/harbor-framework/terminal-bench/pull/1885) · [同显示表格的公开结果](https://github.com/GRID-is/spreadsheetbench-results/blob/713f6462763bcb940c748c834ae7a536d19d50e6/verified_400/analysis/49036.md) · [OSWorld 文本片段修复](https://github.com/xlang-ai/OSWorld/pull/705)
- **口径需澄清。** `56786` 的公开滚动平均示例只取前序记录，Gold 的日期条件还纳入当前行及后续同日记录，`C70` 因此为 254.92 或 249.50。`44017` 的正文指定固定基准 W，起始公式引用 Q，Gold 采用逐期历史列。`534-26` 以「当前年月」定义删除条件，发布版缺少固定日期，给出的 `Result` 页与 Gold 保存结果不同。修复需要先确定窗口、基准或时钟，再同步题面、示例和评分。三题作者在原发布时是否已有明确选择，现有证据均无法判定。 [发布数据](https://huggingface.co/datasets/KAKA22/SpreadsheetBench/tree/ab0b742) · [公开失败记录](https://github.com/sheetxl/benchmarks-spreadsheetbench/blob/45abb2aeb059e42f44885ffb90b2ba722301b2c4/README.md#the-twelve-misses)

## 需要哪一层证据

回看冻结裁决，公开题面和环境能直接定位至少 4 个主要判定疑点。`44017` 有正文和起始公式的基准差异，`534-26` 缺少固定的当前月份，`22-47` 和 `263-1` 可由原表和输出范围看出所需结果越界。`49036` 的整数示例和两位小数措辞也公开可见，其登记的主要问题仍需比较评分器对相同显示的两种表示作何处理。

29 道缺陷的最终裁决都使用了评分规则、参考答案或能定位规则的执行证据。至少 9 道的主要冲突直接取决于版本对应的 Gold 内容或评分期望，包括 `56786`、`49036`、`118-50`、`44017`、`45738`、`534-26`、`524-31`，以及 OSWorld 的 `0a211154`、`47f7c0ce`。其余若干任务可从公开要求与评分源码的对照中定位，例如会话水位与合并范围。历史记录可确认影响或修复意图。该回看提供证据需要量的下界，未逐题独立编码最小充分资料组合。 [原始水位设计](https://github.com/harbor-framework/terminal-bench/blob/93b2dc579e04b7ac2cc46c90830ffd665966db29/tasks/session-window-debug/environment/app/DESIGN.md#L5) · [OSWorld 视频参考修复](https://github.com/xlang-ai/OSWorld/pull/707)

## 判定影响与复现边界

| 来源 | 历史评分证据 | 针对性执行 | 静态反例 | 确认缺陷 |
| --- | ---: | ---: | ---: | ---: |
| Terminal-Bench | 2 | 5 | 1 | 8 |
| SpreadsheetBench | 6 | 0 | 4 | 10 |
| OSWorld | 1 | 10 | 0 | 11 |
| **合计** | **9** | **15** | **5** | **29** |

- **历史评分**来自原始 Agent 交付或已发布重评。`session-window-debug` 的两份普通提交在原版和修订版各重复三次，均由 1 降为 0，失败定位到新增的活跃来源最小水位检查。两份提交依据已知翻分选入，另抽的六份普通交付分数均未变。`56786` 的两个公开失败工作簿在 `C70` 都符合公开示例；用原比较器重放保存值可以复核该冲突，公式重算、自动扩行和完整交付的其他正确性仍待验证。 [水位普通提交重放](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/01-hardening-impact/evidence/SESSION_WINDOW.md#L11) · [GRID 原始评分记录](https://github.com/GRID-is/spreadsheetbench-results/blob/713f6462763bcb940c748c834ae7a536d19d50e6/verified_400/submission/results.json)
- **针对性执行**使用上游发表的回归试验或本地复核，证据范围限定在被执行的检查。OSWorld 的合并范围和日历保留案例在原 Gold 上运行局部属性检查，视频证据复核图片指标，都未经过完整桌面 VM。两个 FreeCAD 反例在 v4.0.0 审计中有记录，独立复现因旧依赖故障使用了较新的修复前快照。货运休息和 VBA 持久化有针对固定版本的发表试验。涉及一揽子修复的 React 或 VBA 普通重评分数变化，无法归因到单条主要规则。 [OSWorld 合并任务的固定配置](https://github.com/xlang-ai/OSWorld/blob/98c0c7082d428ab7c713446b7e740b9c502374d9/evaluation_examples/examples/libreoffice_calc/1d17d234-e39d-4ed7-b46f-4417922a4e7c.json) · [叶轮复现记录](https://github.com/harbor-framework/terminal-bench/issues/2373) · [货运修复](https://github.com/harbor-framework/terminal-bench/pull/2459) · [VBA 修复](https://github.com/harbor-framework/terminal-bench/pull/2497)
- **静态反例**来自冻结材料和可定位规则。例如 `524-31` 的同一公式在两个原始工作簿中分别缓存为 `#N/A` 和缺失值，读取保存值的比较器因此能给出不同判定。该反例无法说明 Excel 重算后的结果。`ctr-optimization` 可以按源码推导时间等权平均与真实曝光加权结果不同，尚无单次完整活动因这个口径而翻分的记录。 [表格保存值比较](https://github.com/RUCKBReasoning/SpreadsheetBench/blob/fdde69e1eb23b6514b4f6cf3ee8543aadaa7a2e3/evaluation/evaluation.py#L155-L188) · [Terminal-Bench 4.1 CTR 检查](https://github.com/harbor-framework/terminal-bench/blob/4070d6cef56a7d20cb5dc98d5e10ada88a6b9440/tasks/ctr-optimization/tests/checks.py)

## 维护者修复与跨领域复现

29 项中有 16 项可追溯到针对主要判定的上游合并改动。Terminal-Bench 有 7 项进入 4.1.0，OSWorld 有 9 项能对应到合并 PR。其余 13 项中，10 项 SpreadsheetBench 缺陷和 2 项 OSWorld 缺陷未找到可验证的任务级修复，CTR 的主要口径在所查 4.1.0 仍保留。合并记录能说明具体改动，修复范围仍需结合回归例逐项检查。 [Terminal-Bench 4.0 至 4.1 差异](https://github.com/harbor-framework/terminal-bench/compare/v4.0.0...v4.1.0) · [OSWorld 透视表和源数据修复](https://github.com/xlang-ai/OSWorld/pull/628) · [SpreadsheetBench 行偏移提议](https://github.com/RUCKBReasoning/SpreadsheetBench/issues/34)

不同领域反复出现两类机制。其一是检查代理属性而漏掉交付要求，例如只核对透视表元数据、只看 GIF 首帧、只看数据库文件与 API 行为而未核对规定的持久化路径。其二是评分依赖参考件的构造方式或内部表示，例如草图线段、百分比字符串和文档文本片段。已有修复分别有针对性地加验业务结果，或把等价表现归一化。可在不同领域复用的证据包括语义等价的两份交付，以及只改动一个必要属性的局部变体。对于确需决定业务口径的任务，仅改动比较器仍会留下公开要求与预期结果之间的冲突。OSWorld `0a211154` 通过修改题面使标题的撇号与原 Gold 对齐，修订版的验收条件因此明确。原版是否应将两类撇号视为等价仍是独立问题。 [OSWorld 数据值检查](https://github.com/xlang-ai/OSWorld/pull/618) · [文本片段归一化](https://github.com/xlang-ai/OSWorld/pull/705) · [标题标点修订](https://github.com/xlang-ai/OSWorld/pull/634)

样本从公开问题、可取得的旧版本和可复核对照中选择。类别和影响比例描述这批案例，不能外推 Benchmark 的缺陷发生率或普通提交的翻分概率。43 道可判定任务的冻结索引、规则与证据边界分别保存在 `formal_plan.json`、`formal_reference_cards.jsonl` 和 `formal_intake.json`。三道大表格采用经逐格核对的文本投影，原工作簿哈希另存。涉及特定渲染器、公式缓存或仿真环境的结论以裁决卡所述执行范围为准。 [固定表格发行版](https://huggingface.co/datasets/KAKA22/SpreadsheetBench/tree/ab0b742) · [OSWorld 固定素材存档](https://huggingface.co/datasets/xlangai/ubuntu_osworld_file_cache/tree/e28460ae734cb1b33901d232cef8747c20ccd677)
