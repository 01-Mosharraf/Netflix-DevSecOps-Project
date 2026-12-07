# Netflix Clone – End-to-End DevSecOps CI/CD Pipeline Using GitHub Actions on AWS EKS

A production-conscious, GitOps-driven DevSecOps reference project deploying a React/TypeScript Netflix Clone to **Amazon EKS** using **GitHub Actions**, **SonarQube**, **Trivy**, **Docker**, **Amazon ECR (OIDC)**, **Helm**, **ArgoCD**, **Prometheus**, and **Grafana**.

> **Important Provenance & Integrity Notice:** The frontend React application under [`application/`](application/) is adapted from the open-source Netflix Clone project (see [`ATTRIBUTION.md`](ATTRIBUTION.md) and [`docs/reference-analysis.md`](docs/reference-analysis.md)). All CI/CD workflows, container hardening, Kubernetes/Helm/ArgoCD manifests, monitoring configurations, and documentation were re-architected for GitHub Actions + AWS EKS without Jenkins.

---

## Architecture Diagram

```mermaid
flowchart TB
    Dev["Developer Push / PR"] --> CI["GitHub Actions: ci.yml"]

    subgraph CI_Pipeline["Stage 1: Continuous Integration (ci.yml)"]
        CI --> Build["Node 20: Yarn Install, Typecheck, Unit Tests, Vite Build"]
        Build --> Sonar["SonarQube Scan & Quality Gate"]
        Build --> TrivyFS["Trivy FS & IaC Misconfig Scan"]
        Sonar --> DockerCI["Docker Multi-Stage Build"]
        TrivyFS --> DockerCI
        DockerCI --> TrivyImg["Trivy Image Scan (CRITICAL Gate)"]
    end

    TrivyImg -->|"main branch pass"| SecScan["GitHub Actions: security-scan.yml"]

    subgraph Security_Publish["Stage 2: Security Gate & ECR Publish (security-scan.yml)"]
        SecScan --> CandBuild["Build Candidate Image"]
        CandBuild --> TrivyGate["Trivy Image Gate (Configurable Severity)"]
        TrivyGate -->|"Pass"| OIDC["AWS IAM OIDC Auth (No Static Keys)"]
        OIDC --> ECR[("Amazon ECR\nsha-<7char>")]
    end

    ECR -->|"pass"| CD["GitHub Actions: cd.yml"]

    subgraph GitOps_CD["Stage 3: GitOps Continuous Deployment (cd.yml + ArgoCD)"]
        CD --> PatchGit["Update helm/netflix/values.yaml & kubernetes/deployment.yaml"]
        PatchGit --> PushMain["Commit & Push [skip ci] to main"]
        PushMain --> Argo["ArgoCD Controller (EKS)"]
        Argo -->|"Automated Sync + Self-Heal"| EKS["Amazon EKS Cluster\nNamespace: netflix"]
    end

    subgraph Observability["Stage 4: Observability (EKS)"]
        EKS --> Prom["Prometheus (cAdvisor + kube-state-metrics)"]
        Prom --> Alerts["PrometheusRule Alerts"]
        Prom --> Graf["Grafana EKS Workload Dashboard"]
    end
```

---

## Technology Stack

| Category | Technology | Role in This Project |
| :--- | :--- | :--- |
| **Application** | React 18, TypeScript, Vite, MUI, Redux Toolkit | Netflix Clone UI consuming TMDB v3 API |
| **SCM & CI/CD** | GitHub & GitHub Actions | Primary CI/CD engine (replaces Jenkins completely) |
| **Code Quality** | SonarQube | Static code analysis, PR decoration, Quality Gate enforcement |
| **Security Scanning** | Trivy | Filesystem, dependency, secret, Dockerfile/K8s/Helm IaC, and image CVE scanning |
| **Containerization** | Docker + `nginxinc/nginx-unprivileged` | Multi-stage Node 20 build → hardened non-root Nginx runtime (port 8080) |
| **Cloud Auth & Registry** | AWS IAM OIDC + Amazon ECR | Passwordless federated auth and immutable `sha-<commit>` image storage |
| **Orchestration & Packaging** | Amazon EKS + Kubernetes + Helm v3 | Restricted pod security, probes, resource limits, multi-env Helm values |
| **GitOps CD** | ArgoCD | Single Kubernetes deployment controller with automated sync, prune, self-heal |
| **Monitoring & Alerting** | Prometheus + Grafana | Cluster/pod metrics scraping, `PrometheusRule` alerts, provisioned dashboard |

---

## How CI, Security Scanning, ECR Publishing, and GitOps CD Work Together

1. **Continuous Integration ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)):**
   Runs on pushes and pull requests to `main`. Installs dependencies (`yarn install --frozen-lockfile`), executes TypeScript typechecking (`yarn typecheck`), runs unit tests (`yarn test`), builds the Vite bundle, runs **SonarQube** static analysis + Quality Gate wait, scans application files and IaC manifests (`Dockerfile`, `kubernetes/`, `helm/`, `argocd/`) with **Trivy**, builds the Docker image, and scans the resulting image before publishing SARIF/table reports.
2. **Docker Image Security & ECR Publishing ([`.github/workflows/security-scan.yml`](.github/workflows/security-scan.yml)):**
   Triggered automatically after `Continuous Integration` succeeds on `main` (or manually via `workflow_dispatch` with a selectable severity threshold). Rebuilds the exact verified commit (`workflow_run.head_sha`), enforces the Trivy vulnerability gate **before** touching AWS, assumes an AWS IAM role via **GitHub OIDC** (`id-token: write`), logs into Amazon ECR, and pushes immutable `sha-<7char>` and full-SHA tags.
3. **GitOps Continuous Deployment ([`.github/workflows/cd.yml`](.github/workflows/cd.yml)):**
   Triggered automatically after `Docker Security Scan and ECR Publish` succeeds. Updates the image tag in [`helm/netflix/values.yaml`](helm/netflix/values.yaml) (and keeps [`kubernetes/deployment.yaml`](kubernetes/deployment.yaml) aligned), commits with `[skip ci]`, and lets **ArgoCD** ([`argocd/application.yaml`](argocd/application.yaml)) reconcile the `helm/netflix` chart onto Amazon EKS. Optionally triggers and waits for ArgoCD CLI health verification when `ARGOCD_SERVER` and `ARGOCD_AUTH_TOKEN` secrets are provided.

> **Single Controller Principle:** GitHub Actions never runs `kubectl apply` or `helm upgrade` directly against EKS; **ArgoCD** is the sole Kubernetes deployment controller.

---

## Repository Structure

```text
Netflix-DevSecOps-Project/
├── application/                        # React + TypeScript + Vite + MUI Netflix Clone
│   ├── public/                         # Static icons & reference UI preview assets
│   ├── src/                            # Application components, routes, Redux slices, utils
│   ├── tests/
│   │   └── common.test.mjs             # Node built-in test runner unit tests
│   ├── .env.example                    # Template for TMDB API configuration
│   ├── index.html
│   ├── nginx.conf                      # Non-root SPA routing, security headers, /healthz
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   └── yarn.lock
├── .github/
│   └── workflows/
│       ├── ci.yml                      # Workflow 1: Build, test, SonarQube, Trivy FS/IaC/Image
│       ├── security-scan.yml           # Workflow 2: Trivy gate + AWS OIDC + ECR push
│       └── cd.yml                      # Workflow 3: GitOps manifest tag update & ArgoCD sync
├── Dockerfile                          # Multi-stage Node 20 -> unprivileged Nginx (UID 101)
├── .dockerignore                       # Excludes non-app dirs, secrets, node_modules
├── docker-compose.yml                  # Local app preview + optional monitoring profile
├── sonarqube/
│   └── sonar-project.properties        # SonarQube scanner & quality gate configuration
├── security/
│   └── trivy/
│       ├── trivy.yaml                  # Trivy scanners, severity, skip-dirs config
│       └── .trivyignore                # Documented CVE exception policy (empty by default)
├── kubernetes/                         # Hardened standalone Kubernetes manifests
│   ├── namespace.yaml                  # Pod Security Standards: restricted
│   ├── configmap.yaml
│   ├── deployment.yaml                 # Non-root, readOnlyRootFilesystem, probes, limits
│   └── service.yaml                    # ClusterIP service (port 80 -> 8080)
├── helm/
│   └── netflix/                        # Multi-environment Helm chart (ArgoCD source)
│       ├── Chart.yaml
│       ├── values.yaml                 # Default/prod values
│       ├── values-dev.yaml
│       ├── values-staging.yaml
│       ├── values-prod.yaml
│       └── templates/
│           ├── _helpers.tpl
│           ├── configmap.yaml
│           ├── deployment.yaml
│           ├── hpa.yaml
│           ├── ingress.yaml
│           ├── namespace.yaml
│           ├── service.yaml
│           └── serviceaccount.yaml
├── argocd/
│   ├── project.yaml                    # Least-privilege ArgoCD AppProject
│   ├── application.yaml                # Primary EKS ArgoCD Application (helm/netflix)
│   └── application-staging.yaml        # Staging environment ArgoCD Application
├── monitoring/
│   ├── prometheus/
│   │   ├── prometheus-config.yaml      # Kubernetes & pod scrape configuration
│   │   ├── servicemonitor.yaml         # Optional Prometheus Operator ServiceMonitor
│   │   └── alert-rules.yaml            # CrashLoop, replica mismatch, CPU/memory alerts
│   └── grafana/
│       ├── provisioning/               # Auto-provisioned Prometheus datasource & dashboards
│       └── dashboards/
│           └── netflix-eks-overview.json
├── scripts/
│   ├── setup-aws-oidc.sh               # AWS IAM OIDC + least-privilege ECR setup script
│   └── validate.py                     # Local YAML/JSON/K8s/Helm/Workflow/Secret validator
├── docs/
│   ├── architecture.md
│   ├── reference-analysis.md           # Task 1 analysis of N4si/DevSecOps-Project
│   ├── aws-oidc-eks-setup.md           # AWS OIDC, IAM policies, ECR & EKS prerequisites
│   ├── argocd-gitops-rollback.md       # ArgoCD install, sync & rollback procedures
│   ├── monitoring-guide.md             # Prometheus/Grafana setup & metric availability
│   └── interview-qa.md                 # DevSecOps technical interview Q&A
├── screenshots/
│   └── README.md                       # Instructions for capturing live verification screenshots
├── ATTRIBUTION.md                      # Upstream author credits & licensing notes
├── .gitignore
└── README.md
```

---

## Prerequisites

- **TMDB API v3 Key:** Free API key from [The Movie Database (TMDB)](https://www.themoviedb.org/settings/api)
- **GitHub Account & Repository:** Actions enabled with OIDC support
- **SonarQube Server or SonarCloud:** Accessible from GitHub-hosted runners (`SONAR_HOST_URL` + `SONAR_TOKEN`)
- **AWS Account:** Permissions to create IAM OIDC provider, IAM role, Amazon ECR repository, and Amazon EKS cluster
- **Local CLI Tools (for local runs/deployment):** Git, Node.js 20 LTS, Yarn, Docker, AWS CLI v2, `kubectl`, `helm`, `argocd` CLI, Python 3 + PyYAML

---

## Step-by-Step Setup & Deployment

### 1. GitHub Actions Setup (Secrets & Variables)

Configure these under **Settings → Secrets and variables → Actions** (full details in [`docs/aws-oidc-eks-setup.md`](docs/aws-oidc-eks-setup.md)):

- **Secrets:** `TMDB_V3_API_KEY`, `SONAR_TOKEN`, `AWS_ROLE_ARN` (and optionally `GITOPS_PAT`, `ARGOCD_SERVER`, `ARGOCD_AUTH_TOKEN`)
- **Variables:** `SONAR_HOST_URL`, `AWS_REGION`, `ECR_REGISTRY`, `ECR_REPOSITORY`, `TRIVY_SEVERITY_THRESHOLD`, `VITE_APP_API_ENDPOINT_URL`

### 2. SonarQube Setup

1. Create a project in SonarQube/SonarCloud with key `netflix-devsecops-project` matching [`sonarqube/sonar-project.properties`](sonarqube/sonar-project.properties).
2. Generate a project analysis token and store it in GitHub Secret `SONAR_TOKEN`.
3. Set `SONAR_HOST_URL` as a GitHub Repository Variable.
4. `ci.yml` uses `fetch-depth: 0` and enforces `SonarSource/sonarqube-quality-gate-action` on both pushes and pull requests.

### 3. Trivy Scanning

- Configuration lives in [`security/trivy/trivy.yaml`](security/trivy/trivy.yaml) and [`security/trivy/.trivyignore`](security/trivy/.trivyignore).
- `ci.yml` runs Trivy `fs` (dependencies & secrets), `config` (Dockerfile, Kubernetes, Helm, ArgoCD misconfigurations), and `image` scans.
- `security-scan.yml` re-verifies the candidate image against `TRIVY_SEVERITY_THRESHOLD` (default `CRITICAL`) before ECR login and push.

### 4. Local Docker Build & Run

```bash
# Build locally (never commit .env)
docker build \
  --build-arg TMDB_V3_API_KEY="your_tmdb_v3_api_key" \
  -t netflix-clone:local .

# Run hardened non-root container on port 8080
docker run --rm -d -p 8080:8080 --name netflix-local netflix-clone:local
curl http://localhost:8080/healthz
```

Or using Docker Compose:
```bash
TMDB_V3_API_KEY="your_tmdb_v3_api_key" docker compose up --build -d
```

### 5. AWS OIDC & Amazon ECR Configuration

Run the reference script (or apply the IAM policies manually from [`docs/aws-oidc-eks-setup.md`](docs/aws-oidc-eks-setup.md)):
```bash
chmod +x scripts/setup-aws-oidc.sh
./scripts/setup-aws-oidc.sh
```

### 6. Amazon EKS & Helm Deployment

Provision an EKS cluster (see [`docs/aws-oidc-eks-setup.md`](docs/aws-oidc-eks-setup.md)), then validate Helm rendering locally:
```bash
helm lint helm/netflix
helm template netflix-app helm/netflix -f helm/netflix/values-prod.yaml
```

For standalone Helm installation without ArgoCD:
```bash
helm upgrade --install netflix-app helm/netflix \
  --namespace netflix \
  --create-namespace \
  -f helm/netflix/values-prod.yaml
```

### 7. ArgoCD GitOps Configuration

Install ArgoCD on EKS and apply the manifests (full instructions and rollback guide in [`docs/argocd-gitops-rollback.md`](docs/argocd-gitops-rollback.md)):
```bash
kubectl apply -f argocd/project.yaml
kubectl apply -f argocd/application.yaml
```

### 8. Prometheus & Grafana Setup

Install `kube-prometheus-stack` on EKS and apply alert rules (details in [`docs/monitoring-guide.md`](docs/monitoring-guide.md)):
```bash
kubectl apply -f monitoring/prometheus/alert-rules.yaml
```
Import [`monitoring/grafana/dashboards/netflix-eks-overview.json`](monitoring/grafana/dashboards/netflix-eks-overview.json) into Grafana, or preview locally with:
```bash
docker compose --profile monitoring up -d
```

---

## Troubleshooting

| Symptom | Likely Cause | Resolution |
| :--- | :--- | :--- |
| **Blank page or missing movies in UI** | `TMDB_V3_API_KEY` secret missing during `docker build` | Verify `TMDB_V3_API_KEY` GitHub Secret is set; Vite injects `VITE_APP_*` env vars at build time. |
| **404 on `/browse` refresh** | Missing SPA Nginx fallback | Ensure [`application/nginx.conf`](application/nginx.conf) with `try_files $uri $uri/ /index.html;` is copied into the image. |
| **Nginx fails with `Read-only file system`** | `readOnlyRootFilesystem: true` without writable scratch dirs | Verify `emptyDir` mounts exist for `/var/cache/nginx`, `/var/run`, and `/tmp` in Deployment manifests. |
| **OIDC `Not authorized to perform sts:AssumeRoleWithWebIdentity`** | Branch/repo condition mismatch in IAM trust policy | Confirm `sub` condition matches `repo:01-Mosharraf/Netflix-DevSecOps-Project:ref:refs/heads/main`. |
| **`cd.yml` fails to push to `main`** | Branch protection rules block `GITHUB_TOKEN` | Configure a fine-grained PAT in `GITOPS_PAT` secret or allow GitHub Actions bypass rules. |

---

## Screenshots

No screenshots have been fabricated. After running the live CI/CD pipeline and EKS deployment in your environment, save real captures under [`screenshots/`](screenshots/README.md).

---

## Acknowledgements & Author Contributions

- **Upstream Application Author:** Endo Aki (`endo-aki22` / `crazy-man22`) — original React, TypeScript, MUI, RTK Query Netflix Clone UI (`application/`).
- **Reference DevSecOps Repository:** Nasiullha Chaudhari ([`N4si/DevSecOps-Project`](https://github.com/N4si/DevSecOps-Project)) — original Jenkins/EC2/Docker/K8s project reference.
- **Re-Architecture & DevSecOps Contributions (`01-Mosharraf`):**
  - Full migration from Jenkins (`pipeline.txt`) to SHA-pinned, least-privilege GitHub Actions workflows (`ci.yml`, `security-scan.yml`, `cd.yml`).
  - Container upgrade to Node 20 + `nginxinc/nginx-unprivileged` non-root runtime with custom SPA `nginx.conf`, `/healthz`, and `.dockerignore`.
  - Declarative SonarQube (`sonar-project.properties`) and Trivy (`trivy.yaml`, `.trivyignore`) gates with SARIF artifact publishing.
  - Passwordless AWS IAM OIDC federation and immutable commit-SHA Amazon ECR tagging.
  - Hardened Kubernetes manifests, multi-environment Helm chart, ArgoCD GitOps `AppProject`/`Application`, Prometheus/Grafana configurations, unit tests, validation suite, and documentation.
