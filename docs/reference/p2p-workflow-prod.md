# p2p-workflow-prod

> Deploys to production on the main branch and sends Slack notifications on both failure and success.

## Usage

```yaml
permissions:
  contents: read
  id-token: write

jobs:
  get-latest-version:
    uses: coreeng/p2p/.github/workflows/p2p-get-latest-image-prod.yaml@main
    with:
      image-name: my-app
    secrets:
      env_vars: ${{ secrets.ENV_VARS }}
      slack_webhook_url: ${{ secrets.SLACK_WEBHOOK_URL }}

  prod:
    needs: [get-latest-version]
    uses: coreeng/p2p/.github/workflows/p2p-workflow-prod.yaml@main
    with:
      version: ${{ needs.get-latest-version.outputs.version }}
    secrets:
      env_vars: ${{ secrets.ENV_VARS }}
      container_registry_user: ${{ secrets.CONTAINER_REGISTRY_USER }}
      container_registry_pat: ${{ secrets.CONTAINER_REGISTRY_PAT }}
      container_registry_url: ${{ secrets.CONTAINER_REGISTRY_URL }}
      slack_webhook_url: ${{ secrets.SLACK_WEBHOOK_URL }}
```

## Permissions

This workflow runs image scanning before deployment. The image scan authenticates to Google Cloud with GitHub OIDC, so caller workflows must grant `id-token: write` alongside `contents: read`.

## Inputs

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `version` | `string` | Yes | — | Non-empty version identifier passed to the image scan and `p2p-prod` make target, and included in Slack notifications. |
| `version-prefix` | `string` | No | `v` | Prefix prepended to `version` to form the `checkout-version` ref (e.g., `v` + `1.2.3` = `v1.2.3`). |
| `dry-run` | `boolean` | No | `false` | When `true`, runs commands without making persistent changes and skips the success Slack notification. |
| `main-branch` | `string` | No | `refs/heads/main` | Full ref of the main branch, used to gate the deploy job and Slack alerts. |
| `region` | `string` | No | `''` | Cloud region used by the `p2p-prod` make target. Falls back to the environment's `REGION` variable, then `europe-west2`. |
| `source` | `string` | No | `${{ vars.PROD }}` | JSON matrix of deploy environments for the prod stage. Used only when `CORECTL_CONTEXT` is unset. |
| `working-directory` | `string` | No | `.` | Repository path from which the make target is executed. |
| `app-name` | `string` | No | `''` | Application name. Must equal the tenant name (each application has its own application tenant). Also scopes image security sticky PR comments so multi-app repositories do not overwrite comments between apps. |
| `tenant-name` | `string` | No | `''` | Tenant name passed to the make target. |
| `skip-subnamespaces-create` | `boolean` | No | `false` | Skips creating subnamespaces before running the make target. |
| `runner-label` | `string` | No | `''` | GitHub Actions runner label for every job in the workflow. When empty, uses the caller's `P2P_RUNNER_LABEL` organization or repository variable, then `ubuntu-24.04`. |
| `runner-labels` | `string` | No | `''` | YAML mapping of P2P command to runner label. Commands without an entry use `runner-label`. Malformed YAML and unknown keys fail the workflow. See [How to choose runners per command](../how-to/choose-runners-per-command.md). |
| `make-flags` | `string` | No | `''` | Make options for this workflow, e.g. `--jobs=4`. When empty, falls back to `P2P_MAKEFLAGS`; if both are empty, adds no options. |
| `security-scan-blocking-severity` | `string` | No | `off` | Minimum security-image-scan finding severity that blocks the workflow: `off`, `low`, `medium`, `high`, or `critical`. Verified image secrets are treated as `critical`. The policy job fails only for blocking findings unless `security-scan-fail-on-non-blocking-findings` is enabled. |
| `security-scan-enabled` | `boolean` | No | `true` | Runs managed image security scans. Set to `false` as an escape hatch to skip image security scanning and policy enforcement while keeping deployment dependencies unblocked. |
| `security-scan-fail-on-non-blocking-findings` | `boolean` | No | `false` | Fails security policy jobs for non-blocking findings so GitHub shows red policy jobs while the workflow continues. Blocking findings always fail the workflow. |

## Secrets

| Name | Required | Description |
|------|----------|-------------|
| `env_vars` | No | Single-line `KEY=value` pairs exported as environment variables into the make target. |
| `container_registry_user` | No | Username for authenticating to the container registry. |
| `container_registry_pat` | No | Personal access token for authenticating to the container registry. |
| `container_registry_url` | No | URL of the container registry. |
| `slack_webhook_url` | No | Slack incoming webhook URL. When set, both failure and success alerts are posted on the main branch. |

## Outputs

This workflow defines no outputs.

## Job Graph

```
validate-version
                Fails early when version is empty.

└── security-image-scan  Calls p2p-workflow-image-scan against the prod-registry images.
                Only runs on main-branch.
                checkout-version = version-prefix + version.
                Blocks the workflow on findings at or above
                security-scan-blocking-severity (default: off).
                When security-scan-enabled=false, records a disabled summary
                and does not run image scanner auth, pulls, or policy jobs.
└── prod-deploy (needs: security-image-scan)
                Runs p2p-prod make target.
                Only runs on main-branch after security-image-scan succeeds.
                checkout-version = version-prefix + version.

notify-failure  (needs: resolve-targets, validate-version, security-image-scan, prod-deploy; runs on main-branch when any job fails)
notify-success  (needs: prod-deploy; runs on main-branch when prod-deploy succeeds and dry-run=false)
```

`notify-failure` and `notify-success` are independent of each other and run after `prod-deploy` completes. Unlike other orchestrator workflows, this workflow sends a Slack notification on successful deployment as well as on failure.

When the repository-level `CORECTL_CONTEXT` variable is set, `resolve-targets`
uses `corectl p2p targets --application <app-name>` to obtain the configured
application targets. Set `app-name` in this mode. The `source`
input is used only when `CORECTL_CONTEXT` is unset.

Image-scan and deployment jobs use the resolved `prod` targets. In legacy mode, their matrix comes from `source`.

When the repository-level `CORECTL_CONTEXT` variable is set, command jobs use
corectl OIDC. When `CORECTL_VERSION` is unset, P2P uses the latest corectl version;
set it to a published version to pin it. `CORECTL_PORTAL_URL` is optional; set it
to use a different Portal instance.

## See also

- [How to pass secrets and environment variables](../how-to/pass-secrets-and-env-vars.md)
- [How to configure Slack alerts](../how-to/configure-slack-alerts.md)
- [How to use multiple environments](../how-to/use-multiple-environments.md)
- [How to customise versioning](../how-to/customise-versioning.md)
- [How to triage security findings](../how-to/triage-security-findings.md)
- [p2p-workflow-image-scan reference](p2p-workflow-image-scan.md)
