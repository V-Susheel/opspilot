"""Day 5: send traces to Application Insights, only when a connection string is set.

On AKS the Helm chart sets APPLICATIONINSIGHTS_CONNECTION_STRING; on your laptop it is usually
empty, so nothing is sent and nothing slows down.
"""
import os

from opentelemetry import trace

import config

tracer = trace.get_tracer("opspilot")


def setup() -> bool:
    """Turn on Azure Monitor if configured. Call once, before the FastAPI app is created."""
    connection_string = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "").strip()
    if not connection_string:
        return False
    from azure.monitor.opentelemetry import configure_azure_monitor

    configure_azure_monitor(
        connection_string=connection_string,
        credential=config.azure_credential(),  # sign in with the pod's identity, no ingestion key
    )
    return True
