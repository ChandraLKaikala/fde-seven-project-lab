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

    def test_mongo_tool_source_and_module_pins(self):
        context = ROOT/"platform/runtime/database"
        script = (context/"build-tools.sh").read_text()
        source = re.search(r"^revision=([0-9a-f]{40})$", script, re.M).group(1)
        self.assertIn("mongodb/mongo-tools/tar.gz/" + source, (context/"Dockerfile").read_text())
        sums = (context/"mongo-tools.sum").read_text().splitlines()
        self.assertEqual(len(sums), 14)
        versions = set()
        for line in sums:
            module, version, digest = line.split()
            self.assertRegex(module, r"^golang.org/x/(crypto|mod|net|sync|sys|term|text)$")
            self.assertRegex(version, r"^v0\.\d+\.\d+(/go\.mod)?$")
            self.assertTrue(digest.startswith("h1:"))
            self.assertEqual(len(base64.b64decode(digest[3:], validate=True)), 32)
            versions.add((module, version))
        archives = {(m, v) for m, v in versions if "/" not in v}
        self.assertEqual(len({m for m, _ in archives}), 7)
        self.assertEqual(versions, archives | {(m, v + "/go.mod") for m, v in archives})

    def test_compose_uses_consistent_immutable_images(self):
        context = ROOT/"platform/runtime/database"
        spec = (context/"Dockerfile").read_text()
        stages = {target: ref for ref, target in re.findall(r"^FROM (\S+) AS (\S+)$", spec, re.M)}
        self.assertEqual(set(stages), {"helper", "compiler", "mongo-tools", "db-mongo", "db-postgres", "vector-build", "db-vector"})
        self.assertRegex(spec, r"ADD --checksum=sha256:[0-9a-f]{64} https://codeload.github.com/tianon/gosu/tar.gz/[0-9a-f]{40} ")
        self.assertEqual(spec.count("COPY --from=helper /out/gosu /usr/local/bin/gosu"), 2)
        self.assertEqual(stages.pop("vector-build"), "db-postgres")
        self.assertEqual(stages["db-vector"], "db-postgres")
        self.assertRegex(spec, r"ADD --checksum=sha256:[0-9a-f]{64} https://codeload.github.com/pgvector/pgvector/tar.gz/[0-9a-f]{40} ")
        vector = (ROOT/"compose.pgvector.yaml").read_text()
        self.assertIn("vector-alpine-data:/var/lib/postgresql/data", vector)
        self.assertNotIn("vector-data:", vector)
        self.assertEqual(stages["mongo-tools"], stages["db-mongo"])
        self.assertRegex(spec, r"ADD --checksum=sha256:[0-9a-f]{64} https://codeload.github.com/mongodb/mongo-tools/tar.gz/[0-9a-f]{40} ")
        # The Go compilers target different libc implementations.
        self.assertRegex(stages.pop("compiler"), r"^golang:1\.27\.5-bookworm@sha256:[0-9a-f]{64}$")
        refs = [ref for ref in stages.values() if ref != "db-postgres"]
        refs.extend(re.findall(r"pgvector/pgvector:[^'\s]+", (ROOT/"scripts/audit-compose.sh").read_text()))
        for path, targets in {
            "compose.yaml": ["db-postgres", "db-mongo"],
            "compose.pgvector.yaml": ["db-vector"],
            "07-production-deployment/compose.yaml": ["db-mongo"],
            "07-production-deployment/compose.dev.yaml": ["db-mongo"],
        }.items():
            source = ROOT/path
            data = source.read_text()
            refs.extend(re.findall(r"^\s+image:\s+(\S+)", data, re.M))
            builds = re.findall(r"build: \{context: (\S+), target: (db-[\w-]+)\}", data)
            self.assertCountEqual([target for _, target in builds], targets)
            for directory, target in builds:
                self.assertEqual((source.parent/directory).resolve(), context)
                self.assertIn(target, stages)
        self.assertIn("build: ./platform/runtime/ollama", (ROOT/"compose.yaml").read_text())
        refs.extend(re.findall(r"^FROM (\S+)", (ROOT/"platform/runtime/ollama/Dockerfile").read_text(), re.M))
        pins = {}
        for ref in refs:
            self.assertRegex(ref, r"^[a-z0-9/.:_-]+@sha256:[0-9a-f]{64}$")
            name = ref.split("@")[0].split(":")[0]
            self.assertEqual(pins.setdefault(name, ref), ref)
        self.assertTrue({"golang", "ollama/ollama", "mongo", "postgres", "pgvector/pgvector"} <= pins.keys())
