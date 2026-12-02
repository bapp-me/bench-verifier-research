"""Post hoc blind regrading of existing answers with a common line-numbered citation registry."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import efficiency_trial as efficiency
import grade_trial as grading
import rescore_history as history
import run_trial as trial
import summarize_efficiency as efficiency_stats
import summarize_trial as stats
from run_trial import runner, score


METHODS = {"G0": "Full", "G4": "Full+Evidence", "Evidence-only": "Evidence-only", "Evidence-first": "Evidence-first"}
ALIAS = "[supplied source]"


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")


def registry(content):
    text = content.decode("utf-8")
    lines = [{"line": n, "text": line} for n, line in enumerate(text.split("\n"), 1)]
    if "\n".join(item["text"] for item in lines).encode("utf-8") != content:
        raise ValueError("The numbered source transcription lost original bytes")
    return {
        "alias": ALIAS, "sha256": runner.digest(content), "numbered_lines": lines,
        "use": ("When the audit cites the alias [supplied source], it refers to the corresponding text in "
                "the numbered source below. Check the actual cited words, lines, locators, and limits. "
                "The registry is identical for every audit of this task and does not establish that an audit "
                "cited or used it. Never supply missing evidence, a missing causal argument, or an unmade "
                "claim from the registry. Apply the ordinary rubric to every finding."),
    }


def augmented(original, source):
    packet = runner.parse_json(original)
    field = "citation_source_registry"
    if field in packet["reference"]:
        raise ValueError("Original reference already contains the new registry")
    packet["reference"][field] = source
    data = encode(packet)
    del packet["reference"][field]
    marker = b'\n  "audit": '
    if encode(packet) != original or data[data.index(marker):] != original[original.index(marker):]:
        raise ValueError("The new blind packet changes the original reference or audit bytes")
    return data


def alias_scope(audit):
    evidence = [e for f in audit["findings"] for e in f["evidence"]]
    if any(ALIAS in e["locator"] for e in evidence):
        return "finding_evidence_locator"
    if any(ALIAS in json.dumps(e, ensure_ascii=False) for e in evidence):
        return "other_finding_evidence_text"
    if ALIAS in json.dumps(audit, ensure_ascii=False):
        return "other_answer_text"
    return "absent"


def sources(args):
    plan = trial.PREVIOUS / "formal_plan.json"
    refs = trial.PREVIOUS / "formal_reference_cards.jsonl"
    cards = score.reference_cards(refs)
    facts, appendix_hash = grading.facts_by_id(args.appendix)
    manifest = score.read_json(trial.EXPERIMENT / "materials_manifest.json")
    if appendix_hash != manifest["facts_sha256"]:
        raise ValueError("Use the frozen primary fact appendix")
    metadata = {"version": 1, "repeat": 1, "plan_phase": "posthoc_citation_source_registry",
                "grading_mode": "common_fact_appendix_plus_line_numbered_source",
                "plan_sha256": runner.digest(plan.read_bytes()), "references_sha256": runner.digest(refs.read_bytes()),
                "appendix_sha256": appendix_hash}
    indices = {}
    for directory in ("blind", "efficiency-blind"):
        path = args.runtime / directory / "rep-1" / "index.json"
        index = score.read_json(path)
        if index["grading_mode"] != "common_fact_check_appendix" or any(
            index[k] != metadata[k] for k in ("appendix_sha256", "plan_sha256", "references_sha256")
        ):
            raise ValueError(f"The original grading mode or sources changed in {directory}")
        indices[directory] = index
        metadata[f"{directory}_index_sha256"] = runner.digest(path.read_bytes())
    prior = score.read_json(args.runtime / "efficiency-results.json")
    if prior["selected_tier"] != "G4" or prior["status"] != "completed":
        raise ValueError("The required completed four-method comparison is unavailable")
    cases = trial.cases_for(None)
    if len(cases) != 43 or any(set(index["cases"]) != set(cases) for index in [*indices.values(), prior]):
        raise ValueError("Original and new evaluation populations differ")
    notes = trial.evidence_rows(trial.EXPERIMENT)
    schemas = {name: score.read_json(trial.PREVIOUS / "prompts" / f"{name}.schema.json") for name in ("grade", "audit")}
    rows, original_tokens = {}, set()
    for identifier, case in cases.items():
        full = trial.frozen_packet(case, trial.PACKETS)
        assisted = trial.audit_evidence(full, notes[identifier], "G4")
        supplementary = assisted[trial.SUPPLEMENT]
        indexed = registry(supplementary)
        compact = efficiency.compact_packet(full, supplementary)
        for arm, method in METHODS.items():
            directory = args.runtime / "runs" / "rep-1" / identifier / arm
            if arm in ("G0", "G4"):
                material = full if arm == "G0" else assisted
                blind_dir, grade_dir, label = "blind", "grades", "D"
            else:
                material = compact if arm == efficiency.COMPACT else efficiency.requested_final(args, directory, full, compact)
                blind_dir, grade_dir, label = "efficiency-blind", "efficiency-grades", arm
            identity, _, _ = trial.prepare_call(material, "audit", label, args.timeout)
            expected_sha = identity["invocation"]["submitted_prompt_sha256"]
            if arm in ("G0", "G4") and expected_sha != manifest["prompt_sha256"][identifier][arm]:
                raise ValueError(f"Trial input differs from published freeze: {identifier}/{arm}")
            receipt_path = directory / "final.json"
            audit = score.read_json(receipt_path)
            if audit["status"] != "ok" or any(audit.get(k) != v for k, v in identity.items()):
                raise ValueError(f"Original audit input or output differs: {identifier}/{arm}")
            runner.validate_output(audit["output"], schemas["audit"], schemas["audit"])
            entry = indices[blind_dir]["cases"][identifier]["arms"][arm]
            token = entry["review_id"]
            if entry["status"] != "submitted" or token in original_tokens:
                raise ValueError(f"Invalid original linkage for {identifier}/{arm}")
            original_tokens.add(token)
            original = (args.runtime / blind_dir / "rep-1" / "blind" / token / "instruction.txt").read_bytes()
            recorded = prior["cases"][identifier]["arms"][method]
            if (entry["sha256"] != runner.digest(original) or recorded["blind_packet_sha256"] != entry["sha256"]
                    or original != grading.serialize_blind(cards[identifier], audit["output"], facts[identifier])):
                raise ValueError(f"Original answer/grade packet bytes differ for {identifier}/{arm}")
            old_grades = args.runtime / grade_dir / "rep-1"
            old_grade_path = old_grades / f"{token}.json"
            old_receipt = score.read_json(old_grade_path)
            old_call, _, _ = trial.prepare_call({"instruction.txt": original}, "grade", "A", args.timeout)
            if old_receipt["status"] != "ok" or any(old_receipt.get(k) != v for k, v in old_call.items()):
                raise ValueError(f"Original grading call differs at {identifier}/{arm}")
            old_grade = score.grade_from(old_grades, original, token, schemas["grade"])
            packet = runner.parse_json(original)
            old = score.observations(packet, [old_grade])
            if not old["graded"] or any(old[m] != recorded[m] for m in score.METRICS):
                raise ValueError(f"Original score not reproduced at {identifier}/{arm}")
            card = cards[identifier]
            rows[identifier, arm] = {
                "data": augmented(original, indexed), "original_token": token,
                "classification": card["classification"], "control_scope": card.get("control_scope"),
                "evaluable": sorted(k for k in ("root", "acceptance_example", "repair", "supporting_evidence", "anchoring_attributes") if card.get(k)),
                "benchmark": case["benchmark"], "task": case["task"], "source_sha256": indexed["sha256"],
                "source_lines": len(indexed["numbered_lines"]), "alias_scope": alias_scope(packet["audit"]),
                "original_packet_sha256": entry["sha256"], "final_receipt_sha256": runner.digest(receipt_path.read_bytes()),
                "original_grade_receipt_sha256": runner.digest(old_grade_path.read_bytes()), "original": {m: old[m] for m in score.METRICS},
            }
    return metadata, rows


def changes(rows):
    result = {}
    for metric in score.METRICS:
        eligible = [r for r in rows if score.evaluable(r, metric)]
        if not eligible:
            continue
        paired = [{**r, "old_value": r["original"][metric], "new_value": r["rescored"][metric]} for r in eligible]
        result[metric] = {"original": score.counts_for([r["old_value"] for r in paired]),
                          "registry": score.counts_for([r["new_value"] for r in paired]),
                          "paired": history.transition(paired, "old_value", "new_value")}
    return {"answers": len(rows), "by_classification": dict(Counter(
        r["control_scope"] + "_control" if r["classification"] == "control" else "defect" for r in rows)),
        "metrics": result}


def alias_strata(rows):
    by_scope = {v: changes([r for r in rows if r["alias_scope"] == v]) for v in
                ("finding_evidence_locator", "other_finding_evidence_text", "other_answer_text", "absent")}
    cited = {"finding_evidence_locator", "other_finding_evidence_text"}
    return {"exact_mention_location": by_scope,
            "alias_in_finding_evidence": changes([r for r in rows if r["alias_scope"] in cited]),
            "no_alias_in_finding_evidence": changes([r for r in rows if r["alias_scope"] not in cited])}


def relative(rows):
    cases = {}
    for r in rows:
        case = cases.setdefault(r["case_id"], {k: r[k] for k in ("classification", "control_scope", "evaluable")})
        for state in ("original", "rescored"):
            case.setdefault("arms", {})[f"{r['method']}/{state}"] = {"status": "submitted", **r[state]}
    results = {}
    for a, b in efficiency_stats.PAIRS:
        first = stats.with_transitions(cases, f"{a}/original", f"{b}/original", "strict_root")
        second = stats.with_transitions(cases, f"{a}/rescored", f"{b}/rescored", "strict_root")
        matched = [c for c in cases.values() if score.evaluable(c, "strict_root") and all(
            c["arms"][f"{method}/{state}"]["strict_root"] is not None for method in (a, b) for state in ("original", "rescored"))]
        common = {state: sum(int(c["arms"][f"{b}/{state}"]["strict_root"]) -
                             int(c["arms"][f"{a}/{state}"]["strict_root"]) for c in matched)
                  for state in ("original", "rescored")}
        results[f"{a} -> {b}"] = {
            "original": first, "registry": second, "common_four_resolved_tasks": len(matched),
            "common_original_difference": score.fraction(common["original"], len(matched)),
            "common_registry_difference": score.fraction(common["rescored"], len(matched)),
            "common_difference_change": score.fraction(common["rescored"] - common["original"], len(matched)),
        }
    return results


def summarize(args, metadata, sources, index):
    grades = args.runtime / args.grade_subdir / "rep-1"
    schema = score.read_json(trial.PREVIOUS / "prompts" / "grade.schema.json")
    rows, costs, tokens = [], [], set()
    for (identifier, arm), source in sorted(sources.items()):
        data = source["data"]
        link = index["cases"][identifier]["arms"][arm]
        token = link["review_id"]
        tokens.add(token)
        receipt = grades / f"{token}.json"
        saved = score.read_json(receipt)
        identity, _, _ = trial.prepare_call({"instruction.txt": data}, "grade", "A", args.timeout)
        if saved["status"] != "ok" or any(saved.get(k) != v for k, v in identity.items()):
            raise ValueError(f"The new grade does not match the registered input at {identifier}/{arm}")
        grade = score.grade_from(grades, data, token, schema)
        scored = score.observations(runner.parse_json(data), [grade])
        if not scored["graded"]:
            raise ValueError(f"Missing grade at {identifier}/{arm}")
        attempts = stats.attempts_at(grades, token)
        costs.extend(attempts)
        rows.append({**{k: v for k, v in source.items() if k not in ("data", "original_token")},
                     "case_id": identifier, "condition": arm, "method": METHODS[arm], "rescored": {m: scored[m] for m in score.METRICS},
                     "rescored_packet_sha256": link["sha256"], "grade_receipt_sha256": runner.digest(receipt.read_bytes()),
                     "grading_cost": stats.model_cost(attempts)})
    if {p.stem.split(".attempt-", 1)[0] for p in grades.glob("*.json")} != tokens:
        raise ValueError("The grading directory contains unlinked receipts or misses a scheduled answer")
    methods = {method: [r for r in rows if r["method"] == method] for method in METHODS.values()}
    result = {
        **metadata, "total_answers": len(rows), "post_hoc": True, "rows": rows,
        "interpretation": ("All old blind inputs are reproduced byte-for-byte before adding one common reference field. "
                           "The answer text is fixed. Regrading uses an independent sample of the same model. "
                           "Alias use is observational. Neither a changed score nor a between-stratum difference "
                           "identifies a unique effect of the locator register."),
        "by_method": {m: changes(values) for m, values in methods.items()}, "by_alias": alias_strata(rows),
        "by_method_and_alias": {m: alias_strata(values) for m, values in methods.items()},
        "relative_strict_root": relative(rows), "cost_new_blind_grading": stats.model_cost(costs),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    runner.save_result(args.output, result)
    print(f"Verified and summarized {len(rows)} registered-source regrades")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    trial.call_options(run)
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("--retry-invalid", action="store_true")
    report = commands.add_parser("summarize")
    report.add_argument("--runtime", type=Path, default=trial.TRIAL)
    report.add_argument("--timeout", type=int, default=180)
    report.add_argument("--output", type=Path, required=True)
    for cmd in (run, report):
        cmd.add_argument("--appendix", type=Path, required=True)
    args = parser.parse_args()
    if getattr(args, "repeat", 1) != 1 or args.timeout != 180:
        parser.error("The locator sensitivity covers primary-round answers, with the original 180-second grading limit")
    args.groups, args.only, args.repeat = list(METHODS), None, 1
    args.blind_subdir, args.grade_subdir = "locator-blind", "locator-grades"
    metadata, rows = sources(args)
    index = history.packets(args, metadata, rows, create=args.command == "run")
    new_ids = {a["review_id"] for c in index["cases"].values() for a in c["arms"].values()}
    if len(new_ids) != 172 or new_ids.intersection(r["original_token"] for r in rows.values()):
        raise ValueError("The new blinded assignment must have 172 unique, previously unused identifiers")
    if args.command == "run":
        return grading.grade(args)
    summarize(args, metadata, rows, index)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, OSError, TypeError, ValueError) as error:
        sys.exit(str(error))
