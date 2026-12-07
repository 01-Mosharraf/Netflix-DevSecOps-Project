# DevSecOps Interview Questions & Answers

Tailored to the **Netflix Clone – End-to-End DevSecOps CI/CD Pipeline Using GitHub Actions on AWS EKS** architecture.

---

### 1. Why did you replace Jenkins with GitHub Actions and AWS OIDC?
- **Eliminates CI Server Maintenance:** Jenkins required provisioning and patching a dedicated EC2 instance (`t2.large`), managing JDK/Node/Docker plugins manually, and securing Jenkins credentials. GitHub Actions provides ephemeral, isolated runners managed by GitHub.
- **Passwordless AWS Authentication:** Instead of storing static `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` secrets that can leak or go stale, GitHub Actions issues an OIDC JWT per job (`id-token: write`), which AWS STS exchanges for short-lived IAM role credentials scoped strictly to `repo:01-Mosharraf/Netflix-DevSecOps-Project:ref:refs/heads/main`.

### 2. Why did you pin GitHub Actions to 40-character commit SHAs instead of tags like `@v4`?
Mutable tags (e.g., `@v4`) can be moved if a third-party action repository or maintainer account is compromised (a real-world supply-chain attack vector). Pinning to the exact immutable 40-character Git commit SHA guarantees the workflow executes the exact audited code every run.

### 3. How does your Docker container achieve non-root and read-only root filesystem hardening?
- **Multi-stage Build:** Compiles the React/Vite bundle in `node:20.18.1-alpine3.20` and copies only `/app/dist` into `nginxinc/nginx-unprivileged:1.27-alpine`, removing Node.js, Yarn, and source code from the runtime image.
- **Unprivileged Execution:** Runs as UID `101` (`nginx`) on unprivileged port `8080`.
- **Kubernetes Security Context:** Enforces `runAsNonRoot: true`, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, `capabilities.drop: ["ALL"]`, and `seccompProfile: RuntimeDefault`. Because Nginx needs writable scratch locations for cache/PID/temp files, `emptyDir` volumes are mounted at `/var/cache/nginx`, `/var/run`, and `/tmp`.

### 4. Why did you add a custom `nginx.conf` for a React SPA?
The application uses `react-router-dom`'s `createBrowserRouter` (`/browse`, `/genre/:genreId`, `/watch`). Default Nginx returns `404 Not Found` on direct refreshes of client-side routes. Adding `try_files $uri $uri/ /index.html;` fixes deep linking, while `/healthz` gives Kubernetes reliable readiness/liveness probes without parsing HTML, and `server_tokens off` + security headers harden HTTP responses.

### 5. Why do you tag ECR images with `sha-<commit>` instead of `:latest`?
`:latest` is mutable and ambiguous: Kubernetes with `imagePullPolicy: IfNotPresent` may keep running stale cached layers, and rollbacks become impossible because you cannot tell which commit `:latest` pointed to yesterday. Immutable `sha-<7char>` tags ensure cryptographic traceability from a running EKS pod back to the exact Git commit, SonarQube scan, and Trivy report.

### 6. Why did you choose ArgoCD as the sole deployment controller instead of running `kubectl apply` in GitHub Actions?
Running `kubectl apply` inside CI creates two problems: (1) GitHub Actions would need cluster-admin network/IAM access into EKS, expanding the blast radius; and (2) mixing push-based `kubectl apply` with ArgoCD creates competing controllers and configuration drift. With GitOps, `cd.yml` only commits the verified image tag to `helm/netflix/values.yaml` (`[skip ci]`), while ArgoCD (`selfHeal: true`, `prune: true`) reconciles EKS from inside the cluster.

### 7. How do you roll back a bad release in this GitOps pipeline?
Run `git revert <gitops-commit-sha> && git push origin main`. Because `selfHeal: true` is enabled on ArgoCD, reverting in Git is preferred over an ad-hoc `kubectl rollout undo` or `argocd app rollback`, which would otherwise be overwritten by ArgoCD's self-healing loop unless auto-sync is disabled first.

### 8. What happens if Trivy detects a Critical CVE in `security-scan.yml`?
The Trivy image gate runs **before** the AWS OIDC and ECR push steps with `exit-code: "1"` on `CRITICAL` vulnerabilities. The workflow fails immediately, uploads the SARIF/table reports as artifacts for triage, and never pushes the vulnerable image to Amazon ECR or triggers `cd.yml`.

### 9. Why did you keep `security/trivy/.trivyignore` empty by default?
Blindly ignoring CVEs hides real risk. Our policy requires documenting the CVE ID, affected package, technical justification (e.g., unreachable build-time code path), owner, and an expiration date for every temporary suppression.

### 10. What metrics can Prometheus actually collect from this static frontend on EKS?
Because Nginx serves static assets rather than an instrumented backend API, Prometheus collects container CPU/memory/network metrics from **cAdvisor/Kubelet**, deployment/pod/restart states from **kube-state-metrics**, and host telemetry from **node-exporter**. If HTTP status code and request latency metrics are needed, an `nginx-prometheus-exporter` sidecar reading `stub_status` can be attached to match `monitoring/prometheus/servicemonitor.yaml`.
