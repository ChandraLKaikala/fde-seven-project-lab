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


def prepare(report):
    rows = report["results"]
    if (not isinstance(rows, list) or not 1 <= len(rows) <= 100
            or type(report["cases"]) is not int or report["cases"] != len(rows)):
        raise ValueError("Expected 1–100 evaluation cases")
    payload = []
    for index, row in enumerate(rows, 1):
        if type(row["id"]) is not int or row["id"] != index:
            raise ValueError("Missing, duplicated or reordered case")
        scores = {key: row["scores"][key] for key in METRICS}
        if any(type(v) not in (int, float) or not 0 <= v <= 1 for v in scores.values()):
            raise ValueError("Expected finite scores from zero to one")
        payload.append(scores)
    return payload


def verify(report, response):
    rows = prepare(report)
    if response["status"]["state"] != "SUCCEEDED":
        raise ValueError("Warehouse check did not finish successfully")
    if response["manifest"].get("truncated") or response["manifest"]["total_row_count"] != 1:
        raise ValueError("Incomplete aggregate")
    (summary,) = response["result"]["data_array"]
    rejected = sum(min(row.values()) < 1 for row in rows)
    if len(summary) != 5 or summary[0] != str(len(rows)) or summary[-1] != str(rejected):
        raise ValueError("Evaluation counts differ")
    for i, key in enumerate(METRICS, 1):
        expected = sum(r[key] for r in rows) / len(rows)
        claimed = report["averages"][key]
        if type(claimed) not in (int, float) or not all(
                math.isclose(x, expected, rel_tol=0, abs_tol=1e-12)
                for x in (claimed, float(summary[i]))):
            raise ValueError("Evaluation averages differ")
    return {"cases": len(rows), "below_target": rejected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    path = parser.parse_args().report
    if path.stat().st_size > 2_000_000:
        raise ValueError("Report too large")
    report = json.loads(path.read_bytes())
    host = os.environ["DATABRICKS_HOST"].rstrip("/")
    warehouse = os.environ["DATABRICKS_WAREHOUSE_ID"]
    if not re.fullmatch(r"https://dbc-[a-z0-9-]+[.]cloud[.]databricks[.]com", host):
        raise ValueError("Expected an AWS Free Edition workspace URL")
    if not re.fullmatch("[0-9a-f]{16}", warehouse):
        raise ValueError("Expected a warehouse ID")
    body = {"warehouse_id": warehouse, "statement": SQL, "wait_timeout": "20s",
            "on_wait_timeout": "CANCEL", "row_limit": 2,
            "parameters": [{"name": "scores", "value": json.dumps(prepare(report))}]}
    req = Request(host + "/api/2.0/sql/statements", data=json.dumps(body).encode(),
                  headers={"Authorization": "Bearer " + os.environ["DATABRICKS_TOKEN"],
                           "Content-Type": "application/json"})
    with build_opener(NoRedirect()).open(req, timeout=30) as response:
        summary = verify(report, json.loads(response.read(65537)))
    print(json.dumps(summary))
    return int(summary["below_target"] > 0)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, TypeError, KeyError, OSError, OverflowError):
        raise SystemExit("Unable to reconcile report. Check report, access and warehouse status.") from None
