"""Static profile diagnostics. The synthetic NOVA source must never execute."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import tempfile
import unittest

SPEC = spec_from_file_location("ai_runtime", Path(__file__).resolve().parents[1]
                               / "tools" / "halveth" / "runtime.py")
runtime = module_from_spec(SPEC)
SPEC.loader.exec_module(runtime)


class AIProfile(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="ai profile ")
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.adapter = base/"adapter"
        self.adapter.write_bytes(b"fixture")
        self.research = base/"research"
        self.catalog = self.research/"komponenten"/"catalog.json"
        self.catalog.parent.mkdir(parents=True)
        self.catalog.write_bytes(b"[]")
        self.review = base/"review"
        self.src = base/"source"
        self.config = self.review/"knowledge"/".nova"/"config.json"
        self.engine = self.src/"src"/"halveth_nova"/"engine.py"
        self.launcher = self.src/"nova.py"
        self.pin = runtime.sha(b"operator selected review")
        self.override = (f"export HALVETH_NOVA_CATALOG='{self.review.as_posix()}' "
                         f"HALVETH_REVIEW_SHA256='{self.pin}';")
        self.router = f'''        ai)
            module='{self.adapter.as_posix()}';
            export HALVETH_ADAPTER_SHA256={runtime.sha(self.adapter.read_bytes())};
            export HALVETH_NOVA_CATALOG='{self.research.as_posix()}';
            export HALVETH_NOVA_SOURCE='{self.src.as_posix()}';
            export HALVETH_RESEARCH_CATALOG_SHA256={runtime.sha(self.catalog.read_bytes())};
            {self.override}
            HALVETH_PROPOSAL_ADAPTER='{self.adapter.as_posix()}' HALVETH_NOVA_CATALOG='{self.research.as_posix()}' HALVETH_REVIEW_SHA256={self.pin}
        ;;
'''

    def inspect(self):
        return runtime.profile(self.router, "review-status")

    def test_present_prerequisites_are_not_readback(self):
        for path in (self.config, self.engine, self.launcher):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"raise RuntimeError('private record not for output')")
        review = self.inspect()
        self.assertEqual(review["status"], "UNKNOWN")
        self.assertEqual(review["review_status"], "NOT_TESTED")
        self.assertEqual(review["catalog_status"], "NOT_REQUIRED")
        self.assertEqual(review["review_pin"], self.pin)
        self.assertEqual(set(review["review_requirements"]["checks"].values()), {"PRESENT"})
        self.assertNotIn("private record", json.dumps(review))
        line = runtime._ai_status_line(review)
        self.assertIn("halveth ai review-status", line)
        self.assertNotIn("Katalog", line)
        self.assertNotIn(str(self.review), line)
        self.assertEqual(runtime.profile(self.router, "qwen")["status"], "PINNED_HISTORICAL")

    def test_missing_workspace_and_runtime_files(self):
        checks = self.inspect()["review_requirements"]["checks"]
        self.assertEqual(checks, dict(workspace_config="MISSING", launcher="MISSING",
                                      engine="MISSING", review_pin="PRESENT"))
        self.config.mkdir(parents=True)
        checks = self.inspect()["review_requirements"]["checks"]
        self.assertEqual(checks["workspace_config"], "NOT_FILE")

    def test_missing_override_never_borrows_proposal_path(self):
        self.router = self.router.replace(self.override, "")
        review = self.inspect()
        self.assertIsNone(review["catalog_path"])
        self.assertIsNone(review["review_pin"])
        self.assertEqual(review["review_requirements"]["checks"]["workspace_config"], "UNRESOLVED")
        self.assertEqual(review["review_requirements"]["checks"]["review_pin"], "UNRESOLVED")

    def test_wrong_adapter_still_fails(self):
        self.adapter.write_bytes(b"other")
        self.assertEqual(self.inspect()["status"], "DIVERGED")

    def test_research_catalog_is_still_required(self):
        self.catalog.unlink()
        p = runtime.profile(self.router, "qwen")
        self.assertEqual(p["status"], "UNKNOWN")
        self.assertIn("Katalog MISSING", runtime._ai_status_line(p))


if __name__ == "__main__":
    unittest.main()
