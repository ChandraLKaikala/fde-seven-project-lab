"""Guard the locked dependency paths actually used by the workbench."""
import base64
import json
import re
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SupplyChain(unittest.TestCase):
    def test_npm_roots_and_registry_integrity(self):
        for path in ("platform/frontend", "02-document-review/frontend", "06-ai-evaluations",
                     "07-production-deployment/client"):
            with self.subTest(path=path):
                project = ROOT / path
                pkg = json.loads((project/"package.json").read_text())
                lock = json.loads((project/"package-lock.json").read_text())
                self.assertEqual(lock["lockfileVersion"], 3)
                packages = lock["packages"]
                self.assertEqual(packages[""]["name"], pkg["name"])
                for kind in ("dependencies", "devDependencies", "optionalDependencies"):
                    self.assertEqual(packages[""].get(kind), pkg.get(kind))
                    for dependency in pkg.get(kind, {}):
                        self.assertIn("node_modules/"+dependency, packages)
                for key, row in packages.items():
                    if not key:
                        continue
                    self.assertTrue(row["resolved"].startswith("https://registry.npmjs.org/"), key)
                    algorithm, digest = row["integrity"].split("-", 1)
                    self.assertEqual(algorithm, "sha512")
                    self.assertEqual(len(base64.b64decode(digest, validate=True)), 64)

    def test_ci_and_images_install_from_lock(self):
        for workflow in (ROOT/".github/workflows").glob("*.yml"):
            self.assertNotRegex(workflow.read_text(), r"\bnpm\s+(install|i)\b", workflow)
        for path in ("platform/runtime/portal.Dockerfile", "07-production-deployment/client/Dockerfile",
                     "07-production-deployment/client/Dockerfile.dev"):
            dockerfile = (ROOT/path).read_text()
            self.assertLess(dockerfile.index("package-lock.json"), dockerfile.index("RUN npm ci"))

    def test_compose_uses_consistent_immutable_images(self):
        pins = {}
        for path in ("compose.yaml", "compose.pgvector.yaml", "07-production-deployment/compose.yaml",
                     "07-production-deployment/compose.dev.yaml"):
            refs = re.findall(r"^\s+image:\s+(\S+)", (ROOT/path).read_text(), re.M)
            self.assertTrue(refs)
            for ref in refs:
                self.assertRegex(ref, r"^[a-z0-9/.:_-]+@sha256:[0-9a-f]{64}$")
                name = ref.split("@")[0].split(":")[0]
                self.assertEqual(pins.setdefault(name, ref), ref)
        self.assertTrue({"ollama/ollama", "mongo", "postgres", "pgvector/pgvector"} <= pins.keys())
