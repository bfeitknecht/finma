# Infrastructure Guide

## 1. Overview
This document describes how to deploy Finma to your Talos Linux Kubernetes cluster in `bfeitknecht/infra`.

## 2. Cluster Environment

| Parameter | Cluster Value | Notes |
| :--- | :--- | :--- |
| **Node Architecture** | ARM64 (`linux/arm64`) | Raspberry Pi 5. Images must support ARM64. |
| **Operating System** | Talos Linux | Immutable operating system. Persistence uses PVCs. |
| **GitOps Engine** | Flux v2 | Manages cluster state through OCI artifacts. |
| **Ingress Controller**| Traefik | Uses Gateway API in namespace `ingress`. |
| **Network Security** | Cilium and Tailscale | Access is limited to LAN and Tailscale devices. |
| **Storage Provisioner**| Local Path | Local disk storage on NVMe and SATA drives. |
| **Backup Operator** | k8up | Restic backups to Garage S3. |

## 3. Network and Ingress

Finma connects to your internal gateway listener (`websecure-internal` on `10.10.20.128`).

### 3.1. HTTPRoute Manifest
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

## 4. GitOps Deployment Files

This repository provides all deployment files in `infra/`.

Copy `infra/kubernetes/applications/finma/` to `kubernetes/applications/finma/` in `bfeitknecht/infra`:
```
infra/kubernetes/applications/finma/
├── backup-schedule.yaml
├── deployment.yaml
├── finma-secrets.example.yaml
├── httproute.yaml
├── kustomization.yaml
├── middleware.yaml
├── namespace.yaml
├── pvc.yaml
└── service.yaml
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
