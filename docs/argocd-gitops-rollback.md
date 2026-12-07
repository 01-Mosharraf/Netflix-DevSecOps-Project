# ArgoCD GitOps Setup & Rollback Guide (Task 9)

## 1. Installing ArgoCD on Amazon EKS

Install ArgoCD inside a dedicated `argocd` namespace without exposing the ArgoCD UI publicly on the internet:

```bash
kubectl create namespace argocd
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/v2.13.2/manifests/install.yaml
kubectl rollout status deployment/argocd-server -n argocd
```

Access the ArgoCD UI securely via `kubectl port-forward` (no public LoadBalancer):

```bash
kubectl port-forward svc/argocd-server -n argocd 8443:443
```

Retrieve the initial admin password and change it immediately:

```bash
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d
```

---

## 2. Applying the GitOps Project & Application

Apply the least-privilege `AppProject` and `Application` manifests:

```bash
kubectl apply -f argocd/project.yaml
kubectl apply -f argocd/application.yaml
```

### Sync Policy Configuration
- **Automated Sync (`prune: true`, `selfHeal: true`):** Any manual drift inside the `netflix` namespace is reverted automatically to match Git, and removed Helm resources are pruned safely (`PruneLast=true`).
- **Single Controller Rule:** GitHub Actions (`cd.yml`) only commits the new ECR image tag to `helm/netflix/values.yaml`. ArgoCD detects the Git commit and deploys to EKS.

---

## 3. Rollback Procedures

Because every deployment corresponds to an immutable Git commit and an immutable ECR image tag (`sha-<7char>`), rollback is fast and auditable:

### Option A: GitOps Revert (Recommended)
Reverting the GitOps commit preserves full audit history and works even when ArgoCD has `selfHeal: true`:
```bash
git log --oneline -n 5
git revert <gitops-commit-sha>
git push origin main
```
ArgoCD automatically reconciles EKS back to the previous image tag within its polling window (or immediately via webhook).

### Option B: ArgoCD CLI Rollback
> Note: If `automated.selfHeal` is enabled, temporarily disable auto-sync before rolling back via CLI, or revert Git immediately afterward so ArgoCD does not re-sync forward.
```bash
argocd app history netflix-devsecops
argocd app set netflix-devsecops --sync-policy none
argocd app rollback netflix-devsecops <REVISION_ID>
```

### Option C: Re-run `cd.yml` with a Known Good Tag
In GitHub Actions → **Continuous Deployment (GitOps)** → **Run workflow**, enter the previous known good `sha-<7char>` image tag. `cd.yml` updates `helm/netflix/values.yaml` and triggers ArgoCD to deploy that exact image.
