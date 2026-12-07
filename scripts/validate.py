#!/usr/bin/env python3
"""Local validation suite for Netflix-DevSecOps-Project.

Checks YAML/JSON syntax, GitHub Actions SHA pinning & permissions,
Dockerfile hardening, Kubernetes/Helm security contexts, and leaked secrets.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import List

import yaml

ROOT = Path(__file__).resolve().parent.parent
ERRORS: List[str] = []
WARNINGS: List[str] = []


def fail(msg: str) -> None:
    ERRORS.append(msg)


def warn(msg: str) -> None:
    WARNINGS.append(msg)


def validate_yaml_files() -> None:
    yaml_files = [
        p
        for p in ROOT.rglob("*.y*ml")
        if ".git" not in p.parts
        and "node_modules" not in p.parts
        and "templates" not in p.parts
    ]
    for path in sorted(yaml_files):
        try:
            docs = list(yaml.safe_load_all(path.read_text(encoding="utf-8")))
            if not docs or all(d is None for d in docs):
                fail(f"Empty YAML document: {path.relative_to(ROOT)}")
        except yaml.YAMLError as exc:
            fail(f"Invalid YAML in {path.relative_to(ROOT)}: {exc}")
    print(f"[PASS] Checked {len(yaml_files)} YAML files for syntax.")


def validate_json_files() -> None:
    json_files = [
        p
        for p in ROOT.rglob("*.json")
        if ".git" not in p.parts and "node_modules" not in p.parts
    ]
    for path in sorted(json_files):
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            fail(f"Invalid JSON in {path.relative_to(ROOT)}: {exc}")
    print(f"[PASS] Checked {len(json_files)} JSON files for syntax.")


def validate_workflows() -> None:
    workflows = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    if not workflows:
        fail("No GitHub Actions workflows found under .github/workflows/")
        return

    sha_pin_re = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*@[0-9a-f]{40}$")
    for wf in workflows:
        data = yaml.safe_load(wf.read_text(encoding="utf-8"))
        rel = wf.relative_to(ROOT)
        if "permissions" not in data:
            fail(f"{rel}: missing top-level least-privilege 'permissions'")
        for job_id, job in (data.get("jobs") or {}).items():
            if "secrets." in str(job.get("if", "")):
                fail(f"{rel} (job {job_id}): 'secrets' context cannot be used in job-level 'if:'")
            for step in job.get("steps") or []:
                if "secrets." in str(step.get("if", "")):
                    fail(f"{rel} (job {job_id}): 'secrets' context cannot be used in step-level 'if:'")
                uses = step.get("uses")
                if uses and not sha_pin_re.match(uses):
                    fail(f"{rel} (job {job_id}): action '{uses}' is not pinned to a 40-char commit SHA")
                run_cmd = step.get("run", "")
                if "aws_access_key_id" in run_cmd.lower():
                    fail(f"{rel} (job {job_id}): references static AWS access key")
    print(f"[PASS] Validated {len(workflows)} GitHub Actions workflows (permissions & SHA pinning).")


def validate_dockerfile() -> None:
    df = ROOT / "Dockerfile"
    if not df.exists():
        fail("Missing root Dockerfile")
        return
    content = df.read_text(encoding="utf-8")
    if content.count("FROM ") < 2:
        fail("Dockerfile should use a multi-stage build")
    if ":latest" in content:
        fail("Dockerfile must not use ':latest' base image tags")
    if not re.search(r"^\s*USER\s+(?!root\b|0\b)\S+", content, re.MULTILINE):
        fail("Dockerfile must configure a non-root USER")
    if "HEALTHCHECK " not in content:
        fail("Dockerfile must define a HEALTHCHECK")
    if not (ROOT / ".dockerignore").exists():
        fail("Missing .dockerignore")
    print("[PASS] Validated Dockerfile and .dockerignore hardening.")


def validate_kubernetes_and_helm() -> None:
    k8s_deploy = yaml.safe_load((ROOT / "kubernetes" / "deployment.yaml").read_text(encoding="utf-8"))
    pod_spec = k8s_deploy["spec"]["template"]["spec"]
    pod_sc = pod_spec.get("securityContext", {})
    if not pod_sc.get("runAsNonRoot"):
        fail("kubernetes/deployment.yaml: pod securityContext.runAsNonRoot must be true")

    container = pod_spec["containers"][0]
    if container["image"].endswith(":latest"):
        fail("kubernetes/deployment.yaml: must not deploy ':latest' image tag")
    c_sc = container.get("securityContext", {})
    if c_sc.get("allowPrivilegeEscalation") is not False:
        fail("kubernetes/deployment.yaml: allowPrivilegeEscalation must be false")
    if c_sc.get("readOnlyRootFilesystem") is not True:
        fail("kubernetes/deployment.yaml: readOnlyRootFilesystem must be true")
    if "ALL" not in (c_sc.get("capabilities", {}).get("drop") or []):
        fail("kubernetes/deployment.yaml: capabilities.drop must include ALL")
    for field in ("resources", "readinessProbe", "livenessProbe"):
        if field not in container:
            fail(f"kubernetes/deployment.yaml: container missing {field}")

    helm_dir = ROOT / "helm" / "netflix"
    if not (helm_dir / "Chart.yaml").exists():
        fail("Missing helm/netflix/Chart.yaml")
    for tmpl in sorted((helm_dir / "templates").glob("*.yaml")):
        raw = tmpl.read_text(encoding="utf-8")
        if raw.count("{{") != raw.count("}}"):
            fail(f"Unbalanced Helm template delimiters in {tmpl.relative_to(ROOT)}")

    print("[PASS] Validated Kubernetes security contexts and Helm template structure.")


def validate_sonarqube_and_trivy() -> None:
    sonar = ROOT / "sonarqube" / "sonar-project.properties"
    if not sonar.exists():
        fail("Missing sonarqube/sonar-project.properties")
    else:
        txt = sonar.read_text(encoding="utf-8")
        for req in ("sonar.projectKey=", "sonar.sources=", "sonar.qualitygate.wait=true"):
            if req not in txt:
                fail(f"sonarqube/sonar-project.properties missing '{req}'")

    trivy_cfg = ROOT / "security" / "trivy" / "trivy.yaml"
    if not trivy_cfg.exists():
        fail("Missing security/trivy/trivy.yaml")
    print("[PASS] Validated SonarQube and Trivy configurations.")


def scan_for_secrets() -> None:
    forbidden_files = [".env", "application/.env"]
    for f in forbidden_files:
        if (ROOT / f).exists():
            fail(f"Forbidden environment file present in repository: {f}")

    secret_patterns = [
        ("AWS Access Key", re.compile(r"AKIA[0-9A-Z]{16}")),
        ("Private Key Block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
        ("GitHub Token", re.compile(r"gh[pousr]_[A-Za-z0-9_]{36,}")),
    ]
    for path in ROOT.rglob("*"):
        if not path.is_file() or ".git" in path.parts or "node_modules" in path.parts:
            continue
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".ico", ".gif", ".woff", ".woff2"}:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for label, pat in secret_patterns:
            if pat.search(text):
                fail(f"Potential {label} found in {path.relative_to(ROOT)}")
    print("[PASS] Completed secret & credential hygiene scan.")


def main() -> int:
    validate_yaml_files()
    validate_json_files()
    validate_workflows()
    validate_dockerfile()
    validate_kubernetes_and_helm()
    validate_sonarqube_and_trivy()
    scan_for_secrets()

    if WARNINGS:
        print("\nWarnings:")
        for w in WARNINGS:
            print(f"  - {w}")

    if ERRORS:
        print("\nValidation FAILED:")
        for err in ERRORS:
            print(f"  - {err}")
        return 1

    print("\nAll local validation checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
