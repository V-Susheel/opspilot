# Function App cannot get a managed identity token

Category: identity
Severity: Sev3

## Symptoms
- Function logs show "ManagedIdentityCredential authentication unavailable" or "No managed identity endpoint found".
- Calls to downstream APIs fail with 401 Unauthorized.

## Likely causes
- Managed identity is not enabled on the Function App.
- The code uses a user-assigned identity but does not pass its client ID.
- The token is requested for the wrong audience (resource URI).

## Checks
1. Check identity: `az functionapp identity show -g <rg> -n <app>`.
2. If user-assigned, confirm the client ID in app settings matches the identity.
3. Log the audience your code requests and compare it with the API's expected audience.

## Fix
1. Enable the system-assigned identity, or attach the user-assigned identity.
2. Pass the client ID to DefaultAzureCredential (setting AZURE_CLIENT_ID) for user-assigned identities.
3. Correct the audience and redeploy.
4. Grant the identity the role it needs on the downstream resource.

## Escalate
If token requests time out inside the app, check outbound network restrictions and contact the platform team.
