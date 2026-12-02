"""Report same-task accuracy, evidence access and measured costs for the efficiency study."""

import argparse
from collections import Counter
from pathlib import Path
import re
import sys

import efficiency_trial as efficiency
import run_trial as trial
import summarize_trial as stats
from run_trial import runner, score


FULL = "Full"
ASSISTED = "Full+Evidence"
COMPACT = efficiency.COMPACT
ON_DEMAND = efficiency.ON_DEMAND
METHODS = (FULL, ASSISTED, COMPACT, ON_DEMAND)
PAIRS = ((ASSISTED, COMPACT), (ASSISTED, ON_DEMAND), (FULL, COMPACT),
         (FULL, ON_DEMAND), (COMPACT, ON_DEMAND), (FULL, ASSISTED))
ROLES = ("request", "final_audit", "blind_grade")


def cost(attempts, planned):
    return {**stats.model_cost(attempts), "planned_calls": planned,
            "attempts_beyond_planned": len(attempts) - planned}


def open_review_costs(original, keyed, planned, used_keyed):
    return {**cost(original + keyed, planned),
            "original_scope_rows": cost(original, planned),
            "keyed_structure_recovery": cost(keyed, 0),
            "accepted_original_tasks": planned - len(used_keyed),
            "accepted_keyed_task_ids": sorted(used_keyed)}


def returned_material(full, compact, requested, audit):
    unique = sorted(set(requested))
    _, _, available = efficiency.request_packet(compact, full)
    if set(unique) - set(available):
        raise ValueError("Requested a file outside the readable catalog")
    citations = [cite["locator"] for finding in audit["findings"] for cite in finding["evidence"]]
    cited = []
    for path in unique:
        token = re.compile(r"(?<![\w.-])" + re.escape(path) + r"(?![\w./-])")
        if any(token.search(locator) for locator in citations):
            cited.append(path)
    return {"files_available": len(available), "available_bytes": sum(len(full[path]) for path in available),
            "requested_paths_as_emitted": requested, "returned_paths": unique,
            "returned_files": len(unique), "returned_bytes": sum(len(full[path]) for path in unique),
            "returned_paths_named_in_final_citations": cited}


def request_summary(cases, details):
    access = {i: item["request"] for i, item in details.items()}
    yes = {i for i, a in access.items() if a["returned_files"]}
    cited = {i for i in yes if access[i]["returned_paths_named_in_final_citations"]}
    totals = Counter({name: sum(a[name] for a in access.values())
                      for name in ("returned_bytes", "returned_files", "files_available", "available_bytes")})
    transitions = {}
    for group, ids in {"requested": yes, "requested_and_named_in_citation": cited,
                       "requested_without_exact_path_citation": yes - cited,
                       "did_not_request": set(cases) - yes}.items():
        subset = {i: cases[i] for i in sorted(ids)}
        transitions[group] = {"all_tasks": len(ids),
                              "strict_root": stats.with_transitions(subset, COMPACT, ON_DEMAND, "strict_root")}
    return {**totals, "selected_tasks": len(access), "tasks_requesting_files": len(yes),
            "request_rate": score.fraction(len(yes), len(access)), "tasks_citing_at_least_one_returned_path": len(cited),
            "cited_among_requesting_rate": score.fraction(len(cited), len(yes)),
            "returned_paths_named_in_final_citations": sum(len(a["returned_paths_named_in_final_citations"])
                                                           for a in access.values()),
            "by_observed_access": transitions,
            "interpretation": "Exact path mentions in finding citations are observable. These subsets are self-selected; "
                              "they do not identify a causal effect of an individual file."}


def verified_receipt(path, material, condition, timeout):
    receipt = score.read_json(path)
    identity, schema_bytes, _ = trial.prepare_call(material, "audit", condition, timeout)
    if receipt["status"] != "ok" or any(receipt.get(k) != v for k, v in identity.items()):
        raise ValueError(f"Final receipt has different inputs or audit settings: {path}")
    schema = runner.parse_json(schema_bytes)
    runner.validate_output(receipt["output"], schema, schema)
    return receipt


def stage_attempts(case_id, group, index, directory, grades):
    arm = index["cases"][case_id]["arms"][group]
    if arm["status"] != "submitted":
        raise ValueError(f"Missing blind linkage: {case_id}/{group}")
    return {"request": stats.attempts_at(directory, "first"),
            "final_audit": stats.attempts_at(directory, "final"),
            "blind_grade": stats.attempts_at(grades, arm["review_id"])}


def method_costs(attempts, method, n):
    result = {role: cost(attempts[role], n if role != "request" or method == ON_DEMAND else 0) for role in ROLES}
    audit_attempts = attempts["request"] + attempts["final_audit"]
    result["operational_audit"] = cost(audit_attempts, n * (2 if method == ON_DEMAND else 1))
    return result


def cost_difference(left, right):
    out = {k: right[k] - left[k] for k in ("attempts", "summed_call_seconds")}
    for token in ("input_tokens", "output_tokens", "cached_input_tokens"):
        a, b = [side["measured_tokens"].get(token) for side in (left, right)]
        out[token] = ({"right_minus_left": b - a, "relative_change": score.fraction(b - a, a)}
                      if a is not None and b is not None else None)
    return out


def open_pair_comparison(case_ids, reviews, left, right):
    def distinct(group, status):
        return {(i, item["key"]) for i in case_ids for item in reviews[(1, i, group)]["findings"]
                if item["status"] == status}
    result = {}
    for status in stats.OPEN_STATUSES:
        a, b = distinct(left, status), distinct(right, status)
        result[status] = {"left_only": sorted(a - b), "right_only": sorted(b - a), "both": len(a & b)}
    return result


def summarize(args):
    decision = score.read_json(args.decision)
    gate = decision["efficiency_gate"]
    plan_hash = runner.digest((trial.PREVIOUS / "formal_plan.json").read_bytes())
    card_path = trial.PREVIOUS / "formal_reference_cards.jsonl"
    card_hash = runner.digest(card_path.read_bytes())
    if decision.get("interim") is not False or decision["plan_sha256"] != plan_hash or decision["references_sha256"] != card_hash:
        raise ValueError("Efficiency analysis requires the completed, matching intervention results")
    header = {"version": 1, "decision_sha256": runner.digest(args.decision.read_bytes()),
              "trigger_decision": gate["decision"], "selected_tier": gate["selected_group"]}
    if gate["decision"] == "do_not_run":
        if gate["selected_group"] is not None:
            raise ValueError("Gate did not open but selected a tier")
        return {**header, "status": "not_run", "experimental_measurements": 0}
    tier = efficiency.selected_tier(args)
    groups = {FULL: "G0", ASSISTED: tier, COMPACT: COMPACT, ON_DEMAND: ON_DEMAND}
    primary = decision["primary"]
    plan = trial.cases_for(None)
    cards = score.reference_cards(card_path)
    if set(primary["cases"]) != set(plan) or set(cards) != set(plan):
        raise ValueError("Efficiency cohort differs from the frozen primary cohort")
    cases = stats.make_cases(plan, cards, plan)
    reviews = stats.read_open(args.open_reviews)
    required = {(1, i, group) for i in plan for group in groups.values()}
    if set(reviews) != required:
        raise ValueError("Expected one jointly adjudicated open-review row per task and each of the four methods")
    hashes = {"plan_sha256": plan_hash, "references_sha256": card_hash}
    new = stats.score_repeat(1, stats.make_cases(plan, cards, plan), efficiency.GROUPS,
                             args.runtime, hashes, score.read_json(trial.PREVIOUS / "prompts/grade.schema.json"),
                             reviews, False, export_subdir="efficiency-blind", grades_subdir="efficiency-grades")
    if new["grading_appendix_sha256"] != primary["grading_appendix_sha256"]:
        raise ValueError("Different common appendices were used across methods")
    indexes = {s: score.read_json(args.runtime / s / "rep-1" / "index.json")
               for s in ("blind", "efficiency-blind")}
    if indexes["efficiency-blind"]["plan_phase"] != f"evidence_efficiency_{tier}":
        raise ValueError("Efficiency receipts are for another evidence tier")
    ledger = {method: {role: [] for role in ROLES} for method in METHODS}
    original_open, structure_recovery = [], []
    used_keyed = []
    shared_open_planned = 0
    details = {}
    for i, full, compact in efficiency.inputs(args, tier):
        directory = args.runtime / "runs" / "rep-1" / i
        requested_packet = efficiency.requested_final(args, directory / ON_DEMAND, full, compact)
        request = score.read_json(directory / ON_DEMAND / "first.json")["output"]["requested_paths"]
        assisted_packet = {**full, trial.SUPPLEMENT: compact[trial.SUPPLEMENT]}
        materials = {FULL: full, ASSISTED: assisted_packet, COMPACT: compact, ON_DEMAND: requested_packet}
        details[i] = {"methods": {}}
        open_hashes, open_modes, original_hashes = set(), set(), set()
        for method, group in groups.items():
            reused = method in (FULL, ASSISTED)
            source = primary if reused else new
            index_name, grade_dir = ("blind", "grades") if reused else ("efficiency-blind", "efficiency-grades")
            row = dict(source["cases"][i]["arms"][group])
            idx = indexes[index_name]["cases"][i]["arms"][group]
            review = reviews[(1, i, group)]
            if (not row["graded"] or row["blind_packet_sha256"] != idx["sha256"]
                    or review["blind_packet_sha256"] != idx["sha256"]):
                raise ValueError(f"Method and open review differ from the sealed answer: {i}/{method}")
            open_hashes.add(review["open_review_receipt_sha256"])
            open_modes.add(review.get("open_review_mode", "original"))
            original_hashes.add(review.get("original_open_review_receipt_sha256", review["open_review_receipt_sha256"]))
            row["independent_open_findings"] = [{k: item[k] for k in ("key","status")} for item in review["findings"]]
            cases[i]["arms"][method] = row
            record = verified_receipt(directory / group / "final.json", materials[method],
                                      "D" if reused else group, args.timeout)
            if review["finding_indices_checked"] != list(range(len(record["output"]["findings"]))):
                raise ValueError(f"Incomplete independent finding coverage for {i}/{method}")
            attempts = stage_attempts(i, group, indexes[index_name], directory / group,
                                      args.runtime / grade_dir / "rep-1")
            for role in ROLES:
                ledger[method][role].extend(attempts[role])
            if method != ON_DEMAND and attempts["request"]:
                raise ValueError(f"Unexpected request round for {i}/{method}")
            if method == ON_DEMAND:
                details[i]["request"] = returned_material(full, compact, request, record["output"])
            details[i]["methods"][method] = {
                "origin_arm": group, "reused_from_primary": reused,
                "audit_receipt_sha256": runner.digest((directory / group / "final.json").read_bytes()),
                "model_cost": method_costs(attempts, method, 1)}
        if len(open_hashes) != 1 or len(open_modes) != 1 or len(original_hashes) != 1:
            raise ValueError(f"Expected all four anonymous reports to share the independent open review: {i}")
        if open_hashes != {None}:
            shared_dir = args.runtime / "open" / "efficiency" / "rep-1"
            canonical = shared_dir / f"{i}.json"
            used = shared_dir / "keyed" / canonical.name if open_modes == {"keyed_recovery"} else canonical
            if (original_hashes != {runner.digest(canonical.read_bytes())}
                    or open_hashes != {runner.digest(used.read_bytes())}):
                raise ValueError(f"Shared open-review receipt mismatch: {i}")
            original_open.extend(stats.attempts_at(shared_dir, i))
            extra_attempts = stats.attempts_at(shared_dir / "keyed", i)
            structure_recovery.extend(extra_attempts)
            if open_modes == {"keyed_recovery"}:
                used_keyed.append(i)
            shared_open_planned += 1
        elif any(reviews[(1, i, group)]["finding_indices_checked"] for group in groups.values()):
            raise ValueError(f"Findings have no completed independent review: {i}")
    summaries = {}
    for method, group in groups.items():
        summaries[method] = {**stats.group_summary(cases, method), "origin_arm": group,
                             "reused_from_primary": method in (FULL, ASSISTED),
                             "model_cost": method_costs(ledger[method], method, len(cases)),
                             "open_findings": stats.open_summary(((1, i, group) for i in cases), reviews)}
    paired = stats.comparison_summary(cases, PAIRS)
    for left, right in PAIRS:
        pair = paired[f"{left}-{right}"]
        pair["operational_cost_change"] = cost_difference(summaries[left]["model_cost"]["operational_audit"],
                                                         summaries[right]["model_cost"]["operational_audit"])
        pair["distinct_open_findings"] = open_pair_comparison(cases, reviews, groups[left], groups[right])
    incremental = [a for method in (COMPACT, ON_DEMAND) for role in ROLES for a in ledger[method][role]]
    return {**header, "status": "completed", "plan_sha256": plan_hash, "references_sha256": card_hash,
            "grading_appendix_sha256": new["grading_appendix_sha256"], "methods": summaries, "paired": paired,
            "cases": cases, "task_access_and_costs": details, "on_demand_access": request_summary(cases, details),
            "shared_open_review_cost": open_review_costs(original_open, structure_recovery, shared_open_planned, used_keyed),
            "incremental_model_cost_for_efficiency_phase": cost(incremental + original_open + structure_recovery,
                                                               len(cases)*5 + shared_open_planned),
            "source_execution": {"auditor_local_test_or_solver_executions": 0, "access": "frozen static files",
                                 "oracle_evidence_preparation_cost": None,
                                 "scope": "Oracle preparation, extraction, metadata export and validation runtime "
                                          "are outside model cost. Complete end-to-end preparation cost was not metered."},
            "inference": {"primary_comparisons": [[ASSISTED, COMPACT], [ASSISTED, ON_DEMAND]],
                          "scored_unit": "frozen task, pairwise-complete on each metric",
                          "interval": "pointwise paired percentile bootstrap 95%, 10000 replicates",
                          "mcnemar": "exact two-sided, unadjusted",
                          "noninferiority_margin": None, "formal_noninferiority_claim": False,
                          "interpretation": "No tolerated deficit was preregistered; similar point estimates or a "
                                            "nonsignificant test do not establish noninferiority. The tier was selected "
                                            "on this cohort. Billed amounts and tokens missing on failed calls are unknown."}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decision", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, default=trial.TRIAL)
    parser.add_argument("--packets", type=Path, default=trial.PACKETS)
    parser.add_argument("--evidence", type=Path, default=trial.EXPERIMENT)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--open-reviews", type=Path, action="append", default=[])
    args = parser.parse_args()
    args.only = None
    data = summarize(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    runner.save_result(args.output, data)
    print(f"Efficiency study: {data['status']}")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, TypeError, ValueError) as error:
        sys.exit(str(error))
