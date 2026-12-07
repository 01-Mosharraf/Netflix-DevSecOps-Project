# Reference Repository Analysis (Task 1)

## 1. Candidate Selection

To recreate this DevSecOps portfolio project cleanly, **`https://github.com/N4si/DevSecOps-Project.git`** was selected and inspected directly (alongside reviewing common community forks such as `chahid001/Netflix-Clone-DevOps`, `sksuraj17/devsecops-netflix`, `gauri17-pro/netflix-devsecops-deployment`, and `RPriest/Netflix-Clone-K8S-End-to-End-Project`).

### Why `N4si/DevSecOps-Project` Was Selected
1. **Complete Application Source:** Contains a well-structured React 18 + TypeScript + Vite + Material UI + Redux Toolkit (RTK Query) Netflix Clone frontend that integrates with the TMDB v3 API.
2. **Container & K8s Baseline:** Includes a multi-stage `Dockerfile` and initial Kubernetes YAML manifests (`deployment.yml`, `service.yml`, `node-service.yaml`) suitable for refactoring into production-hardened Kubernetes and Helm configurations.
3. **Matching DevSecOps Tooling Scope:** Targets the core toolchain (Docker, SonarQube, Trivy, Kubernetes/EKS, ArgoCD, Prometheus, Grafana), making it an ideal baseline to migrate from Jenkins/EC2 to GitHub Actions + AWS OIDC + ECR + Helm + GitOps.

## 2. Upstream Provenance & License Audit

Inspecting the full Git commit history of `N4si/DevSecOps-Project` revealed three distinct layers of authorship:
- **Application Source (`src/`, `public/`, `package.json`, `vite.config.ts`):** Originally authored by **Endo Aki** (`endo_aki22@outlook.com` / `endo-aki22` / `crazy-man22/netflix-clone-react-typescript`).
- **Intermediate Fork (`Kubernetes/`, `.env`):** Commits by `gsbarure` and `Aj7Ay`.
- **DevSecOps Tutorial Layer (`README.md`, `pipeline.txt`, `Kubernetes/node-service.yaml`):** Authored by **Nasiullha Chaudhari (`N4si` / CloudChamp)**.
- **License Finding:** Neither `N4si/DevSecOps-Project` nor the upstream `endo-aki22` commits included an explicit `LICENSE` file. Therefore, this repository preserves full attribution in [`ATTRIBUTION.md`](../ATTRIBUTION.md) without misrepresenting upstream licensing or claiming original frontend commits as newly authored work.

## 3. Gaps Identified in the Reference Repository (and How They Were Fixed)

| Area | Gap in `N4si/DevSecOps-Project` | Remediation Implemented Here |
| :--- | :--- | :--- |
| **CI/CD Engine** | Uses a single `pipeline.txt` Jenkins script tied to an EC2 Jenkins server and DockerHub (`nasi101/netflix:latest`). | Replaced entirely with 3 modular GitHub Actions workflows (`ci.yml`, `security-scan.yml`, `cd.yml`) using SHA-pinned actions and least-privilege `permissions`. |
| **Secret Hygiene** | Tracked a `.env` file in Git history and used placeholder `<yourtmdbapikey>` in Jenkinsfile snippets. | Excluded `.env` via `.gitignore` and `.dockerignore`; kept only `.env.example`; injected `TMDB_V3_API_KEY` solely via GitHub Actions Secrets during build. |
| **Container Runtime** | Used EOL `node:16.17.0-alpine`, ran Nginx as `root` on port `80`, lacked SPA `try_files` fallback (breaking `/browse` and `/watch` reloads), and lacked `HEALTHCHECK`. | Upgraded builder to `node:20.18.1-alpine3.20` with `--frozen-lockfile`; switched runtime to `nginxinc/nginx-unprivileged:1.27-alpine` (UID `101`, port `8080`) with custom `nginx.conf`, security headers, and `/healthz`. |
| **Testing & Quality** | No unit tests, no `typecheck` script, and no `sonar-project.properties`. | Added Node built-in test runner unit tests (`application/tests/common.test.mjs`), `typecheck` script, and `sonarqube/sonar-project.properties` with quality gate enforcement. |
| **Security Scanning** | Ad-hoc `trivy fs . > trivyfs.txt` without failing builds on critical CVEs or scanning IaC/K8s manifests. | Added `security/trivy/trivy.yaml`, documented `.trivyignore` policy, Trivy FS/IaC/Image scans with SARIF upload, and strict `CRITICAL` failure gates before ECR push. |
| **AWS Auth & Registry** | Static DockerHub credentials (`withDockerRegistry`) and mutable `:latest` tags. | Implemented passwordless **AWS IAM OIDC** federation (`id-token: write`) and immutable `sha-<7char>` tagging in **Amazon ECR**. |
| **Kubernetes & GitOps** | Root containers, `:latest` image, `NodePort 30007`, no probes, no resource limits, no Helm chart, no ArgoCD manifest, and competing `kubectl apply` in Jenkins. | Added Pod Security `restricted` Namespace, non-root + `readOnlyRootFilesystem` + dropped capabilities, probes, resource requests/limits, multi-env Helm chart (`helm/netflix/`), and ArgoCD as the sole GitOps controller (`argocd/`). |
| **Observability** | Manual systemd setup instructions in `README.md`. | Added declarative Prometheus scrape configs, `ServiceMonitor`, `PrometheusRule` alerts, Grafana provisioning, and an EKS workload dashboard (`monitoring/`). |
