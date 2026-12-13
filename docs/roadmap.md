# Roadmap

## 1. Overview
This document defines the high-level roadmap for Finma.

## 2. Phases

| Phase | Milestone | Focus | Deliverables |
| :--- | :--- | :--- | :--- |
| **Phase 1** | Plain Text Ledger Core | Core accounting | Beancount directory structure, chart of accounts, and validation |
| **Phase 2** | Swiss Bank Importers | Ingestion pipeline | PostFinance CAMT.053 XML and CSV parsers, Findependent parser |
| **Phase 3** | Cluster Deployment | Kubernetes | Talos manifests in `infra/` ready for `bfeitknecht/infra` |
| **Phase 4** | Mobile and Automation | iPhone and pots | Scriptable widget, Shortcuts, and Pi Durable Bot integration |
| **Phase 5** | Wealth and Analytics | External tools | Wealthfolio sync, options tracking, and local AI integration |

## 3. High-Level Plan
1. **Repository Setup**:
   - Master ledger in Git using Beancount format.
   - Clean task management using `justfile` and `uv`.
2. **Cluster Hosting**:
   - Host service on your Talos cluster at `finma.internal`.
   - Restrict access to home LAN and Tailscale network.
   - Run daily encrypted backups with k8up to Garage S3.
3. **Data Management**:
   - Import PostFinance statements (CAMT.053 XML and CSV).
   - Ingest Findependent PDF confirmation notes.
   - Review pending transactions in `ledger/inbox.beancount`.
4. **Mobile Monitoring**:
   - Check financial status at a glance with the iOS Scriptable widget.
   - Log expenses quickly using Apple Shortcuts.
