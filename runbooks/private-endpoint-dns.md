# Private endpoint name resolves to a public IP

Category: networking
Severity: Sev3

## Symptoms
- A resource with a private endpoint is unreachable from inside the VNet.
- `nslookup <name>.blob.core.windows.net` returns a public IP instead of a 10.x address.

## Likely causes
- The private DNS zone (for example privatelink.blob.core.windows.net) is not linked to the VNet.
- The DNS A record for the private endpoint is missing.
- The VNet uses custom DNS servers that do not forward to Azure DNS (168.63.129.16).

## Checks
1. Run nslookup from a VM inside the VNet.
2. Check the private DNS zone has a virtual network link to this VNet.
3. Check the A record exists and points to the private endpoint's IP.
4. If custom DNS is used, check its forwarders.

## Fix
1. Link the private DNS zone to the VNet.
2. Recreate the private endpoint's DNS zone group so the A record is added.
3. Add a conditional forwarder to 168.63.129.16 on custom DNS servers.

## Escalate
If DNS is correct but traffic still fails, check NSGs and route tables and contact the network team.
