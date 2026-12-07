# Attribution & Provenance

This project recreates and modernizes an end-to-end DevSecOps CI/CD architecture around a public React/TypeScript Netflix Clone application. In accordance with open-source integrity and attribution principles, original authorship is explicitly preserved below.

## Upstream Sources

1. **Netflix Clone React + TypeScript + MUI Application (`application/`)**
   - **Original Author:** Endo Aki (`endo_aki22@outlook.com` / `endo-aki22` / `crazy-man22`)
   - **Upstream Repository:** `netflix-clone-react-typescript`
   - **License Status:** The upstream repository did not include an explicit `LICENSE` file. All original React components, Redux Toolkit slices, theme definitions, routes, and static assets under `application/` remain attributed to their original author.

2. **Reference DevSecOps Repository**
   - **Reference Author:** Nasiullha Chaudhari (`N4si` / CloudChamp)
   - **Reference Repository:** `https://github.com/N4si/DevSecOps-Project`
   - **Previous Fork Contributors Observed in Git History:** `gajanan_barure` (`gsbarure`), `Aj7Ay` (`Aj7Ay/Netflix-clone`)
   - **License Status:** No explicit `LICENSE` file was present in `N4si/DevSecOps-Project`.

## Contributions & Modernization in This Repository (`01-Mosharraf`)

All DevSecOps automation, infrastructure-as-code, security hardening, and documentation outside the original React frontend source were newly designed and implemented for this repository:

- **CI/CD Migration (Jenkins → GitHub Actions):** Replaced the reference Jenkins `pipeline.txt` with three modular, least-privilege GitHub Actions workflows (`ci.yml`, `security-scan.yml`, `cd.yml`) using SHA-pinned actions.
- **Container Hardening:** Upgraded from Node 16 / root Nginx to a multi-stage Node 20 Alpine builder and `nginxinc/nginx-unprivileged` non-root runtime with SPA routing (`nginx.conf`), security headers, `/healthz` endpoint, and `.dockerignore`.
- **Static Analysis & Vulnerability Scanning:** Added declarative `sonarqube/sonar-project.properties` with quality gate enforcement and `security/trivy/trivy.yaml` / `.trivyignore` with SARIF artifact publishing.
- **AWS OIDC & ECR Integration:** Replaced static DockerHub/IAM credentials with short-lived GitHub Actions OIDC IAM role federation and immutable commit-SHA tagging in Amazon ECR.
- **Kubernetes & Helm:** Replaced unhardened `:latest` NodePort manifests with security-hardened Kubernetes manifests (`non-root`, `readOnlyRootFilesystem`, dropped capabilities, resource limits, probes) and a multi-environment Helm chart (`helm/netflix/`).
- **GitOps Continuous Deployment:** Added ArgoCD `AppProject` and `Application` manifests (`argocd/`) as the single deployment controller for AWS EKS.
- **Observability:** Added declarative Prometheus scrape configs, `ServiceMonitor`, alerting rules, and Grafana provisioning + dashboard JSON (`monitoring/`).
- **Testing & Documentation:** Added unit tests (`application/tests/common.test.mjs`), local validation tooling (`scripts/validate.py`), architecture documentation, and interview guides (`docs/`).
