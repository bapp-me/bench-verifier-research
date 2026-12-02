"""Audit ordinary trial receipts supplied with PRs 2472 and 2473; no task execution."""

import argparse
import csv
import hashlib
import io
import json
import re
import statistics
import tarfile
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
REPO = "https://api.github.com/repos/harbor-framework/terminal-bench"
ARCHIVE = "https://github.com/user-attachments/files/34178791/northset-tb41-fix-checks.tar.gz"
DIGEST = "529e2ad4e0adf09a9f052485fb1026a0037fcc5721d99133eff74940176aa398"
BASE_SHA = "06a92e790027045921482f2acd23f3fa598ffe38"
PANEL = {"retro-console-soc": (2302, 2472), "embedding-drift-monitor": (2134, 2473)}
CUTOFF = "2026-11-04T00:00:00Z"
FINAL_SHA = "4070d6cef56a7d20cb5dc98d5e10ada88a6b9440"
FILES = {
    "retro-console-soc": ("tests/test_state.py", "tb-a", "retro_test_state"),
    "embedding-drift-monitor": ("tests/checks.py", "tb-c", "edm_checks"),
}


def fetch(url):
    request = Request(url, headers={"User-Agent": "bench-verifier-research"})
    with urlopen(request, timeout=60) as response:
        return response.read()


def read_archive(cache):
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / "northset-tb41-fix-checks.tar.gz"
    data = path.read_bytes() if path.is_file() else fetch(ARCHIVE)
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Unexpected archive digest; refusing to mix receipt versions")
    if not path.exists():
        path.write_bytes(data)
    return tarfile.open(fileobj=io.BytesIO(data), mode="r:gz")


def ordinary_receipts(archive):
    table = archive.extractfile("n14-receipts/results.tsv").read().decode()
    rows = []
    controls = []
    for item in csv.DictReader(io.StringIO(table), delimiter="\t"):
        task = item["task"]
        if task not in PANEL:
            raise ValueError(f"Unexpected task {task}")
        if not item["job"]:
            controls.append({"task_id": task, "role": item["version"].split("-")[-1],
                             "upstream_run": item["trial"], "reward": int(item["regrade_reward"]),
                             "verifier_wall_seconds": float(item["verifier_seconds"])})
            continue
        member = f"n14-receipts/regrades/{item['version']}/{item['trial']}/trial-result.json"
        receipt = json.load(archive.extractfile(member))
        reward = receipt["verifier_result"]["rewards"]["reward"]
        if reward != float(item["regrade_reward"]) or receipt["exception_info"] is not None:
            raise ValueError(f"Summary/receipt mismatch or failed run at {member}")
        if not receipt["task_name"].endswith("/" + task):
            raise ValueError(f"Task mismatch at {member}")
        _, fix_pr = PANEL[task]
        rows.append({
            "task_id": task, "fix_pr": fix_pr, "trial_id": item["trial"], "job_id": item["job"],
            "upstream_regrade_id": receipt["id"], "configuration": item["submission"],
            "candidate_label": item["version"], "candidate_base_sha": BASE_SHA,
            "recorded_reward": int(item["recorded_reward"]), "candidate_reward": int(reward),
            "exit_code": int(item["rc"]), "run_wall_seconds": int(item["seconds"]),
            "verifier_wall_seconds": float(item["verifier_seconds"]),
            "load_1m_at_start": float(item["load1_start"]), "load_1m_at_end": float(item["load1_end"]),
            "started_at_utc": receipt["started_at"], "finished_at_utc": receipt["finished_at"],
            "source_url": f"https://github.com/harbor-framework/terminal-bench/pull/{fix_pr}",
            "receipt_member": member, "evidence": "recomputed_from_contributor_candidate_receipts",
        })
    ids = [(r["trial_id"], r["candidate_label"]) for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Candidate run is duplicated")
    return rows, controls


def bot_regrade(comment):
    body = comment["body"]
    stable = re.search(r"no reward changes across (\d+) regraded trials", body)
    changed = re.search(r"(\d+) of (\d+) rewards changed", body)
    directions = re.search(r"▲\s*(\d+)\s*·\s*▼\s*(\d+)", body)
    job_count = re.search(r"Harbor jobs \((\d+)\)", body)
    if stable:
        total, gains, losses = int(stable[1]), 0, 0
    elif changed and directions:
        total = int(changed[2])
        gains, losses = map(int, directions.groups())
        if gains + losses != int(changed[1]):
            raise ValueError("Conflicting regrade counts")
    else:
        raise ValueError(f"Regrade summary not recognized: {comment['html_url']}")
    return {"source_url": comment["html_url"], "posted_utc": comment["created_at"],
            "trial_comparisons": total, "score_gains": gains, "score_losses": losses,
            "source_jobs": int(job_count[1]) if job_count else None}


def pr_maintenance(pr):
    pr_data = json.loads(fetch(f"{REPO}/pulls/{pr}"))
    def page(endpoint):
        result = json.loads(fetch(f"{REPO}/{endpoint}?per_page=100"))
        if len(result) >= 100:
            raise ValueError(f"Pagination needed: {endpoint}")
        return result

    comments = [r for r in page(f"issues/{pr}/comments") if r["created_at"] < CUTOFF]
    requests = [r["html_url"] for r in comments if r["user"]["type"] == "User"
                and re.match(r"^/regrade(?:\s|$)", r["body"].strip(), re.IGNORECASE)]
    summaries = [bot_regrade(r) for r in comments if r["user"]["login"] == "github-actions[bot]"
                 and "**Regrade Results**" in r["body"]]
    reviews = [r for r in page(f"pulls/{pr}/reviews") if r["user"]["type"] == "User"
               and r["submitted_at"] and r["submitted_at"] < CUTOFF]
    return {"pr": pr, "source_url": pr_data["html_url"], "created_at_utc": pr_data["created_at"],
            "merged_at_utc": pr_data["merged_at"], "merge_sha": pr_data["merge_commit_sha"],
            "pr_commits": pr_data["commits"], "files_changed": pr_data["changed_files"],
            "explicit_regrade_commands": requests, "bot_result_comments": summaries,
            "user_account_review_records": [{"url": r["html_url"], "state": r["state"],
                                             "submitted_at_utc": r["submitted_at"]} for r in reviews]}


def compare_scoring_files(setup, prs):
    by_pr = {record["pr"]: record["merge_sha"] for record in prs}
    checks = {}
    for task, (path, label, key) in FILES.items():
        _, fix_pr = PANEL[task]
        checks[task] = {}
        for role, sha, worktree in (("base", BASE_SHA, "tb-main"),
                                    ("merged_correction", by_pr[fix_pr], label),
                                    ("released_4_1", FINAL_SHA, label)):
            prefix = re.search(rf"^{worktree} head={BASE_SHA} .*?{key}=([0-9a-f]{{16}})", setup, re.M)
            url = f"https://raw.githubusercontent.com/harbor-framework/terminal-bench/{sha}/tasks/{task}/{path}"
            digest = hashlib.sha256(fetch(url)).hexdigest()
            if not prefix or not digest.startswith(prefix[1]):
                raise ValueError(f"Upstream receipt and immutable scoring file disagree: {url}")
            checks[task][role] = {"source_url": url, "sha256": digest, "receipt_sha256_prefix": prefix[1]}
    return checks


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, required=True, help="Local download cache outside tracked output")
    cli.add_argument("--output", type=Path, default=ROOT / "evidence")
    args = cli.parse_args()
    with read_archive(args.cache) as archive:
        rows, controls = ordinary_receipts(archive)
        setup = archive.extractfile("n14-receipts/vm/setup.log").read().decode()
        patch_hashes = {m.name: hashlib.sha256(archive.extractfile(m).read()).hexdigest()
                        for m in archive if m.isfile() and m.name.startswith("n14-receipts/patches/")}
    task_totals = {}
    for task in PANEL:
        records = [r for r in rows if r["task_id"] == task]
        seconds = [r["verifier_wall_seconds"] for r in records]
        task_totals[task] = {"regrade_attempts": len(records),
                             "unique_ordinary_trials": len({r["trial_id"] for r in records}),
                             "candidate_rewards_by_run": dict(Counter(r["candidate_reward"] for r in records)),
                             "verifier_wall_seconds_sum": round(sum(seconds), 1),
                             "verifier_wall_seconds_median": statistics.median(seconds),
                             "verifier_wall_seconds_min": min(seconds), "verifier_wall_seconds_max": max(seconds)}

    prs = [pr_maintenance(pr) for pr in (2134, 2302, 2472, 2473)]
    report = {
        "scope": "Two purposive mechanism cases. Public external work. Zero local verifier executions in this extraction.",
        "source_url": ARCHIVE, "archive_sha256": DIGEST, "base_sha": BASE_SHA,
        "candidate_patch_sha256": patch_hashes, "summary_member": "n14-receipts/results.tsv",
        "scoring_file_checks": compare_scoring_files(setup, prs),
        "timing_cost_source_member": "n14-receipts/RUN.md", "evidence": "recomputed unless explicitly marked reported",
        "labels": "mainA and mainC are contributor patch candidates on the stated base. Their task-scoped patch hashes do not establish equivalence of the complete environment to released V2.",
        "cohorts": "FPGA: all 117 previously passing leaderboard artifacts. Embedding: 5 previously identified affected IDs, two single-task attempts apiece; not the full 112 or the full 13 affected IDs.",
        "task_totals": task_totals, "controls_from_upstream_summary": controls,
        "contributor_cost_reported": {"currency": "USD", "combined_list_price_estimate": 1.67,
                                      "billing_record": "unknown", "human_hours": "unknown",
                                      "breakdown_description": "0.70 h of n2-standard-32, 0.71 h of n2-standard-16, plus estimated disk cost. Costs cover both tasks including controls.",
                                      "rates_per_machine_hour": {"n2-standard-32": 1.554, "n2-standard-16": 0.777}},
        "aggregation_limits": "Summed run/verifier wall seconds may overlap on the same VM. They are neither billed wall time nor CPU time. Reviews and commits count events, not labor hours. Bot comparisons may reuse the same trial or older historical baselines; do not add them to candidate scoring observations.",
        "pr_snapshot": {"event_cutoff_exclusive": CUTOFF, "review_state_note": "Event timestamps restricted to the interval; review states reflect the public API at extraction.",
                        "prs": prs},
    }
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "corrective_candidate_receipts.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: (r["task_id"], r["trial_id"], r["candidate_label"])))
    (args.output / "panel_maintenance.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
