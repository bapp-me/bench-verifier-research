"""Follow up the frozen six ordinary session-window trials in a separate panel.

Pass --cache, --work and --evidence. This uses the images validated in the
calibration panel. A stable changed score gets two further repeats per version
and a V2 diagnostic. One unchanged pair receives the same two repeat pairs.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import replay_paired as paired
from session_window_replay import TASK, V


def run_once(args, sample, version, repeat):
    trial = sample["trial_id"]
    directory = args.work / f"{TASK}-{trial}-{version}-{repeat}-affinity-2-3"
    receipt = directory / "receipt.json"
    if not receipt.exists():
        paired.score(SimpleNamespace(task=TASK, version=version, sample="ordinary_followup", cpuset=[2, 3],
                                     repeat=repeat, output=args.work, artifact=args.cache / trial))
    record = json.loads(receipt.read_bytes())
    return record


def aggregate(args, samples):
    rows, details = [], []
    for directory in sorted(args.work.glob(f"{TASK}-*")):
        receipt = directory / "receipt.json"
        if not receipt.exists():
            continue
        record = json.loads(receipt.read_bytes())
        trial = record["trial_id"]
        if trial not in samples:
            continue
        row = {k: record.get(k) for k in (
            "task_id", "trial_id", "version", "sha", "sample", "repeat", "image",
            "archive_sha256", "input_tar_sha256", "control_score", "verifier_score", "exit_code",
            "run_status", "wall_sec", "console_sha256", "source_url")}
        row["unit_id"] = "pr2455-integration"
        row["evidence"] = "locally_replayed"
        rows.append(row)
        ctrf = directory / "ctrf.json"
        if ctrf.exists():
            for item in json.loads(ctrf.read_bytes())["results"]["tests"]:
                details.append({k: row[k] for k in ("unit_id", "task_id", "trial_id", "version", "sha", "repeat", "source_url")}
                               | {"test_name": item["name"], "status": item["status"]})
    for name, data in (("local_runs", rows), ("checks", details)):
        if not data:
            continue
        with (args.evidence / f"session_window_followup_{name}.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=data[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("cache", "work", "evidence"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    paired.VERSIONS[TASK] = V
    paired.CONFIG[TASK] = ("bvr-session", 300, {"app"})
    with (args.evidence / "session_window_followup_artifacts.csv").open(encoding="utf-8-sig", newline="") as f:
        samples = {r["trial_id"]: r for r in csv.DictReader(f)}
    if len(samples) != 6:
        raise ValueError("Expected six frozen follow-up draws")
    changed, unchanged = [], []
    try:
        for trial, sample in samples.items():
            if (sample["capture_status"] != "all_declared_ok"
                    or sample["data_status"] != "captured_complete_unreplayed"):
                continue
            left, right = [run_once(args, sample, v, 1) for v in ("v0", "v1")]
            if left["run_status"] == right["run_status"] == "completed":
                (changed if left["verifier_score"] != right["verifier_score"] else unchanged).append(trial)
        # Select one unchanged pair without reference to the observed score value.
        unchanged.sort(key=lambda trial: hashlib.sha256(("session-window-debug/20261202/unchanged-repeat/" + trial).encode()).digest())
        for trial in changed + unchanged[:1]:
            for repeat in (2, 3):
                for v in ("v0", "v1"):
                    run_once(args, samples[trial], v, repeat)
            if trial in changed:
                for repeat in (1, 2, 3):
                    run_once(args, samples[trial], "v2", repeat)
    finally:
        aggregate(args, samples)


if __name__ == "__main__":
    main()
