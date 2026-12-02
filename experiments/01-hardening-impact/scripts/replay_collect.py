"""Collect measured Docker receipts and per-check verdicts, without publishing raw agent output."""

import argparse
import csv
import hashlib
import json
from pathlib import Path


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts", type=Path, required=True, help="Blob-verified LF run directory only")
    parser.add_argument("--experiment", type=Path, required=True)
    args = parser.parse_args()
    trials, check_rows = [], []
    fields = ["task_id","unit_id","trial_id","archive_trial_id","identity_check","sample","version",
              "sha","repeat","cpu_limit","cpu_affinity","memory_mib","timeout_sec","image","image_source","archive_sha256",
              "input_tar_sha256","evidence","control_score","verifier_score","run_status","exit_code",
              "wall_sec","host_load1_before","host_load1_after","checks_reported","checks_passed",
              "checks_failed","output_sha256","source_url"]
    checks = ["task_id","unit_id","trial_id","version","sha","repeat","cpu_affinity","image_source",
              "check","verdict","error_kind"]
    for file in sorted(args.receipts.glob("*/receipt.json")):
        r = json.loads(file.read_bytes())
        folder = file.parent
        unit = {"embedding-drift-monitor":"pr2134-integration", "retro-console-soc":"pr2302-integration"}[r["task_id"]]
        if "run_status" not in r:
            raise ValueError(f"Incomplete infrastructure receipt {folder.name}")
        row = {k:r.get(k) for k in fields}
        row["unit_id"] = unit
        row["archive_trial_id"] = r.get("archive_trial_id",r["trial_id"])
        row["identity_check"] = r.get("identity_check","exact_trial_id")
        row["image_source"] = r.get("image_source","official_git_context_local_build")
        row["cpu_affinity"] = ",".join(map(str,r.get("cpu_affinity") or [])) or "quota_only"
        ctrf = folder/"ctrf.json"
        cases = json.loads(ctrf.read_bytes())["results"]["tests"] if ctrf.exists() else None
        row["checks_reported"] = len(cases) if cases is not None else None
        row["checks_passed"] = sum(c["status"]=="passed" for c in cases) if cases is not None else None
        row["checks_failed"] = sum(c["status"]=="failed" for c in cases) if cases is not None else None
        if ctrf.exists():
            row["output_sha256"] = hashlib.sha256(ctrf.read_bytes()).hexdigest()
        if row["run_status"] == "completed" and not cases:
            row["run_status"] = "score_without_complete_check_report"
        console = (folder/"console.log").read_bytes() if (folder/"console.log").is_file() else b""
        debug_call_error = b"Can't resolve function name" in console and b"$test$plusargs" in console
        for case in cases or []:
            check = {k:row[k] for k in checks if k in row}
            check["check"] = case["name"]
            check["verdict"] = case["status"]
            msg = str(case.get("message","")).lower()
            if case["status"] == "failed":
                check["error_kind"] = ("worker_timeout" if "timed out" in msg or "timeoutexpired" in msg
                                       else "other_check_failure")
                if (debug_call_error and r["task_id"] == "retro-console-soc"
                        and case["name"].split("::")[-1] in {"test_yosys_synthesis","test_ecp5_synthesis_and_pnr"}):
                    check["error_kind"] = "synthesis_rejects_simulation_debug_call"
            else:
                check["error_kind"] = ""
            check_rows.append(check)
        trials.append(row)
    write_csv(args.experiment/"replay_results.csv",fields,trials)
    write_csv(args.experiment/"logs/replay-checks.csv",checks,check_rows)
    print(f"Collected {len(trials)} trial/version/repeat/condition runs and {len(check_rows)} check observations.")


if __name__ == "__main__":
    main()
