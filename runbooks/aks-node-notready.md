# AKS node in NotReady state

Category: kubernetes
Severity: Sev2

## Symptoms
- `kubectl get nodes` shows one or more nodes as NotReady.
- Pods on that node are stuck in Terminating or Pending.

## Likely causes
- The kubelet stopped responding because of memory or disk pressure.
- The node lost network connectivity to the API server.
- The underlying VM is being updated or has a platform issue.

## Checks
1. Describe the node and read Conditions: `kubectl describe node <node>`.
2. Look for MemoryPressure, DiskPressure or PIDPressure set to True.
3. Check the node pool's VM scale set for instance health in the node resource group.
4. Check Azure Service Health for platform events in the region.

## Fixes
1. Cordon and drain the node: `kubectl cordon <node>` then `kubectl drain <node> --ignore-daemonsets --delete-emptydir-data`.
2. Restart or reimage the node's VMSS instance.
3. If the problem repeats, scale the node pool up and remove the bad node.

## Escalate
If more than one node pool is affected, treat it as a cluster incident and page the platform team.
