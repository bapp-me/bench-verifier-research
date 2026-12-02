"""Summarize paired, blinded Experiment 03 audits and their measured model costs."""

import argparse
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = ROOT.parent / "02-semantic-defects"
DEFAULT_RUNTIME = ROOT.parents[2] / ".runtime" / "auditor-failure-diagnosis"
sys.path.insert(0, str(PREVIOUS / "scripts"))
import score_audits as old
from run_codex import digest, parse_json, save_result


GROUPS = ("G0", "G1", "G2", "G3", "G4")
PAIRS = (("G0", "G1"), ("G1", "G2"), ("G2", "G3"), ("G3", "G4"), ("G0", "G4"))
METRICS = old.METRICS
OPEN_STATUSES = ("confirmed", "risk", "unsupported", "unresolved")


def load(path):
    return parse_json(path.read_bytes())


def attempts_at(directory, stem):
    """A copied receipt for the same attempt counts once; distinct attempts retain costs."""
    paths = [*sorted(directory.glob(f"{stem}.attempt-*.json")), directory / f"{stem}.json"]
    attempts = {}
    for path in paths:
        if not path.is_file():
            continue
        raw = load(path)
        start = raw["started_at"]
        entry = {key: raw.get(key) for key in ("started_at", "elapsed_seconds", "usage", "status", "error")}
        if start in attempts and attempts[start] != entry:
            raise ValueError(f"Inconsistent duplicate attempt at {path}")
        attempts[start] = entry
    return [dict(attempts[start], attempt_ordinal=index)
            for index, start in enumerate(sorted(attempts), 1)]


def model_cost(attempts):
    usage = Counter()
    retry_usage = Counter()
    failures = Counter()
    starts, ends = [], []
    elapsed = 0
    for row in attempts:
        duration = row["elapsed_seconds"]
        start = datetime.fromisoformat(row["started_at"])
        starts.append(start)
        ends.append(start + timedelta(seconds=duration))
        elapsed += duration
        usage.update(row["usage"] or {})
        if row.get("attempt_ordinal", 1) > 1:
            retry_usage.update(row["usage"] or {})
        if row["status"] != "ok":
            error = row["error"] or {}
            status = error.get("http_status")
            failures[error.get("provider_reason") or (f"http_{status}" if status else error.get("kind", "unknown"))] += 1
    return {
        "attempts": len(attempts), "returned_ok": sum(row["status"] == "ok" for row in attempts),
        "calls_with_metered_tokens": sum(row["usage"] is not None for row in attempts),
        "measured_tokens": dict(usage), "failures": dict(failures),
        "retry_attempts": sum(row.get("attempt_ordinal", 1) > 1 for row in attempts),
        "retry_calls_with_metered_tokens": sum(row.get("attempt_ordinal", 1) > 1 and row["usage"] is not None
                                               for row in attempts),
        "retry_measured_tokens": dict(retry_usage),
        "summed_call_seconds": round(elapsed, 3),
        "first_start_to_last_finish_seconds": round((max(ends) - min(starts)).total_seconds(), 3) if starts else None,
    }


def with_transitions(cases, left, right, metric):
    result = old.paired_metric(cases, left, right, metric)
    ids = {name: [] for name in ("left_only", "right_only", "both_hit", "both_miss", "unresolved")}
    for case_id, case in sorted(cases.items()):
        if left not in case["arms"] or right not in case["arms"] or not old.evaluable(case, metric):
            continue
        a, b = (case["arms"][arm].get(metric) for arm in (left, right))
        if a is None or b is None:
            category = "unresolved"
        else:
            category = {(True, False): "left_only", (False, True): "right_only",
                        (True, True): "both_hit", (False, False): "both_miss"}[(a, b)]
        ids[category].append(case_id)
    result["case_ids"] = ids
    return result


def group_summary(cases, group):
    result = old.summarize_arm(cases, group)
    return {key: result[key] for key in ("planned", "availability", "reference_status", "graded_audits",
                                         "verdicts", "abstention_rate", "metrics")}


def comparison_summary(cases, pairs):
    summaries = {}
    for left, right in pairs:
        comparisons = {metric: with_transitions(cases, left, right, metric) for metric in METRICS}
        benchmarks = sorted({case["benchmark"] for case in cases.values()})
        comparisons["strict_root_by_benchmark"] = {
            name: with_transitions({k: v for k, v in cases.items() if v["benchmark"] == name},
                                   left, right, "strict_root")
            for name in benchmarks
        }
        summaries[f"{left}-{right}"] = comparisons
    return summaries


def read_open(paths):
    reviews = {}
    for path in paths:
        for number, line in enumerate(path.read_bytes().splitlines(), 1):
            if not line.strip():
                continue
            row = parse_json(line)
            identity = (row["repeat"], row["task_id"], row["group"])
            findings = row["findings"]
            if identity in reviews or not isinstance(findings, list):
                raise ValueError(f"Invalid or duplicate independent review at {path}:{number}")
            for item in findings:
                if (item["status"] not in OPEN_STATUSES or not isinstance(item["key"], str) or not item["key"].strip()
                        or not isinstance(item["evidence"], str) or not item["evidence"].strip()):
                    raise ValueError(f"Invalid independent finding at {path}:{number}")
            reviews[identity] = row
    return reviews


def open_summary(keys, reviews):
    keys = list(keys)
    reports = {status: Counter() for status in OPEN_STATUSES}
    for key in keys:
        for finding in reviews.get(key, {}).get("findings", []):
            reports[finding["status"]][(key[1], finding["key"])] += 1
    return {
        "eligible_audits": len(keys), "independently_checked_audits": sum(key in reviews for key in keys),
        "by_evidence_status": {
            status: {"reports": sum(counts.values()), "distinct_case_issue_pairs": len(counts),
                     "repeat_reports": sum(counts.values()) - len(counts),
                     "case_issue_keys": [[case_id, issue, n] for (case_id, issue), n in sorted(counts.items())]}
            for status, counts in reports.items()
        },
    }


def make_cases(plan, cards, ids):
    cases = {}
    for i in ids:
        card = cards[i]
        case = {"benchmark": plan[i]["benchmark"], "task": plan[i]["task"], "classification": card["classification"],
                "evaluable": sorted(f for f in ("root", "acceptance_example", "repair", "supporting_evidence",
                                                "anchoring_attributes") if card.get(f)), "arms": {}}
        if card["classification"] == "control":
            case["control_scope"] = card.get("control_scope", "whole")
        cases[i] = case
    return cases


def score_repeat(number, cases, groups, runtime, hashes, grade_schema, reviews, partial,
                 *, export_subdir="blind", grades_subdir="grades"):
    rep = f"rep-{number}"
    export = runtime / export_subdir / rep
    grades = runtime / grades_subdir / rep
    index = load(export / "index.json")
    if any(index[k] != v for k, v in hashes.items()):
        raise ValueError(f"Frozen plan/reference digest mismatch for {rep}")
    if (index["repeat"] != number or index.get("grading_mode") != "common_fact_check_appendix"
            or not re.fullmatch(r"[0-9a-f]{64}", index.get("appendix_sha256") or "")):
        raise ValueError(f"Blinded export lacks the registered common appendix or repetition for {rep}")
    combos = {(i, group) for i in cases for group in groups}
    indexed = {(i, group) for i, case in index["cases"].items() for group in case["arms"]}
    if indexed - combos:
        raise ValueError(f"Blinded export contains cases or groups outside the frozen schedule: {indexed - combos}")
    seen_ids = set()
    attempts = {group: {"audit": [], "grade": []} for group in groups}
    for case_id, group in sorted(combos):
        raw_index = index["cases"].get(case_id, {})
        case = cases[case_id]
        for field in ("classification", "control_scope"):
            if raw_index and raw_index.get(field) != case.get(field):
                raise ValueError(f"Frozen reference differs from blinded index for {case_id}: {field}")
        src = raw_index.get("arms", {}).get(group, {})
        audit_dir = runtime / "runs" / rep / case_id / group
        audit_attempts = attempts_at(audit_dir, "first") + attempts_at(audit_dir, "final")
        attempts[group]["audit"].extend(audit_attempts)
        row = {"status": src.get("status", "missing"), "graded": False, "usage": {}}
        case["arms"][group] = row
        grade_attempts = []
        review_id = src.get("review_id")
        if review_id:
            if review_id in seen_ids or not re.fullmatch(r"[0-9a-f]{32}", review_id):
                raise ValueError(f"Invalid blind ID in {rep}: {review_id}")
            seen_ids.add(review_id)
            packet_bytes = (export / "blind" / review_id / "instruction.txt").read_bytes()
            if digest(packet_bytes) != src["sha256"] or src["status"] != "submitted":
                raise ValueError(f"Blinded export integrity failure for {rep}/{case_id}/{group}")
            if not (audit_dir / "final.json").is_file() or load(audit_dir / "final.json")["status"] != "ok":
                raise ValueError(f"Audit receipt missing or failed for {rep}/{case_id}/{group}")
            packet = parse_json(packet_bytes)
            grade_attempts = attempts_at(grades, review_id)
            attempts[group]["grade"].extend(grade_attempts)
            if (grades / f"{review_id}.json").is_file() and "status" not in load(grades / f"{review_id}.json"):
                raise ValueError("Grading requires an observable model receipt")
            grade = old.grade_from(grades, packet_bytes, review_id, grade_schema)
            scored = old.observations(packet, [grade])
            row.update({k: scored[k] for k in ("graded", "verdict", "confirmed_claim", *METRICS) if k in scored})
            row["blind_packet_sha256"] = src["sha256"]
        if not partial and not row["graded"]:
            raise ValueError(f"Incomplete audit/grading for {rep}/{case_id}/{group}; use --partial for interim data")
        row["cost"] = {"audit": model_cost(audit_attempts), "grade": model_cost(grade_attempts)}
        open_record = reviews.get((number, case_id, group))
        if open_record is not None:
            if (open_record.get("blind_packet_sha256") is not None
                    and open_record["blind_packet_sha256"] != row.get("blind_packet_sha256")):
                raise ValueError(f"Independent open-finding review belongs to a different answer: {case_id}/{group}")
            if not review_id:
                raise ValueError(f"Missing submitted answer for independently reviewed case: {case_id}/{group}")
            row["independent_open_findings"] = [{k: f[k] for k in ("key", "status")}
                                                for f in open_record["findings"]]
    foreign = {path.stem.split(".attempt-")[0] for path in grades.glob("*.json")} - seen_ids
    if foreign:
        raise ValueError(f"Grades without blinded-export lineage in {rep}: {sorted(foreign)}")
    pairs = [(a, b) for a, b in PAIRS if a in groups and b in groups]
    summaries = {group: group_summary(cases, group) for group in groups}
    for group, values in attempts.items():
        summaries[group]["model_cost"] = {k: model_cost(v) for k, v in values.items()}
        summaries[group]["independent_open_review"] = open_summary(((number, i, group) for i in cases), reviews)
    return {
        "grading_appendix_sha256": index["appendix_sha256"],
        "groups": summaries, "paired": comparison_summary(cases, pairs),
        "model_cost": {k: model_cost([r for values in attempts.values() for r in values[k]])
                       for k in ("audit", "grade")},
        "independent_open_review": open_summary(((number, i, group) for i, group in combos), reviews),
        "cases": cases,
    }


def open_review_cost(runtime, number, ids):
    directory = runtime / "open" / "trial" / f"rep-{number}"
    standard = [r for i in ids for r in attempts_at(directory, i)]
    keyed = [r for i in ids for r in attempts_at(directory / "keyed", i)]
    return {**model_cost(standard + keyed), "original_format_cost": model_cost(standard),
            "keyed_recovery_cost": model_cost(keyed)}


def efficiency_gate(cases, partial):
    ranked = []
    candidates = {}
    benchmarks = sorted({case["benchmark"] for case in cases.values()})
    for group in GROUPS[1:]:
        root = with_transitions(cases, "G0", group, "strict_root")
        net = root["right_only"] - root["left_only"]
        net_by_benchmark = {
            bench: (sum(cases[i]["benchmark"] == bench for i in root["case_ids"]["right_only"])
                    - sum(cases[i]["benchmark"] == bench for i in root["case_ids"]["left_only"]))
            for bench in benchmarks
        }
        controls = with_transitions(cases, "G0", group, "control_false_positive")
        qualifies = (net >= 3 and sum(gain > 0 for gain in net_by_benchmark.values()) >= 2
                     and controls["eligible"] == controls["scored"] == 2 and controls["right_only"] == 0)
        candidates[group] = {"strict_root_vs_G0": root, "net_gain": net, "net_by_benchmark": net_by_benchmark,
                             "whole_control_false_positive_vs_G0": controls, "meets_gate": qualifies}
        if qualifies:
            ranked.append((-net, group))
    selected = min(ranked)[1] if ranked and not partial else None
    return {"decision": "unresolved" if partial else "run" if selected else "do_not_run",
            "selected_group": selected, "candidates": candidates}


def stability(primary, repeat, groups, number):
    result = {}
    for group in groups:
        paired_cases = {}
        for i, case in repeat["cases"].items():
            paired_cases[i] = {**case, "arms": {"first": primary["cases"][i]["arms"][group],
                                                 "repeat": case["arms"][group]}}
        result[group] = {metric: with_transitions(paired_cases, "first", "repeat", metric) for metric in METRICS}
    return {"first_repeat": 1, "second_repeat": number, "groups": result}


def run(args):
    plan_path, card_path = PREVIOUS / "formal_plan.json", PREVIOUS / "formal_reference_cards.jsonl"
    plan = {case["id"]: case for case in load(plan_path)["cases"]}
    cards = old.reference_cards(card_path)
    if set(plan) != set(cards):
        raise ValueError("Frozen task and reference populations differ")
    history = load(PREVIOUS / "formal_results.json")
    hashes = {"plan_sha256": digest(plan_path.read_bytes()), "references_sha256": digest(card_path.read_bytes())}
    if any(history[k] != v for k, v in hashes.items()) or set(history["cases"]) != set(plan):
        raise ValueError("Historical results do not match this frozen population")
    grade_schema = load(PREVIOUS / "prompts" / "grade.schema.json")
    reviews = read_open(args.open_reviews)
    selected = {1: (list(plan), GROUPS)}
    if not args.first_only:
        spec = load(args.repeat_plan)
        ids, groups, repeat = spec["case_ids"], spec["groups"], spec["repeat"]
        if (repeat <= 1 or not ids or not groups or len(set(ids)) != len(ids) or len(set(groups)) != len(groups)
                or set(ids) - set(plan) or set(groups) - set(GROUPS)):
            raise ValueError("Invalid registered repetition schedule")
        selected[repeat] = (ids, groups)
    allowed_keys = {(n, i, group) for n, (ids, groups) in selected.items() for i in ids for group in groups}
    if set(reviews) - allowed_keys:
        raise ValueError("Independent open-finding records outside requested sample")
    rounds = {n: score_repeat(n, make_cases(plan, cards, ids), groups, args.runtime, hashes,
                               grade_schema, reviews, args.partial) for n, (ids, groups) in selected.items()}
    if len({round_["grading_appendix_sha256"] for round_ in rounds.values()}) != 1:
        raise ValueError("Registered repeats must share the primary scoring appendix")
    for number, (ids, _) in selected.items():
        rounds[number]["model_cost"]["independent_open_review"] = open_review_cost(args.runtime, number, ids)
    result = {
        "version": 1, "primary_metric": "strict_root", "interim": args.partial, **hashes,
        "inference": {"paired_bootstrap_replicates": 10000, "seed": 20261202, "unit": "frozen task",
                      "interval": "pointwise percentile 95%", "mcnemar": "exact two-sided, unadjusted",
                      "open_review_unit": "frozen task + adjudicated nonfocal issue key"},
        "historical_reference_only": {
            "source": "https://github.com/bapp-me/bench-verifier-research/blob/a57ce8b5fc0d88b63b8afa84c3180641b72c5065/experiments/02-semantic-defects/formal_results.json",
            "matched_D2_E_on_strict_root": history["main_e_minus_d2"],
            "all_eligible_by_group": {arm: history["arms"][arm]["metrics"]["strict_root"] for arm in ("D", "D2", "E")},
        },
        "efficiency_gate": efficiency_gate(rounds[1]["cases"], args.partial),
        "primary": rounds[1], "registered_repetitions": {f"rep-{n}": value for n, value in rounds.items() if n > 1},
        "within_group_repeat_stability": {
            f"rep-1_vs_rep-{n}": stability(rounds[1], rounds[n], groups, n)
            for n, (_, groups) in selected.items() if n > 1
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    save_result(args.output, result)
    print(f"Summarized {sum(len(ids)*len(groups) for ids, groups in selected.values())} scheduled audits")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--repeat-plan", type=Path, default=ROOT / "repeats.json")
    parser.add_argument("--first-only", action="store_true", help="Summarize the 43-task primary cohort only")
    parser.add_argument("--partial", action="store_true", help="Emit an explicitly interim result for incomplete grades")
    parser.add_argument("--open-reviews", type=Path, action="append", default=[],
                        help="Independent JSONL verification, one entry per task_id/group/repeat with findings[]")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        run(args)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        parser.exit(2, f"summarize_trial.py: {exc}\n")


if __name__ == "__main__":
    main()
