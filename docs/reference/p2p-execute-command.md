# p2p-execute-command.yaml

> Authenticates to the selected Kubernetes cluster and image registry, sets up the P2P environment variables, and runs a `make` target.

## Usage

```yaml
jobs:
  build:
    uses: coreeng/p2p/.github/workflows/p2p-execute-command.yaml@main
    secrets:
      env_vars: ${{ secrets.ENV_VARS }}
    with:
      command: p2p-build
      version: ${{ needs.version.outputs.version }}
      github_env: fast-feedback
```

## Managed cluster registry

With `CORECTL_CONTEXT`, build targets publish through the private cluster registry
at `127.0.0.1:5000`, and Kubernetes pulls the same image reference through the
managed node proxy. Every enabled managed registry supports both operations.
Deploy the matching managed cluster release and wait for its registry Deployment
and node proxy DaemonSet before testing deployments on k3d or GKE Standard. See the
[image registry reference](https://docs.coreplatform.io/p2p/reference/image-registry).

## Managed application ingress

With `CORECTL_CONTEXT`, application deployment commands inspect `app.yaml` before
cluster connection or namespace creation. Enabled type `portal` requires the
executing step's resolved hostname; the chart selects `core-platform-portal`. Type
`public` uses the application's ordinary chart ingress configuration and does not
require Portal metadata. The target must already provide the matching public
controller and DNS/TLS setup; this workflow does not install them. Untyped ingress retains its existing behavior.
Unknown explicit enabled types fail clearly. Disabled ingress requires neither
metadata nor a ready ingress controller. Build commands and the existing legacy
authentication path retain their behavior. Application environment secrets cannot
override ingress target fields.

## Inputs

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `command` | string | Yes | — | The `make` target to run (e.g. `p2p-build`). |
| `runner-label` | string | No | `''` | GitHub Actions runner label for the command-execution job. When empty, uses the caller's `P2P_RUNNER_LABEL` organization or repository variable, then `ubuntu-24.04`. |
| `make-flags` | string | No | `''` | Make options for this workflow, e.g. `--jobs=4`. When empty, falls back to `P2P_MAKEFLAGS`; if both are empty, adds no options. |
| `ingress-hostname` | string | No | `''` | Exact allocated hostname for the executing deployment step. Required by enabled native Portal ingress. |
| `github_env` | string | No | `''` | GitHub environment name used for deployment protection rules and concurrency grouping. |
| `dry-run` | boolean | No | `false` | When `true`, skips GCP authentication, cluster setup, and the `make` invocation. |
| `region` | string | No | `''` | GCP region. Falls back to the `REGION` repository/environment variable, then `europe-west2`. |
| `subnamespace` | string | No | `''` | Kubernetes subnamespace suffix to create and switch context to before running the command. |
| `app-name` | string | No | `''` | Application name. Must equal the tenant name (each application has its own application tenant). Falls back to `TENANT_NAME` when empty. |
| `tenant-name` | string | No | `''` | Tenant name. Must equal `app-name`. Falls back to the `TENANT_NAME` repository/environment variable when not set. |
| `version` | string | Yes | — | Artifact version passed to the `make` target via `P2P_VERSION`. |
| `checkout-version` | string | No | `''` | Git ref to check out. Ignored when `dry-run` is `true`; the workflow checks out the default ref. |
| `zone` | string | No | `europe-west2-a` | GCP zone. Accepted but unused by the workflow. |
| `pre-targets` | string | No | `''` | Make targets to run before the main command. Accepted but unused by the workflow. |
| `post-targets` | string | No | `''` | Make targets to run after the main command. Accepted but unused by the workflow. |
| `working-directory` | string | No | `'.'` | Directory from which the `make` target is executed. |
| `skip-subnamespaces-create` | boolean | No | `false` | When `true`, skips automatic subnamespace creation even if `subnamespace` is set. |
| `artifacts` | string | No | `''` | YAML-formatted map of command names to artifact paths. Paths matching the active `command` are uploaded after the run. Single-line path entries only. |
| `docker-builder` | string | No | `''` | Docker builder for `p2p-build`: `buildx` or `blacksmith`. When empty, uses the caller's `P2P_DOCKER_BUILDER` organization or repository variable, then `buildx`. Any other value fails the job. See [How to use the Blacksmith Docker builder](../how-to/use-blacksmith-docker-builder.md). |
| `docker-cache-key` | string | No | `''` | Blacksmith Docker layer cache key. When empty, uses `<working-directory>/Dockerfile`. Ignored with `buildx`. |

## Secrets

| Name | Required | Description |
|------|----------|-------------|
| `env_vars` | No | Newline-delimited `KEY=VALUE` pairs decoded into the job environment before the `make` invocation. Single-line entries only. |
| `container_registry_user` | No | Username for an additional container registry login. |
| `container_registry_pat` | No | Password/PAT for an additional container registry login. Required when `container_registry_user` is set. |
| `container_registry_url` | No | URL of the additional container registry. |

## Outputs

This workflow has no outputs.

## Job Graph

1. `exec` — Single job that performs all steps: checkout, GCP auth, cluster setup, Docker builder setup (Buildx, or Blacksmith for `p2p-build` with `docker-builder: blacksmith`), skopeo setup, environment variable decoding, P2P variable export, and the `make` invocation.

## Concurrency

`p2p-build` receives a per-run concurrency group so independent builds can run in parallel. Every other command is grouped by GitHub environment, tenant, application, and subnamespace. Those commands queue rather than cancel when they target the same resources because `cancel-in-progress` is `false`.

## Environment Variables

The following variables are exported to `GITHUB_ENV` before the `make` target runs and are therefore available inside the target:

| Variable | Value |
|----------|-------|
| `P2P_TENANT_NAME` | Resolved tenant name (`tenant-name` input or `TENANT_NAME` variable). |
| `P2P_APP_NAME` | Value of the `app-name` input. |
| `P2P_INGRESS_HOSTNAME` | Resolved `ingress-hostname` input; never constructed from `BASE_DOMAIN`. |
| `P2P_VERSION` | Value of the `version` input. |
| `P2P_REGISTRY` | Base image registry path, assigned by Core Platform when `CORECTL_CONTEXT` is set. |
| `P2P_REGISTRY_FAST_FEEDBACK` | `P2P_REGISTRY/fast-feedback` |
| `P2P_REGISTRY_EXTENDED_TEST` | `P2P_REGISTRY/extended-test` |
| `P2P_REGISTRY_PROD` | `P2P_REGISTRY/prod` |
| `P2P_NAMESPACE_FUNCTIONAL` | `<namespace>-functional` |
| `P2P_NAMESPACE_NFT` | `<namespace>-nft` |
| `P2P_NAMESPACE_INTEGRATION` | `<namespace>-integration` |
| `P2P_NAMESPACE_EXTENDED` | `<namespace>-extended` |
| `P2P_NAMESPACE_PROD` | `<namespace>-prod` |
| `P2P_DOCKER_BUILDER` | `blacksmith` when `p2p-build` runs with the Blacksmith builder, otherwise `buildx`. |
| `PLATFORM_ENVIRONMENT` | Value of the `DPLATFORM` repository/environment variable. |

**Namespace naming**: each application has its own application tenant, so `app-name` always equals `TENANT_NAME` and `<namespace>` is simply `TENANT_NAME`.

## See also

- [How to pass secrets and environment variables](../how-to/pass-secrets-and-env-vars.md)
- [How to use multiple environments](../how-to/use-multiple-environments.md)
- [How to use the Blacksmith Docker builder](../how-to/use-blacksmith-docker-builder.md)
- [Environment configuration](../explanation/environment-configuration.md)
- [Make targets](../explanation/make-targets.md)
