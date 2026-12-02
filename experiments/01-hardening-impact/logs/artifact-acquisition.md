# 普通 trial 的抽样与产物获取

2026 年 12 月 2 日从公开的 [4.1 历史重评图](https://www.tbench.ai/news/terminal-bench-4-1#updated-leaderboard) 提取 4.0 原始 trial。母表有 11,550 个唯一 ID。每题 35 个模型与 harness 配置，每个配置 5 次。脚本固定图表 JS 和内部数据的 SHA-256，抽样仅接受任务、trial、作业、配置和原分数。

## 冻结样本

每题按原分数分层，目标 8 份旧通过、4 份旧失败，一层不足时由另一层补足。抽样前另行列出维护报告中明确点名的个案及待复核对象。以榜单 UUID 排除可精确匹配的已知个案，同时保留两个指定校准 trial 作单独分析。此设计估计的目标仅限排除这些个案后的历史池。若归档中发现其他别名匹配，标记用途并保留冻结行。

每层按 harness、模型、推理配置和 trial ID 的哈希排序。种子 20261202、任务和原分数共同确定系统抽样起点。同层样本的设计权重为 `stratum_n / stratum_k`。这在各题的 12 个普通样本中恰好覆盖 12 个不同作业。各层分母以正式图表逐份记录为准，任务名称或试验数相同的其他回放批次可能包括不同 ID。

| 任务 | 旧通过/失败总数 | 排除已知个案后通过/失败 | 实抽通过/失败 | 普通样本中已确认被维护者使用 |
| --- | ---: | ---: | ---: | ---: |
| retro-console-soc | 117/58 | 112/58 | 8/4 | 7 |
| embedding-drift-monitor | 112/63 | 99/63 | 8/4 | 8 |
| cargo-flight-dispatch | 0/175 | 0/175 | 0/12 | 0 |
| distributed-dedup | 79/96 | 78/96 | 8/4 | 3 |

另有 2 份校准产物。使用历史通过 [维护者回归报告](https://github.com/harbor-framework/terminal-bench/issues/2256) 的附件与原始 trial ID 对照。所有归档内可验证的历史 ID 也与收据比较。两个校准均匹配已知记录；普通样本 18 个确认曾被用于维护，其余 30 个的使用历史未知。抽样表 SHA-256 为 `ce3924e52f8a17faad2b6f43bfa66ded1f84558f7e5942ce86ef2ec8f650c53d`（UTF-8、LF）。

## 获取与核验

按 [Harbor 官方客户端接口](https://github.com/harbor-framework/harbor-client/blob/main/reference.md) 匿名读取正常榜单作业及对应 trial 的元数据，随后请求官方归档。50 份的可见作业配置中都没有发现额外的任务指令。记录中保留作业/归档标识、具体模型、开始及完成时间、任务包摘要、任务产物字节数及哈希。每道题在这批官方历史记录里均出现两个不同的任务包摘要，历史生成环境的一致性需要单独核实。

实际下载和解包 39 个归档（64,492,996 字节），包括 37 份普通样本与 2 份校准，提取的任务交付文件共 12,193,085 字节。39 份的原始 `artifacts/manifest.json` 均标示该任务要求收集的文件或目录为 `ok`。这一步验证交付物收集与恢复；实际评分结果由重放日志记录。因 16 GiB 运行环境不可用，去重任务只实取第一个普通样本，其余 11 份验证到下载描述及归档大小，未读取内容。校准和普通样本的原始归档只保存在研究仓库外。

23 个归档的 `result.json` trial UUID 与 Hub ID 完全一致。另外 16 个内部 UUID 不同，脚本保留两个 ID，并要求该 Hub trial 的官方归档同时满足任务名称、完整运行名、锁定的任务包摘要及毫秒精度的开始时间。缺失这些证据的异名归档不计作已核实。归档校验只恢复普通文件和目录；重放程序可直接从原始归档复原文件时间与权限，并核验逐文件摘要。

## 复现命令

从实验目录运行，`$cache` 指向研究仓库之外的私有目录。数据获取与抽样脚本使用 Python 3.12 标准库。无模型调用或付费云作业。

```powershell
python scripts/fetch_frame.py --output "$cache/frame.json"
python scripts/sample_trials.py "$cache/frame.json"
python scripts/fetch_ordinary_artifacts.py --cache "$cache" --one-archive distributed-dedup
```

每份已取得的 trial 在缓存的 `ordinary/<UUID>/` 或 `calibration/<UUID>/` 下保留原始 `archive.tar.gz`、`config.json`、`lock.json`、`result.json`、`files.sha256.json` 和 `source-identity.json`。规范化的普通文件位于 `projection-<file_manifest_sha256>/artifacts/app`，拷贝完成后写入 `.complete`。公开表中的 `artifact_source_url` 只保留官方稳定端点，临时下载地址和响应凭据均不持久化。

独立空缓存复取普通 FPGA 样本 `8237d7fe-4a66-42aa-b998-4e91db6b1e07` 后，归档 SHA-256 仍为 `748ad92dc27c7ee0ed798179a2894f134dbf0dae98db985f179422bd06b1b196`。配对重放程序据此核对所有输入文件，生成的输入 tar SHA-256 为 `4f03329fffaaa854a653b1a2c4af551d7d55e9dca305b67fb5dc6dbcc84f737a`。
