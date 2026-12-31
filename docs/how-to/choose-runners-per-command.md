# How to Choose Runners per Command

`runner-label` applies to every job in a stage workflow. Use `runner-labels` to run individual P2P commands on a different runner, for example a larger one for the build.

## 1. Set a small default and override heavy commands

`runner-labels` is a YAML mapping of command to runner label:

```yaml
fastfeedback:
  uses: coreeng/p2p/.github/workflows/p2p-workflow-fastfeedback.yaml@v1
  with:
    version: ${{ needs.version.outputs.version }}
    runner-label: small-runner
    runner-labels: |
      p2p-build: large-runner
      p2p-nft: medium-runner
```

A command without an entry uses `runner-label`, then the `P2P_RUNNER_LABEL` variable, then `ubuntu-24.04`.

## 2. Use the allowed keys

- `p2p-build`
- `p2p-showcase`
- `p2p-functional`
- `p2p-nft`
- `p2p-integration`
- `p2p-extended-test`
- `p2p-prod`

The fast-feedback, extended-test and prod workflows accept the same keys and ignore those for commands they do not run, so you can pass one mapping to all three.

Unknown keys, empty or non-string labels, and malformed YAML fail the pipeline in target resolution, before any command runs.

Jobs that are not commands, such as security scans, target resolution, promotion and notifications, always follow `runner-label`.

## 3. Keep the build on Blacksmith when using its Docker builder

With `docker-builder: blacksmith`, `p2p-build` must resolve to a Blacksmith runner, through either its `runner-labels` entry or `runner-label`. See [How to use the Blacksmith Docker builder](use-blacksmith-docker-builder.md).

---

- [p2p-workflow-fastfeedback reference](../reference/p2p-workflow-fastfeedback.md)
- [p2p-workflow-extended-test reference](../reference/p2p-workflow-extended-test.md)
- [p2p-workflow-prod reference](../reference/p2p-workflow-prod.md)
