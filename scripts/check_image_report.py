"""Print every Trivy finding and enforce complete OS and gosu coverage."""
from collections import Counter
import json
import sys


def check(service, report):
    shadow = set()
    totals = Counter()
    os_scanned = helper_scanned = False
    helper_critical = False
    yaml_versions = set()
    yaml_finding = False
    for result in report["Results"]:
        target = result["Target"].lstrip("/")
        helper = target == "usr/local/bin/gosu" and result["Type"] == "gobinary"
        if result.get("Packages"):
            os_scanned |= result["Class"] == "os-pkgs"
            if result["Class"] == "os-pkgs" and result["Type"] == "ubuntu":
                shadow.update(pkg["Name"] for pkg in result["Packages"] if pkg.get("Version"))
            helper_scanned |= helper
            yaml_versions.update(pkg["Version"] for pkg in result["Packages"] if pkg["Name"] == "js-yaml")
        for issue in result.get("Vulnerabilities", []):
            severity = issue["Severity"]
            totals[severity] += 1
            print(target, severity, issue["VulnerabilityID"], issue["PkgName"],
                  issue["InstalledVersion"], issue.get("Status", "-"),
                  issue.get("FixedVersion", "-"))
            yaml_finding |= issue["PkgName"] == "js-yaml"
            helper_critical |= helper and severity == "CRITICAL"
    print(f"{service} HIGH={totals['HIGH']} CRITICAL={totals['CRITICAL']}")
    if service == "ollama":
        if not {"login", "passwd"} <= shadow or totals["HIGH"] or totals["CRITICAL"]:
            raise ValueError("Incomplete or vulnerable Ollama image")
        return
    if not os_scanned or not helper_scanned:
        raise ValueError("Missing OS or gosu package inventory")
    if helper_critical:
        raise ValueError("Critical vulnerability in gosu")
    if totals["CRITICAL"]:
        raise ValueError("Critical vulnerability in runtime image")
    if service == "mongo":
        print("js-yaml inventory", sorted(yaml_versions))
        if yaml_versions != {"3.15.3"} or yaml_finding:
            raise ValueError("Missing, unexpected or vulnerable MongoDB js-yaml bundle")


if __name__ == "__main__":
    check(sys.argv[1], json.load(sys.stdin))
