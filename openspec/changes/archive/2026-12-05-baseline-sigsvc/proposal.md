# Proposal: Baseline sigsvc repo-local specs

## Why

yag.im keeps shared architecture and cross-service contracts in the OpenSpec store `yag-specs`, which this repository references. This change gives `sigsvc` its own baseline for behaviour that only `sigsvc` owns. The requirements move unchanged from the store (store change `move-repo-internal-requirements`), so each one exists in exactly one place.

## What Changes

- Add 2 requirements describing current `sigsvc`-internal behaviour, including known defects. Those defects cite `X-nn` from the store's `ISSUES.md`.
- No code changes.

## Capabilities

### New Capabilities

- `connection-handling`: Describes sigsvc's internal connection processing model: in-process state, sequential per-connection handling and concurrent disconnect handling.

### Modified Capabilities

None.

## Impact

- Specs only. Store capabilities relevant to `sigsvc` remain in `yag-specs`; use `openspec list --specs --store yag-specs` to see them.
