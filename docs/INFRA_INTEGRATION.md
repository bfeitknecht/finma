# Infrastructure Integration Guide

## 1. Overview
This document describes how to deploy Finma to your Talos Linux Kubernetes cluster in `bfeitknecht/infra`.

## 2. Cluster Environment

| Parameter | Cluster Value | Description |
| :--- | :--- | :--- |
| **Node Architecture** | ARM64 (`linux/arm64`) | Raspberry Pi 5 with 16 GB RAM. Build container images for `linux/arm64`. |
| **Operating System** | Talos Linux 1.14.2 | Immutable operating system. Store all data on persistent volumes. |
| **Kubernetes Version**| 1.35.3 | Core Kubernetes control plane. |
| **GitOps Engine** | Flux v2 | GitOps tool with OCI repositories and Kustomize. |
| **Ingress Controller**| Traefik v3.7 | Gateway API implementation in the `ingress` namespace. |
| **Network Security** | Cilium and Tailscale | Access is limited to home LAN and Tailscale devices. |
| **Persistent Storage**| Local Path Provisioner | Local disk storage on NVMe and SATA drives. |
| **Backup Engine** | k8up | Restic backup operator that writes to Garage S3. |

## 3. Network and Ingress

Do not expose Finma to the public internet. Connect Finma to the internal gateway listener.

### 3.1. Gateway API HTTPRoute
Apply this HTTPRoute manifest in namespace `finma`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: finma
  namespace: finma
spec:
  parentRefs:
    - name: traefik-gateway
      namespace: ingress
      sectionName: websecure-internal
  hostnames:
    - finma.internal
  rules:
    - filters:
        - type: ExtensionRef
          extensionRef:
            group: traefik.io
            kind: Middleware
            name: internal-allowlist
      backendRefs:
        - name: finma
          port: 80
```

### 3.2. IP Allowlist Middleware
Create this Middleware manifest in namespace `finma`:

```yaml
apiVersion: traefik.io/v1alpha1
kind: Middleware
metadata:
  name: internal-allowlist
  namespace: finma
spec:
  ipAllowList:
    sourceRange:
      - 10.10.0.0/16
      - 100.64.0.0/10
```

### 3.3. DNS Resolution
- On home LAN: AdGuard Home (`10.10.20.153`) resolves `finma.internal` to `10.10.20.128`.
- On iPhone outside home: Tailscale Split DNS sends `internal.` queries to AdGuard Home (`10.10.20.153`).

## 4. Storage and Backup

### 4.1. Persistent Volume Claim
Finma stores Beancount text files and PDF statements on local storage:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: finma-data
  namespace: finma
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: local-path
  resources:
    requests:
      storage: 10Gi
```

### 4.2. Backup Schedule (k8up)
The k8up operator executes backups in the `Europe/Zurich` time zone:

```yaml
apiVersion: k8up.io/v1
kind: Schedule
metadata:
  name: finma-backup
  namespace: finma
spec:
  backup:
    schedule: "0 4 * * *"
    failedJobsHistoryLimit: 3
  prune:
    schedule: "0 6 * * *"
    failedJobsHistoryLimit: 3
    retention:
      keepLast: 7
      keepDaily: 14
      keepWeekly: 8
      keepMonthly: 12
```

## 5. GitOps Manifest Structure

This repository provides all deployment files in directory `infra/`.

Copy `infra/kubernetes/applications/finma/` to `kubernetes/applications/finma/` in `bfeitknecht/infra`:

```
infra/kubernetes/applications/finma/
├── kustomization.yaml
├── namespace.yaml
├── pvc.yaml
├── deployment.yaml
├── service.yaml
├── httproute.yaml
├── middleware.yaml
└── backup-schedule.yaml
```

Append `infra/kubernetes/cluster/applications.patch.yaml` to `kubernetes/cluster/applications.yaml`:

```yaml
---
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: finma
  namespace: flux-system
spec:
  dependsOn:
    - name: storage
    - name: traefik
  interval: 10m0s
  path: ./kubernetes/applications/finma
  prune: true
  wait: true
  sourceRef:
    kind: OCIRepository
    name: flux-system
  decryption:
    provider: sops
    secretRef:
      name: sops-age
```
  interval: 10m0s
  dependsOn:
    - name: traefik
    - name: storage
  path: ./kubernetes/applications/finma
  prune: true
  sourceRef:
    kind: OCIRepository
    name: infra
  timeout: 2m0s
```
