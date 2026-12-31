"""Execute the runner label step from p2p-resolve-targets.yaml."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STEP = (ROOT / ".github/workflows/p2p-resolve-targets.yaml").read_text().split(
    "      - name: Resolve runner labels\n", 1)[1].split("\n      - name:", 1)[0]
SCRIPT = "\n".join(line[10:] for line in STEP.split("        run: |\n", 1)[1].splitlines())


def resolve(labels):
    with tempfile.NamedTemporaryFile("r") as output:
        result = subprocess.run(["bash", "-c", SCRIPT], capture_output=True, text=True,
                                env=dict(os.environ, RUNNER_LABELS=labels, GITHUB_OUTPUT=output.name))
        return result, output.read()


class RunnerLabelTests(unittest.TestCase):
    def test_accepts_empty_and_mappings(self):
        for labels, expected in (
            ("", {}),
            ("\n", {}),
            ("{}", {}),
            ("# p2p-build: large\n", {}),
            ("p2p-build: large\np2p-prod: small\n", {"p2p-build": "large", "p2p-prod": "small"}),
            ('{"p2p-functional": "small"}', {"p2p-functional": "small"}),
        ):
            with self.subTest(labels=labels):
                result, output = resolve(labels)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(output, f"runner-labels={json.dumps(expected, separators=(',', ':'))}\n")

    def test_rejects_invalid_input(self):
        for labels, error in (
            ("p2p-biuld: large", "unknown keys: p2p-biuld. Allowed keys: p2p-build, p2p-showcase"),
            ("- p2p-build", "must be a YAML mapping"),
            ("large", "must be a YAML mapping"),
            ("p2p-build: large\n---\np2p-prod: small", "must be a YAML mapping"),
            ("p2p-build: 4", "non-empty strings: p2p-build"),
            ("p2p-build:", "non-empty strings: p2p-build"),
            ('p2p-build: ""', "non-empty strings: p2p-build"),
            ("p2p-build: [large", "must be a YAML mapping"),
        ):
            with self.subTest(labels=labels):
                result, output = resolve(labels)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(error, result.stderr)
                self.assertEqual(output, "")


if __name__ == "__main__":
    unittest.main()
