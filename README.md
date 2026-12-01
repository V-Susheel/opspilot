# OpsPilot

An on-call assistant that answers cloud incident questions from runbooks, using retrieval-augmented generation (RAG) on Azure.

**Status:** Day 2 - FastAPI web API in a Docker container; Azure resources defined in Terraform.

## How it works
1. `rag/ingest.py` splits each runbook into one chunk per section, embeds each chunk with `text-embedding-3-small`, and stores text + vector in Azure AI Search.
2. `rag/ask.py` embeds the question, runs hybrid (keyword + vector) search for the top 3 chunks, and asks the chat model to answer only from those chunks, citing them.

## Run locally
```
python -m venv .venv
.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # then fill in your values
python rag/ingest.py
python rag/ask.py "VMSS instances unhealthy, what do I check?"
```

## Run as a container
```
docker build -t opspilot-api:0.2 .
docker run --rm -p 8000:8000 --env-file .env opspilot-api:0.2
```
Open http://localhost:8000/docs and try `POST /ask`.

## Infrastructure (Terraform)
```
cd infra
$env:ARM_SUBSCRIPTION_ID = (az account show --query id -o tsv)
terraform init
terraform plan -out tfplan
terraform apply tfplan
./write-env.ps1      # writes ../.env from Terraform outputs
```

## Roadmap
- [x] Day 1: local RAG with cited answers
- [x] Day 2: FastAPI + Docker + Terraform
- [ ] Day 3: AKS with Helm and workload identity (no keys)
- [ ] Day 4: GitHub Actions CI/CD with OIDC
- [ ] Day 5: App Insights, KQL dashboards, answer-quality checks
- [ ] ML: anomaly detection + incident triage with MLflow

All runbooks in this repo are synthetic samples written for this project.
