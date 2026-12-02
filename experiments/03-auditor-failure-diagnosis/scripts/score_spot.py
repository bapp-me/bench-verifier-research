"""Compare the prespecified independent source checks with unchanged blind scores."""

import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path

import summarize_trial as stats
from run_trial import EXPERIMENT, runner, score


def collect(spot, report):
    plan = score.read_json(EXPERIMENT / "sensitivity_plan.json")["sample"]
    index = score.read_json(spot / "index.json")
    key = lambda r: (r["case_id"], r["group"], r["metric"])
    if len(index) != len(plan) or {key(r) for r in index} != {key(r) for r in plan}:
        raise ValueError("Answer linkage differs from the registered sample")
    reviews = {}
    for path in sorted(spot.glob("checked-*.jsonl")):
        for line in path.read_bytes().splitlines():
            row = runner.parse_json(line)
            if row["token"] in reviews or (row["value"] is not None and type(row["value"]) is not bool):
                raise ValueError("Invalid or duplicated independent check")
            reviews[row["token"]] = row
    if set(reviews) != {r["token"] for r in index}:
        raise ValueError("Independent source checks must cover all selected responses")
    if report["interim"]:
        raise ValueError("Use a complete primary result")
    cases = deepcopy(report["primary"]["cases"])
    rows = []
    for link in sorted(index, key=key):
        case_id, group, metric = key(link)
        item = reviews[link["token"]]
        blind = score.read_json(spot / link["benchmark"] / (link["token"] + ".json"))
        if (item["case_id"], item["metric"]) != (case_id, metric) or not item["rationale"].strip():
            raise ValueError("Source check does not identify its target")
        grade_input = json.dumps({k: blind[k] for k in ("reference", "audit")},
                                 ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
        arm = cases[case_id]["arms"][group]
        if arm["blind_packet_sha256"] != runner.digest(grade_input):
            raise ValueError("Source check and main grader received different answers")
        primary = arm[metric]
        rows.append({"case_id": case_id, "group": group, "benchmark": link["benchmark"], "metric": metric,
                     "primary": primary, "checked": item["value"], "rationale": item["rationale"],
                     "locators": item["locators"], "source_receipt_sha256": link["source_sha256"],
                     "blind_packet_sha256": arm["blind_packet_sha256"]})
        arm[metric] = item["value"]
    sensitivity = stats.efficiency_gate(cases, partial=False)
    return {
        "sample_size": len(rows), "agreement_including_joint_uncertainty": sum(r["primary"] == r["checked"] for r in rows),
        "metrics_sampled": dict(Counter(r["metric"] for r in rows)), "checks": rows,
        "sensitivity_strict_root": {group: stats.group_summary(cases, group)["metrics"]["strict_root"] for group in stats.GROUPS},
        "sensitivity_gate": {"decision": sensitivity["decision"], "selected_group": sensitivity["selected_group"]},
        "primary_gate": {k: report["efficiency_gate"][k] for k in ("decision", "selected_group")},
        "scope": "Only the independently checked cells were substituted for sensitivity. Registered primary results use the original blind grades.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("spot", "report", "output"):
        parser.add_argument(f"--{arg}", type=Path, required=True)
    args = parser.parse_args()
    runner.save_result(args.output, collect(args.spot, score.read_json(args.report)))
