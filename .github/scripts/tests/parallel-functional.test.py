"""Run the reusable workflow shell steps against a recording Kubernetes client."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[2] / 'workflows'
EXEC = (WORKFLOWS / 'p2p-execute-command.yaml').read_text()
FAST = (WORKFLOWS / 'p2p-workflow-fastfeedback.yaml').read_text()


def script(name):
    step = EXEC.split('      - name: ' + name + '\n', 1)[1].split('\n      - name:', 1)[0]
    return '\n'.join(line[10:] for line in step.split('        run: |\n', 1)[1].splitlines())


class FunctionalTests(unittest.TestCase):
    def test_only_opted_in_pull_request_functional_jobs_get_a_private_group(self):
        self.assertIn('default: false', FAST.split('      parallel-pr-functional:', 1)[1]
                      .split('      run-fastfeedback-integration-on-prs:', 1)[0])
        jobs = FAST.split('\njobs:', 1)[1]
        self.assertEqual(jobs.count('parallel-pr-functional:'), 1)
        functional = jobs.split('  functional-test:', 1)[1].split('  nft-test:', 1)[0]
        self.assertIn("parallel-pr-functional: ${{ inputs.parallel-pr-functional && github.event_name == 'pull_request' }}", functional)
        self.assertIn("inputs.parallel-pr-functional && format('{0}-{1}-{2}', inputs.subnamespace, github.run_id, github.run_attempt) || inputs.subnamespace", EXEC)
        self.assertIn("always() && steps.setup-subnamespace.outputs.disposable != ''", EXEC)
        self.assertLess(EXEC.index('Delete disposable functional'), EXEC.index('Disconnect from cluster'))

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        cli = self.path / 'kubectl'
        cli.write_text("""#!/bin/bash
echo "$*" >> calls
case "$1" in
  auth) echo "${ACCESS:-yes}" ;;
  create|apply) cat > manifest; exit "${CREATE_STATUS:-0}" ;;
esac
""")
        cli.chmod(0o755)
        self.env = dict(os.environ, PATH=f"{self.path}:{os.environ['PATH']}", TENANT_NAME='sre-agent',
                        APP_NAME='sre-agent', STAGE='functional', ISOLATED='true',
                        GITHUB_RUN_ID='123', GITHUB_RUN_ATTEMPT='1', GITHUB_OUTPUT=str(self.path/'out'))

    def setup_anchor(self, **env):
        return subprocess.run(['bash', '-c', script('Set up subnamespace')], cwd=self.path,
                              env=dict(self.env, **env), capture_output=True, text=True)

    def test_each_attempt_targets_and_cleans_up_its_own_anchor(self):
        for run, attempt in [('123', '1'), ('123', '2'), ('456', '1')]:
            expected = f'sre-agent-functional-{run}-{attempt}'
            result = self.setup_anchor(GITHUB_RUN_ID=run, GITHUB_RUN_ATTEMPT=attempt)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('name: ' + expected, (self.path/'manifest').read_text())
            outputs = dict(line.split('=', 1) for line in (self.path/'out').read_text().splitlines())
            self.assertEqual(outputs, dict(disposable=expected, namespace=expected, parent='sre-agent'))
            env = dict(self.env, PARENT=outputs['parent'], DISPOSABLE_NAMESPACE=outputs['disposable'],
                       GITHUB_ENV=str(self.path/'env'), CORECTL_CONTEXT='', P2P_INGRESS_HOSTNAME='')
            variables = script('Set p2p variables')
            for key, value in [('inputs.parallel-pr-functional', 'true'), ('inputs.dry-run', 'false'),
                               ('env.TENANT_NAME', 'sre-agent'), ('inputs.app-name', 'sre-agent'),
                               ('inputs.version', 'v1'), ('env.REGION', 'r'), ('env.PROJECT_ID', 'p')]:
                variables = variables.replace('${{ ' + key + ' }}', value)
            subprocess.run(['bash', '-e', '-c', variables], cwd=self.path, env=env, check=True, capture_output=True)
            values = (self.path/'env').read_text().splitlines()
            self.assertIn('P2P_NAMESPACE_FUNCTIONAL=' + expected, values)
            self.assertIn('P2P_ISOLATED_FUNCTIONAL=true', values)
            self.assertIn('P2P_NAMESPACE_INTEGRATION=sre-agent-integration', values)
            subprocess.run(['bash', '-c', script('Delete disposable functional subnamespace')],
                           cwd=self.path, env=env, check=True)
            self.assertIn(f'-n sre-agent delete subnamespaceanchor {expected} --ignore-not-found --timeout=3m',
                          (self.path/'calls').read_text().splitlines())
            (self.path/'out').unlink()

    def test_shared_namespace_is_never_marked_for_deletion(self):
        result = self.setup_anchor(ISOLATED='false', APP_NAME='app', STAGE='integration')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.path/'out').read_text(), 'namespace=sre-agent-app-integration\n')
        self.assertEqual((self.path/'calls').read_text(), 'apply -n sre-agent -f -\n')

    def test_rejects_no_delete_access_oversize_names_and_existing_anchors(self):
        for args in [dict(ACCESS='no'), dict(APP_NAME='x' * 60), dict(CREATE_STATUS='1')]:
            with self.subTest(args=args):
                self.assertNotEqual(self.setup_anchor(**args).returncode, 0)
                self.assertFalse((self.path/'out').exists())


if __name__ == '__main__':
    unittest.main()
