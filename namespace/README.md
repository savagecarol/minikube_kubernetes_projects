# Kubernetes Namespaces

A namespace is a logical partition inside one cluster. Resource names only need to be unique **within** a namespace, so you can have a `mongodb-service` in `databases` and another one in `dev` without a clash.

## Default namespaces

| Namespace | Purpose |
|---|---|
| `default` | Where things go if you do not specify a namespace |
| `kube-system` | Kubernetes system components (DNS, proxy, etc.). Do not touch |
| `kube-public` | Publicly readable data, rarely used |
| `kube-node-lease` | Node heartbeats |

```bash
kubectl get namespaces
```

## Why use namespaces

- **Grouping**: keep related things together (databases, logging, apps).
- **Isolation of names**: same resource names in different environments (dev, staging, prod).
- **Access control**: RBAC can give a team access to one namespace only.
- **Resource limits**: ResourceQuota caps CPU, memory and object counts per namespace.
- **Easy cleanup**: deleting a namespace deletes everything inside it.

What namespaces do **not** do by default: block network traffic. Any pod can reach any service in any namespace unless you add NetworkPolicies (and a CNI that enforces them).

## Grouping example

```
cluster
├── databases       MongoDB, PostgreSQL, Redis
├── elasticsearch   Elasticsearch, Kibana
├── services        web app, API, workers
├── monitoring      Prometheus, Grafana
└── kube-system     (Kubernetes internals)
```

You decide the grouping. Common patterns:

| Pattern | Example names |
|---|---|
| By type of workload | `databases`, `elasticsearch`, `services` |
| By environment | `dev`, `staging`, `prod` |
| By team | `team-payments`, `team-search` |
| Team + environment | `payments-dev`, `payments-prod` |

---

## Creating namespaces

Command:

```bash
kubectl create namespace databases
kubectl create namespace elasticsearch
kubectl create namespace services
```

Or YAML (see `namespace-example.yaml`):

```bash
kubectl apply -f namespace-example.yaml
```

## Working in a namespace

Use `-n` on every command:

```bash
kubectl get pods -n databases
kubectl apply -f k8s/mongodb-deployment.yaml -n databases
kubectl logs deploy/mongodb -n databases
kubectl get pods -A                 # all namespaces
```

Or set a default namespace for your current context so you can skip `-n`:

```bash
kubectl config set-context --current --namespace=services
kubectl config view --minify | grep namespace     # check which one is active
kubectl config set-context --current --namespace=default   # switch back
```

Two ways to put a resource in a namespace:

1. `-n <name>` on the command (YAML has no namespace set).
2. `metadata.namespace: <name>` inside the YAML. If you use both and they differ, kubectl errors out.

Tip: leave `namespace` out of your YAML and pass `-n`. The same file then works for dev, staging and prod.

---

## Talking across namespaces (DNS)

Inside the same namespace, use the short name:

```
mongodb-service
```

From another namespace, add the namespace:

```
mongodb-service.databases
mongodb-service.databases.svc.cluster.local     # full name
```

Format: `<service>.<namespace>.svc.cluster.local`

Test it:

```bash
kubectl run test -n services --rm -it --image=busybox:1.36 --restart=Never -- nslookup mongodb-service.databases
```

## Secrets and ConfigMaps are namespaced

A pod can only use Secrets and ConfigMaps from **its own namespace**. If the web app (in `services`) needs the MongoDB credentials (in `databases`), create the Secret in both namespaces.

---

## Your CRUD project with namespaces

MongoDB in `databases`, Flask app in `services`.

```bash
kubectl create namespace databases
kubectl create namespace services

# Secret in both namespaces (Mongo uses it to create the user, web app uses it to log in)
kubectl apply -f k8s/secret.yaml -n databases
kubectl apply -f k8s/secret.yaml -n services

# MongoDB
kubectl apply -f k8s/mongodb-deployment.yaml -n databases
kubectl apply -f k8s/mongodb-service.yaml -n databases

# ConfigMap for the web app: DB host now needs the namespace
kubectl create configmap mongo-config -n services \
  --from-literal=DB_HOST=mongodb-service.databases:27017 \
  --from-literal=DB_NAME=cruddb

# Web app
kubectl apply -f k8s/web-deployment.yaml -n services
kubectl apply -f k8s/web-service.yaml -n services
```

Check:

```bash
kubectl get all -n databases
kubectl get all -n services
minikube service web-service -n services --url
```

If you edit `k8s/configmap.yaml` instead, set `DB_HOST: mongodb-service.databases:27017`.

---

## Are there nested namespaces?

**No.** Kubernetes namespaces are flat. You cannot put a namespace inside another namespace.

Workarounds:

- **Naming convention**: `payments-dev`, `payments-prod`, `search-dev`. Labels (`team=payments`, `env=dev`) let you select groups: `kubectl get ns -l team=payments`.
- **Hierarchical Namespace Controller (HNC)**: an add-on from the Kubernetes SIGs that adds parent/child namespaces and policy inheritance. It is not part of core Kubernetes, so check that it is still maintained before depending on it.
- **Separate clusters or virtual clusters** (for example vcluster) when you need strong multi-tenant isolation.

---

## Moving something from `default` to another namespace

**You cannot move a resource.** The namespace of an object is fixed when it is created. You have to create it in the new namespace and delete the old one.

### Method 1 (best): re-apply your YAML

If you still have the YAML file:

```bash
kubectl apply -f nginx-deployment.yaml -n dev
kubectl delete -f nginx-deployment.yaml -n default
```

Order: create the new one first, check it works, then delete the old one.

### Method 2: you created it with a command, or lost the YAML

Export it, strip the cluster-generated fields, apply it to the new namespace.

```bash
kubectl get deployment nginx-deployment -n default -o yaml > nginx-export.yaml
```

Edit `nginx-export.yaml` and remove:

- `metadata.namespace`
- `metadata.uid`
- `metadata.resourceVersion`
- `metadata.creationTimestamp`
- `metadata.managedFields`
- `status:` (whole block)
- For Services also: `spec.clusterIP` and `spec.clusterIPs`
- Optional: the `kubectl.kubernetes.io/last-applied-configuration` annotation

Then:

```bash
kubectl create namespace dev            # if it does not exist
kubectl apply -f nginx-export.yaml -n dev
kubectl get pods -n dev
kubectl delete deployment nginx-deployment -n default
```

With `yq` installed (`brew install yq`) you can do it in one go:

```bash
kubectl get deployment nginx-deployment -n default -o yaml \
  | yq 'del(.metadata.namespace, .metadata.uid, .metadata.resourceVersion, .metadata.creationTimestamp, .metadata.managedFields, .status)' \
  | kubectl apply -n dev -f -
```

### Things to handle when moving

| Resource | What to do |
|---|---|
| Deployment, Pod | Recreate as above. Pods restart (new IPs) |
| Service | Recreate. It gets a **new ClusterIP**. Remove `clusterIP` from the YAML |
| Secret, ConfigMap | Recreate in the new namespace **before** the Deployment that uses them |
| PVC | Cannot move. Create a new PVC in the new namespace and copy the data (for example with a temporary pod mounting both). The old PVC and its data are removed on delete, so back up first |
| Other apps pointing to it | Update their DNS names: `svc` becomes `svc.<new-namespace>` |

Quick copy of a Secret or ConfigMap to another namespace:

```bash
kubectl get secret mongo-secret -n default -o yaml \
  | yq 'del(.metadata.namespace, .metadata.uid, .metadata.resourceVersion, .metadata.creationTimestamp, .metadata.managedFields)' \
  | kubectl apply -n services -f -
```

---

## Resource quotas and limits

Cap what a namespace can use. Full example in `namespace-example.yaml`.

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: databases-quota
  namespace: databases
spec:
  hard:
    pods: "10"
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
```

```bash
kubectl describe resourcequota -n databases     # used vs hard limits
```

Important: once a CPU or memory quota exists, every pod in that namespace **must** declare requests and limits, or it is rejected. Add a `LimitRange` with defaults (included in `namespace-example.yaml`) so pods without them still get created.

## Access control per namespace (RBAC)

Give a user or service account access to one namespace only:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: services
rules:
- apiGroups: [""]
  resources: ["pods", "pods/log"]
  verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: read-pods
  namespace: services
subjects:
- kind: User
  name: dev-user
  apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
```

Check permissions:

```bash
kubectl auth can-i list pods -n services --as dev-user
kubectl auth can-i list pods -n databases --as dev-user
```

`Role` and `RoleBinding` are namespaced. `ClusterRole` and `ClusterRoleBinding` apply cluster-wide.

## Network isolation (optional)

By default all pods can talk to each other across namespaces. To restrict it, use a NetworkPolicy. Example: only allow pods from the `services` namespace to reach MongoDB:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-from-services
  namespace: databases
spec:
  podSelector:
    matchLabels:
      app: mongodb
  policyTypes:
  - Ingress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: services
    ports:
    - port: 27017
```

NetworkPolicies only work if the network plugin enforces them. Default minikube does not. Start it with `minikube start --cni=calico` to test them.

## Cluster-wide resources (no namespace)

Some objects are not namespaced: Nodes, Namespaces, PersistentVolumes, StorageClasses, ClusterRoles.

```bash
kubectl api-resources --namespaced=true     # namespaced types
kubectl api-resources --namespaced=false    # cluster-wide types
```

---

## Useful commands

```bash
kubectl get ns
kubectl get ns --show-labels
kubectl describe ns databases
kubectl get all -n databases
kubectl get pods -A
kubectl get pods --all-namespaces -o wide
kubectl get svc -A
kubectl label ns databases env=prod
kubectl delete ns elasticsearch          # deletes EVERYTHING inside it
```

Deleting a namespace is destructive. If it hangs in `Terminating`, a resource inside is usually blocked by a finalizer: `kubectl get all -n <ns>` and `kubectl describe ns <ns>` to find it.

## Cleanup for the example

```bash
kubectl delete -f namespace-example.yaml
```

Deleting the namespaces also deletes everything inside them (pods, services, secrets, PVCs).