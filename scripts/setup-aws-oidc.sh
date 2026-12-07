#!/usr/bin/env bash
# Reference setup script for AWS IAM OIDC Federation and Amazon ECR.
# Review all variables before executing. Does NOT provision paid EKS clusters automatically.

set -euo pipefail

AWS_REGION="${AWS_REGION:-us-east-1}"
GITHUB_ORG="${GITHUB_ORG:-01-Mosharraf}"
GITHUB_REPO="${GITHUB_REPO:-Netflix-DevSecOps-Project}"
ECR_REPOSITORY="${ECR_REPOSITORY:-netflix-clone}"
IAM_ROLE_NAME="${IAM_ROLE_NAME:-GitHubActions-Netflix-ECR-Role}"
IAM_POLICY_NAME="${IAM_POLICY_NAME:-GitHubActions-Netflix-ECR-PushPolicy}"

AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
OIDC_PROVIDER_ARN="arn:aws:iam::${AWS_ACCOUNT_ID}:oidc-provider/token.actions.githubusercontent.com"

echo "Using AWS Account: ${AWS_ACCOUNT_ID} in region ${AWS_REGION}"

# 1. Create GitHub Actions OIDC Provider if it does not already exist
if ! aws iam get-open-id-connect-provider --open-id-connect-provider-arn "${OIDC_PROVIDER_ARN}" >/dev/null 2>&1; then
  aws iam create-open-id-connect-provider \
    --url "https://token.actions.githubusercontent.com" \
    --client-id-list "sts.amazonaws.com" \
    --thumbprint-list "6938fd4d98bab03faadb97b34396831e3780aea1" "1c58a3a8518e8759bf075b76b750d4f2df264fcd"
  echo "Created IAM OIDC provider."
else
  echo "IAM OIDC provider already exists."
fi

# 2. Create Amazon ECR repository with scan-on-push and immutable tags
if ! aws ecr describe-repositories --repository-names "${ECR_REPOSITORY}" --region "${AWS_REGION}" >/dev/null 2>&1; then
  aws ecr create-repository \
    --repository-name "${ECR_REPOSITORY}" \
    --region "${AWS_REGION}" \
    --image-scanning-configuration scanOnPush=true \
    --image-tag-mutability IMMUTABLE \
    --encryption-configuration encryptionType=AES256
  echo "Created ECR repository: ${ECR_REPOSITORY}"
else
  echo "ECR repository already exists: ${ECR_REPOSITORY}"
fi

# 3. Create least-privilege IAM Trust Policy scoped to main branch & workflow_dispatch on this repo
TRUST_POLICY=$(cat <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "${OIDC_PROVIDER_ARN}"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:${GITHUB_ORG}/${GITHUB_REPO}:ref:refs/heads/main"
        }
      }
    }
  ]
}
EOF
)

# 4. Create least-privilege ECR push policy scoped strictly to this repository
ECR_POLICY=$(cat <<EOF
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
      "Resource": "arn:aws:ecr:${AWS_REGION}:${AWS_ACCOUNT_ID}:repository/${ECR_REPOSITORY}"
    }
  ]
}
EOF
)

if ! aws iam get-role --role-name "${IAM_ROLE_NAME}" >/dev/null 2>&1; then
  aws iam create-role \
    --role-name "${IAM_ROLE_NAME}" \
    --assume-role-policy-document "${TRUST_POLICY}" \
    --description "Least-privilege OIDC role for GitHub Actions to push Netflix Clone images to ECR"
else
  aws iam update-assume-role-policy \
    --role-name "${IAM_ROLE_NAME}" \
    --policy-document "${TRUST_POLICY}"
fi

aws iam put-role-policy \
  --role-name "${IAM_ROLE_NAME}" \
  --policy-name "${IAM_POLICY_NAME}" \
  --policy-document "${ECR_POLICY}"

ROLE_ARN=$(aws iam get-role --role-name "${IAM_ROLE_NAME}" --query 'Role.Arn' --output text)
echo "Setup complete."
echo "Add GitHub Secret AWS_ROLE_ARN=${ROLE_ARN}"
echo "Add GitHub Variable AWS_REGION=${AWS_REGION}"
echo "Add GitHub Variable ECR_REGISTRY=${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"
echo "Add GitHub Variable ECR_REPOSITORY=${ECR_REPOSITORY}"
