"""Day 6: make the training data. Everything is synthetic, so it is safe to commit and share.

Writes two files:
  data/metrics.csv  7 days of node metrics every 5 minutes, with incidents injected and labelled
  data/tickets.csv  incident tickets (title + description) labelled with a category

Run from the repo root:  python ml/simulate.py
The random seed is fixed, so every run (your laptop, the pipeline) makes exactly the same data.
"""
import csv
import pathlib

import numpy as np

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
POINTS_PER_DAY = 288  # one point every 5 minutes
NODES = ["aks-node-0", "aks-node-1", "aks-node-2"]

# (node, day, hour, kind, length in points). Each one is a labelled incident.
INCIDENTS = [
    ("aks-node-0", 1, 10, "cpu_spike", 12),
    ("aks-node-1", 2, 14, "memory_leak", 36),
    ("aks-node-2", 3, 3, "disk_fill", 30),
    ("aks-node-0", 4, 16, "network_drop", 8),
    ("aks-node-1", 5, 9, "cpu_spike", 10),
    ("aks-node-2", 5, 20, "memory_leak", 30),
    ("aks-node-0", 6, 2, "disk_fill", 24),
    ("aks-node-2", 6, 13, "network_drop", 6),
]


def node_metrics(rng: np.random.Generator, days: int) -> np.ndarray:
    """Normal behaviour: a daily traffic curve plus noise. Columns: cpu, mem, disk, net."""
    n = days * POINTS_PER_DAY
    t = np.arange(n)
    daily = np.sin(2 * np.pi * (t % POINTS_PER_DAY) / POINTS_PER_DAY - np.pi / 2)  # low at night
    cpu = 35 + 15 * daily + rng.normal(0, 4, n)
    mem = 55 + 5 * daily + rng.normal(0, 2, n)
    disk = 40 + 0.0005 * t + rng.normal(0, 0.5, n)  # grows very slowly, like real logs
    net = 60 + 30 * daily + rng.normal(0, 6, n)
    return np.clip(np.column_stack([cpu, mem, disk, net]), 0, 100)


def inject(values: np.ndarray, start: int, length: int, kind: str, rng: np.random.Generator) -> None:
    """Change the metrics in place to look like a real incident of this kind."""
    end = min(start + length, len(values))
    span = end - start
    if kind == "cpu_spike":
        values[start:end, 0] = rng.uniform(92, 99, span)
    elif kind == "memory_leak":
        values[start:end, 1] = np.linspace(values[start, 1], 97, span) + rng.normal(0, 0.5, span)
    elif kind == "disk_fill":
        values[start:end, 2] = np.linspace(values[start, 2], 98, span)
    elif kind == "network_drop":
        values[start:end, 3] = rng.uniform(0, 2, span)


def simulate_metrics(days: int = 7, seed: int = 42) -> list[dict]:
    rng = np.random.default_rng(seed)
    rows = []
    for node in NODES:
        values = node_metrics(rng, days)
        labels = np.zeros(len(values), dtype=int)
        for inc_node, day, hour, kind, length in INCIDENTS:
            if inc_node == node and day < days:
                start = day * POINTS_PER_DAY + hour * 12
                inject(values, start, length, kind, rng)
                labels[start:start + length] = 1
        for i, (cpu, mem, disk, net) in enumerate(values):
            rows.append({"node": node, "step": i, "cpu_pct": round(cpu, 2), "mem_pct": round(mem, 2),
                         "disk_pct": round(disk, 2), "net_mbps": round(net, 2), "is_incident": int(labels[i])})
    return rows


# Words that point to each category, plus phrases shared by every ticket (the hard part for a model).
VOCAB = {
    "compute": {
        "subjects": ["VM", "virtual machine", "scale set instance", "VMSS", "app server", "Windows server"],
        "symptoms": ["CPU at 100%", "high CPU usage", "out of memory", "memory keeps growing", "very slow to respond",
                     "instances unhealthy", "keeps rebooting", "disk almost full", "health probe failing on instances"],
    },
    "kubernetes": {
        "subjects": ["AKS cluster", "pod", "node pool", "deployment in Kubernetes", "kubelet", "AKS node"],
        "symptoms": ["CrashLoopBackOff", "node NotReady", "pods stuck Terminating", "ImagePullBackOff",
                     "OOMKilled containers", "pods pending, no capacity", "liveness probe failing"],
    },
    "networking": {
        "subjects": ["Application Gateway", "private endpoint", "load balancer", "DNS zone", "VNet peering", "website"],
        "symptoms": ["502 Bad Gateway", "DNS resolves to public IP", "connection timeouts", "backend pool unhealthy",
                     "nslookup returns wrong address", "traffic not reaching backend", "TLS handshake fails"],
    },
    "identity": {
        "subjects": ["managed identity", "Key Vault", "service principal", "Entra app registration", "RBAC role"],
        "symptoms": ["403 Forbidden reading secret", "cannot get access token", "token expired", "access denied",
                     "client secret expired", "missing role assignment", "AADSTS error on sign-in"],
    },
    "storage": {
        "subjects": ["storage account", "blob container", "file share", "Data Lake", "blob upload"],
        "symptoms": ["AuthorizationPermissionMismatch", "403 on blob upload", "container not found",
                     "throttling 503 server busy", "SAS token rejected", "slow blob downloads"],
    },
    "cicd": {
        "subjects": ["release pipeline", "GitHub Actions workflow", "Azure DevOps release", "deployment job", "build"],
        "symptoms": ["stuck waiting for approval", "canary stage never finishes", "build agent offline",
                     "deployment job timed out", "artifact not found", "pipeline failed at deploy step"],
    },
}
SHARED = ["in production", "since this morning", "after the last change", "customers affected", "urgent",
          "in East US", "in West Europe", "intermittently", "for the payments service", "Sev2", "please help",
          "started after the deploy", "on the checkout app", "alert fired"]
TEMPLATES = [
    "{subject} {symptom} {shared}",
    "{symptom} on {subject}, {shared}",
    "{shared}: {subject} shows {symptom}",
    "Users report {symptom}. {subject} {shared}",
    "Alert: {subject} - {symptom}",
]


def simulate_tickets(per_category: int = 120, seed: int = 7, confusion: float = 0.25,
                     mislabelled: float = 0.05) -> list[dict]:
    """Tickets from templates, made messy on purpose like real ones.

    confusion:   share of tickets that also mention a symptom from another category
    mislabelled: share of tickets filed under the wrong team (it happens in every real queue)
    """
    rng = np.random.default_rng(seed)
    categories = list(VOCAB)
    rows = []
    for category in categories:
        for _ in range(per_category):
            words = VOCAB[category]
            text = rng.choice(TEMPLATES).format(
                subject=rng.choice(words["subjects"]),
                symptom=rng.choice(words["symptoms"]),
                shared=rng.choice(SHARED),
            )
            if rng.random() < confusion:  # add a misleading phrase from another category
                other = VOCAB[rng.choice([c for c in categories if c != category])]
                text += f", also seeing {rng.choice(other['symptoms'])}"
            label = rng.choice([c for c in categories if c != category]) if rng.random() < mislabelled else category
            rows.append({"text": text, "category": str(label)})
    rng.shuffle(rows)
    return rows


def write_csv(path: pathlib.Path, rows: list[dict]) -> None:
    path.parent.mkdir(exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    metrics, tickets = simulate_metrics(), simulate_tickets()
    write_csv(DATA / "metrics.csv", metrics)
    write_csv(DATA / "tickets.csv", tickets)
    incidents = sum(r["is_incident"] for r in metrics)
    print(f"data/metrics.csv: {len(metrics)} rows, {incidents} labelled as incident ({len(INCIDENTS)} incidents)")
    print(f"data/tickets.csv: {len(tickets)} tickets in {len(VOCAB)} categories")


if __name__ == "__main__":
    main()
