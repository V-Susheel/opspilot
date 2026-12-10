# OpsPilot

![CI/CD](https://github.com/V-Susheel/opspilot/actions/workflows/ci-cd.yml/badge.svg)

An on-call assistant that answers cloud incident questions from runbooks, using retrieval-augmented generation (RAG) on Azure.

**Status:** Day 6 - ML: incident triage classifier (text to owning team) and node-metrics anomaly detector, tracked and registered with MLflow in Azure Machine Learning, retrained and quality-gated in CI/CD, served at /triage and /anomaly and handed over to the RAG answer. Day 5 - Application Insights tracing (latency, tokens, fallback rate) with keyless ingestion, KQL workbook, and an answer-quality gate in CI/CD. Day 4 - CI/CD with GitHub Actions (tests, build, push, approved deploy, smoke test) signing in to Azure with OIDC. Day 3 - running on AKS, image in Azure Container Registry, deployed with Helm, keyless access to Azure OpenAI and AI Search via workload identity.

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

## Deploy to AKS
```
cd infra; terraform apply
$ACR = terraform output -raw acr_login_server
az acr login --name $ACR.Split('.')[0]
cd ..; docker build -t "$ACR/opspilot-api:0.3" .; docker push "$ACR/opspilot-api:0.3"
az aks get-credentials -g rg-opspilot-dev -n <aks name>
helm upgrade --install opspilot ./charts/opspilot -n opspilot --create-namespace --set ...
kubectl -n opspilot port-forward svc/opspilot 8080:80
```
## ML (Day 6)
```
pip install -r requirements-ml.txt
python ml/simulate.py          # synthetic node metrics + incident tickets into data/
python ml/train_triage.py      # trains, checks the quality bar, saves models/triage.joblib
python ml/train_anomaly.py     # same for models/anomaly.joblib
mlflow ui --backend-store-uri sqlite:///mlflow.db    # local run history at http://localhost:5000
```

## Roadmap
- [x] Day 1: local RAG with cited answers
- [x] Day 2: FastAPI + Docker + Terraform
- [x] Day 3: AKS with Helm and workload identity (no keys)
- [x] Day 4: GitHub Actions CI/CD with OIDC
- [x] Day 5: App Insights, KQL dashboards, answer-quality checks
- [x] ML: anomaly detection + incident triage with MLflow

All runbooks in this repo are synthetic samples written for this project.
Day 5 workbook images:
<img width="517" height="335" alt="image" src="https://github.com/user-attachments/assets/9ef2570d-bcea-480c-a9ef-1ef3317a9aaf" />

## Machine learning jobs compare

<img width="478" height="257" alt="image" src="https://github.com/user-attachments/assets/4df38c5a-dd6b-45ce-89a6-a05f0c14ec5f" />

<img width="472" height="206" alt="image" src="https://github.com/user-attachments/assets/aa223674-706a-4d33-ad5c-21d3d003d321" />



## Monitoring in Application Insights

<img width="518" height="295" alt="image" src="https://github.com/user-attachments/assets/5391dacc-4ba1-42a5-8fcd-c9bd0081b021" />

<img width="506" height="295" alt="image" src="https://github.com/user-attachments/assets/0513d74d-ecf0-4570-92cb-35e5e90ad7af" />

<img width="710" height="365" alt="image" src="https://github.com/user-attachments/assets/dd6a029b-3759-48b6-9e75-66fce4a9fe74" />




