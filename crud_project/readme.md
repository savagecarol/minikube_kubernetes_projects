# Flask + MongoDB CRUD on Kubernetes (minikube)

Simple CRUD app (Python Flask + HTML) with MongoDB, deployed on minikube.

## Project structure

```
k8s-crud/
├── app.py
├── templates/index.html
├── requirements.txt
├── Dockerfile
└── k8s/
    ├── secret.yaml
    ├── configmap.yaml
    ├── mongodb-deployment.yaml
    ├── mongodb-service.yaml
    ├── web-deployment.yaml
    └── web-service.yaml
```

## Architecture

```
Browser --> web-service (NodePort 30007) --> web-app pod (Flask :5000)
                                                  |
                                    mongodb-service (ClusterIP :27017)
                                                  |
                                            mongodb pod (+ PVC)
```

- `configmap.yaml`: DB host and DB name
- `secret.yaml`: MongoDB username and password

---

## Step 1: Start minikube

```bash
minikube start
kubectl get nodes
```

Expected: node `minikube` is `Ready`.

## Step 2: Go to the project folder

```bash
cd k8s-crud
```

## Step 3: Build the Docker image inside minikube

```bash
minikube image build -t flask-crud:1.0 .
```

Verify:

```bash
minikube image ls | grep flask-crud
```

## Step 4: Create the Secret and ConfigMap

```bash
kubectl apply -f k8s/secret.yaml
kubectl apply -f k8s/configmap.yaml
```

Verify:

```bash
kubectl get secret mongo-secret
kubectl get configmap mongo-config
kubectl describe configmap mongo-config
```

## Step 5: Deploy MongoDB

```bash
kubectl apply -f k8s/mongodb-deployment.yaml
kubectl apply -f k8s/mongodb-service.yaml
```

Wait until it is running:

```bash
kubectl get pods -l app=mongodb -w
```

Press `Ctrl+C` once STATUS is `Running`. Then check the PVC and service:

```bash
kubectl get pvc
kubectl get svc mongodb-service
kubectl get endpointslice -l kubernetes.io/service-name=mongodb-service
```

## Step 6: Deploy the web app

```bash
kubectl apply -f k8s/web-deployment.yaml
kubectl apply -f k8s/web-service.yaml
```

Wait until it is running:

```bash
kubectl get pods -l app=web-app -w
```

## Step 7: Check everything

```bash
kubectl get all
kubectl get pods -o wide
kubectl get svc
```

Check the app logs:

```bash
kubectl logs deploy/web-app
```

Check the health endpoint (confirms app-to-MongoDB connection):

```bash
kubectl exec deploy/web-app -- python -c "import urllib.request;print(urllib.request.urlopen('http://localhost:5000/health').read())"
```

Expected output: `b'ok'`

## Step 8: Open the app in the browser

```bash
minikube service web-service --url
```

Open the printed URL. On Mac with the docker driver, keep this terminal open.

Test CRUD: add an item, edit it, delete it.

## Step 9: Verify env vars reach the app

```bash
kubectl exec deploy/web-app -- env | grep -E "DB_|MONGO_"
```

## Step 10: Test that data persists

Add a few items in the browser, then delete the MongoDB pod:

```bash
kubectl delete pod -l app=mongodb
kubectl get pods -w
```

When the new pod is `Running`, refresh the browser. The items are still there (PVC).

## Step 11: Test that the service survives pod IP change

```bash
kubectl get pods -l app=web-app -o wide
kubectl delete pod -l app=web-app
kubectl get pods -l app=web-app -o wide
```

The pod IP changes, but the app is still reachable through `web-service`.

## Step 12: Scale the web app (optional)

```bash
kubectl scale deployment web-app --replicas=3
kubectl get pods -l app=web-app
kubectl get endpointslice -l kubernetes.io/service-name=web-service
```

Scale back:

```bash
kubectl scale deployment web-app --replicas=1
```

---

## Updating the app code

After changing `app.py` or the HTML, bump the tag so Kubernetes picks up the new image:

```bash
minikube image build -t flask-crud:1.1 .
kubectl set image deployment/web-app web-app=flask-crud:1.1
kubectl rollout status deployment/web-app
```

Also update the `image:` line in `k8s/web-deployment.yaml` to keep the file in sync.

## Troubleshooting

| Problem | Check |
|---|---|
| `ErrImageNeverPull` / `ImagePullBackOff` | Image not built in minikube. Re-run Step 3 and `minikube image ls \| grep flask-crud` |
| Web pod `CrashLoopBackOff` | `kubectl logs deploy/web-app` |
| Page loads but add/delete fails | MongoDB not ready yet, or wrong credentials. `kubectl logs deploy/mongodb` |
| Auth failed after changing the secret | Mongo only reads the root user on first init. Delete the PVC (see Cleanup) and redeploy |
| Service has no endpoints | Selector mismatch. `kubectl describe svc web-service` and compare with pod labels |
| Cannot open URL on Mac | Keep the `minikube service ... --url` terminal open |

Useful debug commands:

```bash
kubectl describe pod <pod-name>
kubectl logs <pod-name>
kubectl get events --sort-by=.metadata.creationTimestamp
kubectl exec -it deploy/mongodb -- mongosh -u admin -p password123 --authenticationDatabase admin
```

Inside mongosh:

```js
use cruddb
db.items.find()
```

## Cleanup

Delete everything:

```bash
kubectl delete -f k8s/web-service.yaml
kubectl delete -f k8s/web-deployment.yaml
kubectl delete -f k8s/mongodb-service.yaml
kubectl delete -f k8s/mongodb-deployment.yaml
kubectl delete -f k8s/configmap.yaml
kubectl delete -f k8s/secret.yaml
```

Or in one command:

```bash
kubectl delete -f k8s/
```

`mongodb-deployment.yaml` includes the PVC, so deleting it also removes the stored data.

Stop minikube:

```bash
minikube stop
```

## Notes

- Do not commit real passwords to git. `secret.yaml` here is for learning only.
- `stringData` in the Secret is plain text in the file; Kubernetes stores it base64-encoded.
- Apply order matters: Secret and ConfigMap first, since the pods reference them.