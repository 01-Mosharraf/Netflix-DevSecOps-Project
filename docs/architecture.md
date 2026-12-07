# Architecture & CI/CD Data Flow

## End-to-End DevSecOps Flow

```mermaid
flowchart LR
    Dev["Developer Push / PR"] --> CI["GitHub Actions: ci.yml"]
    subgraph CI_Stage["1. Continuous Integration & Static Gates"]
        CI --> Build["Node 20: Yarn Install, Typecheck, Unit Tests, Vite Build"]
        Build --> Sonar["SonarQube Scan & Quality Gate"]
        Build --> TrivyFS["Trivy FS & IaC Config Scan"]
        Sonar --> ImgBuild["Docker Multi-Stage Build"]
        TrivyFS --> ImgBuild
        ImgBuild --> TrivyImgCI["Trivy Image Scan (CRITICAL Gate)"]
    end

    TrivyImgCI -->|"main branch success"| SecCD["GitHub Actions: security-scan.yml"]
    subgraph ECR_Stage["2. Security Gate & ECR Publish"]
        SecCD --> BuildCand["Build Candidate Image"]
        BuildCand --> TrivyGate["Trivy Image Gate (Configurable Threshold)"]
        TrivyGate -->|"Pass"| OIDC["AWS IAM OIDC Federation (No Static Keys)"]
        OIDC --> ECR[("Amazon ECR\nsha-<commit>")]
    end

    ECR -->|"workflow_run success"| CD["GitHub Actions: cd.yml"]
    subgraph GitOps_Stage["3. GitOps Continuous Deployment"]
        CD --> UpdateHelm["Update helm/netflix/values.yaml & kubernetes/deployment.yaml"]
        UpdateHelm --> GitPush["Commit & Push [skip ci] to main"]
        GitPush --> ArgoCD["ArgoCD Controller (EKS)"]
        ArgoCD -->|"Syncs Helm Chart"| EKS["Amazon EKS Cluster\nNamespace: netflix"]
    end

    subgraph Obs_Stage["4. Observability (EKS)"]
        EKS --> Prom["Prometheus + kube-state-metrics + cAdvisor"]
        Prom --> Alert["PrometheusRule Alerts"]
        Prom --> Graf["Grafana Dashboards"]
    end
```

## Separation of Concerns: Why There Is Only One Deployment Controller

- **GitHub Actions (`ci.yml` + `security-scan.yml` + `cd.yml`)** is responsible solely for building, testing, scanning, publishing immutable container images to Amazon ECR, and updating the declarative GitOps configuration (`helm/netflix/values.yaml`) in Git.
- **ArgoCD (`argocd/application.yaml`)** is the **sole Kubernetes deployment controller**. It watches `helm/netflix` on `main`, reconciles differences between Git and EKS (`selfHeal: true`, `prune: true`), and prevents configuration drift.
- `cd.yml` **never** runs `kubectl apply` or `helm upgrade` directly against EKS, eliminating competing deployment controllers.
