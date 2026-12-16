#!/usr/bin/env bash
set -euo pipefail

MINIKUBE_CONTEXT="${MINIKUBE_CONTEXT:-minikube}"

if ! command -v kubectl >/dev/null 2>&1; then
  echo "Error: kubectl is required. Install kubectl and add it to PATH." >&2
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is required. Install Python 3 and add it to PATH." >&2
  exit 1
fi

if ! kubectl --context="$MINIKUBE_CONTEXT" get pods --all-namespaces --output=json | python3 -c '
import json
import sys

pods = json.load(sys.stdin).get("items", [])
failing = 0
running = 0
unknown = 0
failure_reasons = {
    "CrashLoopBackOff",
    "CreateContainerConfigError",
    "CreateContainerError",
    "CreatePodSandboxError",
    "ErrImagePull",
    "ImagePullBackOff",
    "InvalidImageName",
    "RunContainerError",
}

for pod in pods:
    status = pod.get("status", {})
    phase = status.get("phase", "Unknown")
    container_statuses = status.get("containerStatuses", [])
    all_statuses = container_statuses + status.get("initContainerStatuses", [])
    has_failed_container = any(
        container.get("state", {}).get("terminated", {}).get("exitCode", 0) != 0
        or container.get("state", {}).get("waiting", {}).get("reason") in failure_reasons
        for container in all_statuses
    )

    if phase == "Failed" or has_failed_container:
        failing += 1
        continue

    ready_condition = any(
        condition.get("type") == "Ready" and condition.get("status") == "True"
        for condition in status.get("conditions", [])
    )
    all_containers_ready = bool(container_statuses) and all(
        container.get("ready", False) for container in container_statuses
    )

    if phase == "Running" and ready_condition and all_containers_ready:
        running += 1
    else:
        unknown += 1

total = failing + running + unknown
print(f"Minikube context: {sys.argv[1]}")
print(f"Total pods: {total}")
print(f"Successfully running (ready): {running}")
print(f"Failing: {failing}")
print(f"Unknown / not ready: {unknown}")
' "$MINIKUBE_CONTEXT"; then
  echo "Error: could not read Pods from Kubernetes context '$MINIKUBE_CONTEXT'. Check that Minikube is running and the context is available." >&2
  exit 1
fi
