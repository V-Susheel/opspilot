# Storage account returns 403 AuthorizationFailure

Category: storage
Severity: Sev3

## Symptoms
- Blob reads or writes fail with 403 AuthorizationFailure or AuthorizationPermissionMismatch.
- A Function App cannot read its input container.

## Likely causes
- The identity has a control-plane role (Contributor) but no data-plane role such as "Storage Blob Data Contributor".
- The storage firewall allows only selected networks.
- Shared key access is disabled and the app still uses a connection string.

## Checks
1. Read the exact error code: AuthorizationPermissionMismatch means missing data role; AuthorizationFailure often means the firewall.
2. List role assignments on the storage account scope.
3. Check networking: public access setting, allowed VNets and IPs, private endpoints.

## Fix
1. Assign "Storage Blob Data Reader" or "Storage Blob Data Contributor" to the identity.
2. Add the caller's subnet or IP to the firewall, or use a private endpoint.
3. Switch the app from a connection string to managed identity.

## Escalate
If access must stay restricted, raise a request with the security team before changing firewall rules.
