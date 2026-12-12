# Minikube Setup (macOS)

Local single-node Kubernetes cluster for learning and testing.

## Prerequisites

- macOS with Homebrew
- Docker Desktop (used as the minikube driver)
- 2+ CPUs, 4 GB+ free RAM

## Step 1: Install Homebrew (skip if installed)

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
brew --version
```

## Step 2: Install Docker Desktop

```bash
brew install --cask docker
```

Open Docker Desktop once from Applications and wait until it shows "running".

```bash
docker version
docker ps
```

## Step 3: Install kubectl and minikube

```bash
brew install kubectl
brew install minikube
```

Verify:

```bash
kubectl version --client
minikube version
```

## Step 4: Start the cluster

```bash
minikube start --driver=docker --cpus=2 --memory=4096
```

Verify:

```bash
minikube status
kubectl get nodes
kubectl cluster-info
```

Expected: node `minikube` with STATUS `Ready`.

## Step 5: Enable useful addons (optional)

```bash
minikube addons list
minikube addons enable metrics-server
minikube addons enable dashboard
```

Open the dashboard:

```bash
minikube dashboard
```

Check resource usage (after metrics-server is ready):

```bash
kubectl top nodes
kubectl top pods
```

## Step 6: Smoke test

```bash
kubectl create deployment hello --image=nginx
kubectl expose deployment hello --type=NodePort --port=80
kubectl get pods,svc
minikube service hello --url
```

Open the URL in the browser. Clean up:

```bash
kubectl delete svc hello
kubectl delete deployment hello
```

## Using local Docker images with minikube

Minikube runs its own Docker environment, so images built on your Mac are not visible to it. Two options:

**Option A (recommended): build directly into minikube**

```bash
minikube image build -t myapp:1.0 .
minikube image ls
```

**Option B: load an existing local image**

```bash
docker build -t myapp:1.0 .
minikube image load myapp:1.0
```

Use `imagePullPolicy: IfNotPresent` (or `Never`) in the Deployment and avoid the `latest` tag.

## Daily commands

```bash
minikube start            # start the cluster
minikube stop             # stop (keeps your data and resources)
minikube status           # check state
minikube pause            # pause without stopping
minikube unpause
minikube ssh              # shell into the node
minikube ip               # node IP
minikube service <svc> --url   # get URL for a NodePort service
minikube tunnel           # expose LoadBalancer services (keep running)
```

## Reset / uninstall

```bash
minikube delete           # delete the cluster (removes all resources and data)
minikube delete --all     # delete all profiles
```

Uninstall tools:

```bash
brew uninstall minikube kubectl
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `Cannot connect to the Docker daemon` | Open Docker Desktop and wait until it is running |
| `minikube start` hangs or fails | `minikube delete` then `minikube start --driver=docker` |
| Not enough memory error | Increase Docker Desktop memory (Settings > Resources) or lower `--memory` |
| `kubectl` points to the wrong cluster | `kubectl config get-contexts` then `kubectl config use-context minikube` |
| NodePort URL not opening on Mac | Use `minikube service <svc> --url` and keep that terminal open |
| `ImagePullBackOff` on a local image | Build with `minikube image build` and use `imagePullPolicy: IfNotPresent` |
| Pods Pending, no resources | `kubectl describe pod <pod>` and check Events; increase CPU/memory |
| Dashboard not opening | `minikube addons enable dashboard` then `minikube dashboard` |