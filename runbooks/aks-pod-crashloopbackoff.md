# AKS pod in CrashLoopBackOff

Category: kubernetes
Severity: Sev3

## Symptoms
- `kubectl get pods` shows a pod with status CrashLoopBackOff and a rising restart count.
- The service returns errors or has fewer ready replicas than expected.

## Likely causes
- The application exits on startup because of a missing environment variable or secret.
- The container image is wrong or was built for the wrong CPU architecture.
- The liveness probe fails before the app finishes starting.
- The container is killed for using more memory than its limit (OOMKilled).

## Checks
1. Describe the pod and read the Events section: `kubectl describe pod <pod> -n <ns>`.
2. Read logs from the previous crashed container: `kubectl logs <pod> -n <ns> --previous`.
3. Look for "OOMKilled" in the last state of the container.
4. Compare the image tag with the one the pipeline deployed.

## Fix
1. Missing config: add the environment variable or secret to the deployment and roll out again.
2. OOMKilled: raise the memory limit or fix the memory leak.
3. Slow start: add a startup probe or increase initialDelaySeconds on the liveness probe.
4. Bad image: roll back with `kubectl rollout undo deployment/<name> -n <ns>`.

## Escalate
If a rollback does not stabilise the pod within 15 minutes, page the owning team.
