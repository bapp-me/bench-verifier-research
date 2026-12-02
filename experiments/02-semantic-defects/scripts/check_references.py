"""Verify the independent review receipts for a frozen set of cases."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from run_codex import MODELS, SLICES


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def locate(roots, case_id, reviewer, stage):
    paths = [root / "reference" / case_id / reviewer / f"{stage}.json" for root in roots]
    present = [path for path in paths if path.is_file()]
    if len(present) > 1:
        raise ValueError(f"Duplicate canonical receipts for {case_id}/{reviewer}/{stage}")
    return present[0] if present else None


def check(roots, cases):
    status = Counter()
    rows = []
    for case in cases:
        case_id = case["id"]
        row = {"case_id": case_id, "reviewers": {}}
        for reviewer, (model, effort) in MODELS.items():
            previous = None
            stages = {}
            row["reviewers"][reviewer] = stages
            for stage, condition in (("public", "B"), ("final", "D")):
                path = locate(roots, case_id, reviewer, stage)
                if path is None:
                    stages[stage] = {"status": "missing"}
                    status["missing"] += 1
                    continue
                receipt = load(path)
                invocation = receipt["invocation"]
                slices = SLICES[:2] if condition == "B" else SLICES
                if (receipt["role"], receipt["condition"], receipt["reviewer"],
                    invocation["model"], invocation["reasoning_effort"], invocation["visible_slices"]) != (
                    "reference", condition, reviewer, model, effort, list(slices)):
                    raise ValueError(f"Unexpected model, phase or information scope for {case_id}/{reviewer}/{stage}")
                bounded = {name: descriptor for name, descriptor in case["file_receipts"].items()
                           if name.split("/", 1)[0] in slices}
                inputs = {item["path"]: {"bytes": item["bytes"], "sha256": item["sha256"]}
                          for item in invocation["evidence"]}
                note = inputs.pop("independent_note.json", None)
                expected_note = None
                if condition == "D":
                    if previous is None:
                        raise ValueError(f"Final receipt lacks a successful public-stage predecessor: {case_id}/{reviewer}")
                    encoded = json.dumps(previous, ensure_ascii=False, sort_keys=True).encode("utf-8")
                    expected_note = {"bytes": len(encoded), "sha256": hashlib.sha256(encoded).hexdigest()}
                if inputs != bounded or note != expected_note:
                    raise ValueError(f"Receipt differs from frozen artifacts or the prior note: {case_id}/{reviewer}/{stage}")
                state = receipt["status"]
                stages[stage] = {"status": state, "receipt_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                status[state] += 1
                if condition == "B" and state == "ok":
                    previous = receipt["output"]
        rows.append(row)
    complete = sum(all(stage["status"] == "ok"
                       for reviewer in row["reviewers"].values() for stage in reviewer.values()) for row in rows)
    return {"cases": len(cases), "complete_dual_reviews": complete, "stages": dict(status), "receipts": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, type=Path, action="append")
    parser.add_argument("--runs", required=True, type=Path, action="append")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    cases = [case for plan in args.plan for case in load(plan)["cases"]]
    if len({case["id"] for case in cases}) != len(cases):
        raise ValueError("Input plans contain a duplicate case ID")
    result = check(args.runs, cases)
    if args.output:
        args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "receipts"}, sort_keys=True))


if __name__ == "__main__":
    main()
