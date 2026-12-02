"""Summarize session coverage, transport errors and usage without copying outputs."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path


STAGES = {"first", "public", "final"}


def summarize(root):
    groups = defaultdict(lambda: {"initial": Counter(), "attempts": Counter(), "latest": Counter(),
                                  "failures": Counter(), "usage": Counter()})
    cases = Counter()
    for phase in ("reference", "audit"):
        sessions = defaultdict(dict)
        for receipt in (root / phase).glob("*/*/*.json"):
            stage = receipt.stem.split(".attempt-", 1)[0]
            if stage not in STAGES:
                continue
            case, group = receipt.relative_to(root / phase).parts[:2]
            record = json.loads(receipt.read_text(encoding="utf-8"))
            sessions[(case, group, stage)][record["started_at"]] = record
        for (case, group, stage), by_time in sorted(sessions.items()):
            records = [by_time[start] for start in sorted(by_time)]
            reviewer = records[0]["reviewer"]
            if any(record["reviewer"] != reviewer for record in records):
                raise ValueError(f"Reviewer changed within retries for {case}/{group}/{stage}")
            key = f"{phase}/{reviewer}"
            totals = groups[key]
            totals["initial"][records[0]["status"]] += 1
            totals["latest"][records[-1]["status"]] += 1
            for record in records:
                totals["attempts"][record["status"]] += 1
                error = record.get("error") or {}
                if error:
                    reason = error.get("provider_reason")
                    status = error.get("http_status")
                    label = reason or (f"http_{status}" if status else error["kind"])
                    totals["failures"][label] += 1
                totals["usage"].update(record.get("usage") or {})
            if stage == "final" and records[-1]["status"] == "ok":
                cases[f"{phase}/{group}"] += 1
    return {"sessions": dict(groups), "final_outputs": dict(cases)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    data = json.dumps(summarize(args.run_dir), indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(data, encoding="utf-8")
    else:
        print(data, end="")


if __name__ == "__main__":
    main()
