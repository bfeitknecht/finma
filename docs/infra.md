# Deployment in the cluster

finma runs as one app in the `infra` repository: `kubernetes/applications/finma/`. The files in `infra/` here are the template. Copy them to the infra repository, then release infra.

## Image

- `just release --patch` tags the next version. `publish-image.yaml` (the reusable workflow in infra) builds `linux/amd64` and `linux/arm64` and pushes `ghcr.io/bfeitknecht/finma:<tag>` and `:latest`.
- The deployment uses a pinned tag. Renovate bumps it. finma holds state, so it does not use Keel.

## What the manifests do

| File                              | Content                                                                                                        |
| --------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| `deployment.yaml`                 | user 1000, read-only root, `enableServiceLinks: false`; an init container runs `finma init` on an empty volume |
| `pvc.yaml`                        | `finma-data`, `local-path` (rbpi)                                                                              |
| `httproute.yaml`                  | `finma.internal`, `internal-allowlist`; authentik on every path except `/api/`                                 |
| `authentik.yaml`                  | the forward auth middleware                                                                                    |
| `networkpolicy.yaml`              | only Traefik reaches the pod                                                                                   |
| `backup-schedule.yaml`            | k8up, daily, restic as root                                                                                    |
| `cluster/applications.patch.yaml` | the Flux Kustomization                                                                                         |

## Steps in the infra repository

1. Copy `infra/kubernetes/applications/finma/` and append `infra/kubernetes/cluster/applications.patch.yaml` to `kubernetes/cluster/applications.yaml`.
2. Seed `finma-secrets.sops.yaml` with a random `FINMA_API_TOKEN` (infra `AGENTS.md`, "Secrets").
3. Add `finma.internal` to the `internal-hosts` certificate `dnsNames`.
4. Add an authentik app `finma` (blueprint, forward auth, bound to bf). Allow the route to reach `authentik-server` like exhib.
5. Update the atlas DATA block and `docs/COMPONENTS.md`. Then release infra.

## Restore

The ledger is plain text on `finma-data`. k8up keeps daily restic snapshots in Garage.
