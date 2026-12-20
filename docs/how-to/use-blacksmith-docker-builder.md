# How to Use the Blacksmith Docker Builder

On [Blacksmith](https://www.blacksmith.sh/) runners, `p2p-build` can use Blacksmith's Docker builder, which keeps the layer cache on a sticky disk instead of in the GitHub Actions cache.

## 1. Run on Blacksmith and opt in

The builder works only on Blacksmith runners, so set `runner-label` too. P2P never picks the builder from the runner label.

```yaml
fastfeedback:
  uses: coreeng/p2p/.github/workflows/p2p-workflow-fastfeedback.yaml@v1
  with:
    version: ${{ needs.version.outputs.version }}
    runner-label: blacksmith-4vcpu-ubuntu-2404
    docker-builder: blacksmith
```

To opt in every workflow in a repository or organization, set the `P2P_DOCKER_BUILDER` variable to `blacksmith` instead. `docker-builder` accepts only `buildx` and `blacksmith`; any other value fails the job.

## 2. Know what changes

- Only `p2p-build` uses the Blacksmith builder. Every other command keeps the standard Buildx setup.
- If the Blacksmith builder cannot be set up, the job fails. P2P does not fall back to a local builder.
- The Blacksmith builder does not load images into the local Docker image store by default. Pass `--load` or `--push` to `docker buildx build`.

## 3. Choose a cache key

The cache key defaults to `<working-directory>/Dockerfile`. Set `docker-cache-key` when several P2P builds share a working directory, or when one working directory builds several apps that you want cached separately:

```yaml
with:
  working-directory: services/api
  docker-builder: blacksmith
  docker-cache-key: services/api/Dockerfile-worker
```

## 4. Check your cache flags

The Blacksmith builder caches layers itself, so `p2p.mk` leaves `p2p_image_cache` empty when it is in use. P2P exports `P2P_DOCKER_BUILDER` to Make (`blacksmith` or `buildx`); use it to drop any `--cache-from type=gha` or `--cache-to type=gha` flags your Makefile adds on its own.

---

- [p2p-workflow-fastfeedback reference](../reference/p2p-workflow-fastfeedback.md)
- [p2p-execute-command reference](../reference/p2p-execute-command.md)
