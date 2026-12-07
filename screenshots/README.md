# Screenshots & Verification Evidence

> **Integrity Policy:** No deployment screenshots, pipeline logs, or monitoring graphs are fabricated or pre-populated in this repository.

After configuring your GitHub secrets, SonarQube server, AWS OIDC/ECR, and AWS EKS cluster with ArgoCD and Prometheus/Grafana, capture and store your real execution screenshots here:

1. `ci-pipeline-success.png` — GitHub Actions `Continuous Integration` workflow run summary
2. `sonarqube-quality-gate.png` — SonarQube Quality Gate `Passed` dashboard for `netflix-devsecops-project`
3. `trivy-security-report.png` — Trivy vulnerability scan results / GitHub Security SARIF tab
4. `ecr-repository.png` — Amazon ECR repository showing immutable `sha-<commit>` images
5. `argocd-sync-healthy.png` — ArgoCD UI showing `netflix-devsecops` Synced & Healthy on AWS EKS
6. `grafana-eks-dashboard.png` — Grafana `Netflix Clone - AWS EKS Workload Overview` dashboard
7. `netflix-app-live.png` — Live Netflix Clone UI running from EKS

> Note: Original UI preview screenshots belonging to the upstream React Netflix Clone application remain in [`../application/public/assets/`](../application/public/assets/).
