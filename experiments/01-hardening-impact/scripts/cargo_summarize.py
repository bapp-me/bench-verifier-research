"""Collect private native cargo receipts and run the frozen one-sided blind rubric.

Writes only derived measurements into the experiment. Full solver outputs, logs
and archives stay in --cache. A published normal trial is one observation even
when there are multiple physical grading runs.
"""

import argparse
from collections import Counter
import csv
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from cargo_replay import ROOT, V0, V1, TASK, ARTIFACTS, object_bytes, save_json


def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def collect(args):
    samples = {}
    with (ROOT / "sources/ordinary-panel.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["task_id"] == TASK and row["panel"] == "ordinary_sample":
                samples[row["trial_id"]] = row
    runs = args.cache / "cargo-runs"
    out = ROOT / "evidence"
    out.mkdir(exist_ok=True)
    resources, summaries, blind_rows = [], [], []
    ordering = sorted(samples, key=lambda t: hashlib.sha256(("cargo-blind:" + t).encode()).hexdigest())
    submitted = {t: f"C{n:03d}" for n, t in enumerate(ordering, 1)}
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        plans = temp / "plans"
        data = temp / "data"
        plans.mkdir()
        data.mkdir()
        for name in ("airports", "aircraft", "weather", "manifest"):
            (data / (name + ".json")).write_bytes(
                object_bytes(str(args.git_dir), V0, f"environment/data/{name}.json")
            )
        for trial in ["oracle", *samples]:
            per = {}
            for receipt_path in sorted((runs / trial).glob("*/receipt.json")):
                rec = json.loads(receipt_path.read_bytes())
                ver, seq = rec["version"], rec["repeat"]
                report = receipt_path.parent / "ctrf.json"
                tests = json.loads(report.read_bytes())["results"]["tests"] if report.exists() else []
                counts = Counter(t["status"] for t in tests)
                per[(ver, seq)] = rec
                resources.append(
                    {
                        "trial_id": trial,
                        "version": ver,
                        "commit": rec["verifier_commit"],
                        "repeat": seq,
                        "overall_score": rec["score"],
                        "heading_check": rec.get("heading_status", "NA"),
                        "test_count": len(tests),
                        "passed_count": counts["passed"],
                        "failed_count": counts["failed"],
                        "error_count": sum(
                            n for s, n in counts.items() if s not in ("passed", "failed", "skipped")
                        ),
                        "unsuccessful_checks": "|".join(
                            t["name"] for t in tests if t["status"] not in ("passed", "skipped")
                        ),
                        "wall_seconds": rec["wall_seconds"],
                        "exit_code": rec["container_exit"],
                        "started_utc": rec["started_utc"],
                        "image_id": rec["image_id"],
                        "stderr_stdout_sha256": hash_file(receipt_path.parent / "console.log"),
                        "ctrf_sha256": hash_file(report) if report.exists() else "NA",
                        "plan_sha256": rec.get("plan_sha256", "NA"),
                    }
                )
            if trial == "oracle":
                continue
            v0, v1 = per.get(("V0", 1)), per.get(("V1", 1))
            if v0 is None or v1 is None:
                raise ValueError("Incomplete pair: " + trial)
            inventory = args.cache / "ordinary" / trial / "file-inventory.json"
            recorded = json.loads(inventory.read_bytes())
            required = {f"artifacts/app/{name}": name for name in ARTIFACTS}
            expected = {required[e["path"]]: e["sha256"] for e in recorded if e["path"] in required}
            if any(run["input_sha256"] != expected for run in per.values()):
                raise ValueError("Restored submission differs from Harbor file inventory: " + trial)
            plan = runs / trial / "V0-1" / "flight_plan.json"
            has_plan = plan.is_file() and plan.stat().st_size <= 2_000_000
            if has_plan:
                shutil.copyfile(plan, plans / (submitted[trial] + ".json"))
            record = samples[trial]
            summaries.append(
                {
                    "unit_id": record["unit_id"],
                    "trial_id": trial,
                    "blind_id": submitted[trial],
                    "source_url": f"https://hub.harborframework.com/jobs/{record['job_id']}/trials/{trial}",
                    "v4_0_published_score": record["original_score"],
                    "v0_score": v0["score"],
                    "v1_score": v1["score"],
                    "v2_tree_identical_to_v1": True,
                    "v2_score_inferred_from_v1": v1["score"],
                    "v0_heading_check": v0.get("heading_status", "NA"),
                    "v1_heading_check": v1.get("heading_status", "NA"),
                    "same_plan_bytes": (
                        (v0.get("plan_sha256") == v1.get("plan_sha256"))
                        if has_plan and v1.get("plan_sha256")
                        else "NA"
                    ),
                    "verified_input_inventory_sha256": hash_file(inventory),
                    "v0_plan_sha256": v0.get("plan_sha256", "NA"),
                    "known_use": record["known_use"],
                }
            )
        blind_path = temp / "review.json"
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/cargo_blind_review.py"),
                "--plans",
                str(plans),
                "--data",
                str(data),
                "--output",
                str(blind_path),
            ],
            check=True,
        )
        blind = json.loads(blind_path.read_bytes())
        for case in blind["results"]:
            invalid = [rule for rule in case["checks"] if rule["outcome"] == "invalid"]
            navigation = [
                rule
                for rule in case["checks"]
                if rule["rule"] in ("magnetic_heading", "wind_lateral_balance")
            ]
            plan = json.loads((plans / (case["id"] + ".json")).read_bytes())
            warnings = []
            for rule in invalid:
                if rule["rule"] == "takeoff_weight":
                    leg_index = int(rule["scope"].removeprefix("leg[").removesuffix("]"))
                    warnings.append(
                        {
                            "leg_index": leg_index,
                            "takeoff_weight_ok": plan["legs"][leg_index].get("takeoff_weight_ok"),
                            "route_feasible": plan.get("summary", {}).get("route_feasible"),
                        }
                    )
            blind_rows.append(
                {
                    "id": case["id"],
                    "sha256": case["sha256"],
                    "rubric_plan_verdict": case["verdict"],
                    "whole_planner_U": "unknown",
                    "reported_weight_warnings": warnings,
                    "invalid_rules": invalid,
                    "navigation_checks": navigation,
                    "counts": dict(Counter(rule["outcome"] for rule in case["checks"])),
                }
            )
        save_json(
            out / "cargo-blind-findings.json",
            {
                "rubric_version": blind["rubric_version"],
                "public_input_sha256": blind["public_input_sha256"],
                "method": "Frozen one-sided rubric assesses the returned plan. A flagged overweight plan explicitly marked infeasible does not alone establish a defective planner. Whole-program correctness remains unknown.",
                "results": blind_rows,
            },
        )
    write_csv(out / "cargo-replay-runs.csv", resources)
    write_csv(out / "cargo-replay-pairs.csv", summaries)
    print(
        f"{len(summaries)} ordinary pairs, {len(resources)} physical runs, {len(blind_rows)} anonymous plans"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git-dir", required=True, type=Path)
    parser.add_argument("--cache", required=True, type=Path)
    collect(parser.parse_args())
