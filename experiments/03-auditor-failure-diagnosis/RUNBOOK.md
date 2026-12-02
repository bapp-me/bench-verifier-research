# 重建与核验实验 03

实验 03 沿用实验 02 的私有运行目录和原任务发行物。公开仓库记录原件来源、逐文件哈希、事实附录、干预输入指纹与汇总。完整重跑需要事先备齐与正式清单一致的 43 个材料包。下列命令从研究仓库根目录执行，`$run` 是本轮输出目录；准备新运行时使用空目录。Codex CLI 通过实验进程的 `SEMANTIC_EVAL_API_KEY` 或终端的隐藏输入读取凭据。正式运行的 CLI 为 0.128.0。[实验 02 正式清单](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/formal_plan.json) · [证据与提示哈希](https://github.com/bapp-me/bench-verifier-research/blob/main/experiments/03-auditor-failure-diagnosis/materials_manifest.json)

```powershell
$exp = 'experiments/03-auditor-failure-diagnosis'
$scripts = Join-Path $exp 'scripts'
$run = '../.runtime/auditor-failure-diagnosis'
$facts = Join-Path $run 'facts.jsonl'
$repeatCases = (Get-Content -Raw "$exp/repeats.json" | ConvertFrom-Json).case_ids
python -B "$scripts/freeze_materials.py" --facts $facts --manifest "$exp/materials_manifest.json"
python -B "$scripts/run_trial.py" --dry-run --runtime $run
python -B "$scripts/run_trial.py" --runtime $run
python -B "$scripts/run_trial.py" --runtime $run --repeat 2 --only $repeatCases
```

每轮重复使用正式输出前，运行器检查提示、材料、配置和结构化结果。已诊断的超时可在同一命令增加 `--retry-timeout`，临时 HTTP 错误可增加相应的 `--retry-http`。对确已保留失败收据、没有 HTTP 状态且 CLI 未返回完整结果的调用使用 `--retry-incomplete`。盲评索引或开放发现的条目数无效时，可在原命令增加 `--retry-invalid`。每次重试都会保留旧收据以及能读取到的费用计量。统计报告只把实际返回的 token 用量合计，API 未披露的费用另记未知。

```powershell
python -B "$scripts/grade_trial.py" export --runtime $run --appendix $facts
python -B "$scripts/grade_trial.py" grade --runtime $run
python -B "$scripts/grade_trial.py" export --runtime $run --repeat 2 --only $repeatCases --appendix $facts
python -B "$scripts/grade_trial.py" grade --runtime $run --repeat 2
python -B "$scripts/check_open.py" run --runtime $run --appendix $facts
python -B "$scripts/check_open.py" export --runtime $run --appendix $facts --output "$run/open-primary.jsonl"
python -B "$scripts/check_open.py" run --runtime $run --repeat 2 --appendix $facts --vocabulary "$run/open-primary.jsonl"
python -B "$scripts/check_open.py" export --runtime $run --repeat 2 --appendix $facts --vocabulary "$run/open-primary.jsonl" --output "$run/open-repeat.jsonl"
python -B "$scripts/summarize_trial.py" --runtime $run --open-reviews "$run/open-primary.jsonl" --open-reviews "$run/open-repeat.jsonl" --output "$run/intervention-results.json"
```

检查 `efficiency_gate.decision`。若为 `run`，读取 `selected_group`，运行两个新增组和对应的盲评。两个完整材料组复用主轮收据。若为 `do_not_run`，效率汇总工具接受原决定并输出未启动的记录。

```powershell
$decision = "$run/intervention-results.json"
$gate = (Get-Content -Raw $decision | ConvertFrom-Json).efficiency_gate
if ($gate.decision -eq 'run') {
  python -B "$scripts/efficiency_trial.py" --runtime $run --decision $decision
  python -B "$scripts/grade_efficiency.py" export --runtime $run --decision $decision --appendix $facts
  python -B "$scripts/grade_efficiency.py" grade --runtime $run
  $selection = @('--cohort','efficiency','--groups','G0',$gate.selected_group,'Evidence-only','Evidence-first',
                 '--blind',"$run/blind/rep-1",'--blind',"$run/efficiency-blind/rep-1",
                 '--appendix',$facts,'--vocabulary',"$run/open-primary.jsonl")
  python -B "$scripts/check_open.py" run --runtime $run @selection
  python -B "$scripts/check_open.py" export --runtime $run @selection --output "$run/open-efficiency.jsonl"
  python -B "$scripts/summarize_efficiency.py" --runtime $run --decision $decision --open-reviews "$run/open-efficiency.jsonl" --output "$run/efficiency-results.json"
} else {
  python -B "$scripts/summarize_efficiency.py" --runtime $run --decision $decision --output "$run/efficiency-results.json"
}
```

实验一也可以单独核验。向 `summarize_diagnosis.py` 提供实验 02 的历史审计目录时，脚本会逐份比对 172 份前置笔记和最终答案收据的 SHA-256，并与原分的逐题记录核对。没有原始运行目录时，只使用公开逐项记录即可重建汇总。[原分与历史参考结果](https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/formal_results.json)

若同题匿名开放核查多次遗漏或错配原 finding，向 `check_open.py run` 与 `export` 添加 `--recover-structure`。工具优先采用完整的原始收据，只对仍不完整的题另存固定键复核。没有发现的原始报告不分配输出行。各次调用均计入开销。

要用实验 03 的附录对 86 份历史答卷再次盲评，运行 `rescore_history.py run --appendix $facts`，随后运行 `rescore_history.py summarize --appendix $facts --output "$run/history-rescore.json"`。用 `publish_ledger.py --runtime $run --output "$run/receipts.jsonl"` 可从原收据重建脱敏的调用与用量账本。后者同时列出正式调用、失败尝试和单独的连通性检查。

实验三事后的引文定位敏感性分析，用 `rescore_locator.py run --appendix $facts` 对四组全部 172 份既有答案重新打分，再用 `rescore_locator.py summarize --appendix $facts --output "$run/locator-sensitivity.json"` 汇总。每题的四组均使用字节相同的逐行登记，原答卷和原裁决仍可通过盲包哈希核对。
