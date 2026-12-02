"""Freeze the ordinary-output panel before requesting submissions or new scores."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SEED = 20261202
TASKS = {
    "retro-console-soc": "pr2302-integration",
    "embedding-drift-monitor": "pr2134-integration",
    "cargo-flight-dispatch": "pr2533-heading-consistency",
    "distributed-dedup": "pr2535-performance-repeatability",
}
CALIBRATION = {
    "retro-console-soc": "8f0c064a-412b-42da-a701-6ced04d1bd70",
    "embedding-drift-monitor": "067d54a3-3328-45a3-a19d-f56f5f9002cb",
}


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def take_systematic(rows, k, task, score):
    """Equal first-order inclusion probability k/N within each score stratum."""
    if not k:
        return []
    ordered = sorted(rows, key=lambda r: (
        r["harness"], r["model"], r["effort"], digest(r["trial_id"])))
    n = len(ordered)
    start = int(digest(f"{SEED}/{task}/{score}"), 16) % n
    return [ordered[(i * n + start) // k] for i in range(k)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frame", type=Path)
    parser.add_argument("--catalog", type=Path, default=ROOT / "sources/published-calibration-ids.json")
    parser.add_argument("--output", type=Path, default=ROOT / "sources/ordinary-panel.csv")
    args = parser.parse_args()
    frame = json.loads(args.frame.read_bytes())
    catalog = json.loads(args.catalog.read_bytes())
    named = catalog["named_calibration_ids_by_task"]
    reused = catalog["exact_reused_trial_ids_by_task"]
    with (ROOT / "versions.csv").open(encoding="utf-8-sig", newline="") as file:
        v0 = {r["unit_id"]:r["commit_sha"] for r in csv.DictReader(file) if r["version"] == "V0"}
    records = []
    for task, unit in TASKS.items():
        candidates = [r for r in frame if r["task_id"] == task]
        assert len({r["trial_id"] for r in candidates}) == len(candidates) == 175
        excluded = set(named.get(task, []))
        by_score = {s: [r for r in candidates if r["original_score"] == s and r["trial_id"] not in excluded] for s in (1, 0)}
        k1 = min(8, len(by_score[1]))
        k0 = min(12 - k1, len(by_score[0]))
        k1 = min(12 - k0, len(by_score[1]))
        for score, k in [(1,k1),(0,k0)]:
            n = len(by_score[score])
            for row in take_systematic(by_score[score], k, task, score):
                records.append(dict(row, unit_id=unit, v0_commit_sha=v0[unit],
                    panel="ordinary_sample", stratum_n=n, stratum_k=k,
                    known_use="reused" if row["trial_id"] in reused.get(task, []) else "unknown"))
        control = CALIBRATION.get(task)
        if control:
            row = next(r for r in candidates if r["trial_id"] == control)
            assert control in excluded
            records.append(dict(row, unit_id=unit, v0_commit_sha=v0[unit],
                panel="published_calibration",stratum_n="NA",stratum_k="NA",known_use="reused"))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w",encoding="utf-8",newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    print(f"Frozen {len(records)} rows in {len(TASKS)} tasks, seed {SEED}.")


if __name__ == "__main__":
    main()
