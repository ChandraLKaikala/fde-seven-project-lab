"""Reconcile a local run.mjs report on an existing Databricks SQL warehouse."""

import argparse
import json
import math
import os
import re
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener

METRICS = ("accuracy", "completeness", "formatting")
SQL = """WITH cases AS (
  SELECT explode(from_json(:scores,
    'ARRAY<STRUCT<accuracy:DOUBLE,completeness:DOUBLE,formatting:DOUBLE>>')) AS s
)
SELECT count(*), avg(s.accuracy), avg(s.completeness), avg(s.formatting),
       count_if(least(s.accuracy,s.completeness,s.formatting) < 1)
FROM cases"""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Warehouse redirects are disabled")


def read_json(stream, limit):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Duplicate JSON key")
        return obj

    def reject_constant(value):
        raise ValueError("Nonfinite JSON number")

    def finite_float(value):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Nonfinite JSON number")
        return number

    raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("JSON document too large")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant, parse_float=finite_float)


def prepare(report):
    if not isinstance(report, dict) or not isinstance(report.get("averages"), dict):
        raise ValueError("Expected an evaluation report with averages")
    rows = report.get("results")
    if (not isinstance(rows, list) or not 1 <= len(rows) <= 100
            or type(report.get("cases")) is not int or report["cases"] != len(rows)):
        raise ValueError("Expected 1–100 evaluation cases")
    payload = []
    for index, row in enumerate(rows, 1):
        if (not isinstance(row, dict) or type(row.get("id")) is not int
                or row["id"] != index or not isinstance(row.get("scores"), dict)):
            raise ValueError("Missing, duplicated or reordered case")
        scores = {key: row["scores"].get(key) for key in METRICS}
        if any(type(v) not in (int, float) or not 0 <= v <= 1 for v in scores.values()):
            raise ValueError("Expected finite scores from zero to one")
        payload.append(scores)
    for key in METRICS:
        claimed = report["averages"].get(key)
        expected = math.fsum(row[key] for row in payload) / len(payload)
        if (type(claimed) not in (int, float) or not 0 <= claimed <= 1
                or not math.isclose(claimed, expected, rel_tol=0, abs_tol=1e-12)):
            raise ValueError("Invalid local average")
    return payload


def has_inline_aggregate(manifest, result):
    if not isinstance(manifest, dict) or not isinstance(result, dict):
        return False
    if (manifest.get("truncated", False) is not False
            or manifest.get("format", "JSON_ARRAY") != "JSON_ARRAY"
            or type(manifest.get("total_row_count")) is not int
            or manifest["total_row_count"] != 1
            or result.get("external_links") not in (None, [])
            or any(result.get(key) is not None for key in
                   ("next_chunk_link", "next_chunk_internal_link", "next_chunk_index"))):
        return False
    expected = {"row_count": 1, "row_offset": 0, "chunk_index": 0}

    def matches_fields(obj, fields):
        return all(key not in obj or (type(obj[key]) is int and obj[key] == value)
                   for key, value in fields.items())

    if not matches_fields(manifest, {"total_chunk_count": 1}) or not matches_fields(result, expected):
        return False
    if "chunks" in manifest:
        chunks = manifest["chunks"]
        if (not isinstance(chunks, list) or len(chunks) != 1 or not isinstance(chunks[0], dict)
                or not expected.keys() <= chunks[0].keys() or not matches_fields(chunks[0], expected)):
            return False
    return True


def verify(report, response):
    rows = prepare(report)
    if not isinstance(response, dict):
        raise ValueError("Expected warehouse response")
    status, manifest, result = (response.get(key) for key in ("status", "manifest", "result"))
    if not isinstance(status, dict) or status.get("state") != "SUCCEEDED" or status.get("error") is not None:
        raise ValueError("Warehouse check did not finish successfully")
    if not has_inline_aggregate(manifest, result):
        raise ValueError("Incomplete aggregate")
    table = result.get("data_array")
    if (not isinstance(table, list) or len(table) != 1 or not isinstance(table[0], list)
            or len(table[0]) != 5 or not all(isinstance(v, str) for v in table[0])):
        raise ValueError("Expected one five-column JSON_ARRAY row")
    summary = table[0]
    rejected = sum(min(row.values()) < 1 for row in rows)
    if summary[0] != str(len(rows)) or summary[-1] != str(rejected):
        raise ValueError("Evaluation counts differ")
    for i, key in enumerate(METRICS, 1):
        expected = math.fsum(r[key] for r in rows) / len(rows)
        if not re.fullmatch(r"[0-9]+(?:[.][0-9]+)?(?:[eE][+-]?[0-9]+)?", summary[i]):
            raise ValueError("Invalid warehouse number")
        observed = float(summary[i])
        if not 0 <= observed <= 1 or not math.isclose(observed, expected, rel_tol=0, abs_tol=1e-12):
            raise ValueError("Evaluation averages differ")
    return {"cases": len(rows), "below_target": rejected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    path = parser.parse_args().report
    with path.open("rb") as stream:
        report = read_json(stream, 2_000_000)
    scores = prepare(report)
    host = os.environ["DATABRICKS_HOST"].rstrip("/")
    warehouse = os.environ["DATABRICKS_WAREHOUSE_ID"]
    if not re.fullmatch(r"https://dbc-[a-z0-9-]+[.]cloud[.]databricks[.]com", host):
        raise ValueError("Expected an AWS Free Edition workspace URL")
    if not re.fullmatch("[0-9a-f]{16}", warehouse):
        raise ValueError("Expected a warehouse ID")
    body = {"warehouse_id": warehouse, "statement": SQL, "wait_timeout": "50s",
            "on_wait_timeout": "CANCEL", "row_limit": 2,
            "parameters": [{"name": "scores", "value": json.dumps(scores, allow_nan=False)}]}
    token = os.environ["DATABRICKS_TOKEN"]
    if not token or not token.isascii() or not token.isprintable() or " " in token:
        raise ValueError("Invalid access configuration")
    req = Request(host + "/api/2.0/sql/statements", data=json.dumps(body).encode(),
                  headers={"Authorization": "Bearer " + token,
                           "Content-Type": "application/json"})
    with build_opener(NoRedirect()).open(req, timeout=60) as response:
        summary = verify(report, read_json(response, 65536))
    print(json.dumps(summary))
    return int(summary["below_target"] > 0)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, TypeError, KeyError, OSError, OverflowError, RecursionError):
        raise SystemExit("Unable to reconcile report. Check report, access and warehouse status.") from None
