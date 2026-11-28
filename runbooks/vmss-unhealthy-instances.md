# VMSS instances reported unhealthy

Category: compute
Severity: Sev2

## Symptoms
- Instances in a Virtual Machine Scale Set show "Unhealthy" in the health extension or load balancer probe.
- Deployments are blocked because rolling upgrades wait for healthy instances.
- Capacity drops in one or more regions.

## Likely causes
- The application health probe endpoint is failing (app crashed or port closed).
- The VM is stuck after a failed extension or OS update.
- Disk is full, so the application cannot start.

## Checks
1. List instances and their health: `az vmss get-instance-view -g <rg> -n <vmss> --instance-id "*" -o table`.
2. Check whether the failures are limited to one region or one upgrade domain.
3. Get just-in-time (JIT) access, log in to one failed instance, and collect the Windows event logs (System and Application).
4. Confirm the health probe port responds locally on the instance.

## Fix
1. Restart the unhealthy instance: `az vmss restart -g <rg> -n <vmss> --instance-ids <id>`.
2. If it is still unhealthy after 10 minutes, reimage it: `az vmss reimage -g <rg> -n <vmss> --instance-ids <id>`.
3. For many instances, split the list across engineers on shift and work in parallel.

## Escalate
If more than 20% of instances in a region stay unhealthy after reimage, page the service owner and send a status update every 2 hours.
