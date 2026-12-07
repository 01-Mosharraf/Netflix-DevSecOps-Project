# AWS OIDC, ECR, and EKS Setup Guide (Task 7)

This project authenticates GitHub Actions to AWS using **OpenID Connect (OIDC)** short-lived tokens (`sts:AssumeRoleWithWebIdentity`). Long-lived `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` secrets are **never** created or stored.

> **Cost Notice:** Provisioning an Amazon EKS cluster and worker nodes incurs AWS charges (EKS control plane + EC2 instances + NAT/ALB). Only run EKS provisioning commands when you intend to deploy and test live infrastructure, and tear down unused clusters afterward.

---

## 1. AWS IAM OIDC Identity Provider

Create an IAM OIDC provider for GitHub Actions in your AWS account (one-time per AWS account):

- **Provider URL:** `https://token.actions.githubusercontent.com`
- **Audience:** `sts.amazonaws.com`

---

## 2. Least-Privilege IAM Role & Trust Policy

Create an IAM role (e.g. `GitHubActions-Netflix-ECR-Role`) with a trust policy restricted strictly to this repository's `main` branch:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<AWS_ACCOUNT_ID>:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:01-Mosharraf/Netflix-DevSecOps-Project:ref:refs/heads/main"
        }
      }
    }
  ]
}
```

Attach a least-privilege inline policy scoped only to the `netflix-clone` ECR repository:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "GetECRAuthorizationToken",
      "Effect": "Allow",
      "Action": [
        "ecr:GetAuthorizationToken"
      ],
      "Resource": "*"
    },
    {
      "Sid": "PushToNetflixRepositoryOnly",
      "Effect": "Allow",
      "Action": [
        "ecr:BatchCheckLayerAvailability",
        "ecr:GetDownloadUrlForLayer",
        "ecr:BatchGetImage",
        "ecr:InitiateLayerUpload",
        "ecr:UploadLayerPart",
        "ecr:CompleteLayerUpload",
        "ecr:PutImage"
      ],
      "Resource": "arn:aws:ecr:<AWS_REGION>:<AWS_ACCOUNT_ID>:repository/netflix-clone"
    }
  ]
}
```

You can automate steps 1–3 using [`scripts/setup-aws-oidc.sh`](../scripts/setup-aws-oidc.sh).

---

## 3. Amazon ECR Repository

Create the private ECR repository with immutable image tags and scan-on-push enabled:

```bash
aws ecr create-repository \
  --repository-name netflix-clone \
  --region us-east-1 \
  --image-scanning-configuration scanOnPush=true \
  --image-tag-mutability IMMUTABLE \
  --encryption-configuration encryptionType=AES256
```

---

## 4. Amazon EKS Cluster Prerequisites

Before installing ArgoCD and deploying the application on EKS:

1. **Cluster & Managed Node Group:**
   ```bash
   eksctl create cluster \
     --name netflix-eks \
     --region us-east-1 \
     --version 1.31 \
     --nodegroup-name standard-workers \
     --node-type t3.medium \
     --nodes 2 \
     --nodes-min 2 \
     --nodes-max 4 \
     --managed
   ```
2. **ECR Pull Permissions on EKS Nodes:** EKS managed node groups attach `AmazonEC2ContainerRegistryReadOnly` to the node IAM role automatically, allowing pods in `netflix` to pull private ECR images without `imagePullSecrets`.
3. **Optional Ingress Controller:** Install the AWS Load Balancer Controller if enabling `ingress.enabled=true` in `helm/netflix/values.yaml`.
4. **Metrics Server:** Required if enabling HorizontalPodAutoscaler (`autoscaling.enabled=true`).

---

## 5. GitHub Repository Secrets & Variables

Configure the following under **GitHub Repository → Settings → Secrets and variables → Actions**:

### Repository Secrets
| Name | Required | Purpose |
| :--- | :--- | :--- |
| `TMDB_V3_API_KEY` | Yes | TMDB API v3 key injected at Vite build time (`Dockerfile` build arg). |
| `SONAR_TOKEN` | Yes | Authentication token for SonarQube / SonarCloud analysis and quality gate check. |
| `AWS_ROLE_ARN` | Yes | ARN of the IAM OIDC role (`arn:aws:iam::<ACCOUNT_ID>:role/GitHubActions-Netflix-ECR-Role`). |
| `GITOPS_PAT` | Optional | Fine-grained PAT (`Contents: Read & Write`) if `main` branch protection blocks `GITHUB_TOKEN` pushes from `cd.yml`. |
| `ARGOCD_SERVER` | Optional | ArgoCD server host if using active CLI sync/wait in `cd.yml`. |
| `ARGOCD_AUTH_TOKEN` | Optional | ArgoCD automation token paired with `ARGOCD_SERVER`. |

### Repository Variables
| Name | Example Value | Purpose |
| :--- | :--- | :--- |
| `SONAR_HOST_URL` | `https://sonarqube.example.com` | SonarQube server base URL. |
| `AWS_REGION` | `us-east-1` | AWS region hosting ECR and EKS. |
| `ECR_REGISTRY` | `123456789012.dkr.ecr.us-east-1.amazonaws.com` | ECR registry domain written into GitOps manifests by `cd.yml`. |
| `ECR_REPOSITORY` | `netflix-clone` | Target Amazon ECR repository name. |
| `TRIVY_SEVERITY_THRESHOLD` | `CRITICAL` | Default Trivy severity gate for `security-scan.yml` (`CRITICAL` or `CRITICAL,HIGH`). |
| `VITE_APP_API_ENDPOINT_URL` | `https://api.themoviedb.org/3` | TMDB API base URL passed to Vite build. |
