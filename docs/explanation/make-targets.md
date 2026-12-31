# Make targets

The P2P pipeline calls the tenant's `Makefile` at each stage, passing a set of environment variables to every target and expecting targets to be present for the stages in use. A missing target causes the pipeline step to succeed rather than fail.

See [p2p-execute-command reference](../reference/p2p-execute-command.md) and [p2p-promote-image reference](../reference/p2p-promote-image.md) for full workflow reference.

## Expected targets per stage

### Fast-feedback

| Target | Subnamespace | Description |
|--------|-------------|-------------|
| `p2p-build` | (none) | Builds and pushes the image to the fast-feedback registry |
| `p2p-functional` | `functional` | Runs functional tests |
| `p2p-nft` | `nft` | Runs non-functional tests |
| `p2p-integration` | `integration` | Runs integration tests (after functional and nft) |

### Extended-test

| Target | Subnamespace | Description |
|--------|-------------|-------------|
| `p2p-extended-test` | `extended` | Runs extended, longer-running tests |

### Prod

| Target | Subnamespace | Description |
|--------|-------------|-------------|
| `p2p-prod` | `prod` | Deploys the application to production |

### Promotion

| Target | Called by | Description |
|--------|----------|-------------|
| `p2p-promote-to-extended-test` | `p2p-promote-image` | Copies image from fast-feedback to extended-test registry |
| `p2p-promote-to-prod` | `p2p-promote-image` | Copies image from extended-test to prod registry |

## Parallel execution

To shorten builds with independent work, pass `make-flags: '--jobs=4'` (or another
job limit) on the application's workflow call. Each application in a monorepo
can select its own value alongside `runner-label`.

P2P passes the non-empty input as Make's native `MAKEFLAGS`, which also propagates
to recursive `$(MAKE)` calls. An empty input falls back to the optional
`P2P_MAKEFLAGS` organization/repository variable. If both are empty, P2P adds no
options. Use `make-flags: '--jobs=1'` to override a parallel fallback with serial
execution. See [Make parallelism](environment-configuration.md#make-parallelism)
for configuration.

Make runs independent prerequisites concurrently when `--jobs` is enabled.
Listing targets in order does not create a dependency between them: for example,
`p2p-build: build-app push-app` needs `push-app: build-app` to ensure the image is
built before it is pushed. Declare equivalent dependencies between publishing,
deployment, and test recipes.

For multiple components, each push can depend on its own build:

```makefile
.PHONY: p2p-build build-api build-ui push-api push-ui
p2p-build: push-api push-ui
push-api: build-api
push-ui: build-ui
```

With `--jobs=2`, the API and UI builds can run concurrently, and each push waits
for its corresponding build. The job limit controls Make recipes; commands within
one recipe retain their order.

## Environment variables available to all targets

The `p2p-execute-command` workflow sets the following environment variables before calling `make`:

### Core variables

| Variable | Value | Description |
|----------|-------|-------------|
| `REGISTRY` | `<REGION>-docker.pkg.dev/<PROJECT_ID>/tenant/<TENANT_NAME>` | Base registry path for the tenant |
| `VERSION` | The version string from `p2p-version` | Image tag to build or deploy |
| `PLATFORM_ENVIRONMENT` | Same as `DPLATFORM` | Cluster/platform name |

### P2P variables

| Variable | Example value | Description |
|----------|--------------|-------------|
| `P2P_TENANT_NAME` | `my-app` | Tenant name |
| `P2P_APP_NAME` | `my-app` | App name (always equals tenant name — each application has its own application tenant) |
| `P2P_VERSION` | `1.2.4` | Version string |
| `P2P_REGISTRY` | `europe-west2-docker.pkg.dev/core-platform-dev-1a2b3c/tenant/my-app` | Base registry for the tenant |
| `P2P_REGISTRY_FAST_FEEDBACK` | `<P2P_REGISTRY>/fast-feedback` | Fast-feedback registry path |
| `P2P_REGISTRY_EXTENDED_TEST` | `<P2P_REGISTRY>/extended-test` | Extended-test registry path |
| `P2P_REGISTRY_PROD` | `<P2P_REGISTRY>/prod` | Prod registry path |
| `P2P_NAMESPACE_FUNCTIONAL` | `my-app-functional` | Functional test subnamespace |
| `P2P_NAMESPACE_NFT` | `my-app-nft` | NFT subnamespace |
| `P2P_NAMESPACE_INTEGRATION` | `my-app-integration` | Integration test subnamespace |
| `P2P_NAMESPACE_EXTENDED` | `my-app-extended` | Extended-test subnamespace |
| `P2P_NAMESPACE_PROD` | `my-app-prod` | Prod subnamespace |
| `P2P_DOCKER_BUILDER` | `buildx` | `blacksmith` when `p2p-build` runs with the [Blacksmith Docker builder](../how-to/use-blacksmith-docker-builder.md), otherwise `buildx` |

Each application has its own application tenant, so app name always equals tenant name. The namespace pattern is `<TENANT_NAME>-<subnamespace>`.

## kubectl access

Every target runs with a kubeconfig pre-configured for the tenant's GKE cluster, with the context set to the subnamespace for the current step. For example, `p2p-functional` runs with the current namespace set to `P2P_NAMESPACE_FUNCTIONAL`.

Targets can call `kubectl` directly without any additional setup.

## Subnamespace lifecycle

The pipeline creates subnamespaces automatically before calling the relevant make target (unless `skip-subnamespaces-create` is set). Each subnamespace is a Hierarchical Namespace Controller (HNC) `SubnamespaceAnchor` resource under the tenant's root namespace, and persists across runs.

| Target | Subnamespace used |
|--------|------------------|
| `p2p-build` | (no subnamespace; runs in root namespace context) |
| `p2p-functional` | `<tenant>[-<app>]-functional` |
| `p2p-nft` | `<tenant>[-<app>]-nft` |
| `p2p-integration` | `<tenant>[-<app>]-integration` |
| `p2p-extended-test` | `<tenant>[-<app>]-extended` |
| `p2p-prod` | `<tenant>[-<app>]-prod` |

## Optional targets

When a make target is absent from the Makefile, `make` exits with a non-zero code and the pipeline treats it as a no-op, continuing to the next step. This means:

- A project that has no integration tests can simply omit `p2p-integration` from its Makefile.
- A project that has no extended tests can omit `p2p-extended-test`.
- The pipeline does not fail; it skips the step.

## Additional variables for promotion targets

The `p2p-promote-image` workflow sets additional variables when calling `p2p-promote-to-extended-test` and `p2p-promote-to-prod`:

| Variable | Description |
|----------|-------------|
| `SOURCE_REGISTRY` | Full base registry URL for the source environment |
| `SOURCE_ACCESS_TOKEN` | OAuth2 access token for the source registry |
| `DEST_ACCESS_TOKEN` | OAuth2 access token for the destination registry |
| `SOURCE_AUTH_OVERRIDE` | Path to the source GCP credentials file |
| `DEST_AUTH_OVERRIDE` | Path to the destination GCP credentials file |

Promotion targets use these variables to authenticate to both source and destination registries when copying images — typically with skopeo or `docker buildx imagetools`.

## Minimal Makefile example

The following Makefile shows the standard P2P structure, using the `p2p.mk` helper for consistent variable naming and the dependency-chain pattern for p2p targets. Placeholder commands mark where actual build, test, and deploy logic belongs.

```makefile
# App and tenant name must match the Core Platform tenancy
P2P_TENANT_NAME ?= my-app
P2P_APP_NAME ?= $(P2P_TENANT_NAME)  # app name must equal tenant name

# Download and include the p2p helper makefile
$(shell curl -fsSL "https://raw.githubusercontent.com/coreeng/p2p/v1/p2p.mk" -o ".p2p.mk")
include .p2p.mk

# Define p2p targets as dependency chains
p2p-build:         build-app           push-app
p2p-functional:    build-functional    push-functional    deploy-functional    run-functional
p2p-nft:           build-nft           push-nft           deploy-nft           run-nft
p2p-integration:   build-integration   push-integration   deploy-integration   run-integration
p2p-extended-test: build-extended-test push-extended-test deploy-extended-test run-extended-test
p2p-prod:                                                 deploy-prod

# Build targets
.PHONY: build-app
build-app:
	docker buildx build $(p2p_image_cache) --tag "$(p2p_image_tag)" .

.PHONY: build-functional
build-functional:
	docker buildx build $(p2p_image_cache) --tag "$(p2p_image_tag)" tests/functional/

.PHONY: build-nft
build-nft:
	docker buildx build $(p2p_image_cache) --tag "$(p2p_image_tag)" tests/nft/

.PHONY: build-integration
build-integration:
	docker buildx build $(p2p_image_cache) --tag "$(p2p_image_tag)" tests/integration/

.PHONY: build-extended-test
build-extended-test:
	docker buildx build $(p2p_image_cache) --tag "$(p2p_image_tag)" tests/extended/

.PHONY: build-%
build-%:
	@echo "WARNING: $@ not implemented"

# Push targets — all images pushed the same way
.PHONY: push-%
push-%:
	docker image push "$(p2p_image_tag)"

# Deploy targets — deploy the app and tests to the appropriate subnamespace
.PHONY: deploy-%
deploy-%:
	helm upgrade --install "$(p2p_app_name)" your-chart -n "$(p2p_namespace)" \
		--set image.repository="$(p2p_registry)/$(p2p_app_name)" \
		--set image.tag="$(p2p_version)" \
		--atomic

# Run targets — execute tests in the subnamespace
.PHONY: run-functional
run-functional:
	bash scripts/helm-test.sh functional "$(p2p_namespace)" "$(p2p_app_name)" true

.PHONY: run-nft
run-nft:
	bash scripts/helm-test.sh nft "$(p2p_namespace)" "$(p2p_app_name)" true

.PHONY: run-integration
run-integration:
	bash scripts/helm-test.sh integration "$(p2p_namespace)" "$(p2p_app_name)" false

.PHONY: run-extended-test
run-extended-test:
	bash scripts/helm-test.sh extended "$(p2p_namespace)" "$(p2p_app_name)" false

.PHONY: run-%
run-%:
	@echo "WARNING: $@ not implemented"

# Promotion targets — use skopeo with the auth tokens provided by the pipeline
.PHONY: p2p-promote-to-extended-test
p2p-promote-to-extended-test:
	skopeo copy \
	  --src-creds oauth2accesstoken:$(SOURCE_ACCESS_TOKEN) \
	  --dest-creds oauth2accesstoken:$(DEST_ACCESS_TOKEN) \
	  docker://$(SOURCE_REGISTRY)/fast-feedback/$(p2p_app_name):$(VERSION) \
	  docker://$(P2P_REGISTRY_EXTENDED_TEST)/$(p2p_app_name):$(VERSION)

.PHONY: p2p-promote-to-prod
p2p-promote-to-prod:
	skopeo copy \
	  --src-creds oauth2accesstoken:$(SOURCE_ACCESS_TOKEN) \
	  --dest-creds oauth2accesstoken:$(DEST_ACCESS_TOKEN) \
	  docker://$(SOURCE_REGISTRY)/extended-test/$(p2p_app_name):$(VERSION) \
	  docker://$(P2P_REGISTRY_PROD)/$(p2p_app_name):$(VERSION)
```

## See also

- [Pipeline model](pipeline-model.md)
- [p2p-execute-command reference](../reference/p2p-execute-command.md)
- [p2p-promote-image reference](../reference/p2p-promote-image.md)
