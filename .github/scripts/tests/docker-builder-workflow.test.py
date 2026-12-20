import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / ".github/workflows/p2p-execute-command.yaml"


def step(name):
    return WORKFLOW.read_text().split("      - name: " + name + "\n", 1)[1].split("\n      - name:", 1)[0]


class DockerBuilderWorkflowTests(unittest.TestCase):
    def test_exactly_one_builder_step_runs(self):
        self.assertIn("if: ${{ env.P2P_DOCKER_BUILDER == 'blacksmith' }}", step("Setup Blacksmith Docker builder"))
        self.assertIn("if: ${{ env.P2P_DOCKER_BUILDER != 'blacksmith' }}", step("Setup Docker Buildx"))

    def test_blacksmith_is_effective_only_for_real_builds(self):
        expected = ("P2P_DOCKER_BUILDER: ${{ (inputs.docker-builder || vars.P2P_DOCKER_BUILDER || 'buildx') == 'blacksmith'"
                    " && inputs.command == 'p2p-build' && inputs.dry-run == false && 'blacksmith' || 'buildx' }}")
        self.assertIn(expected, WORKFLOW.read_text())

    def test_blacksmith_step_defaults_cache_key_and_disables_fallback(self):
        block = step("Setup Blacksmith Docker builder")
        self.assertIn("uses: useblacksmith/setup-docker-builder@v2", block)
        self.assertIn("cache-key: ${{ inputs.docker-cache-key || format('{0}/Dockerfile', inputs.working-directory) }}", block)
        self.assertIn("nofallback: true", block)

    def test_fastfeedback_forwards_builder_to_build_only(self):
        text = (ROOT / ".github/workflows/p2p-workflow-fastfeedback.yaml").read_text()
        build = text.split("\n  build:\n", 1)[1].split("\n\n  ", 1)[0]
        for line in ("docker-builder: ${{ inputs.docker-builder }}", "docker-cache-key: ${{ inputs.docker-cache-key }}"):
            self.assertIn(line, build)
            self.assertEqual(text.count(line), 1, line)


if __name__ == "__main__":
    unittest.main()
