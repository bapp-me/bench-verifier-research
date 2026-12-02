"""Freeze a score-stratified supplementary draw with no access to revised judgments."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

from fetch_frame import CHART_SHA256, CHART_URL
from session_window_fetch import ROOT, SOURCE


TASK = "session-window-debug"
SEED = 20261202
K = 3


def rank(row):
    key = f"{TASK}/{SEED}/{row['original_score']}/{row['trial_id']}"
    return hashlib.sha256(key.encode("ascii")).hexdigest()


def group(row):
    return (row["model"], row["harness"])


def initial_inclusion(counts, selected_group):
    """Chance that a given row is the first in one of the first three distinct groups."""
    total = sum(counts.values())
    chance = 1 / total
    for g, n in counts.items():
        if g == selected_group:
            continue
        chance += (n / total) / (total - n)
        for h, m in counts.items():
            if h not in (g, selected_group):
                chance += (n / total) * (m / (total - n)) / (total - n - m)
    return chance


def draw(frame_path):
    with (ROOT / "evidence/session_window_artifacts.csv").open(newline="", encoding="utf-8-sig") as f:
        named = list(csv.DictReader(f))
    excluded = {r[col] for r in named for col in ("trial_id", "archive_trial_id")}
    frame_bytes = frame_path.read_bytes()
    full = [r for r in json.loads(frame_bytes) if r["task_id"] == TASK]
    allowed = {"task_id", "trial_id", "job_id", "original_score", "model", "harness", "effort", "config_index"}
    assert len(full) == len({r["trial_id"] for r in full}) == 175
    assert all(set(r) == allowed for r in full)
    design = {
        "task_id":TASK, "unit_id":"pr2455-integration", "seed":SEED,
        "source":CHART_URL, "source_sha256":CHART_SHA256,
        "original_only_frame_sha256": hashlib.sha256(frame_bytes).hexdigest(),
        "calibration_source":SOURCE, "excluded_hub_and_archive_ids":sorted(excluded),
        "excluded_ids_present_in_frame":sorted(excluded & {r["trial_id"] for r in full}),
        "frame_size":len(full), "panel":"ordinary_followup",
        "selection":"Within each original score sort SHA256(UTF8(session-window-debug/20261202/<score>/<trial_uuid>)). Take the first three distinct (model,harness) pairs. Seed, UUID, score and model identities are the only inputs.",
        "reserve_order":"All remaining rows in original-score stratum in hash order. No replacements for unfavorable or unchanged scores. Any access failure retains its original slot in the primary panel.",
        "inclusion_weight":"Inverse row probability for first selection under exchangeable random hash ranks. Each first distinct model/harness group is drawn proportional to its remaining group size, then a row is uniform within the group. Conditional on this original frame, not a claim of population representativeness. Reserve rows' weights describe original three-slot design only.",
        "repeat_rule":"Repeat flips twice if budget permits. For the unchanged audit, rank stable unchanged trial IDs by SHA256(UTF8(session-window-debug/20261202/unchanged-repeat/<trial_uuid>)) and take the first (one per task).",
        "known_use":"unknown; not one of the two named calibration submissions; earlier maintainer reuse cannot be ruled out.",
        "strata": {},
    }
    for score in (1, 0):
        rows = [r for r in full if r["original_score"] == score and r["trial_id"] not in excluded]
        counts = Counter(map(group, rows))
        if len(counts) < K:
            raise ValueError("Insufficient distinct model/harness pairs.")
        ordered = sorted(rows, key=rank)
        seen, selected, reserve = set(), [], []
        for row in ordered:
            key = group(row)
            p = initial_inclusion(counts, key)
            record = {**row, "draw_sha256": rank(row), "inclusion_probability":p, "design_weight":1/p}
            if len(selected)<K and key not in seen:
                seen.add(key)
                selected.append(record)
            else:
                reserve.append(record)
        assert abs(sum(n * initial_inclusion(counts, g) for g,n in counts.items()) - K)<1e-10
        design["strata"][str(score)] = {
            "n_before_exclusion":sum(r["original_score"]==score for r in full),
            "eligible":len(rows),"selected_n":K,
            "model_harness_cell_sizes":[{"model":g[0],"harness":g[1],"n":n} for g,n in sorted(counts.items())],
            "selected":selected,"reserve_order":[r["trial_id"] for r in reserve],
        }
    return design


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frame",type=Path)
    parser.add_argument("--output",type=Path,default=ROOT/"sources/session_window_followup_draw.json")
    args=parser.parse_args()
    data=draw(args.frame)
    raw=(json.dumps(data,indent=2,ensure_ascii=False)+"\n").encode()
    if args.output.exists() and args.output.read_bytes()!=raw:
        raise ValueError("Refusing to change existing frozen followup draw.")
    args.output.write_bytes(raw)
    for score,s in data["strata"].items():
        print(score,s["eligible"],[(r["trial_id"],r["model"]) for r in s["selected"]])
