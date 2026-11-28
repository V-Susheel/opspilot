# Deployment pipeline stuck waiting at canary

Category: deployment
Severity: Sev3

## Symptoms
- A release has been waiting at the canary stage longer than the expected bake time.
- The production stage has not started and a fix is blocked.

## Likely causes
- The manual approval is waiting for an approver who is out of office.
- A health gate on canary is failing, so the pipeline will not continue.
- The agent pool has no free agents.

## Checks
1. Open the pipeline run and check which check or approval is pending.
2. Read the health gate results for the canary environment.
3. Check the agent pool queue for waiting jobs.

## Fix
1. Ask a backup approver listed for the environment to approve.
2. If the health gate fails, investigate canary first; do not bypass the gate.
3. If agents are busy, cancel stale runs or add agent capacity.

## Escalate
For an urgent fix, ask the release manager to approve an expedited deployment with a shortened bake time.
