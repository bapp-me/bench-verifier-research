"""Summarize per-response source reviews, preserving the historical scores."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path


EXPERIMENT = Path(__file__).resolve().parents[1]
PREVIOUS = EXPERIMENT.parent / "02-semantic-defects"
ARMS = ("D2", "E")


def lines(path):
    return [json.loads(line) for line in path.read_bytes().splitlines() if line.strip()]


def summarize(raw):
    plan = json.loads((PREVIOUS / "formal_plan.json").read_bytes())["cases"]
    historical = json.loads((PREVIOUS / "formal_results.json").read_bytes())["cases"]
    cards = {r["case_id"]: r for r in lines(PREVIOUS / "formal_reference_cards.jsonl")}
    cases = {r["id"]: r for r in plan}
    rows = [r for file in sorted(EXPERIMENT.glob("review_*.jsonl")) for r in lines(file)]
    keys = {(row["case_id"], row["condition"]) for row in rows}
    if len(keys) != len(rows) or keys != {(item, arm) for item in cases for arm in ARMS}:
        raise ValueError("Incomplete or duplicated historical reviews")
    sufficiency = {r["case_id"]: r for r in lines(EXPERIMENT / "sufficiency.jsonl")}
    if set(sufficiency) != {i for i in cases if cards[i]["classification"] == "defect"}:
        raise ValueError("Incomplete evidence sufficiency review")
    rates, stages, adequate = defaultdict(Counter), defaultdict(Counter), defaultdict(list)
    open_counts, concepts, divergent, nonhits_with_confirmed = Counter(), defaultdict(set), [], []
    by_case = defaultdict(dict)
    for row in rows:
        case_id, arm = row["case_id"], row["condition"]
        score = historical[case_id]["arms"][arm]["strict_root"]
        case, card = cases[case_id], cards[case_id]
        if row["task_id"] != case["task"] or (card["classification"] == "defect" and row["original_grounded"] != score):
            raise ValueError(f"Historical result or source task differs for {case_id}/{arm}")
        if raw:
            for part in ("first", "final"):
                payload = (raw / case_id / arm / f"{part}.json").read_bytes()
                if hashlib.sha256(payload).hexdigest() != row[f"{part}_receipt_sha256"]:
                    raise ValueError(f"Historical {part} receipt changed for {case_id}/{arm}")
        focal = row["focal_review"]
        confirmed = False
        for finding in row["other_findings"]:
            status = finding["status"]
            if status not in {"confirmed", "risk", "unsupported", "unresolved"} or not finding["evidence"].strip():
                raise ValueError(f"Invalid nonfocal review for {case_id}/{arm}")
            open_counts[status] += 1
            concepts[case_id, finding["key"]].add(status)
            confirmed |= status == "confirmed"
        if card["classification"] != "defect":
            if focal != "control":
                raise ValueError(f"Control misclassified for {case_id}/{arm}")
            continue
        if focal not in ("hit", "miss", "uncertain"):
            raise ValueError(f"Invalid defect classification for {case_id}/{arm}")
        by_case[case_id][arm] = focal
        old = "uncertain" if score is None else "hit" if score else "miss"
        for level in ("all", case["benchmark"]):
            rates[(level, arm)][f"historical_{old}"] += 1
            rates[(level, arm)][f"review_{focal}"] += 1
            if focal == "miss":
                stages[(level, arm)].update(row["stages"] or ["Undetermined"])
        if focal != old:
            divergent.append(dict(case_id=case_id, task=case["task"], condition=arm, old=old, review=focal))
        if focal == "miss":
            adequate[sufficiency[case_id]["sufficiency"]].append([case_id, arm])
            if confirmed:
                nonhits_with_confirmed.append([case_id, arm])
    statuses = ("confirmed", "risk", "unsupported", "unresolved")
    mixed = [[i, k, sorted(v)] for (i, k), v in sorted(concepts.items()) if len(v) > 1]
    return {
        "scope": {"tasks": len(cases), "responses": len(rows), "defect_responses": len(by_case) * 2},
        "rates": {f"{scope}/{arm}": v for (scope, arm), v in sorted(rates.items())},
        "observed_stages_among_reviewed_misses": {f"{scope}/{arm}": v for (scope, arm), v in sorted(stages.items())},
        "by_case_paired": dict(Counter(f'{r["D2"]}/{r["E"]}' for r in by_case.values())),
        "focal_disagreements": sorted(divergent, key=lambda r: (r["case_id"], r["condition"])),
        "misses_by_material_sufficiency": dict(adequate),
        "misses_with_other_confirmed": nonhits_with_confirmed,
        "open_issue_mentions": open_counts,
        "unique_concepts_by_status": {s: sum(s in observed for observed in concepts.values()) for s in statuses},
        "distinct_concepts_across_statuses": len(concepts),
        "cross_status_concepts": mixed,
        "deduplication": "Within task by reviewed mechanism. A concept can have different degrees of support in different answers.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, help="Optional Experiment 02 audit directory containing per-case receipts")
    parser.add_argument("--output", type=Path, required=True)
    opts = parser.parse_args()
    result = summarize(opts.raw)
    opts.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
