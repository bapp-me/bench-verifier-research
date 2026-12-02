"""Summarize binary scores of fixed local artifacts without mixing CPU settings or upstream receipts."""
import csv
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
TRANSITIONS = (("v0", "v1"), ("v1", "v2"), ("v0", "v2"))


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def save(path, records):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def local_scores():
    by_trial = defaultdict(lambda: defaultdict(list))
    fingerprints = {}
    attempts = set()
    for filename, environment in (
        (ROOT / "replay_results.csv", None),
        (EVIDENCE / "session_window_local_runs.csv", "calibration"),
        (EVIDENCE / "session_window_followup_local_runs.csv", "cpuset_2,3"),
    ):
        for r in read(filename):
            condition = environment or r["cpu_affinity"]
            if r.get("image_source") not in (None, "", "official_git_context_local_build"):
                condition += "/" + r["image_source"]
            key = (r["task_id"], r["sample"], condition, r["trial_id"])
            fingerprint = (r["archive_sha256"], r["input_tar_sha256"])
            if not all(fingerprint) or fingerprints.setdefault(r["trial_id"], fingerprint) != fingerprint:
                raise ValueError(f"Unmatched input files for trial {r['trial_id']}")
            attempt = key + (r["version"].lower(), r["repeat"])
            if attempt in attempts:
                raise ValueError(f"Duplicate measurement: {attempt}")
            attempts.add(attempt)
            score = r["verifier_score"]
            accepted = r["run_status"] == "completed" and score in {"0", "1"}
            by_trial[key][r["version"].lower()].append(int(score) if accepted else None)
    for r in read(EVIDENCE / "cargo-replay-runs.csv"):
        if r["trial_id"] == "oracle":
            continue
        key = ("cargo-flight-dispatch", "ordinary_sample", "cargo_default", r["trial_id"])
        value = r["overall_score"]
        accepted = r["exit_code"] == "0" and value in {"0", "1", "0.0", "1.0"}
        by_trial[key][r["version"].lower()].append(int(float(value)) if accepted else None)
    return by_trial


def agreed(attempts):
    if not attempts or None in attempts or len(set(attempts)) != 1:
        return None
    return attempts[0]


def main():
    decisions = read(EVIDENCE / "adjudications.csv")
    truth = {r["trial_id"]: r["u_primary"] for r in decisions}
    if len(truth) != len(decisions) or not set(truth.values()).issubset({"0", "1", "?"}):
        raise ValueError("Unrecognized or duplicate independent judgment")
    details, groups = [], defaultdict(list)
    for (task, panel, condition, trial), versions in sorted(local_scores().items()):
        for old, new in TRANSITIONS:
            # Do not impute an execution from an identical tree, the published score,
            # an attempt under a different environment, or any later successful retry.
            a, b = versions.get(old, []), versions.get(new, [])
            if not a and not b:
                continue
            before, after = agreed(a), agreed(b)
            valid = before is not None and after is not None
            u = truth.get(trial, "?")
            if valid and before == after:
                verdict = "unchanged"
            elif valid and u in {"0", "1"}:
                verdict = {
                    (1, 0, 0): "corrected_fp", (1, 0, 1): "introduced_fn",
                    (0, 1, 1): "corrected_fn", (0, 1, 0): "introduced_fp",
                }[(before, after, int(u))]
            elif valid:
                verdict = "unknown_flip"
            elif not a or not b:
                verdict = "stage_not_run"
            else:
                verdict = "score_unavailable_or_discordant"
            key = (task, panel, condition, old + "_" + new)
            entry = dict(task_id=task, panel=panel, environment=condition, transition=key[-1],
                         trial_id=trial, from_attempts=len(a), to_attempts=len(b),
                         from_score=before if before is not None else "NA",
                         to_score=after if after is not None else "NA", u_primary=u,
                         both_repeated_and_agree=bool(valid and min(len(a), len(b)) > 1),
                         disposition=verdict)
            details.append(entry)
            groups[key].append(entry)
    metrics = []
    for (task, panel, condition, change), records in sorted(groups.items()):
        counts = Counter(r["disposition"] for r in records)
        n = len(records) - counts["stage_not_run"] - counts["score_unavailable_or_discordant"]
        net = counts["corrected_fp"] + counts["corrected_fn"] - counts["introduced_fp"] - counts["introduced_fn"]
        m = counts["unknown_flip"]
        metrics.append(dict(task_id=task, panel=panel, environment=condition, transition=change,
                            trials_with_either_stage=len(records), comparable_pairs=n,
                            both_repeated_and_agree=sum(r["both_repeated_and_agree"] for r in records),
                            stage_not_run=counts["stage_not_run"],
                            score_unavailable_or_discordant=counts["score_unavailable_or_discordant"],
                            unchanged=counts["unchanged"] if n else "NA",
                            corrected_fp=counts["corrected_fp"] if n else "NA",
                            corrected_fn=counts["corrected_fn"] if n else "NA",
                            introduced_fp=counts["introduced_fp"] if n else "NA",
                            introduced_fn=counts["introduced_fn"] if n else "NA",
                            unknown_flip=m if n else "NA",
                            net_lower_pp=round(100 * (net - m) / n, 4) if n else "NA",
                            net_upper_pp=round(100 * (net + m) / n, 4) if n else "NA"))
    if not details:
        raise ValueError("No local attempts found")
    save(EVIDENCE / "local_transitions.csv", details)
    save(EVIDENCE / "local_panel_metrics.csv", metrics)


if __name__ == "__main__":
    main()
