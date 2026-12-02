"""Fetch the two *original* ordinary outputs named in PR #2455's public regrade.

From the experiment directory:
    python scripts/session_window_fetch.py --cache <private-cache>/session-window-calibration

The archive contains third-party material. Only its hashed manifest and trial
metadata are written into this repository. Acquisition never executes its files.
"""
import argparse
import csv
from pathlib import Path

from fetch_ordinary_artifacts import ROOT, SPEC, acquisition, request_json


SOURCE = "https://github.com/harbor-framework/terminal-bench/pull/2455#issuecomment-6596694746"
ORIGINALS = (
    ("542367e9-c4ae-5255-ab76-4c9045749e8e", "12ddec39-5591-579b-bc6f-1d39e8115c42"),
    ("67472e26-b1ec-5f01-9cd8-85e1188af1c8", "2dfd40bf-f20e-5dcd-aff1-6b6f3bfd77ad"),
)


def fetch(cache):
    if cache.resolve().is_relative_to(ROOT.parents[1]):
        raise ValueError("Store third-party archives outside the repository.")
    task = "session-window-debug"
    # The ordinary Harbor trial capture manifest declares this directory as the
    # final app product. The second mount, /logs/artifacts, is not graded code.
    SPEC[task] = ["/app/app"]
    with (ROOT / "candidate_manifest.csv").open(encoding="utf-8-sig", newline="") as candidates:
        candidate = next(row for row in csv.DictReader(candidates) if row["pr"] == "2455" and row["task_id"] == task)
    results = []
    for job_id, trial_id in ORIGINALS:
        trial = request_json("/trials/" + trial_id)["trial"]
        job = request_json("/jobs/" + job_id)["job"]
        if trial["job_id"] != job_id or trial["task"]["name"] != "terminal-bench/session-window-debug":
            raise ValueError("Original trial metadata mismatch")
        score = (trial.get("rewards") or {}).get("reward")
        if score != 1 or not job.get("config", {}).get("agents"):
            raise ValueError("Cannot corroborate ordinary original job and score")
        base = {
            "panel": "published_calibration", "unit_id": candidate["unit_id"], "task_id": task,
            "trial_id": trial_id, "job_id": job_id, "original_score": score,
            "v0_commit_sha": candidate["parent_sha"], "known_use": "reused_public_pr_regrade",
            "selection_source": SOURCE,
        }
        row = acquisition(base, cache, {job_id: job}, descriptor_only_ids=set())
        if row["capture_status"] != "all_declared_ok" or row["extra_instructions_observed"] != "no_in_visible_fields":
            raise ValueError(f"Unusable ordinary capture {trial_id}: {row['data_status']}")
        results.append(row)
    out = ROOT / "evidence" / "session_window_artifacts.csv"
    out.parent.mkdir(exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    for row in results:
        print(row["trial_id"], row["archive_sha256"], row["product_files"], row["product_bytes"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    fetch(parser.parse_args().cache)
