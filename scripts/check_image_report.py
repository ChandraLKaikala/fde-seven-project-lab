"""Print every Trivy finding and enforce complete OS and gosu coverage."""
from collections import Counter
import json
import sys


def check(service, report):
    totals = Counter()
    os_scanned = helper_scanned = False
    helper_critical = False
    for result in report["Results"]:
        target = result["Target"].lstrip("/")
        helper = target == "usr/local/bin/gosu" and result["Type"] == "gobinary"
        if result.get("Packages"):
            os_scanned |= result["Class"] == "os-pkgs"
            helper_scanned |= helper
        for issue in result.get("Vulnerabilities", []):
            severity = issue["Severity"]
            totals[severity] += 1
            print(target, severity, issue["VulnerabilityID"], issue["PkgName"],
                  issue["InstalledVersion"], issue.get("Status", "-"),
                  issue.get("FixedVersion", "-"))
            helper_critical |= helper and severity == "CRITICAL"
    print(f"{service} HIGH={totals['HIGH']} CRITICAL={totals['CRITICAL']}")
    if not os_scanned or not helper_scanned:
        raise ValueError("Missing OS or gosu package inventory")
    if helper_critical:
        raise ValueError("Critical vulnerability in gosu")


if __name__ == "__main__":
    check(sys.argv[1], json.load(sys.stdin))
