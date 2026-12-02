"""Recompute the two purposive case panels from Northset's public ordinary-trial receipts."""

import argparse
import csv
import hashlib
import io
import json
import subprocess
import tarfile
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ISSUE = "https://github.com/harbor-framework/terminal-bench/issues/2256"
GITHUB = "https://github.com/harbor-framework/terminal-bench"
TASKS = ("embedding-drift-monitor", "retro-console-soc")
INITIAL = dict(zip(TASKS, (2134, 2302)))
FIX = dict(zip(TASKS, (2473, 2472)))
V400 = "452bf305c6daa62fc59061d22133a7cbc7c1572e"
V410 = "4070d6cef56a7d20cb5dc98d5e10ada88a6b9440"
EARLY1 = "2c22157c0e5359334adc48d845cc60a08bc14480"
EARLY2 = "06a92e790027045921482f2acd23f3fa598ffe38"
LATE = "9d2b28b4e6b76369d02a4ac39815f9e8f1c1262e"
TIMEOUT_VARIANT_C = "b2b39e12273bc6799474571bfcb4894928e6041d"
NESTED_FIXCHECK = "northset-tb41-update/fixcheck/northset-tb41-fixcheck.tar.gz"
NESTED_HASH = "3eecab9184cf04a91dcab0e795325cab55dd0bbe05ac169f902d43494f280e83"
PATCHES = {
    2134: "fb107622e773f7efb75042d08991d55b93640b58",
    2473: "2daf480276b22c40c5c2e2301c7ac3096bca83a9",
    2302: "7dcecbd7e5427bec70b013da5549667ceaace041",
    2472: "2794f06ad44ab2dd061e0d550a4e99152b218b8e",
}

# The first two hashes were published by the contributor. The release bundle
# hash is our pin on the downloaded bytes. Each table uses an allow-listed member.
BUNDLES = {
    "oct_batch1": ("34160492/northset-tb41-preregrade-final", "northset-tb41-preregrade",
                   "16b7f4b7e9585fd8821c575275b0f10310be181bb9565e8340e68474f1bad3a9", 6512341190, "2026-10-30T01:04:23Z"),
    "oct_batch2": ("34175506/northset-tb41-update", "northset-tb41-update",
                   "9fb3f2f12f962f88bca7272d4fb4740a2747eaa6823ce82dadf483c5afd7d90d", 6520025471, "2026-10-30T10:00:33Z"),
    "nov_release": ("34374446/northset-tb41-release-regrade", "northset-tb41-release-regrade",
                    "c1d2708e927f70aaf3615ebe352c6b79c0335e133c92c06fd6d09134f2e95b68", 6632002242, "2026-11-04T13:33:50Z"),
}


def source_info(batch):
    path, _, digest, comment, published = BUNDLES[batch]
    return {
        "url": f"https://github.com/user-attachments/files/{path}.tar.gz",
        "sha256": digest, "source_url": f"{ISSUE}#issuecomment-{comment}",
        "published_utc": published,
    }


def get_bundle(batch, cache):
    meta = source_info(batch)
    path = cache / meta["url"].split("/")[-1]
    if not path.exists():
        with urllib.request.urlopen(meta["url"], timeout=60) as response:
            payload = response.read(20_000_001)
        if hashlib.sha256(payload).hexdigest() != meta["sha256"]:
            raise ValueError(f"Unexpected attachment: {batch}")
        path.write_bytes(payload)
    if hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
        raise ValueError(f"Unexpected cached attachment: {batch}")
    return tarfile.open(path, "r:gz")


def read_table(bundle, batch, relative):
    name = f"{BUNDLES[batch][1]}/{relative}"
    return read_member_table(bundle, name)


def read_member_table(bundle, name):
    member = bundle.getmember(name)
    if not member.isfile() or member.size > 8_000_000:
        raise ValueError(name)
    with bundle.extractfile(member) as stream:
        return list(csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8"), delimiter="\t"))


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"Empty data: {path}")
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def classify(reward, exit_code, error):
    if exit_code != "0" or error:
        return "error"
    if reward in {"1", "1.0"}:
        return "pass"
    if reward in {"0", "0.0"}:
        return "fail"
    return "unscored"


def git_tree_snapshot(upstream):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(upstream), *args], text=True).strip()

    result = []
    for task in TASKS:
        initial, fix = PATCHES[INITIAL[task]], PATCHES[FIX[task]]
        refs = {"initial_parent": git("rev-parse", f"{initial}^1"), "initial_merge": initial,
                "fix_parent": git("rev-parse", f"{fix}^1"), "fix_merge": fix,
                "v4.0.0": V400, "oct_batch1": EARLY1, "oct_batch2": EARLY2,
                "nov_first_pass": LATE, "v4.1.0": V410}
        for label, sha in refs.items():
            prefix = f"tasks/{task}/"
            entries = git("ls-tree", sha, prefix + "tests", prefix + "environment",
                          prefix + "task.toml", prefix + "instruction.md")
            objects = {}
            for line in entries.splitlines():
                meta, path = line.split("\t", 1)
                objects[path.removeprefix(prefix)] = meta.split()[2]
            if set(objects) != {"tests", "environment", "task.toml", "instruction.md"}:
                raise ValueError(f"Incomplete task tree: {task} {sha}")
            result.append({"task_id": task, "stage": label, "commit_sha": sha, **objects,
                           "source_url": f"{GITHUB}/tree/{sha}/tasks/{task}"})
    return result


def recompute(bundles, out, corrective_receipts):
    frame = read_table(bundles["oct_batch2"], "oct_batch2", "coverage/hub_population.tsv")
    frame = [r for r in frame if r["task"] in TASKS and r["reward"] and float(r["reward"]) == 1]
    by_id = {r["trial"]: r for r in frame}
    by_alias = {r["repo_trial_id_same_name"]: r for r in frame if r["repo_trial_id_same_name"]}
    if len(by_id) != len(frame) or len(by_alias) != sum(bool(r["repo_trial_id_same_name"]) for r in frame):
        raise ValueError("Nonunique published trial crosswalk")
    runs = []
    per_trial = defaultdict(dict)

    def add(r, batch, member, sha, run, score, rc, error, seconds, load, lane):
        trial = r["trial"]
        match = by_id.get(trial) or by_alias.get(trial)
        if not match or match["task"] != r["task"]:
            raise ValueError(f"Unmatched trial: {trial}")
        alias = match["trial"] != trial
        job = r.get("job", match["job"])
        if job != match["repo_job" if alias else "job"]:
            raise ValueError(f"Ambiguous job link: {trial}")
        outcome = classify(score, rc, error)
        key = (lane, run)
        scores = per_trial[match["trial"]]
        if key in scores:
            raise ValueError(f"Duplicate observation: {trial} {key}")
        scores[key] = outcome
        runs.append({
            "task_id": match["task"], "leaderboard_trial_id": match["trial"],
            "leaderboard_job_id": match["job"], "source_trial_id": trial, "source_job_id": job,
            "join_basis": "publisher_same_name_crosswalk" if alias else "exact_id",
            "model": match["model"], "harness": match["agent"], "effort": match["effort"],
            "historical_score": match["reward"], "bundle": batch, "bundle_member": member,
            "lane": lane, "run": run, "commit_sha": sha, "score_raw": score or "NA",
            "exit_code": rc or "NA", "error": error or "none", "observed": outcome,
            "wall_seconds": seconds or "NA", "load1_start": load or "NA",
        })

    specs = [("oct_batch1", "results.tsv", EARLY1), ("oct_batch2", "lr41x/results.tsv", EARLY2),
             ("nov_release", "first-pass-results.tsv", LATE)]
    for batch, member, main in specs:
        for r in read_table(bundles[batch], batch, member):
            if r["task"] not in TASKS or float(r["recorded_reward"]) != 1:
                continue
            run = r.get("version") or r["run_kind"]
            if r.get("counted", "yes") != "yes":
                continue
            add(r, batch, member, V400 if run.startswith("v400") else main, run,
                r.get("regrade_reward", r.get("reward")), r.get("rc", r.get("exit_status")),
                r["error"], r["seconds"], r.get("load1_start"), batch)

    # Same-VM timeout probes on historical, deliberately selected *ordinary*
    # submissions. A contributor's diagnostic variant is not the emitted release.
    with bundles["oct_batch2"].extractfile(NESTED_FIXCHECK) as stream:
        packed = stream.read()
    if hashlib.sha256(packed).hexdigest() != NESTED_HASH:
        raise ValueError("Wrong same-VM diagnostic payload")
    table_name = "hjf-receipts/results.tsv"
    with tarfile.open(fileobj=io.BytesIO(packed), mode="r:gz") as inside:
        for r in read_member_table(inside, table_name):
            if r["task"] != "embedding-drift-monitor":
                continue
            run = r["version"]
            if run not in ("C-1", "C-2", "main-samevm-1", "main-samevm-2"):
                raise ValueError(run)
            sha = TIMEOUT_VARIANT_C if run.startswith("C-") else EARLY1
            add(r, "oct_batch2", f"{NESTED_FIXCHECK}!{table_name}", sha, run, r["regrade_reward"],
                r["rc"], r["error"], r["seconds"], r["load1_start"], "oct_same_vm")
    member = "release-confirmation.tsv"
    for r in read_table(bundles["nov_release"], "nov_release", member):
        if r["task"] not in TASKS or r["trial"] not in by_id:
            continue
        for tag, sha in (("v4.0.0", V400), ("v4.1.0", V410)):
            field = tag + "_package_"
            add(r, "nov_release", member, sha, r[field+"run"], r[field+"reward"],
                r[field+"exit"], r[field+"error"], None, r[field+"load"], "nov_packages")

    runs.sort(key=lambda r: (r["task_id"], r["leaderboard_trial_id"], r["lane"], r["run"]))
    write_csv(out/"panel_receipt_runs.csv", runs)
    # The PR attachment and #2256 use different UUIDs in some archived jobs.
    # Preserve this distinction; the crosswalk does not hash-verify the sources.
    canonical = {r["source_trial_id"]: r["leaderboard_trial_id"] for r in runs}
    candidates = defaultdict(dict)
    with corrective_receipts.open(encoding="utf-8", newline="") as file:
        for r in csv.DictReader(file):
            trial = canonical[r["trial_id"]]
            if by_id[trial]["task"] != r["task_id"] or r["candidate_label"] in candidates[trial]:
                raise ValueError(f"Ambiguous corrective-candidate row: {trial}")
            candidates[trial][r["candidate_label"]] = classify(r["candidate_reward"], r["exit_code"], "")
    pairs = []
    for trial, r in sorted(by_id.items(), key=lambda it: (it[1]["task"],it[0])):
        records = per_trial[trial]
        early_lanes = [b for b in ("oct_batch1","oct_batch2") if (b,"main-1") in records]
        if len(early_lanes) != 1 or ("nov_release", "main-1") not in records:
            raise ValueError(f"Incomplete or overlapping pass cohort: {trial}")
        lane = early_lanes[0]
        def state(label, run):
            return records.get((label,run),"NA")
        oct_states = [state(lane,run) for run in ("main-1","main-2","v400-1","main-3")]
        matched = oct_states[:3] == ["fail","fail","pass"]
        nov_states = [state("nov_release", f"main-{i}") for i in range(1,4)]
        pairs.append({"task_id":r["task"],"leaderboard_trial_id":trial, "leaderboard_job_id":r["job"],
                      "model":r["model"],"harness":r["agent"],"effort":r["effort"],
                      "october_batch":lane, "historical_score": r["reward"],
                      "oct_first":oct_states[0],"oct_repeat":oct_states[1],"oct_v400_control":oct_states[2],
                      "oct_quiet_repeat":oct_states[3],"oct_two_fails_with_valid_control":str(matched).lower(),
                      "oct_same_vm_original_first":state("oct_same_vm","main-samevm-1"),
                      "oct_same_vm_original_second":state("oct_same_vm","main-samevm-2"),
                      "oct_same_vm_variant_first":state("oct_same_vm","C-1"),
                      "oct_same_vm_variant_second":state("oct_same_vm","C-2"),
                      "corrective_pr_mainA_1":candidates[trial].get("mainA-1","NA"),
                      "corrective_pr_mainC_1":candidates[trial].get("mainC-1","NA"),
                      "corrective_pr_mainC_2":candidates[trial].get("mainC-2","NA"),
                      "nov_first":nov_states[0],"nov_repeat":nov_states[1],"nov_quiet_repeat":nov_states[2],
                      "nov_v400_control":state("nov_release","v400-1"),
                      "nov_v400_second_control":state("nov_release","v400-2"),
                      "nov_v400_published_package":state("nov_packages","rel40-1"),
                      "nov_v410_published_package":state("nov_packages","rel41-1"),
                      "reuse_history":"reused_for_maintenance", "evidence_level":"recomputed_from_published"})
    write_csv(out/"panel_receipt_pairs.csv", pairs)

    capacities = []
    for row in runs:
        if row["task_id"] != "retro-console-soc" or row["bundle"] != "oct_batch1":
            continue
        trial, run = row["source_trial_id"], row["run"]
        path = f"{BUNDLES['oct_batch1'][1]}/receipts/retro-console-soc/{trial}/{run}/verifier/pnr_report.json"
        try:
            member = bundles["oct_batch1"].getmember(path)
        except KeyError:
            continue
        if not member.isfile() or member.size > 2_000_000:
            raise ValueError(path)
        with bundles["oct_batch1"].extractfile(member) as stream:
            used = json.load(stream)["utilization"]["TRELLIS_COMB"]["used"]
        capacities.append({"leaderboard_trial_id":row["leaderboard_trial_id"],"source_trial_id":trial,
                           "task_id":"retro-console-soc","commit_sha":row["commit_sha"],"run":run,
                           "placed_logic_cells":used,"exceeds_12000":str(used>12000).lower(),
                           "bundle":"oct_batch1","member":path})
    write_csv(out/"panel_fpga_resource_measurements.csv", capacities)

    summary = {"sources":{b:source_info(b) for b in BUNDLES}, "by_task":{}}
    for task in TASKS:
        cohort = [p for p in pairs if p["task_id"]==task]
        matched = [p for p in cohort if p["oct_two_fails_with_valid_control"]=="true"]
        late = {k:dict(Counter(p[k] for p in cohort)) for k in
                ["nov_first","nov_repeat","nov_quiet_repeat","nov_v410_published_package"]}
        reports = [r for r in runs if r["task_id"]==task]
        summary["by_task"][task] = {
            "distinct_recorded_passes":len(cohort),
            "october_by_batch":{batch:{"passes_in_frame":sum(p["october_batch"]==batch for p in cohort),
                "two_fails_with_clean_v400_control":sum(p["october_batch"]==batch for p in matched)}
                for batch in ("oct_batch1","oct_batch2")},
            "october_controlled_cases_with_quiet_pass":sum(p["oct_quiet_repeat"]=="pass" for p in matched),
            "october_controlled_cases_passing_another_original_run":sum(
                "pass" in [p["oct_quiet_repeat"],p["oct_same_vm_original_first"],p["oct_same_vm_original_second"]]
                for p in matched),
            "october_controlled_cases_passing_variant_C":sum(p["oct_same_vm_variant_first"]=="pass" for p in matched),
            "october_controlled_cases_passing_tested_correction_candidates":sum(
                any(p[k]=="pass" for k in ("oct_same_vm_variant_first", "corrective_pr_mainA_1","corrective_pr_mainC_1"))
                for p in matched),
            "november":late,
            "nov_clean_pass_in_any_main_attempt_among_october_controlled_cases":sum(
                "pass" in [p[k] for k in ("nov_first","nov_repeat","nov_quiet_repeat")] for p in matched),
            "nov_clean_pass_in_any_main_attempt_among_all":sum(
                "pass" in [p[k] for k in ("nov_first","nov_repeat","nov_quiet_repeat")] for p in cohort),
            "source_ids_linked_only_by_publisher_crosswalk":len({r["source_trial_id"] for r in reports
                                                                 if r["join_basis"]!="exact_id"}),
            "upstream_run_count_by_lane":dict(Counter(r["lane"] for r in reports)),
            "task_seconds_sum_where_recorded_by_lane":{
                lane:sum(int(r["wall_seconds"]) for r in reports if r["lane"]==lane)
                for lane in ("oct_batch1","oct_batch2","oct_same_vm","nov_release")
                if any(r["lane"] == lane for r in reports)},
            "local_verifier_executions":0, "independent_correctness_adjudications":0,
        }
    (out/"panel_receipt_summary.json").write_bytes((json.dumps(summary,indent=2)+"\n").encode())


def main():
    from contextlib import ExitStack
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--upstream", type=Path, required=True, help="Git repository with the frozen Terminal-Bench commits")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--corrective-receipts", type=Path, default=ROOT / "evidence" / "corrective_candidate_receipts.csv",
                        help="Paired PR-attachment records generated by recompute_maintenance.py")
    args = parser.parse_args()
    args.cache_dir.mkdir(parents=True, exist_ok=True)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        archives={b:stack.enter_context(get_bundle(b,args.cache_dir)) for b in BUNDLES}
        recompute(archives,args.output_dir,args.corrective_receipts)
    write_csv(args.output_dir/"panel_version_objects.csv", git_tree_snapshot(args.upstream))


if __name__=="__main__":
    main()
