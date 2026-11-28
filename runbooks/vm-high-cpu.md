# VM CPU stays above 90%

Category: compute
Severity: Sev3

## Symptoms
- Azure Monitor alert: Percentage CPU above 90% for 15 minutes.
- The application responds slowly or times out.

## Likely causes
- A traffic spike above the VM's capacity.
- A runaway process, such as a stuck scheduled task or antivirus scan.
- The VM size is too small for the workload.

## Checks
1. Look at the CPU chart in Azure Monitor for the last 24 hours to see if it is a spike or a trend.
2. Log in and find the top process (Task Manager on Windows, `top` on Linux).
3. Run a KQL query on the Perf table to compare with other instances.

## Fix
1. Stop or restart the runaway process.
2. For a traffic spike, scale out (add instances) if the VM is in a scale set.
3. For a long-term trend, resize the VM to a larger size during a maintenance window.

## Escalate
If CPU is high on every instance at once, treat it as a service-wide incident.
