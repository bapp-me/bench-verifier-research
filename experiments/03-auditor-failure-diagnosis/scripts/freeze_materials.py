"""Check the full panel and export a common fact appendix for blind grading."""

import argparse
import json
from pathlib import Path

import run_trial as trial


def records(path):
    return [trial.runner.parse_json(line) for line in path.read_bytes().splitlines() if line.strip()]


def freeze(facts_path):
    cases = trial.cases_for(None)
    cards = trial.evidence_rows(trial.EXPERIMENT)
    files = sorted(trial.EXPERIMENT.glob("appendix_*.jsonl"))
    facts = sorted([r for path in files for r in records(path)], key=lambda r: r["task_id"])
    if len(facts) != len(cases) or {r["task_id"] for r in facts} != set(cases) or set(cards) != set(cases):
        raise ValueError("Fact or intervention evidence does not match the 43 frozen cases")
    if any(set(r) != {"task_id", "facts"} or not r["facts"].strip() for r in facts):
        raise ValueError("Each appendix must contain one nonempty facts string per case")
    content = ("\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in facts) + "\n").encode()
    facts_path.parent.mkdir(parents=True, exist_ok=True)
    if facts_path.exists() and facts_path.read_bytes() != content:
        raise ValueError("Existing fact appendix differs from prepared sources")
    facts_path.write_bytes(content)
    rows = {}
    for case_id, case in cases.items():
        full = trial.frozen_packet(case, trial.PACKETS)
        row = {}
        for group in trial.GROUPS:
            material = trial.audit_evidence(full, cards[case_id], group)
            identity, _, _ = trial.prepare_call(material, "audit", "D", 180)
            row[group] = identity["invocation"]["submitted_prompt_sha256"]
        rows[case_id] = row
    return {
        "plan_sha256": trial.runner.digest((trial.PREVIOUS / "formal_plan.json").read_bytes()),
        "facts_sha256": trial.runner.digest(content),
        "source_files": {p.name: trial.runner.digest(p.read_bytes())
                         for p in sorted([*files, *trial.EXPERIMENT.glob("evidence_*.jsonl")])},
        "prompt_sha256": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--facts", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    result = freeze(args.facts)
    if args.manifest.exists() and trial.score.read_json(args.manifest) != result:
        raise ValueError("Existing material manifest differs")
    trial.runner.save_result(args.manifest, result)
    print(f"Verified {len(result['prompt_sha256'])} tasks and {len(result['source_files'])} material files")
