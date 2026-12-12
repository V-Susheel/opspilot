"""Day 7: call the OpsPilot Lambda function URL. The URL uses AWS_IAM auth, so every request must be
signed with your AWS credentials (SigV4), the AWS way of proving who is calling. This script signs for you.

Usage (from the repo root, after `aws login`):
  python scripts/aws_call.py health
  python scripts/aws_call.py ask "Users see 502 errors on the public website"
  python scripts/aws_call.py triage "Checkout website returns 502 Bad Gateway since 9am"
  python scripts/aws_call.py anomaly-demo

The URL is read from OPSPILOT_AWS_URL, or from `terraform -chdir=infra-aws output -raw function_url`.
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest


def function_url() -> str:
    url = os.getenv("OPSPILOT_AWS_URL") or subprocess.run(
        ["terraform", "-chdir=infra-aws", "output", "-raw", "function_url"],
        capture_output=True, text=True, check=True).stdout
    return url.strip().rstrip("/")


def call(method: str, path: str, body: dict | None = None) -> dict:
    """Sign the request for the 'lambda' service with whatever credentials boto3 finds, then send it."""
    session = boto3.Session()
    url = function_url()
    # The Region is part of the URL (https://<id>.lambda-url.<region>.on.aws), so sign for that Region
    region = url.split(".lambda-url.")[1].split(".")[0]
    data = json.dumps(body).encode() if body is not None else None
    request = AWSRequest(method=method, url=url + path, data=data,
                         headers={"Content-Type": "application/json"} if data else {})
    SigV4Auth(session.get_credentials(), "lambda", region).add_auth(request)
    prepared = urllib.request.Request(request.url, data=data, method=method, headers=dict(request.headers))
    try:
        with urllib.request.urlopen(prepared, timeout=90) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        raise SystemExit(f"HTTP {error.code}: {error.read().decode()[:500]}") from None


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    command, text = sys.argv[1], " ".join(sys.argv[2:])
    if command == "health":
        result = call("GET", "/health")
    elif command == "ask":
        result = call("POST", "/ask", {"question": text})
    elif command == "triage":
        result = call("POST", "/triage", {"text": text})
    elif command == "anomaly-demo":  # 12 calm points, then a disk filling up
        calm = [{"cpu_pct": 35, "mem_pct": 55, "disk_pct": 40, "net_mbps": 60}] * 12
        bad = [{"cpu_pct": 35, "mem_pct": 55, "disk_pct": d, "net_mbps": 60} for d in (85, 90, 95)]
        result = call("POST", "/anomaly", {"node": "demo-node", "points": calm + bad, "ask_runbook": True})
    else:
        raise SystemExit(f"Unknown command {command!r}.\n{__doc__}")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
