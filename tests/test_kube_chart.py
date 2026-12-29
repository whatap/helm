from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "charts" / "kube"
OPEN_AGENT_MANIFEST = CHART / "yaml" / "open" / "open-agent.yaml"


def assert_wildcard_non_resource_rules(test, role):
    rules = [rule for rule in role["rules"] if "nonResourceURLs" in rule]
    test.assertGreaterEqual(len(rules), 1, role["metadata"]["name"])
    for rule in rules:
        test.assertEqual(["*"], rule["nonResourceURLs"])


class KubeChartRbacTest(unittest.TestCase):
    def render(self, *extra_args, chart=CHART):
        result = subprocess.run(
            [
                "helm",
                "template",
                "whatap-kube",
                str(chart),
                "--namespace",
                "whatap-monitoring",
                "--set-string",
                "whatap.license=test-license",
                "--set-string",
                "whatap.host=127.0.0.1",
                "--set-string",
                "whatap.port=6600",
                *extra_args,
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        return [document for document in yaml.safe_load_all(result.stdout) if document]

    def master_env(self, *extra_args, chart=CHART):
        deployment = next(
            document for document in self.render(*extra_args, chart=chart)
            if document["kind"] == "Deployment"
            and document["metadata"]["name"] == "whatap-master-agent"
        )
        master = next(
            container for container in deployment["spec"]["template"]["spec"]["containers"]
            if container["name"] == "whatap-master-agent"
        )
        return {entry["name"]: entry.get("value") for entry in master["env"]}

    def test_custom_resources_false_is_forwarded_without_collect_cr(self):
        env = self.master_env("--set", "collect_custom_resources=false")
        self.assertIn("collect_custom_resources", env)
        self.assertEqual("false", env["collect_custom_resources"])
        self.assertNotIn("collect_cr", env)

    def test_custom_resources_default_uses_agent_default(self):
        env = self.master_env()
        self.assertNotIn("collect_custom_resources", env)
        self.assertNotIn("collect_cr", env)

    def test_custom_resources_null_uses_agent_default(self):
        env = self.master_env("--set", "collect_custom_resources=null")
        self.assertNotIn("collect_custom_resources", env)
        self.assertNotIn("collect_cr", env)

    def test_custom_resources_true_enables_collect_cr(self):
        env = self.master_env("--set", "collect_custom_resources=true")
        self.assertEqual("true", env["collect_custom_resources"])
        self.assertEqual("true", env["collect_cr"])

    def reused_env(self, *extra_args):
        # `helm upgrade --reuse-values` swaps the new chart defaults for the values of the installed release.
        with tempfile.TemporaryDirectory() as directory:
            chart = Path(directory) / "kube"
            shutil.copytree(CHART, chart)
            with tarfile.open(ROOT / "kube-1.13.3.tgz", "r:gz") as package:
                (chart / "values.yaml").write_bytes(package.extractfile("kube/values.yaml").read())
            return self.master_env("--is-upgrade", *extra_args, chart=chart)

    def test_reused_1_13_3_default_false_keeps_agent_default(self):
        env = self.reused_env()
        self.assertNotIn("collect_custom_resources", env)
        self.assertNotIn("collect_cr", env)

    def test_reused_values_can_still_turn_collection_on_or_off(self):
        env = self.reused_env("--set", "collect_custom_resources=true")
        self.assertEqual("true", env["collect_custom_resources"])
        self.assertEqual("true", env["collect_cr"])
        env = self.reused_env(
            "--set", "collect_custom_resources=false", "--set", "collect_custom_resources_allow_false=true",
        )
        self.assertEqual("false", env["collect_custom_resources"])
        self.assertNotIn("collect_cr", env)

    def test_default_agent_and_open_agent_allow_all_non_resource_urls(self):
        documents = self.render("--set", "deploymentOpen.enabled=true")
        roles = {
            document["metadata"]["name"]: document
            for document in documents
            if document["kind"] == "ClusterRole"
        }

        assert_wildcard_non_resource_rules(self, roles["whatap"])
        assert_wildcard_non_resource_rules(self, roles["whatap-open-agent-role"])

    def test_chart_version_is_1_13_4(self):
        chart_metadata = yaml.safe_load((CHART / "Chart.yaml").read_text())

        self.assertEqual("1.13.4", chart_metadata["version"])

    def test_packaged_open_agent_manifest_allows_all_non_resource_urls(self):
        documents = [
            document
            for document in yaml.safe_load_all(OPEN_AGENT_MANIFEST.read_text())
            if document
        ]
        roles = [
            document for document in documents if document.get("kind") == "ClusterRole"
        ]

        self.assertGreaterEqual(len(roles), 1)
        for role in roles:
            assert_wildcard_non_resource_rules(self, role)


if __name__ == "__main__":
    unittest.main()
