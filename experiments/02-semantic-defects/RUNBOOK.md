# 实验 02 运行说明

`pilot_cases.json` 固定八个校准任务及其材料哈希，来源信息保存在实验侧。每个条件包以 `instruction.txt`、`env/`、`verifier/`、`gold/` 分目录组织。原题材料优先使用固定版本的公开原件。表格另带可审阅的单元格和公式投影，乐谱 PDF 另带完整页面图片。原件和投影分别记录哈希。校准使用准备好的静态材料，Environment 的效果限于这些可复查的输入投影和设置。任务来源、历史修订、官方分数和参考裁决都存放在条件包之外。

从研究仓库根目录调用。将 `PACKETS` 指向哈希一致的条件包根目录，将 `OUT` 指向本次实验输出目录。进程可从 `SEMANTIC_EVAL_API_KEY` 读取凭据，交互运行时会以隐藏输入读取。对外提交记录前检查原始任务材料和模型输出中可再分发的范围。

```powershell
python experiments/02-semantic-defects/scripts/run_batch.py --plan experiments/02-semantic-defects/pilot_cases.json --packets $env:PACKETS --output $env:OUT --phase reference --parallel 4
python experiments/02-semantic-defects/scripts/run_batch.py --plan experiments/02-semantic-defects/pilot_cases.json --packets $env:PACKETS --output $env:OUT --phase audit --parallel 4
```

阶段输出按匿名案例、组别和会话保存。可以通过 `--only CASE_ID` 复查指定案例，使用 `--codex PATH` 明确 CLI 版本。材料、提示或配置改变时使用新的输出目录。参数一致的成功收据可复用。已诊断的瞬时网关错误可用 `--retry-http STATUS` 按原参数重试一次，超时可用 `--retry-timeout` 按原限制重试。原收据另存为 `*.attempt-*.json`。JSON 记录中包含实际可见文件、模型配置、执行用时、结构化结果及可用的 Token 用量。审计不运行 Solver 或 Verifier，已有的官方重评和另行执行的局部功能测试在参考裁决中登记。

参考阶段可用 `--reviewer sol` 或 `--reviewer terra` 只运行一位 Reviewer。另一位的记录单独保留，双审阅均完成并独立裁决后，再使用正式参考标签发布配对结果。

正式阶段将符合资格的案例清单、两阶段参考收据哈希和评分卡一并冻结。正式 Auditor 的输入为 `formal_plan.json` 所指向的条件包。Auditor 返回并封存后，从每个答案生成独立评分包。评分包带焦点证据和单个回答，组别映射只保存在导出目录的索引中。复核争议时先检查证据和引用，再查看组别。

```powershell
python experiments/02-semantic-defects/scripts/run_batch.py --plan experiments/02-semantic-defects/formal_plan.json --packets $env:PACKETS --output $env:FORMAL_RUNS --phase audit --timeout 180 --parallel 4
python experiments/02-semantic-defects/scripts/score_audits.py export --plan experiments/02-semantic-defects/formal_plan.json --references experiments/02-semantic-defects/formal_reference_cards.jsonl --runs $env:FORMAL_RUNS --output $env:BLIND_EXPORT
python experiments/02-semantic-defects/scripts/run_grading.py --blind (Join-Path $env:BLIND_EXPORT blind) --output $env:GRADES --parallel 4
python experiments/02-semantic-defects/scripts/score_audits.py summarize --export $env:BLIND_EXPORT --grades $env:GRADES --output $env:REPORT_JSON
```

若有第二份独立评分，可重复指定 `--grades`，分歧字段保留为未决。证据复核后的裁决可单独通过 `--adjudicated` 提供。报告的配对区间基于已评分的同题配对重采样 10,000 次，McNemar 检验基于两种不一致方向。局部对照仅判定聚焦于登记要求的错误断言。
