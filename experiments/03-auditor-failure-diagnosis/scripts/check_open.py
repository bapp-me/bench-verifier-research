"""Verify nonfocal claims against original sources across anonymous same-task audits."""

import argparse
from bisect import bisect_right
from collections import defaultdict
import json
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile

import grade_trial
import run_trial as trial
from run_trial import runner, score


TEMPLATE = trial.EXPERIMENT / "prompts" / "open"
ADDITIONS = {"reports.json", "decision.json", "observations.txt", "terminology.json"}
KEY = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")


def prior_keys(paths):
    vocab = defaultdict(set)
    for path in paths:
        for line in path.read_bytes().splitlines():
            if line.strip():
                row = runner.parse_json(line)
                for item in row["findings"]:
                    key = item["key"]
                    if not KEY.fullmatch(key):
                        raise ValueError(f"Invalid existing issue key in {path}")
                    vocab[row["task_id"]].add(key)
    return vocab


def read_indexes(directories, appendix_hash):
    indexes = []
    expected = {"plan_sha256": runner.digest((trial.PREVIOUS / "formal_plan.json").read_bytes()),
                "references_sha256": runner.digest((trial.PREVIOUS / "formal_reference_cards.jsonl").read_bytes())}
    for directory in directories:
        index = score.read_json(directory / "index.json")
        if any(index.get(key) != value for key, value in expected.items()):
            raise ValueError(f"Blind index differs from frozen plan or reference cards: {directory}")
        if index.get("appendix_sha256") not in (None, appendix_hash):
            raise ValueError(f"Blind index has a different fact-check appendix: {directory}")
        indexes.append((directory, index))
    return indexes


def read_reports(case_id, groups, indexes, card):
    reports, linkage = {}, {}
    canonical_reference = {k: v for k, v in card.items() if k != "case_id"}
    canonical_reference["supporting_evidence"] = [
        {k: item[k] for k in ("locator", "supports")} for item in card["supporting_evidence"]]
    schema = score.read_json(trial.PREVIOUS / "prompts" / "audit.schema.json")
    for group in groups:
        choices = []
        for directory, index in indexes:
            arms = index["cases"].get(case_id, {}).get("arms", {})
            if group in arms:
                choices.append((directory, arms[group]))
        if len(choices) != 1 or choices[0][1]["status"] != "submitted":
            raise ValueError(f"Expected one sealed answer: {case_id}/{group}")
        directory, row = choices[0]
        token = row["review_id"]
        if not re.fullmatch(r"[0-9a-f]{32}", token):
            raise ValueError("Invalid blinded review id")
        data = (directory / "blind" / token / "instruction.txt").read_bytes()
        if runner.digest(data) != row["sha256"]:
            raise ValueError(f"Blind packet hash mismatch: {token}")
        packet = runner.parse_json(data)
        ref = dict(packet["reference"])
        ref.pop("fact_check_appendix", None)
        if canonical_reference != ref:
            raise ValueError(f"Blind packet contains a different frozen decision: {case_id}")
        runner.validate_output(packet["audit"], schema, schema)
        # Short opaque identifiers keep model output compact while retaining the randomized order.
        short = token[:10]
        if short in linkage:
            raise ValueError("Blinded review identifiers collide on their short prefix")
        reports[short] = grade_trial.mask_condition(packet["audit"]["findings"])
        linkage[short] = {"group": group, "blind_packet_sha256": row["sha256"]}
    return reports, linkage, canonical_reference


def expectations(reports):
    return {(token, i) for token, findings in reports.items() for i in range(len(findings))}


def check_rows(output, expected, no_claim=frozenset()):
    seen = set()
    for row in output["rows"]:
        pair = (row["report"], row["index"])
        if pair in seen or pair not in expected:
            raise ValueError(f"Unexpected or duplicate report/finding index: {pair}")
        seen.add(pair)
        items = row["items"]
        empty_nonclaim = row["scope"] == "other" and not items and pair in no_claim
        if (row["scope"] == "focal") != (not items) and not empty_nonclaim:
            raise ValueError(f"Scope and nonfocal item count disagree: {pair}")
        keys = [item["key"] for item in items]
        if len(keys) != len(set(keys)) or any(not KEY.fullmatch(key) for key in keys):
            raise ValueError(f"Invalid or duplicate nonfocal mechanism key: {pair}")
    if expected != seen:
        raise ValueError(f"Omitted {len(expected - seen)} required finding indices")


def source_lines(text):
    normalized, offsets, original_lines = [], [], []
    length = 0
    for line_no, raw in enumerate(text.splitlines(), 1):
        line = " ".join(raw.split())
        if line:
            offsets.append(length)
            original_lines.append(line_no)
            normalized.append(line)
            length += len(line) + 1
    return " ".join(normalized), offsets, original_lines


def locate_quote(source, quote, locator):
    if not source or not quote or not locator:
        return None
    normalized, offsets, line_numbers = source
    requested = re.search(r"(?:\blines?\s+|#L)(\d+)(?:(?:\s*[-–:]\s*L?)(\d+))?", locator, re.I)
    hits = []
    pos = normalized.find(quote)
    while pos >= 0:
        first = line_numbers[bisect_right(offsets, pos) - 1]
        last = line_numbers[bisect_right(offsets, pos + len(quote) - 1) - 1]
        if not requested or (first >= int(requested[1]) and last <= int(requested[2] or requested[1])):
            hits.append({"start_line": first, "end_line": last, "normalized_offset": pos})
            if len(hits) == 2:
                return None
        pos = normalized.find(quote, pos + 1)
    return hits[0] if hits else None


def checked_items(output, sources):
    normalized = {name: source_lines(text) for name, text in sources.items()}
    findings = defaultdict(lambda: defaultdict(list))
    for row in output["rows"]:
        for item in row["items"]:
            citations, unverified = [], []
            for source in item["sources"]:
                path, locator = source["path"], source["locator"].strip()
                quote = " ".join(source["quote"].split())
                actual_location = locate_quote(normalized.get(path), quote, locator)
                if actual_location is None:
                    unverified.append(path or "(empty)")
                else:
                    citations.append({"path": path, "locator": locator,
                                      "verified_location": actual_location,
                                      "quote_sha256": runner.digest(quote.encode("utf-8"))})
            status, reason = item["status"], item["reason"]
            if status == "confirmed" and (unverified or not citations):
                status = "unresolved"
                reason += " Source-quote check was incomplete; independent confirmation is pending."
            findings[row["report"]][item["key"]].append({
                "index": row["index"], "status": status, "reviewer_status": item["status"],
                "reason": reason, "sources": citations, "unverified_sources": unverified,
            })
    return findings


def flatten(open_items):
    result = []
    for key, entries in sorted(open_items.items()):
        statuses = {entry["status"] for entry in entries}
        status = next(iter(statuses)) if len(statuses) == 1 else "unresolved"
        references = sorted({f"{cite['path']} ({cite['locator']})"
                             for entry in entries for cite in entry["sources"]})
        reasons = list(dict.fromkeys(entry["reason"] for entry in entries))
        if len(statuses) > 1:
            reasons.append("Same-report assertions received different assessments; the joint status is unresolved.")
        result.append({"key": key, "status": status, "evidence": " ".join(reasons + references),
                       "finding_checks": entries})
    return result


def prepare(args):
    cases = trial.cases_for(args.only)
    cards = score.reference_cards(trial.PREVIOUS / "formal_reference_cards.jsonl")
    facts, appendix_hash = grade_trial.facts_by_id(args.appendix)
    indexes = read_indexes(args.blind or [args.runtime / "blind" / f"rep-{args.repeat}"], appendix_hash)
    vocab = prior_keys(args.vocabulary)
    if len(set(args.groups)) != len(args.groups) or not args.groups:
        raise ValueError("Specify a nonempty list of distinct groups")
    if not args.only and args.repeat != 1:
        scheme = score.read_json(trial.EXPERIMENT / "repeats.json")
        if args.repeat != scheme["repeat"]:
            raise ValueError("Specify --only for unregistered repetitions")
        cases = {i: cases[i] for i in scheme["case_ids"]}
    for case_id, case in sorted(cases.items()):
        reports, linkage, reference = read_reports(case_id, args.groups, indexes, cards[case_id])
        packet = trial.frozen_packet(case, args.packets)
        if ADDITIONS & set(packet):
            raise ValueError("Original packet shadows review metadata")
        packet.update({"reports.json": encoded(reports), "decision.json": encoded(reference),
                       "observations.txt": facts[case_id].encode("utf-8"),
                       "terminology.json": encoded(sorted(vocab[case_id]))})
        path = args.runtime / "open" / args.cohort / f"rep-{args.repeat}" / f"{case_id}.json"
        yield case_id, path, packet, linkage, reports


def no_claim_indices(reports):
    return {(token, i) for token, findings in reports.items() for i, finding in enumerate(findings)
            if finding["status"] == "no_material_issue"}


def keyed_template(expected):
    original = score.read_json(TEMPLATE.with_suffix(".schema.json"))
    properties = original["properties"]["rows"]["items"]["properties"]
    value = {"type": "object", "properties": {k: properties[k] for k in ("scope", "items")},
             "required": ["scope", "items"], "additionalProperties": False}
    keys = [f"{token}__{index}" for token, index in sorted(expected)]
    schema = {"type": "object", "properties": {k: {"$ref": "#/$defs/finding"} for k in keys},
              "required": keys, "additionalProperties": False, "$defs": {"finding": value}}
    instructions = (b"\n\nReturn the assessment for each actual report and zero-based finding index using "
                    b"the exact required property reportID__index in the schema. No property is provided "
                    b"for a report with zero findings. The value contains the same scope and items. "
                    b"A finding explicitly marked no_material_issue which asserts no nonfocal issue "
                    b"may use other with an empty items array. Assess all items directly from the supplied sources.")
    return TEMPLATE.with_suffix(".md").read_bytes() + instructions, encoded(schema)


def keyed_rows(output, expected):
    required = {f"{token}__{index}" for token, index in expected}
    if set(output) != required:
        raise ValueError("Keyed review differs from the exact sealed report/finding identifiers")
    return {"rows": [{"report": token, "index": index, **output[f"{token}__{index}"]}
                     for token, index in sorted(expected)]}


def checked_receipt(path, packet, template, expected, no_claim, timeout, *, keyed=False):
    data = path.read_bytes()
    receipt = runner.parse_json(data)
    identity, schema_data, _ = trial.prepare_call(packet, template, "D", timeout)
    if any(receipt.get(k) != v for k, v in identity.items()):
        raise ValueError(f"Review input or configuration differs from frozen materials: {path}")
    if receipt["status"] != "ok":
        if (receipt.get("error") or {}).get("kind") == "schema":
            return None, runner.digest(data)
        raise ValueError(f"Review has a transport or execution failure requiring a same-configuration retry: {path}")
    schema = runner.parse_json(schema_data)
    try:
        runner.validate_output(receipt["output"], schema, schema)
        rows = keyed_rows(receipt["output"], expected) if keyed else receipt["output"]
        check_rows(rows, expected, no_claim)
    except ValueError:
        return None, runner.digest(data)
    return rows, runner.digest(data)


def model_job(args, job):
    path, packet, template, expected, no_claim, keyed = job
    def validate(output):
        check_rows(keyed_rows(output, expected) if keyed else output, expected, no_claim)
    return trial.run_receipt(args, path, packet, template, "D", validate)


def run(args):
    jobs, empty, accepted = [], 0, 0
    for case_id, path, packet, linkage, reports in prepare(args):
        expected = expectations(reports)
        if not expected:
            empty += 1
            continue
        no_claim = no_claim_indices(reports)
        keyed = args.recover_structure
        if keyed:
            original, _ = checked_receipt(path, packet, TEMPLATE, expected, no_claim, args.timeout)
            if original is not None:
                accepted += 1
                continue
        destination = path.parent / "keyed" / path.name if keyed else path
        template = keyed_template(expected) if keyed else TEMPLATE
        jobs.append((case_id, (destination, packet, template, expected, no_claim, keyed)))
    print(f"Validated {len(jobs)} review inputs; {accepted} valid original receipts; {empty} empty tasks.", flush=True)
    if args.dry_run or not jobs:
        return 0
    return trial.run_parallel(args, jobs, lambda job: model_job(args, job))


def export(args):
    rows = []
    for case_id, path, packet, linkage, reports in prepare(args):
        expected = expectations(reports)
        checked = {}
        receipt_hash, original_hash, mode, scopes = None, None, "empty", defaultdict(list)
        if expected:
            no_claim = no_claim_indices(reports)
            output, original_hash = checked_receipt(path, packet, TEMPLATE, expected, no_claim, args.timeout)
            mode, receipt_hash = "original", original_hash
            if output is None and args.recover_structure:
                output, receipt_hash = checked_receipt(path.parent / "keyed" / path.name, packet,
                                                        keyed_template(expected), expected, no_claim,
                                                        args.timeout, keyed=True)
                mode = "keyed_recovery"
            if output is None:
                raise ValueError(f"No complete open review for {case_id}")
            _, texts, _ = runner.prepare_material(packet)
            sources = {k: v for k, v in texts.items() if k not in ADDITIONS or k == "observations.txt"}
            checked = checked_items(output, sources)
            for entry in output["rows"]:
                scopes[entry["report"]].append({"index": entry["index"], "scope": entry["scope"],
                                                "open_item_count": len(entry["items"])})
        for token, link in sorted(linkage.items(), key=lambda entry: entry[1]["group"]):
            rows.append({"task_id": case_id, "group": link["group"], "repeat": args.repeat,
                         "finding_indices_checked": list(range(len(reports[token]))),
                         "findings": flatten(checked.get(token, {})),
                         "finding_scopes": sorted(scopes[token], key=lambda item: item["index"]),
                         "blind_packet_sha256": link["blind_packet_sha256"],
                         "open_review_mode": mode, "original_open_review_receipt_sha256": original_hash,
                         "open_review_receipt_sha256": receipt_hash})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("wb", dir=args.output.parent, delete=False) as stream:
        temp = Path(stream.name)
        for row in rows:
            stream.write(encoded(row) + b"\n")
    try:
        temp.replace(args.output)
    finally:
        temp.unlink(missing_ok=True)
    print(f"Exported {len(rows)} independently checked audits.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "export"))
    trial.call_options(parser)
    parser.add_argument("--only", nargs="+", metavar="CASE_ID")
    parser.add_argument("--groups", nargs="+", default=trial.GROUPS)
    parser.add_argument("--cohort", choices=("trial", "historical", "efficiency"), default="trial")
    parser.add_argument("--packets", type=Path, default=trial.PACKETS)
    parser.add_argument("--blind", type=Path, action="append",
                        help="Sealed blinded index directory; repeat to combine distinct arms across exports")
    parser.add_argument("--appendix", type=Path, required=True, help="Common factual appendix from blind scoring")
    parser.add_argument("--vocabulary", type=Path, action="append", default=[],
                        help="Prior open-review JSONL, supplying task-specific issue keys only")
    parser.add_argument("--retry-invalid", action="store_true")
    parser.add_argument("--recover-structure", action="store_true",
                        help="Run or export an exact-key review only after a structurally invalid original result")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--output", type=Path, help="Destination JSONL for export")
    args = parser.parse_args()
    if args.repeat < 1 or args.timeout < 1 or (args.command == "export" and not args.output):
        parser.error("Positive repeat and timeout are required; export requires --output")
    return run(args) if args.command == "run" else export(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, OSError, TypeError, ValueError) as error:
        sys.exit(str(error))
