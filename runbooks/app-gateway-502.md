# Application Gateway returns 502 Bad Gateway

Category: networking
Severity: Sev2

## Symptoms
- Users get HTTP 502 from the public endpoint.
- Application Gateway backend health shows backends as Unhealthy.

## Likely causes
- The backend app is down or listening on a different port.
- The health probe path returns a non-200 status.
- An NSG on the backend subnet blocks traffic from the Application Gateway subnet.
- A backend certificate is expired or its name does not match the probe host name.

## Checks
1. View backend health: `az network application-gateway show-backend-health -g <rg> -n <appgw>`.
2. Read the reason text for each unhealthy backend.
3. Check NSG rules on the backend subnet for inbound traffic from the gateway subnet.
4. Test the probe path directly from a VM in the same VNet.

## Fix
1. Fix or restart the backend application.
2. Correct the probe path, port or host name.
3. Allow the gateway subnet in the backend NSG.
4. Renew or replace the backend certificate.

## Escalate
If backends are healthy but 502s continue, check WAF logs for blocked requests and contact the network team.
