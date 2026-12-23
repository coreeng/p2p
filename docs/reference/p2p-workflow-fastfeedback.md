# p2p-workflow-fastfeedback

> Runs build, functional, NFT, and integration tests in the fast-feedback environment, then promotes to extended-test on main or tag pushes. Also runs source security scanning independently of `build`, and image scanning after `build` completes.

## Usage

```yaml
permissions:
  contents: read
  id-token: write
  pull-requests: write

jobs:
  fast-feedback:
    uses: coreeng/p2p/.github/workflows/p2p-workflow-fastfeedback.yaml@main
    with:
      version: ${{ needs.version.outputs.version }}
    secrets:
      env_vars: ${{ secrets.ENV_VARS }}
      container_registry_user: ${{ secrets.CONTAINER_REGISTRY_USER }}
      container_registry_pat: ${{ secrets.CONTAINER_REGISTRY_PAT }}
      container_registry_url: ${{ secrets.CONTAINER_REGISTRY_URL }}
      slack_webhook_url: ${{ secrets.SLACK_WEBHOOK_URL }}
```

## Permissions

P2P workflows use GitHub's OIDC token to authenticate to platform services during build, test, promotion, and security scanning. Caller workflows should grant `id-token: write` alongside `contents: read` as part of the standard P2P setup.

Grant `pull-requests: write` when the workflow runs on pull requests so source and image security scans can update their sticky PR comments. Without it, scans still write workflow summaries and artifacts, but PR comments cannot be posted.

## Inputs

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `version` | `string` | Yes | — | Version identifier for the build and all subsequent stages. |
| `dry-run` | `boolean` | No | `false` | When `true`, runs commands without making persistent changes. |
| `main-branch` | `string` | No | `refs/heads/main` | Full ref of the main branch, used to gate promotion and Slack alerts. |
| `checkout-version` | `string` | No | `''` | Git ref to check out. Defaults to the current workflow ref when empty. |
| `app-name` | `string` | No | `''` | Application name. Must equal the tenant name (each application has its own application tenant). Also scopes source and image security sticky PR comments so multi-app repositories do not overwrite comments between apps. |
| `tenant-name` | `string` | No | `''` | Tenant name passed to all make targets. |
| `region` | `string` | No | `''` | Cloud region used by all make targets. Falls back to the environment's `REGION` variable, then `europe-west2`. |
| `source` | `string` | No | `${{ vars.FAST_FEEDBACK }}` | JSON matrix of deploy environments for the fast-feedback stage. Used only when `CORECTL_CONTEXT` is unset. |
| `destination` | `string` | No | `${{ vars.EXTENDED_TEST }}` | JSON matrix of deploy environments to promote to after integration tests pass. Used only when `CORECTL_CONTEXT` is unset. |
| `working-directory` | `string` | No | `.` | Repository path from which make targets are executed. |
| `runner-label` | `string` | No | `''` | GitHub Actions runner label for every job in the workflow. When empty, uses the caller's `P2P_RUNNER_LABEL` organization or repository variable, then `ubuntu-24.04`. |
| `make-flags` | `string` | No | `''` | Make options for this workflow, e.g. `--jobs=4`. When empty, falls back to `P2P_MAKEFLAGS`; if both are empty, adds no options. |
| `run-fastfeedback-integration-on-prs` | `boolean` | No | `false` | When `true`, runs the `integration-test` job on pull requests. Integration tests always run on main or tags. |
| `parallel-pr-functional` | `boolean` | No | `false` | Give each pull request functional job its own concurrency group and disposable HNC subnamespace. Requires an app name and automatic subnamespace creation. |
| `skip-subnamespaces-create` | `boolean` | No | `false` | Skips creating subnamespaces before running make targets. |
| `artifacts` | `string` | No | `''` | YAML-formatted map of make target names to artifact paths. Paths matching each active command are uploaded after that command runs. |
| `security-scan-blocking-severity` | `string` | No | `off` | Minimum security finding severity that blocks the workflow: `off`, `low`, `medium`, `high`, or `critical`. When blocking is enabled, verified secrets are treated as `critical`. Policy jobs fail only for blocking findings unless `security-scan-fail-on-non-blocking-findings` is enabled. |
| `security-scan-enabled` | `boolean` | No | `true` | Runs managed source and image security scans. Set to `false` as an escape hatch to skip security scanning and policy enforcement while keeping build/test/promotion dependencies unblocked. |
| `security-scan-fail-on-non-blocking-findings` | `boolean` | No | `false` | Fails security policy jobs for non-blocking findings so GitHub shows red policy jobs while the workflow continues. Blocking findings always fail the workflow. |

## Parallel functional tests

Set `parallel-pr-functional: true` to isolate functional tests on `pull_request`
events. Integration and other stages keep their shared environments. Each attempt
appends the GitHub run ID and attempt number to the functional namespace.
The full name must fit in 63 characters. The deployment identity needs permission
to create and delete subnamespace anchors in the parent.

Use `P2P_NAMESPACE_FUNCTIONAL` for all fixtures and releases. When
`P2P_ISOLATED_FUNCTIONAL=true`, use namespace-local Services or unique hosts.
P2P does not allocate a new ingress hostname. The job deletes its own anchor
after testing, including on failure or normal cancellation. If the runner is
lost, check the run ID and attempt before removing the orphaned anchor in the
parent namespace.

## Secrets

| Name | Required | Description |
|------|----------|-------------|
| `env_vars` | No | Single-line `KEY=value` pairs exported as environment variables into make targets. |
| `container_registry_user` | No | Username for authenticating to the container registry. |
| `container_registry_pat` | No | Personal access token for authenticating to the container registry. |
| `container_registry_url` | No | URL of the container registry. |
| `slack_webhook_url` | No | Slack incoming webhook URL. When set, a failure alert is posted if any job fails on the main branch. |

## Outputs

| Name | Description |
|------|-------------|
| `version` | The `version` input, passed through unchanged for downstream workflows to consume. |

## Job Graph

```
build
├── functional-test   (needs: build)
└── nft-test          (needs: build)
    └── integration-test  (needs: functional-test, nft-test)
                          Skipped on pull requests unless
                          run-fastfeedback-integration-on-prs=true.
                          Always runs on main-branch or tag pushes.
        └── promote       (needs: integration-test, security-image-scan, security-source-scan)
                          Runs only on main-branch or tag pushes.

security-image-scan           (needs: build)
                     Calls p2p-workflow-image-scan against the built images.
                     Checks out the same checkout-version ref for image target resolution.
                     Blocks the workflow on findings at or above
                     security-scan-blocking-severity (default: off).
                     When security-scan-enabled=false, records a disabled summary
                     and does not run image scanner auth, pulls, or policy jobs.

security-source-scan  (independent of build; runs in parallel)
                      Calls p2p-workflow-source-security-scan with secret-scan-scope: changes.
                      Checks out the same checkout-version ref as build/test jobs.
                      Scans source repository-wide; working-directory does not narrow
                      TruffleHog source secret scanning or Trivy source SCA.
                      Reports source vulnerabilities and git-tree secrets.
                      Blocks only on vulnerabilities at or above
                      security-scan-blocking-severity or verified secrets when the
                      threshold is not off.
                      When security-scan-enabled=false, records a disabled summary
                      and does not run source scanners or policy jobs.

notify-failure       (needs: all jobs; runs on main-branch when any job fails)
```

When the repository-level `CORECTL_CONTEXT` variable is set, `resolve-targets`
uses `corectl p2p targets --application <app-name>` to obtain the configured
application targets. Set `app-name` in this mode. The `source` and `destination`
inputs are used only when `CORECTL_CONTEXT` is unset.

Command and image-scan jobs use the resolved `fastFeedback` targets. The `promote` job uses the resolved `extendedTest` targets. In legacy mode, these matrices come from `source` and `destination`. The `security-source-scan` job is not part of the matrix; it runs once per workflow. Security PR comments are scoped to `app-name`.

Set the repository-level `CORECTL_CONTEXT` GitHub Actions variable (for example,
`core-platform-integration/cecg-test`) to enable corectl OIDC. When `CORECTL_VERSION`
is unset, P2P uses the latest corectl version. Set `CORECTL_VERSION` to a published
version to pin it. `CORECTL_PORTAL_URL` is optional; set it to use a different
Portal instance. Each command job resolves the package to a digest for that run,
downloads corectl, and checks its published SHA-256 checksums. It connects to the
cluster named by that job's `DPLATFORM` GitHub environment variable, or by the
GitHub environment name when `DPLATFORM` is unset, and exports an isolated
kubeconfig for kubectl, Helm, and Make. It then attempts to disconnect after
artifacts are uploaded. A disconnect failure produces a warning without failing
the job. Both paths run `kubectl cluster-info --namespace "$TENANT_NAME"` and
`kubectl auth whoami` before running Make. They check permission to create
subnamespaces only when automatic subnamespace creation is enabled and
requested. In corectl mode, they also wait for deployment permission in the
new subnamespace. The caller must grant `id-token: write`. The repository must be
associated with a delivery unit in the Portal context on the target cluster;
the cluster needs Pinniped configuration and namespace RBAC before the command
job can deploy. The corectl tunnel renews its GitHub OIDC assertion and Pinniped
credentials during long-running jobs.

`runner-label` applies to command execution, security scanning, promotion, and notification jobs. Set it on a workflow call for an explicit override. To configure callers centrally, define `P2P_RUNNER_LABEL` as an organization variable and grant the required repositories access. A repository variable with the same name overrides the organization value. When neither setting has a value, P2P uses `ubuntu-24.04`.

## See also

- [How to pass secrets and environment variables](../how-to/pass-secrets-and-env-vars.md)
- [How to upload artifacts](../how-to/upload-artifacts.md)
- [How to skip stages on pull requests](../how-to/skip-stages-on-prs.md)
- [How to configure Slack alerts](../how-to/configure-slack-alerts.md)
- [How to use multiple environments](../how-to/use-multiple-environments.md)
- [How to triage security findings](../how-to/triage-security-findings.md)
- [Secrets scanning explanation](../explanation/secrets-scanning.md)
- [Image scanning explanation](../explanation/image-scanning.md)
- [p2p-workflow-source-security-scan reference](p2p-workflow-source-security-scan.md)
- [p2p-workflow-image-scan reference](p2p-workflow-image-scan.md)
- [p2p-workflow-security-scan reference (scheduled umbrella)](p2p-workflow-security-scan.md)
