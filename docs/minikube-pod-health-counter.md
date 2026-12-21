# Count Minikube application pod health on WSL

`scripts/minikube-pod-health.sh` counts Pods in every namespace of a Minikube cluster, including Kubernetes system Pods. For each Pod that is running and ready, it also fetches the latest 75 log lines from every container. It uses `kubectl` and Python 3, both available for Ubuntu 24.04 on WSL; it does not depend on a particular Minikube version.

## Prerequisites

- Minikube is running and accessible from Ubuntu 24.04 under WSL.
- `kubectl` is installed and configured with the `minikube` context.
- Python 3 is installed (`python3 --version`).

## Run

From the repository root:

```bash
bash scripts/minikube-pod-health.sh
```

The script queries the `minikube` kubectl context explicitly. To use a Minikube profile with a different context name, set `MINIKUBE_CONTEXT`:

```bash
MINIKUBE_CONTEXT=my-minikube bash scripts/minikube-pod-health.sh
```

The output includes counts of Pods that are **successfully running** (phase is `Running` and the Pod and all its containers are ready), **failing** (phase is `Failed`, a container has terminated with a non-zero exit code, or a known container startup failure such as `CrashLoopBackOff` or `ImagePullBackOff` is reported), and **unknown / not ready** (all remaining states, including `Pending`, `Succeeded`, `Unknown`, and running but not-ready Pods). A Pod with several containers is counted once; replicas are counted individually. A Deployment with no Pods is not included in the Pod counts.

Logs are fetched only for Pods counted as successfully running and ready. Each log section is labeled with its namespace and Pod name; an empty log stream is reported as such. If log retrieval fails, the script reports the error and exits unsuccessfully after attempting the remaining ready Pods.

If the script cannot connect to the context, it reports an error instead of printing misleading counts. Start Minikube and check `kubectl config get-contexts` and `minikube status` before retrying.
