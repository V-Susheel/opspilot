# VM memory usage stays above 90%

Category: compute
Severity: Sev3

## Symptoms
- Azure Monitor alert: memory in use above 90% (or Available Memory Bytes below 10%) for 15 minutes.
- The application responds slowly, times out, or throws out-of-memory errors.
- Disk activity is high because the VM is paging memory to disk.

## Likely causes
- A memory leak: one process grows steadily until it is restarted.
- A traffic spike that needs more memory than the VM has.
- A cache or database service (for example SQL Server) configured to use too much memory.
- The VM size is too small for the workload.

## Checks
1. Look at the memory chart in Azure Monitor for the last 7 days. A slow climb that resets after each restart points to a leak; a sudden jump points to load.
2. Log in and find the top memory users. Windows: `Get-Process | Sort-Object WS -Descending | Select-Object -First 10 Name, Id, WS`. Linux: `ps aux --sort=-%mem | head`.
3. On Windows, check the System event log for event ID 2004 (low virtual memory), which names the processes using the most memory.
4. Compare with other instances using KQL on the Perf table:
   `Perf | where ObjectName == "Memory" and CounterName == "% Committed Bytes In Use" | summarize avg(CounterValue) by Computer, bin(TimeGenerated, 15m)`

## Fix
1. Before restarting anything, record the top process and, if possible, take a memory dump of it. A restart deletes the evidence the app team needs.
2. Restart only the leaking process or service first, if that is safe for the application.
3. If memory stays high, run the VM restart automation (Logic App) for this VM, or restart it with `az vm restart -g <rg> -n <vm>`.
4. If the VM is a scale set instance and a restart does not help, reimage that instance.
5. If high memory is a steady trend rather than a leak, resize the VM to a larger size during a maintenance window.

## Escalate
- If memory is high on every instance at once, treat it as a service-wide incident.
- If one process leaks memory repeatedly, raise a bug with the owning team and attach the memory dump and the 7-day chart.
