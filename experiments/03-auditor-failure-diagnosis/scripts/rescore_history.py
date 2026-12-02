"""Regrade the 86 archived D2/E answers with the common Experiment 03 fact appendix."""

import argparse
from collections import Counter
import hashlib
import hmac
from pathlib import Path
import secrets
import sys

import grade_trial as grading
import run_trial as trial
import summarize_trial as stats
from run_trial import runner, score


ARMS = ("D2", "E")
OLD_RUNTIME = trial.RUNTIME / "semantic-defects"
RESEARCH_VALUE = {"hit": True, "miss": False, "uncertain": None, "control": None}


def review_rows(cases):
    rows = {}
    for path in sorted(trial.EXPERIMENT.glob("review_*.jsonl")):
        for line in path.read_bytes().splitlines():
            if not line.strip():
                continue
            row = runner.parse_json(line)
            key = row["case_id"], row["condition"]
            if key in rows or row["focal_review"] not in RESEARCH_VALUE:
                raise ValueError(f"Invalid retrospective review row at {key}")
            rows[key] = row
    if set(rows) != {(identifier, arm) for identifier in cases for arm in ARMS}:
        raise ValueError("Research-side reviews must cover both historical answers to every task")
    return rows


def historical_sources(args):
    cases = trial.cases_for(None)
    if len(cases) != 43:
        raise ValueError("This sensitivity study covers exactly 43 frozen tasks")
    research = review_rows(cases)
    plan = trial.PREVIOUS / "formal_plan.json"
    refs = trial.PREVIOUS / "formal_reference_cards.jsonl"
    old_results = trial.PREVIOUS / "formal_results.json"
    old_index = args.history / "blinded-formal" / "index.json"
    cards = score.reference_cards(refs)
    index, published = score.read_json(old_index), score.read_json(old_results)
    facts, fact_hash = grading.facts_by_id(args.appendix)
    if fact_hash != score.read_json(trial.EXPERIMENT / "materials_manifest.json")["facts_sha256"]:
        raise ValueError("Appendix differs from the published Experiment 03 material freeze")
    frozen = {"plan_sha256": runner.digest(plan.read_bytes()), "references_sha256": runner.digest(refs.read_bytes())}
    if any(index.get(k) != v or published.get(k) != v for k, v in frozen.items()):
        raise ValueError("Experiment 02 reference or plan differs from the frozen scores")
    if set(index["cases"]) != set(published["cases"]) or set(index["cases"]) != set(cases):
        raise ValueError("Historical linkage and public result cohorts differ")
    metadata = {**frozen, "version": 1, "plan_phase": "historical_appendix_rescore", "repeat": 1,
                "grading_mode": "common_fact_check_appendix", "appendix_sha256": fact_hash,
                "historical_results_sha256": runner.digest(old_results.read_bytes()),
                "original_blind_index_sha256": runner.digest(old_index.read_bytes())}
    schemas = {name: score.read_json(trial.PREVIOUS / "prompts" / f"{name}.schema.json")
               for name in ("audit", "interpret", "grade")}
    rows, old_tokens = {}, set()
    for identifier, case in cases.items():
        for arm in ARMS:
            label = f"{identifier}/{arm}"
            review = research[identifier, arm]
            old_row = published["cases"][identifier]["arms"][arm]
            entry = index["cases"][identifier]["arms"][arm]
            old_token = entry["review_id"]
            if old_token in old_tokens:
                raise ValueError(f"Repeated historical blind ID at {label}")
            old_tokens.add(old_token)
            original = args.history / "runs" / "formal-audit" / "audit" / identifier / arm
            for stage in ("first", "final"):
                if runner.digest((original / f"{stage}.json").read_bytes()) != review[f"{stage}_receipt_sha256"]:
                    raise ValueError(f"Historical {stage} receipt changed at {label}")
            answer, status = score.select_output(original, case["file_receipts"], arm, schemas)
            raw = (old_index.parent / "blind" / old_token / "instruction.txt").read_bytes()
            if (status != "submitted" or entry["status"] != status or entry["sha256"] != runner.digest(raw)
                    or entry["sha256"] != old_row["sha256"] or grading.serialize_blind(cards[identifier], answer, None) != raw):
                raise ValueError(f"Historical prompt, answer or blind linkage mismatch at {label}")
            old_grade = score.grade_from(args.history / "grades-formal", raw, old_token, schemas["grade"])
            observations = score.observations(runner.parse_json(raw), [old_grade])
            if not observations["graded"] or any(old_row[k] != observations[k] for k in score.METRICS):
                raise ValueError(f"Public original scores do not reproduce from the archived grading receipt at {label}")
            card = cards[identifier]
            if card["classification"] == "defect":
                if review["focal_review"] == "control" or review["original_grounded"] != old_row["strict_root"]:
                    raise ValueError(f"Research review does not reference the frozen defect score at {label}")
                metric = "strict_root"
            else:
                if review["focal_review"] != "control":
                    raise ValueError(f"Research review disagrees with frozen control eligibility at {label}")
                metric = "control_false_positive" if card.get("control_scope", "whole") == "whole" else "scoped_control_false_positive"
            added = grading.serialize_blind(card, answer, facts[identifier])
            rows[identifier, arm] = {
                "benchmark": case["benchmark"], "task": case["task"], "classification": card["classification"],
                "control_scope": card.get("control_scope"), "metric": metric,
                "original": {name: old_row[name] for name in score.METRICS},
                "research_focal_review": review["focal_review"], "original_packet_sha256": entry["sha256"],
                "first_receipt_sha256": review["first_receipt_sha256"],
                "final_receipt_sha256": review["final_receipt_sha256"], "data": added,
            }
    return metadata, rows


def packets(args, metadata, rows, create):
    directory = grading.destination(args)
    index_path = directory / "index.json"
    key_path = directory / ".blind-id-key"
    if not create and (not index_path.is_file() or not key_path.is_file()):
        raise ValueError("No frozen historical-rescore export is available")
    with trial.exclusive(directory / ".export.lock"):
        if not key_path.is_file():
            if index_path.exists():
                raise ValueError("The historical-rescore blind linkage key has been lost")
            with key_path.open("xb") as stream:
                stream.write(secrets.token_bytes(32))
        key = key_path.read_bytes()
        cases, tokens = {}, set()
        for (identifier, arm), row in sorted(rows.items()):
            token = hmac.new(key, f"historical/{identifier}/{arm}".encode("ascii"), hashlib.sha256).hexdigest()[:32]
            if token in tokens:
                raise ValueError("Blind ID collision")
            tokens.add(token)
            data = row["data"]
            path = directory / "blind" / token / "instruction.txt"
            if create and not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as stream:
                    stream.write(data)
            if not path.is_file() or path.read_bytes() != data:
                raise ValueError(f"Historical-rescore grading packet differs from source: {token}")
            case = cases.setdefault(identifier, {"classification": row["classification"], "arms": {}})
            if row["control_scope"]:
                case["control_scope"] = row["control_scope"]
            case["arms"][arm] = {"status": "submitted", "review_id": token, "sha256": runner.digest(data),
                                 "original_packet_sha256": row["original_packet_sha256"]}
        found = {p.name for p in (directory / "blind").iterdir()}
        if tokens != found:
            raise ValueError("Unexpected or missing historical regrading packet")
        expected = {**metadata, "cases": cases}
        if index_path.is_file() and score.read_json(index_path) != expected:
            raise ValueError("Historical rescoring index, references or task links have changed")
        if not index_path.is_file():
            runner.save_result(index_path, expected)
    return expected


def transition(rows, left, right):
    names = {True: "positive", False: "negative", None: "unresolved"}
    table = Counter(f"{names[r[left]]}_to_{names[r[right]]}" for r in rows)
    changes = [f"{r['case_id']}/{r['condition']}" for r in rows if r[left] != r[right]]
    agreements = sum(r[left] == r[right] for r in rows if r[left] is not None and r[right] is not None)
    resolved = sum(r[left] is not None and r[right] is not None for r in rows)
    return {"eligible": len(rows), "both_resolved": resolved, "agree_among_resolved": agreements,
            "transitions": dict(sorted(table.items())), "changed_or_changed_resolution": changes}


def comparison(rows):
    result = {}
    for metric in sorted({r["metric"] for r in rows}):
        eligible = [r for r in rows if r["metric"] == metric]
        result[metric] = {"original": score.counts_for([r["original_value"] for r in eligible]),
                          "appendix": score.counts_for([r["appendix_value"] for r in eligible]),
                          "original_to_appendix": transition(eligible, "original_value", "appendix_value")}
        if metric == "strict_root":
            result[metric].update(
                research=score.counts_for([r["research_value"] for r in eligible]),
                original_to_research=transition(eligible, "original_value", "research_value"),
                research_to_appendix=transition(eligible, "research_value", "appendix_value"),
            )
    return result


def paired_effect(rows):
    cases = {}
    for row in rows:
        if row["metric"] != "strict_root":
            continue
        case = cases.setdefault(row["case_id"], {"classification": "defect", "evaluable": ["root"], "arms": {}})
        case["arms"][row["condition"]] = {"status": "submitted", "strict_root": row["appendix_value"]}
    return stats.with_transitions(cases, "D2", "E", "strict_root")


def summarize(args, metadata, sources, index):
    directory = args.runtime / args.grade_subdir / "rep-1"
    schema = score.read_json(trial.PREVIOUS / "prompts" / "grade.schema.json")
    rows, attempts, tokens = [], [], set()
    for (identifier, arm), source in sorted(sources.items()):
        row = {k: v for k, v in source.items() if k != "data"}
        data = source["data"]
        ref = index["cases"][identifier]["arms"][arm]
        token = ref["review_id"]
        tokens.add(token)
        receipt = directory / f"{token}.json"
        expected, _, _ = trial.prepare_call({"instruction.txt": data}, "grade", "A", args.timeout)
        if not receipt.is_file():
            raise ValueError(f"Missing historical-rescore grade at {identifier}/{arm}")
        saved = score.read_json(receipt)
        if saved.get("status") != "ok" or any(saved.get(k) != v for k, v in expected.items()):
            raise ValueError(f"Grading receipt does not match the frozen rescore input at {identifier}/{arm}")
        grade = score.grade_from(directory, data, token, schema)
        scored = score.observations(runner.parse_json(data), [grade])
        if not scored["graded"]:
            raise ValueError(f"Missing historical-rescore grade at {identifier}/{arm}")
        metric = row["metric"]
        row.update(case_id=identifier, condition=arm, appendix={k: scored[k] for k in score.METRICS},
                   original_value=row["original"][metric], appendix_value=scored[metric],
                   research_value=RESEARCH_VALUE[row["research_focal_review"]],
                   rescored_packet_sha256=ref["sha256"], grade_receipt_sha256=runner.digest(receipt.read_bytes()))
        row["original_appendix_differ"] = row["original_value"] != row["appendix_value"]
        row["research_appendix_differ"] = (row["research_value"] != row["appendix_value"] if metric == "strict_root" else None)
        audit_attempts = stats.attempts_at(directory, token)
        row["grading_cost"] = stats.model_cost(audit_attempts)
        attempts.extend(audit_attempts)
        rows.append(row)
    if {p.stem.split(".attempt-", 1)[0] for p in directory.glob("*.json")} != tokens:
        raise ValueError("Grade directory contains unexpected IDs or misses source links")
    result = {
        **metadata, "unit": "archived answer", "total_answers": len(rows), "rows": rows,
        "interpretation": ("A newly sampled blind grader evaluated archived answers with a common fact appendix. "
                           "Differences include regrading variability. The research-side retrospective focal "
                           "judgment is available for defects only. A control's scored quantity is a false positive."),
        "comparisons": comparison(rows), "by_condition": {arm: comparison([r for r in rows if r["condition"] == arm]) for arm in ARMS},
        "by_benchmark": {bench: comparison([r for r in rows if r["benchmark"] == bench]) for bench in sorted({r["benchmark"] for r in rows})},
        "paired_appendix_E_minus_D2": paired_effect(rows), "grading_cost": stats.model_cost(attempts),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    runner.save_result(args.output, result)
    print(f"Verified 86 historical grades and saved {args.output.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    trial.call_options(run)
    run.add_argument("--retry-invalid", action="store_true")
    run.add_argument("--dry-run", action="store_true", help="Prepare and verify all blind packets without model calls")
    report = commands.add_parser("summarize")
    report.add_argument("--runtime", type=Path, default=trial.TRIAL)
    report.add_argument("--timeout", type=int, default=180)
    report.add_argument("--output", type=Path, required=True)
    for cmd in (run, report):
        cmd.add_argument("--appendix", type=Path, required=True)
        cmd.add_argument("--history", type=Path, default=OLD_RUNTIME)
    args = parser.parse_args()
    if getattr(args, "repeat", 1) != 1 or args.timeout != 180:
        parser.error("Historical regrading uses a single replication and the primary grading timeout of 180 seconds")
    args.blind_subdir, args.grade_subdir = "history-blind", "history-grades"
    args.groups, args.only, args.repeat = ARMS, None, 1
    metadata, rows = historical_sources(args)
    index = packets(args, metadata, rows, create=args.command == "run")
    if args.command == "run":
        return grading.grade(args)
    summarize(args, metadata, rows, index)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, OSError, TypeError, ValueError) as error:
        sys.exit(str(error))
