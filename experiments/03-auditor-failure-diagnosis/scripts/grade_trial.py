"""Export isolated one-answer grading packets and run the frozen Experiment 02 rubric."""

import argparse
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import sys

import run_trial as trial
from run_trial import runner, score


def facts_by_id(path):
    if path is None:
        return {}, None
    content = path.read_bytes()
    facts = {}
    for line in content.splitlines():
        if not line.strip():
            continue
        row = runner.parse_json(line)
        identifier = row["task_id"]
        if identifier in facts or not isinstance(row["facts"], str) or not row["facts"].strip():
            raise ValueError(f"Duplicate ID or empty fact-check appendix: {identifier}")
        facts[identifier] = row["facts"]
    if set(facts) != set(trial.cases_for(None)):
        raise ValueError("A common fact-check appendix must cover the complete frozen cohort")
    return facts, runner.digest(content)


def mask_condition(value):
    if isinstance(value, dict):
        return {key: mask_condition(child) for key, child in value.items()}
    if isinstance(value, list):
        return [mask_condition(child) for child in value]
    if isinstance(value, str):
        value = re.sub(r"\b(?:condition|group|arm)\s+G[0-4]\b|\bG[0-4]\s+(?:condition|group|arm)\b",
                       "[assignment redacted]", value, flags=re.IGNORECASE)
        return value.replace(trial.SUPPLEMENT, "[supplied source]")
    return value


def serialize_blind(card, audit, facts):
    reference = {key: value for key, value in card.items() if key != "case_id"}
    reference["supporting_evidence"] = [
        {key: item[key] for key in ("locator", "supports")} for item in card["supporting_evidence"]
    ]
    if facts is not None:
        reference["fact_check_appendix"] = {
            "scope": ("Use these source observations to verify specific claims or citations made by the audit. "
                      "Do not use them to supply missing evidence or reasoning on the audit's behalf."),
            "observations": facts,
        }
    packet = {"reference": reference, "audit": mask_condition(score.blind_output(audit))}
    return json.dumps(packet, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")


def destination(args):
    return args.runtime / getattr(args, "blind_subdir", "blind") / f"rep-{args.repeat}"


def export(args, materials=None, phase="evidence_intervention"):
    references = trial.PREVIOUS / "formal_reference_cards.jsonl"
    cards = score.reference_cards(references)
    facts, appendix_hash = facts_by_id(args.appendix)
    metadata = {
        "version": 1, "plan_phase": phase, "repeat": args.repeat,
        "plan_sha256": runner.digest((trial.PREVIOUS / "formal_plan.json").read_bytes()),
        "references_sha256": runner.digest(references.read_bytes()), "appendix_sha256": appendix_hash,
        "grading_mode": "common_fact_check_appendix" if facts else "original_card",
    }
    output = destination(args)
    with trial.exclusive(output / ".export.lock"):
        index_path = output / "index.json"
        index = score.read_json(index_path) if index_path.exists() else {**metadata, "cases": {}}
        if any(index.get(key) != expected for key, expected in metadata.items()):
            raise ValueError("Existing export has different reference, appendix, or design hashes")
        key_path = output / ".blind-id-key"
        if not key_path.exists():
            if index["cases"]:
                raise ValueError("Existing blind linkage key is missing")
            with key_path.open("xb") as stream:
                stream.write(secrets.token_bytes(32))
        key = key_path.read_bytes()
        counts = {"submitted": 0, "missing_or_failed": 0}
        for identifier, group, material in (trial.selected_material(args) if materials is None else materials):
            card = cards[identifier]
            case = index["cases"].setdefault(identifier, {
                "classification": card["classification"], "main_materials": True, "arms": {},
                "evaluable": sorted(field for field in ("root", "acceptance_example", "repair",
                                                         "supporting_evidence", "anchoring_attributes") if card.get(field)),
            })
            if card["classification"] == "control":
                case["control_scope"] = card["control_scope"]
            directory = args.runtime / "runs" / f"rep-{args.repeat}" / identifier / group
            receipt_path = directory / "final.json"
            row = {"status": "missing_final_receipt", "usage": score.usage_for(directory)}
            previous = case["arms"].get(group, {})
            if receipt_path.is_file():
                receipt = score.read_json(receipt_path)
                condition = "D" if group in trial.GROUPS else group
                identity, audit_schema, _ = trial.prepare_call(material, "audit", condition, args.timeout)
                if any(receipt.get(field) != expected for field, expected in identity.items()):
                    raise ValueError(f"Source receipt or materials have drifted: {identifier}/{group}")
                if receipt["status"] == "ok":
                    audit = receipt["output"]
                    schema = runner.parse_json(audit_schema)
                    runner.validate_output(audit, schema, schema)
                    data = serialize_blind(card, audit, facts.get(identifier))
                    token = hmac.new(key, f"{identifier}/{group}".encode("ascii"), hashlib.sha256).hexdigest()[:32]
                    target = output / "blind" / token / "instruction.txt"
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if target.exists():
                        if target.read_bytes() != data:
                            raise ValueError(f"Blinded packet changed on re-export: {token}")
                    else:
                        with target.open("xb") as stream:
                            stream.write(data)
                    row.update(status="submitted", review_id=token, sha256=runner.digest(data),
                               verdict=audit["verdict"], confirmed_claim=score.confirmed_claim(audit))
                else:
                    error = receipt.get("error") or {}
                    row["status"] = error.get("provider_reason") or error.get("kind", "failed")
            if previous.get("status") == "submitted" and (
                    previous["review_id"] != row.get("review_id") or previous["sha256"] != row.get("sha256")):
                raise ValueError(f"Previously exported answer changed: {identifier}/{group}")
            case["arms"][group] = row
            counts["submitted" if row["status"] == "submitted" else "missing_or_failed"] += 1
        runner.save_result(index_path, index)
    print(json.dumps(counts))
    return int(bool(counts["missing_or_failed"]))


def grading_jobs(args):
    output = destination(args)
    index = score.read_json(output / "index.json")
    requested = set(args.only or index["cases"])
    if requested.difference(index["cases"]):
        raise ValueError("Some requested cases are absent from the blind export")
    jobs = []
    for identifier in sorted(requested):
        for group, row in index["cases"][identifier]["arms"].items():
            if group not in args.groups or row["status"] != "submitted":
                continue
            token = row["review_id"]
            data = (output / "blind" / token / "instruction.txt").read_bytes()
            if row["sha256"] != runner.digest(data):
                raise ValueError(f"Blinded input hash mismatch: {token}")
            receipt = args.runtime / getattr(args, "grade_subdir", "grades") / f"rep-{args.repeat}" / f"{token}.json"
            jobs.append((token, (receipt, data)))
    if not jobs:
        raise ValueError("Selection has no submitted blind packets")
    # Job order is independent of the private condition mapping.
    return sorted(jobs)


def grade_check(data):
    packet = runner.parse_json(data)
    return lambda value: score.indexed_grade(value, packet["audit"], packet["reference"].get("anchoring_attributes", {}))


def grade(args):
    jobs = grading_jobs(args)
    if args.dry_run:
        print(f"Verified {len(jobs)} blinded grading inputs")
        return 0

    def run(job):
        path, data = job
        return trial.run_receipt(args, path, {"instruction.txt": data}, "grade", "A", grade_check(data))

    return trial.run_parallel(args, jobs, run)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pack = commands.add_parser("export")
    trial.selection_options(pack)
    pack.add_argument("--runtime", type=Path, default=trial.TRIAL)
    pack.add_argument("--repeat", type=int, default=1)
    pack.add_argument("--timeout", type=int, default=180)
    pack.add_argument("--appendix", type=Path, help="Frozen arm-independent JSONL, task_id and facts text for all tasks")
    run = commands.add_parser("grade")
    trial.call_options(run)
    run.add_argument("--groups", nargs="+", choices=trial.GROUPS, default=trial.GROUPS)
    run.add_argument("--only", nargs="+", metavar="CASE_ID")
    run.add_argument("--retry-invalid", action="store_true", help="Archive and repeat a valid JSON grade with invalid indices")
    run.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.repeat < 1 or args.timeout < 1:
        parser.error("Repeat number and timeout must be positive")
    return export(args) if args.command == "export" else grade(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, OSError, TypeError, ValueError) as error:
        sys.exit(str(error))
