from contextlib import redirect_stdout
from io import StringIO
import unittest

from scripts.check_image_report import check


class DatabaseReports(unittest.TestCase):
    def setUp(self):
        self.os = {"Class": "os-pkgs", "Target": "Debian", "Type": "debian",
                   "Packages": [{"Name": "libxml2"}]}
        self.helper = {"Class": "lang-pkgs", "Target": "usr/local/bin/gosu",
                       "Type": "gobinary", "Packages": [{"Name": "stdlib"}]}

    def test_vendor_critical_remains_visible(self):
        self.os["Vulnerabilities"] = [{"Severity": "CRITICAL", "PkgName": "libxml2",
                                      "VulnerabilityID": "CVE-2026-6653", "InstalledVersion": "2.9"}]
        with redirect_stdout(StringIO()) as out, self.assertRaisesRegex(ValueError, "Critical"):
            check("vector-db", {"Results": [self.os, self.helper]})
        self.assertIn("CVE-2026-6653 libxml2", out.getvalue())
        self.assertIn("vector-db HIGH=0 CRITICAL=1", out.getvalue())

    def test_critical_helper_fails(self):
        self.helper["Vulnerabilities"] = [{"Severity": "CRITICAL", "PkgName": "stdlib",
                                          "VulnerabilityID": "CVE-2025-68121", "InstalledVersion": "1.24.6"}]
        with redirect_stdout(StringIO()), self.assertRaisesRegex(ValueError, "Critical"):
            check("postgres", {"Results": [self.os, self.helper]})

    def test_missing_or_empty_inventory_fails(self):
        for results in ([], [self.os], [self.helper], [self.os, dict(self.helper, Packages=[])]):
            with redirect_stdout(StringIO()), self.assertRaisesRegex(ValueError, "inventory"):
                check("mongo", {"Results": results})

    def test_mongo_requires_the_patched_bundle(self):
        yaml = {"Class": "lang-pkgs", "Target": "Node.js", "Type": "node-pkg",
                "Packages": [{"Name": "js-yaml", "Version": "3.15.3"}]}
        with redirect_stdout(StringIO()):
            check("mongo", {"Results": [self.os, self.helper, yaml]})
            for extra in ([], [dict(yaml, Packages=[{"Name": "js-yaml", "Version": "3.13.1"}])],
                          [dict(yaml, Vulnerabilities=[{"PkgName": "js-yaml", "Severity": "HIGH",
                                                       "InstalledVersion": "3.15.3", "VulnerabilityID": "test"}])]):
                with self.assertRaisesRegex(ValueError, "js-yaml"):
                    check("mongo", {"Results": [self.os, self.helper, *extra]})
