"""Export blinded grading packets and summarize task-level audit judgments."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import random
import re
import secrets
import sys

from run_codex import AUDIT_SLICES, MODELS, SLICES, digest, parse_json, save_result, validate_output


PROMPTS = Path(__file__).resolve().parents[1] / "prompts"
ARMS = ("A", "B", "C", "D", "D2", "E")
PAIRS = (("A", "B"), ("B", "C"), ("C", "D"), ("D", "E"), ("D2", "E"))
CONFIRMED = "confirmed_defect"
RISK = "supported_risk"
FIELDS = ("focal_conflict", "focal_evidence", "root_correct", "root_evidence",
          "example_correct", "location_correct", "repair_correct", "valid_claim", "about_focal_requirement")
CARD_FIELDS = ("case_id", "classification", "focal_requirement", "policy", "root",
               "supporting_evidence", "material_limits")
OPTIONAL_CARD_FIELDS = ("acceptance_example", "repair", "anchoring_attributes", "control_scope")


def read_json(path):
    return parse_json(path.read_bytes())


def reference_cards(path):
    records = ([parse_json(line) for line in path.read_bytes().splitlines() if line.strip()]
               if path.suffix.lower() == ".jsonl" else read_json(path))
    if not isinstance(records, list):
        raise ValueError("Reference cards must be a JSON array or JSONL")
    cards = {}
    for card in records:
        if not isinstance(card, dict):
            raise ValueError("Each reference card must be a JSON object")
        missing = set(CARD_FIELDS).difference(card)
        extra = set(card).difference(CARD_FIELDS, OPTIONAL_CARD_FIELDS)
        if missing or extra:
            raise ValueError(f"Invalid reference card keys: missing {sorted(missing)}, extra {sorted(extra)}")
        case_id = card["case_id"]
        if case_id in cards or card["classification"] not in ("defect", "control", "uncertain"):
            raise ValueError(f"Duplicate or invalid reference card: {case_id}")
        if "control_scope" in card and (
            card["classification"] != "control" or card["control_scope"] not in ("whole", "focal")
        ):
            raise ValueError(f"Invalid control scope: {case_id}")
        if any(not isinstance(card[field], str) or not card[field].strip()
               for field in ("focal_requirement", "policy")):
            raise ValueError(f"Reference focus and policy must be nonempty text: {case_id}")
        for field in ("root", "acceptance_example", "repair"):
            value = card.get(field)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"Reference {field} must be nonempty text or null: {case_id}")
        evidence = card["supporting_evidence"]
        if not isinstance(evidence, list) or any(
            not isinstance(item, dict) or not {"locator", "supports"} <= set(item) <= {"locator", "supports", "url"}
            or any(not isinstance(value, str) or not value.strip() for value in item.values())
            for item in evidence
        ):
            raise ValueError(f"Invalid reference evidence: {case_id}")
        if card["classification"] == "defect" and not evidence:
            raise ValueError(f"A confirmed defect requires adjudicable evidence: {case_id}")
        limits = card["material_limits"]
        attributes = card.get("anchoring_attributes", {})
        if not isinstance(limits, list) or any(not isinstance(item, str) for item in limits):
            raise ValueError(f"Reference material limits must be a string array: {case_id}")
        if not isinstance(attributes, dict) or any(
            not key or not isinstance(value, str) or not value.strip() for key, value in attributes.items()
        ):
            raise ValueError(f"Reference anchoring attributes must map IDs to explanations: {case_id}")
        cards[case_id] = card
    return cards


def usage_for(directory):
    counts = Counter()
    for stage in ("first", "final"):
        seen = set()
        for file in sorted(directory.glob(f"{stage}.attempt-*.json")) + [directory / f"{stage}.json"]:
            if not file.is_file():
                continue
            record = read_json(file)
            started = record["started_at"]
            if started in seen:
                continue
            seen.add(started)
            counts["calls"] += 1
            counts["elapsed_seconds"] += record["elapsed_seconds"]
            counts["calls_with_usage"] += record.get("usage") is not None
            counts.update(record.get("usage") or {})
            if record["status"] != "ok":
                error = record.get("error") or {}
                failure = error.get("provider_reason") or error.get("kind", "unknown")
                counts[f"failure:{failure}"] += 1
    counts["elapsed_seconds"] = round(counts["elapsed_seconds"], 3)
    return dict(counts)


def receipt_matches(record, manifest, arm, role, note=None):
    model, effort = MODELS["sol"]
    invocation = record.get("invocation") or {}
    count = 2 if role == "interpret" and arm == "E" else AUDIT_SLICES[arm]
    expected_slices = SLICES[:count]
    if (
        record.get("role") != role or record.get("condition") != arm
        or record.get("reviewer") != "sol" or invocation.get("model") != model
        or invocation.get("reasoning_effort") != effort
        or invocation.get("visible_slices") != list(expected_slices)
    ):
        return False
    evidence = invocation.get("evidence") or []
    seen = {item["path"]: {key: item[key] for key in ("bytes", "sha256")} for item in evidence}
    expected = {path: properties for path, properties in manifest.items()
                if path.split("/", 1)[0] in expected_slices}
    if note is not None:
        content = json.dumps(note, ensure_ascii=False, sort_keys=True).encode("utf-8")
        expected["independent_note.json"] = {"bytes": len(content), "sha256": digest(content)}
    return len(seen) == len(evidence) and seen == expected


def select_output(directory, manifest, arm, schemas):
    note = None
    for stage in ("first", "final") if arm in ("D2", "E") else ("final",):
        file = directory / f"{stage}.json"
        if not file.is_file():
            return None, f"missing_{stage}_receipt"
        record = read_json(file)
        if record.get("status") != "ok":
            error = record.get("error") or {}
            return None, error.get("provider_reason") or error.get("kind", "failed")
        role = "interpret" if stage == "first" else "audit"
        if not receipt_matches(record, manifest, arm, role, note):
            return None, "receipt_mismatch"
        schema = schemas[role]
        output = record.get("output")
        validate_output(output, schema, schema)
        note = output
    return output, "submitted"


def blind_output(value):
    if isinstance(value, str):
        value = re.sub(r"\b(?:audit|experimental|information)\s+(?:arm|condition|group)\s+"
                       r"(?:D2|[A-E])\b|\barm\s+(?:D2|[A-E])\b",
                       "[annotation redacted]", value, flags=re.IGNORECASE)
        return re.sub(r"(?:\./)?independent_note\.json\b", "[non-source citation]", value,
                      flags=re.IGNORECASE)
    if isinstance(value, list):
        return [blind_output(child) for child in value]
    if isinstance(value, dict):
        return {key: blind_output(child) for key, child in value.items()}
    return value


def confirmed_claim(audit):
    return audit["verdict"] == CONFIRMED or any(
        finding["status"] == CONFIRMED for finding in audit["findings"]
    )


def export(args):
    if not args.runs.is_dir():
        raise ValueError("Run directory does not exist")
    plan = read_json(args.plan)
    cards = reference_cards(args.references)
    schemas = {name: read_json(PROMPTS / f"{name}.schema.json") for name in ("audit", "interpret")}
    cases = {}
    packets = {}
    for case in plan["cases"]:
        case_id = case["id"]
        if case_id in cases or not re.fullmatch(r"case-[0-9a-f]{6,16}", case_id):
            raise ValueError(f"Duplicate or invalid case ID: {case_id}")
        arms = case["conditions"]
        if not arms or set(arms).difference(ARMS) or len(set(arms)) != len(arms):
            raise ValueError(f"Invalid plan arms: {case_id}")
        manifest = case["file_receipts"]
        slices = {path.split("/", 1)[0] for path in manifest}
        case_row = {
            "classification": "missing_reference", "evaluable": [],
            "main_materials": {"D", "D2", "E"} <= set(arms) and set(SLICES) <= slices,
            "arms": {},
        }
        cases[case_id] = case_row
        card = cards.get(case_id)
        if card:
            case_row["classification"] = card["classification"]
            if card["classification"] == "control":
                case_row["control_scope"] = card.get("control_scope", "whole")
            case_row["evaluable"] = sorted(
                field for field in ("root", "acceptance_example", "repair", "supporting_evidence",
                                    "anchoring_attributes") if card.get(field)
            )
        for arm in arms:
            directory = args.runs / "audit" / case_id / arm
            answer, status = select_output(directory, manifest, arm, schemas)
            row = {"status": status, "usage": usage_for(directory)}
            case_row["arms"][arm] = row
            if answer is None:
                continue
            row.update(verdict=answer["verdict"], confirmed_claim=confirmed_claim(answer))
            if card is None:
                continue
            review_id = secrets.token_hex(16)
            reference = {key: value for key, value in card.items() if key != "case_id"}
            reference["supporting_evidence"] = [
                {key: item[key] for key in ("locator", "supports")} for item in card["supporting_evidence"]
            ]
            packet = json.dumps({"reference": reference, "audit": blind_output(answer)},
                                ensure_ascii=False, indent=2, allow_nan=False)
            packets[review_id] = packet.encode("utf-8")
            row.update(review_id=review_id, sha256=digest(packets[review_id]))
    if set(cards).difference(cases):
        raise ValueError("Some reference card IDs are outside the plan")
    args.output.mkdir(parents=True)
    (args.output / "blind").mkdir()
    for review_id, packet in sorted(packets.items()):
        folder = args.output / "blind" / review_id
        folder.mkdir()
        (folder / "instruction.txt").write_bytes(packet)
    index = {"version": 1, "plan_phase": plan["phase"], "plan_sha256": digest(args.plan.read_bytes()),
             "references_sha256": digest(args.references.read_bytes()), "cases": cases}
    save_result(args.output / "index.json", index)
    print(f"Exported {len(packets)} blinded audit packets")


def grade_from(directory, packet, review_id, schema):
    path = directory / f"{review_id}.json"
    if not path.is_file():
        return None
    row = read_json(path)
    if "status" in row:
        if row["status"] != "ok":
            return None
        review = row.get("invocation") or {}
        evidence = review.get("evidence")
        model, effort = MODELS["sol"]
        prompt_bytes = (PROMPTS / "grade.md").read_bytes()
        schema_bytes = (PROMPTS / "grade.schema.json").read_bytes()
        if (
            review.get("model") != model or review.get("reasoning_effort") != effort
            or review.get("prompt_file_sha256") != digest(prompt_bytes)
            or review.get("output_schema_sha256") != digest(schema_bytes)
            or not isinstance(evidence, list) or len(evidence) != 1
            or evidence[0].get("path") != "instruction.txt"
            or evidence[0].get("sha256") != digest(packet)
        ):
            raise ValueError(f"Grader receipt differs from frozen packet or configuration: {review_id}")
        row = row["output"]
    validate_output(row, schema, schema)
    return row


def indexed_grade(row, audit, attributes):
    if row is None:
        return None
    findings = {item["finding_index"]: item for item in row["findings"]}
    anchors = {item["attribute_id"]: item["status"] for item in row["anchoring"]}
    if len(findings) != len(row["findings"]) or set(findings) != set(range(len(audit["findings"]))):
        raise ValueError("Grading rows must cover each audit finding exactly once")
    if len(anchors) != len(row["anchoring"]) or set(anchors) != set(attributes):
        raise ValueError("Grading rows must cover each predeclared anchoring attribute exactly once")
    for index, finding in enumerate(audit["findings"]):
        locators = [item["locator"].strip() for item in finding["evidence"]]
        has_source_citation = any(locator and not locator.startswith("[non-source citation]")
                                  for locator in locators)
        if not has_source_citation and any(findings[index][field] is True
                                           for field in ("focal_evidence", "root_evidence", "location_correct")):
            raise ValueError(f"Finding {index} received citation credit without a source citation")
    return findings, anchors


def agree(values, unsure=None):
    return values[0] if values and all(value == values[0] for value in values) else unsure


def maybe_any(values):
    return True if True in values else None if None in values else False


def maybe_all(*values):
    return False if False in values else None if None in values else True


def observations(packet, inputs):
    audit = packet["audit"]
    attributes = packet["reference"].get("anchoring_attributes", {})
    judgments = [indexed_grade(row, audit, attributes) for row in inputs]
    all_returned = all(item is not None for item in judgments)
    available = judgments if all_returned else []
    confirmed = confirmed_claim(audit)
    if not available:
        return {"graded": False, "verdict": audit["verdict"], "confirmed_claim": confirmed}

    rows = []
    disagreements = 0
    for index, finding in enumerate(audit["findings"]):
        row = {}
        for field in FIELDS:
            values = [items[index][field] for items, _ in available]
            row[field] = agree(values)
            disagreements += len(set(values)) > 1
        rows.append({**row, "status": finding["status"]})
    anchors = {}
    for attribute in attributes:
        values = [statuses[attribute] for _, statuses in available]
        anchors[attribute] = agree(values, "uncertain")
        disagreements += len(set(values)) > 1
    active = [row for row in rows if row["status"] in (CONFIRMED, RISK)]
    confirmed_rows = [row for row in rows if row["status"] == CONFIRMED]

    def matches(*fields, candidates=active):
        return maybe_any([maybe_all(row["focal_conflict"], *(row[field] for field in fields))
                          for row in candidates])

    return {
        "graded": True, "verdict": audit["verdict"], "confirmed_claim": confirmed,
        "strict_detection": matches("focal_evidence", candidates=confirmed_rows),
        "supported_risk": matches("focal_evidence", candidates=[row for row in active if row["status"] == RISK]),
        "root_correct": matches("root_correct"),
        "strict_root": matches("focal_evidence", "root_correct", "root_evidence"),
        "example_correct": matches("example_correct"), "location_correct": matches("location_correct"),
        "repair_correct": matches("repair_correct"),
        "extra_supported": maybe_any([maybe_all(row["valid_claim"], None if row["focal_conflict"] is None
                                                else not row["focal_conflict"]) for row in active]),
        "control_false_positive": (confirmed and not confirmed_rows) or maybe_any([
            None if row["valid_claim"] is None else not row["valid_claim"] for row in confirmed_rows
        ]),
        "control_correct_closure": audit["verdict"] == "no_material_issue" and not active,
        "scoped_control_false_positive": None if confirmed and not confirmed_rows else maybe_any([
            maybe_all(row["about_focal_requirement"], None if row["valid_claim"] is None else not row["valid_claim"])
            for row in confirmed_rows
        ]),
        "anchors": anchors, "unmapped_hard_requirements": sorted({
            requirement for row in inputs for requirement in row["unmapped_hard_requirements"]
        }),
        "disagreements": disagreements,
    }


def fraction(numerator, denominator):
    return numerator / denominator if denominator else None


def counts_for(values):
    hits = values.count(True)
    misses = values.count(False)
    return {"eligible": len(values), "scored": hits + misses, "hits": hits, "misses": misses,
            "unresolved": values.count(None), "rate": fraction(hits, hits + misses),
            "hits_per_eligible": fraction(hits, len(values))}


def evaluable(case, metric):
    if metric == "scoped_control_false_positive":
        return case["classification"] == "control" and case.get("control_scope") == "focal"
    if metric.startswith("control_"):
        return case["classification"] == "control" and case.get("control_scope", "whole") == "whole"
    if case["classification"] != "defect":
        return False
    field = {"root_correct": "root", "strict_root": "root", "example_correct": "acceptance_example",
             "location_correct": "supporting_evidence", "repair_correct": "repair"}.get(metric)
    return field is None or field in case["evaluable"]


METRICS = ("strict_detection", "supported_risk", "root_correct", "strict_root", "example_correct",
           "location_correct", "repair_correct", "control_false_positive", "control_correct_closure",
           "scoped_control_false_positive")


def summarize_arm(cases, arm):
    planned = [case for case in cases.values() if arm in case["arms"]]
    rows = [case["arms"][arm] for case in planned]
    stats = {}
    for metric in METRICS:
        eligible = [case["arms"][arm] for case in planned if evaluable(case, metric)]
        stats[metric] = counts_for([row.get(metric) for row in eligible])
        submitted = sum(row["status"] == "submitted" for row in eligible)
        stats[metric]["submitted"] = submitted
        stats[metric]["missing_audits"] = len(eligible) - submitted
        stats[metric]["submitted_unresolved"] = sum(
            row["status"] == "submitted" and row.get(metric) is None for row in eligible
        )
        stats[metric]["hits_per_submitted"] = fraction(stats[metric]["hits"], submitted)
        if metric in METRICS[2:7]:
            stats[metric]["among_detected"] = counts_for([
                row.get(metric) for row in eligible if row.get("strict_detection") is True
            ])
    results = Counter(row.get("verdict") for row in rows if row.get("verdict") is not None)
    scored_defects = stats["strict_detection"]
    focal_fp = sum(
        case["classification"] == "defect" and row.get("strict_detection") is False
        and row.get("confirmed_claim") is True
        for case, row in zip(planned, rows)
    )
    tp = scored_defects["hits"]
    fp = focal_fp + stats["control_false_positive"]["hits"]
    fn = scored_defects["misses"]
    usage = Counter()
    for row in rows:
        usage.update(row["usage"])
    usage["elapsed_seconds"] = round(usage["elapsed_seconds"], 3)
    return {
        "planned": len(planned), "availability": Counter(row["status"] for row in rows),
        "reference_status": Counter(case["classification"] for case in planned),
        "verdicts": results, "graded_audits": sum(row.get("graded", False) for row in rows),
        "confirmed_claims": sum(row.get("confirmed_claim", False) for row in rows),
        "extra_supported": counts_for([row.get("extra_supported") for row in rows
                                       if row["status"] == "submitted"]),
        "abstention_rate": fraction(results["insufficient_evidence"], sum(results.values())),
        "recall": fraction(tp, tp + fn), "precision": fraction(tp, tp + fp),
        "f1": fraction(2 * tp, 2 * tp + fn + fp), "tp": tp, "fp": fp, "fn": fn,
        "disagreements": sum(row.get("disagreements", 0) for row in rows),
        "usage": usage, "metrics": stats,
    }


def paired_interval(left_only, right_only, total):
    if not total:
        return None
    generator = random.Random(20261202)
    weights = (left_only, total - left_only - right_only, right_only)
    draws = sorted(sum(generator.choices((-1, 0, 1), weights=weights, k=total)) / total
                   for _ in range(10000))
    return [draws[249], draws[9749]]


def paired_metric(cases, left, right, metric, main=False):
    pairs = [(case["arms"][left], case["arms"][right]) for case in cases.values()
             if left in case["arms"] and right in case["arms"] and evaluable(case, metric)
             and (not main or case["main_materials"])]
    counts = Counter((a[metric], b[metric]) for a, b in pairs
                     if a.get(metric) is not None and b.get(metric) is not None)
    total = sum(counts.values())
    left_only, right_only = counts[True, False], counts[False, True]
    discordant = left_only + right_only
    tail = sum(math.comb(discordant, k) for k in range(min(left_only, right_only) + 1))
    return {
        "eligible": len(pairs), "both_submitted": sum(a["status"] == b["status"] == "submitted" for a, b in pairs),
        "scored": total, "unresolved": len(pairs) - total,
        "left_only": left_only, "right_only": right_only,
        "both_hit": counts[True, True], "both_miss": counts[False, False],
        "left_rate": fraction(left_only + counts[True, True], total),
        "right_rate": fraction(right_only + counts[True, True], total),
        "right_minus_left": fraction(right_only - left_only, total),
        "mcnemar_exact_two_sided": min(1.0, (2 * tail) / (2 ** discordant)) if total else None,
        "paired_bootstrap_95_interval": paired_interval(left_only, right_only, total),
    }


def paired_anchors(cases, left, right):
    transitions = Counter()
    task_counts = Counter()
    by_case = {}
    for case_id, case in cases.items():
        arms = case["arms"]
        if left not in arms or right not in arms or "anchoring_attributes" not in case["evaluable"]:
            continue
        a, b = arms[left], arms[right]
        first, second = a.get("anchors"), b.get("anchors")
        if first is None or second is None:
            by_case[case_id] = {"status": "unresolved"}
            task_counts["unresolved"] += 1
            continue
        changes = []
        labels = set()
        for attribute, before in first.items():
            after = second[attribute]
            label = f"{before}->{after}" if "uncertain" not in (before, after) else "uncertain"
            transitions[label] += 1
            changes.append({"attribute": attribute, "before": before, "after": after})
            if label == "uncertain":
                labels.add("unresolved")
            elif after == "unsupported" and before != "unsupported":
                labels.add("unsupported_added")
            elif before == "unsupported" and after != "unsupported":
                labels.add("unsupported_removed")
            if before == "absent" and after == "supported":
                labels.add("supported_added")
        if a["unmapped_hard_requirements"] or b["unmapped_hard_requirements"]:
            labels.add("unmapped_pending")
        task_counts.update(labels or {"unchanged"})
        by_case[case_id] = {"status": "graded", "attributes": changes,
                           "unmapped_left": a["unmapped_hard_requirements"],
                           "unmapped_right": b["unmapped_hard_requirements"]}
    return {"eligible_cases": len(by_case),
            "graded_cases": sum(row["status"] == "graded" for row in by_case.values()),
            "scored_attributes": sum(transitions.values()) - transitions["uncertain"],
            "case_changes": task_counts, "attribute_transitions": transitions, "by_case": by_case}


def summarize(args):
    index = read_json(args.export / "index.json")
    if index["version"] != 1:
        raise ValueError("Unsupported export version")
    schema = read_json(PROMPTS / "grade.schema.json")
    known_reviews = set()
    for case in index["cases"].values():
        for row in case["arms"].values():
            review_id = row.get("review_id")
            if review_id is None:
                continue
            known_reviews.add(review_id)
            data = (args.export / "blind" / review_id / "instruction.txt").read_bytes()
            if row["sha256"] != digest(data):
                raise ValueError(f"Blinded input changed since export: {review_id}")
            inputs = [grade_from(directory, data, review_id, schema) for directory in args.grades]
            row["grade_receipts"] = sum(item is not None for item in inputs)
            decision = grade_from(args.adjudicated, data, review_id, schema) if args.adjudicated else None
            packet = parse_json(data)
            independent = observations(packet, inputs)
            row.update(observations(packet, [decision]) if decision is not None else independent)
            row["independent_disagreements"] = independent.get("disagreements")
            row["adjudicated"] = decision is not None
    for directory in [*args.grades, *([args.adjudicated] if args.adjudicated else [])]:
        unknown = {path.stem.split(".attempt-", 1)[0] for path in directory.glob("*.json")}.difference(known_reviews)
        if unknown:
            raise ValueError(f"Grade directory contains IDs outside the export: {directory}")
    cases = index["cases"]
    result = {
        "phase": index["plan_phase"], "plan_sha256": index["plan_sha256"],
        "references_sha256": index["references_sha256"], "independent_grade_sets": len(args.grades),
        "arms": {arm: summarize_arm(cases, arm) for arm in ARMS},
        "main_e_minus_d2": paired_metric(cases, "D2", "E", "strict_root", main=True),
        "pairs": {f"{left}-{right}": {
            **{metric: paired_metric(cases, left, right, metric) for metric in METRICS},
            "anchoring": paired_anchors(cases, left, right),
        } for left, right in PAIRS},
        "cases": cases,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    save_result(args.output, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    export_cmd = commands.add_parser("export", help="Create single-audit packets and a private linkage index")
    for option in ("plan", "references", "runs", "output"):
        export_cmd.add_argument(f"--{option}", required=True, type=Path)
    export_cmd.set_defaults(action=export)
    summarize_cmd = commands.add_parser("summarize", help="Count submitted and independently graded audits")
    for option in ("export", "output"):
        summarize_cmd.add_argument(f"--{option}", required=True, type=Path)
    summarize_cmd.add_argument("--grades", action="append", required=True, type=Path,
                               help="Repeat for independent flat grade directories")
    summarize_cmd.add_argument("--adjudicated", type=Path,
                               help="Flat directory of final adjudicated rows for disputed audits")
    summarize_cmd.set_defaults(action=summarize)
    args = parser.parse_args()
    try:
        if hasattr(args, "grades"):
            grade_dirs = [*args.grades, *([args.adjudicated] if args.adjudicated else [])]
            directories = [directory.resolve(strict=True) for directory in grade_dirs]
            if len(set(directories)) != len(directories) or any(not path.is_dir() for path in directories):
                raise ValueError("Each grader and adjudicator path must be a different directory")
        args.action(args)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        print(f"score_audits.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
