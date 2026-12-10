# VM disk almost full

Category: compute
Severity: Sev3

## Symptoms
- Azure Monitor alert or OpsPilot anomaly alert: disk used above 90% on the OS or data disk.
- Writes fail with "No space left on device" (Linux) or "There is not enough space on the disk" (Windows).
- Logs stop being written, databases go read-only, or containers fail to start on an AKS node (DiskPressure).

## Likely causes
- Application or web server logs that are never rotated or cleaned up.
- Old container images and stopped containers filling the node disk.
- Crash dumps, temp files or a backup job writing to the wrong drive.
- The disk is simply too small for normal growth.

## Checks
1. Confirm which disk and how fast it is filling: look at the disk chart for the last 24 hours. A steep ramp points to a runaway writer; a slow climb points to missing cleanup.
2. Find the biggest folders. Linux: `sudo du -xh / --max-depth=2 | sort -h | tail -20`. Windows: `Get-ChildItem C:\ -Recurse -ErrorAction SilentlyContinue | Sort-Object Length -Descending | Select-Object -First 20 FullName, Length`.
3. On an AKS node, check for DiskPressure: `kubectl describe node <node> | grep -i pressure`, and image usage with `crictl images` from a node debug shell.
4. Compare with other instances using KQL on the Perf table:
   `Perf | where CounterName == "% Used Space" or CounterName == "% Free Space" | summarize avg(CounterValue) by Computer, InstanceName, bin(TimeGenerated, 15m)`

## Fix
1. Free space safely first: delete rotated logs and temp files, never database or application data files.
2. Turn on log rotation for the writer you found (logrotate on Linux, IIS log cleanup on Windows).
3. On AKS, let the kubelet garbage-collect unused images, or cordon, drain and reimage the node if it is stuck.
4. If growth is normal, expand the disk: `az disk update -g <rg> -n <disk> --size-gb <new size>`, then extend the partition inside the OS.

## Escalate
- If the disk fills again within a day after cleanup, raise a bug with the application team with the folder sizes you found.
- If a database volume is full, escalate to the database team before deleting anything.
