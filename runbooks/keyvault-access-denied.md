# Key Vault returns 403 access denied

Category: identity
Severity: Sev3

## Symptoms
- Application logs show "Forbidden" or "does not have secrets get permission" when reading a secret or certificate.
- A deployment fails at the step that reads a certificate from Key Vault.

## Likely causes
- The managed identity has no RBAC role on the vault (for example "Key Vault Secrets User").
- The vault uses access policies, not RBAC, and the identity is missing from the policy.
- The Key Vault firewall blocks the caller's network.
- A role was assigned less than 10 minutes ago and has not propagated yet.

## Checks
1. Find the vault's permission model: `az keyvault show -n <vault> --query properties.enableRbacAuthorization`.
2. List role assignments on the vault scope: `az role assignment list --scope <vault-resource-id> -o table`.
3. Confirm the identity's object ID matches the one in the error message.
4. Check the vault's networking settings for firewall rules or private endpoint only.

## Fix
1. RBAC model: assign "Key Vault Secrets User" (or "Key Vault Certificate User") to the identity at vault scope.
2. Access policy model: add a policy with Get and List for the identity.
3. Wait 10 minutes for propagation, then retry.

## Escalate
If permissions are correct and the error continues, check for an Azure Policy deny assignment and contact the subscription owner.
