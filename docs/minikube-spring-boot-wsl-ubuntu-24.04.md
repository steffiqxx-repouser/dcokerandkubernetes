# Deploy a Spring Boot application to Minikube on WSL Ubuntu 24.04

This guide runs a conventional Spring Boot executable JAR in a Docker container on a local Minikube Kubernetes cluster from Ubuntu 24.04 under WSL 2. It uses Docker Desktop's WSL integration and a `NodePort` Service for local access. The examples use Java 17 and port `8080`; adjust them to match your application.

## 1. Prerequisites

- Windows 10/11 with WSL 2 and the Ubuntu 24.04 distribution.
- Docker Desktop for Windows, with **Use the WSL 2 based engine** enabled and Ubuntu 24.04 enabled under **Settings → Resources → WSL Integration**.
- A Spring Boot project that builds an executable JAR. Install a JDK and Maven in Ubuntu if the project does not include the Maven Wrapper. Use the Java version required by the project.

Open the Ubuntu WSL terminal and verify Docker integration:

```bash
docker version
docker info
```

If these commands fail, start Docker Desktop and check its WSL integration settings before continuing. Avoid installing a separate Docker daemon inside WSL when using Docker Desktop's WSL integration.

## 2. Install kubectl and Minikube

Install `kubectl` using the official Kubernetes package repository, then install Minikube using its current Linux installation instructions. For example, on an x86-64 Ubuntu system:

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://pkgs.k8s.io/core:/stable:/v1.34/deb/Release.key \
  | sudo gpg --dearmor -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg
sudo chmod 644 /etc/apt/keyrings/kubernetes-apt-keyring.gpg
echo 'deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] https://pkgs.k8s.io/core:/stable:/v1.34/deb/ /' \
  | sudo tee /etc/apt/sources.list.d/kubernetes.list
sudo apt-get update
sudo apt-get install -y kubectl
```

Download and install the latest Minikube Linux `amd64` release from the [official Minikube start guide](https://minikube.sigs.k8s.io/docs/start/). For example:

```bash
curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube
rm minikube-linux-amd64
```

Check the installations:

```bash
kubectl version --client
minikube version
```

> Kubernetes package versions evolve. If the `v1.34` apt repository shown above is no longer available, substitute the currently supported stable minor version from the [Kubernetes installation documentation](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/).

## 3. Start the Minikube cluster

Start Minikube with the Docker driver:

```bash
minikube start --driver=docker
```

Confirm the node is ready and kubectl is pointed at the Minikube context:

```bash
minikube status
kubectl config current-context
kubectl get nodes
```

The current context should be `minikube`. If resource pressure prevents the cluster from starting, close resource-heavy applications or configure suitable CPU and memory limits in Docker Desktop, then retry.

## 4. Build the Spring Boot JAR

Run these commands from the Spring Boot project root (the directory containing `pom.xml`). For a Maven project with the wrapper:

```bash
chmod +x ./mvnw
./mvnw clean package
```

For Maven without the wrapper, use `mvn clean package`. For Gradle, use the project's wrapper, for example `./gradlew clean bootJar`.

Confirm an executable JAR was produced:

```bash
ls -lh target/*.jar
```

For this repository's `Sample1App`, run the Maven build from that directory, for example `cd Sample1App`, if its source project and `pom.xml` are present there.

## 5. Create a Docker image

The repository's sample Dockerfile expects a built JAR in `target/`, uses a Java 17 runtime, and listens on container port `8080`. From the directory that contains both that Dockerfile and `target/`, build the image:

```bash
docker build -t spring-demo:1.0 .
```

If you are using another project, ensure its Dockerfile copies the JAR into the image and starts it with `java -jar`; use a runtime image compatible with the Java version used to build the app. Do not copy a Dockerfile that expects Java 17 unchanged if your application requires a different Java version.

Load the image into Minikube so Kubernetes can use the local image without a registry:

```bash
minikube image load spring-demo:1.0
minikube image ls | grep spring-demo
```

## 6. Deploy the application

From the project directory, create `k8s/spring-boot.yaml` with the following manifest (create the `k8s` directory first if needed). The image name must exactly match the image you built and loaded.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: spring-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: spring-demo
  template:
    metadata:
      labels:
        app: spring-demo
    spec:
      containers:
        - name: spring-demo
          image: spring-demo:1.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: spring-demo
spec:
  type: NodePort
  selector:
    app: spring-demo
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

Apply the manifest and check that the Pod becomes ready:

```bash
kubectl apply -f k8s/spring-boot.yaml
kubectl rollout status deployment/spring-demo
kubectl get deployments,pods,services
```

The example assumes the application listens on `0.0.0.0:8080` inside its container (Spring Boot's default). If it uses another port or a non-root context path, update `containerPort`, the Service target, and the URL accordingly.

## 7. Open the application

Ask Minikube to open the NodePort Service:

```bash
minikube service spring-demo --url
```

Open the returned URL from the Ubuntu terminal using `curl`, or paste it into a Windows browser:

```bash
curl "$(minikube service spring-demo --url)"
```

A successful response depends on the application's routes; a `404` at `/` can still mean the application is running if it does not define a root route. Use an endpoint that the application actually serves.

## 8. Inspect and troubleshoot

```bash
kubectl get pods -l app=spring-demo
kubectl describe pod -l app=spring-demo
kubectl logs deployment/spring-demo
kubectl get events --sort-by=.lastTimestamp
```

Common issues:

- **`ImagePullBackOff` / `ErrImagePull`:** Check the image tag in the manifest and load the local image again with `minikube image load spring-demo:1.0`. Keep `imagePullPolicy: IfNotPresent` for this local-image workflow.
- **Pod exits or restarts:** Read `kubectl logs deployment/spring-demo`; check that the JAR built successfully, the Dockerfile uses a compatible Java runtime, and required configuration is present.
- **Service responds but the app does not:** Confirm the app listens on port `8080` in the container and that the Service selector matches the Deployment's Pod labels.
- **Cannot connect from WSL/browser:** Check `minikube status`, run `minikube service spring-demo --url` again, and verify Docker Desktop WSL integration is active.
- **App depends on a database or another service:** Deploy that dependency separately and configure the app to use its Kubernetes Service DNS name. Docker Compose service names and Compose configuration do not automatically carry over to Kubernetes. Do not put production credentials directly in a manifest; use Kubernetes Secrets or an appropriate external secret manager.

## 9. Update or remove the deployment

After changing the code, rebuild the JAR and image, load the image again, and restart the deployment. For repeatable updates, use a new image tag (for example `spring-demo:1.1`) and update the manifest before applying it.

```bash
docker build -t spring-demo:1.1 .
minikube image load spring-demo:1.1
# Change image: spring-demo:1.1 in k8s/spring-boot.yaml
kubectl apply -f k8s/spring-boot.yaml
kubectl rollout status deployment/spring-demo
```

Remove the Kubernetes resources when finished:

```bash
kubectl delete -f k8s/spring-boot.yaml
```

Stop Minikube (the cluster can be restarted later):

```bash
minikube stop
```

Delete the local cluster and its data only when you no longer need it:

```bash
minikube delete
```

## References

- [Minikube: Start](https://minikube.sigs.k8s.io/docs/start/)
- [Kubernetes: Install and Set Up kubectl on Linux](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/)
- [Docker Desktop: WSL 2 backend](https://docs.docker.com/desktop/features/wsl/)
