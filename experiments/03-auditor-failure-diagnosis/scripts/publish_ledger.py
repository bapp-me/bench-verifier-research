"""Export receipt fingerprints, status and metered usage with no answer text or credentials."""

import argparse
from collections import Counter
import json
from pathlib import Path

from run_trial import TRIAL, runner, score


def receipts(runtime):
    for f in sorted((runtime / "runs").glob("rep-*/*/*/*.json")):
        repeat, case_id, group, name = f.relative_to(runtime / "runs").parts
        role = name.split(".")[0]
        yield f, ("audit" if group.startswith("G") else "efficiency_audit",
                  int(repeat[4:]), case_id, group, role)
    for stage, export, grades in [("focal_grade", "blind", "grades"),
                                  ("efficiency_grade", "efficiency-blind", "efficiency-grades"),
                                  ("historical_regrade", "history-blind", "history-grades"),
                                  ("locator_regrade", "locator-blind", "locator-grades")]:
        for file in sorted((runtime / export).glob("rep-*/index.json")):
            index = score.read_json(file)
            repeat = int(file.parent.name[4:])
            identities = {row["review_id"]: (case, arm) for case, info in index["cases"].items()
                          for arm, row in info["arms"].items() if "review_id" in row}
            for f in sorted((runtime / grades / file.parent.name).glob("*.json")):
                case, group = identities[f.name.split(".")[0]]
                yield f, (stage, repeat, case, group, "grade")
    for f in sorted((runtime / "open").glob("*/rep-*/*.json")):
        phase, repeat, name = f.relative_to(runtime / "open").parts
        yield f, ("open_review", int(repeat[4:]), name.split(".")[0], phase, "review")
    for f in sorted((runtime / "open").glob("*/rep-*/keyed/*.json")):
        phase, repeat, _, name = f.relative_to(runtime / "open").parts
        yield f, ("open_review", int(repeat[4:]), name.split(".")[0], phase, "keyed_recovery")
    probe = runtime / "connection-check.json"
    if probe.is_file():
        yield probe, ("connection_test", 0, None, None, "probe")


def publish(runtime, output):
    rows = {}
    selected_open_hashes = set()
    for export in ("open-primary.jsonl", "open-repeat.jsonl", "open-efficiency.jsonl"):
        path = runtime / export
        if path.is_file():
            selected_open_hashes.update(runner.parse_json(line)["open_review_receipt_sha256"]
                                        for line in path.read_bytes().splitlines() if line.strip())
    for f, identity in receipts(runtime):
        data = f.read_bytes()
        report = runner.parse_json(data)
        invocation = report["invocation"]
        if (invocation["model"], invocation["reasoning_effort"]) != runner.MODELS["sol"]:
            raise ValueError(f"Unexpected model on {f.name}")
        stage, repeat, case_id, group, role = identity
        started_at = report["started_at"]
        answer = report["output"]
        row = {"phase": stage, "repeat": repeat, "case_id": case_id, "group": group, "role": role,
               "started_at": started_at, "elapsed_seconds": report["elapsed_seconds"], "status": report["status"],
               "archived": ".attempt-" in f.name, "error_kind": (report["error"] or {}).get("kind"),
               "http_status": (report["error"] or {}).get("http_status"),
               "model": invocation["model"], "effort": invocation["reasoning_effort"], "usage": report["usage"],
               "submitted_prompt_sha256": invocation["submitted_prompt_sha256"],
               "output_schema_sha256": invocation["output_schema_sha256"], "receipt_sha256": runner.digest(data),
               "canonical_answer_sha256": runner.digest(json.dumps(answer, sort_keys=True, separators=(",", ":"),
                                                                    ensure_ascii=False).encode()) if answer is not None else None}
        row["accepted"] = (row["receipt_sha256"] in selected_open_hashes if stage == "open_review"
                           else row["status"] == "ok" and not row["archived"])
        key = (*identity, started_at)
        if key in rows:
            if {k: v for k, v in row.items() if k not in ("archived", "receipt_sha256")} != {
                    k: v for k, v in rows[key].items() if k not in ("archived", "receipt_sha256")}:
                raise ValueError("Different calls have the same receipt identity")
            if row["archived"]:
                continue
        rows[key] = row
    with output.open("wb") as stream:
        for row in sorted(rows.values(), key=lambda x: (x["started_at"], x["phase"], str(x["case_id"]))):
            stream.write((json.dumps(row, ensure_ascii=False) + "\n").encode())
    print(dict(Counter(r["phase"] for r in rows.values())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=TRIAL)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    publish(args.runtime, args.output)
