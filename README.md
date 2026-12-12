# OpsPilot

![CI/CD (Azure)](https://github.com/V-Susheel/opspilot/actions/workflows/ci-cd.yml/badge.svg)
![AWS](https://github.com/V-Susheel/opspilot/actions/workflows/aws.yml/badge.svg)

An AI on-call assistant for cloud incidents. It answers questions from runbooks with cited steps (RAG), routes incidents to the owning team and spots unusual node metrics (ML). It runs on **Azure and AWS from the same Docker image**, and every deploy has to pass automated answer-quality and model-quality checks.

## What's inside

- **RAG over runbooks:** answers only from retrieved runbook sections, cites them like `[1]`, and refuses questions the runbooks don't cover.
- **ML in front of the RAG:** an incident triage classifier (text to owning team, with a confidence threshold) and a node-metrics anomaly detector, tracked and registered with MLflow.
- **Two clouds, one image:** AKS on Azure, Lambda on AWS (Lambda Web Adapter). One adapter module swaps the AI services.
- **No stored keys anywhere:** workload identity and IAM roles for the app, GitHub OIDC for both pipelines.
- **Quality gates in CI/CD:** 15 real questions scored on retrieval, citations and refusals, plus model-quality bars, before any deploy.
- **Observability:** OpenTelemetry to Application Insights, KQL workbook (Azure); CloudWatch logs (AWS).
- **Infrastructure as code:** Terraform for both clouds (`infra/`, `infra-aws/`).

## Architecture

```mermaid
flowchart LR
    U[Engineer or pipeline] --> API[OpsPilot API<br/>FastAPI in Docker]
    API --> ML[ML models<br/>triage + anomaly]
    API --> RAG[RAG: embed, search, answer]
    subgraph Azure
      AKS[AKS pod] -.runs.-> API
      AOAI[Azure OpenAI<br/>gpt-5-mini, text-embedding-3-small]
      AIS[Azure AI Search<br/>hybrid]
    end
    subgraph AWS
      LAM[Lambda] -.runs.-> API
      BR[Bedrock<br/>Nova 2 Lite, Titan V2]
      S3V[S3 Vectors]
    end
    RAG --> AOAI
    RAG --> AIS
    RAG --> BR
    RAG --> S3V
```

| Job | Azure | AWS |
| --- | --- | --- |
| Run the app | AKS + Helm | Lambda + function URL (IAM auth) |
| Image registry | Azure Container Registry | Amazon ECR |
| Chat model / embeddings | gpt-5-mini / text-embedding-3-small (Foundry) | Nova 2 Lite / Titan Text Embeddings V2 (Bedrock) |
| Runbook search | Azure AI Search (hybrid) | S3 Vectors (vector) |
| App identity | Workload identity | IAM role |
| Pipeline sign-in | Entra federated credential (OIDC) | IAM OIDC provider + role |
| ML tracking | MLflow in Azure Machine Learning | same models, baked into the image |

## Repository layout

```
rag/          API, RAG (ask, ingest, evaluate), ML serving, cloud adapters (config.py, aws_backend.py)
ml/           synthetic data and training scripts with quality gates
runbooks/     12 synthetic runbooks
eval/         answer-quality questions and hand-written triage tickets
tests/        22 unit tests (no cloud access needed)
infra/        Terraform for Azure       infra-aws/   Terraform for AWS
charts/       Helm chart for AKS        scripts/     signed calls to the AWS function URL
.github/      ci-cd.yml (Azure) and aws.yml (AWS)
```

## How it works

1. `rag/ingest.py` splits each runbook into one chunk per section, embeds each chunk, and stores text + vector (Azure AI Search, or S3 Vectors when `OPSPILOT_CLOUD=aws`).
2. `rag/ask.py` embeds the question, retrieves the top 3 chunks, and asks the chat model to answer only from them, citing each step.
3. `POST /triage` predicts the owning team; if confident, it also returns the runbook answer. `POST /anomaly` scores recent node metrics, names the suspect metric, and can ask the runbooks what to do.
4. `rag/evaluate.py` runs 15 fixed questions and fails the pipeline if retrieval, citations or refusals fall below their bars.

## Run locally (Azure)

```
python -m venv .venv
.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env            # then fill in your values
python rag/ingest.py
python rag/ask.py "VMSS instances unhealthy, what do I check?"
pytest -q
```

## Run as a container

```
docker build -t opspilot-api:local .
docker run --rm -p 8000:8000 --env-file .env opspilot-api:local
```

Open http://localhost:8000/docs and try `POST /ask`, `/triage` or `/anomaly`.

## Infrastructure and deploy: Azure

```
cd infra
$env:ARM_SUBSCRIPTION_ID = (az account show --query id -o tsv)
terraform init
terraform plan -out tfplan
terraform apply tfplan
./write-env.ps1      # writes ../.env from Terraform outputs
```

Deployments to AKS run from GitHub Actions (`ci-cd.yml`) after approval. To reach the service manually: `kubectl -n opspilot port-forward svc/opspilot 8080:80`.

## Infrastructure and deploy: AWS

```
aws login --profile <profile>; $env:AWS_PROFILE = "<profile>"
terraform -chdir=infra-aws init
terraform -chdir=infra-aws apply          # first with deploy_function = false, then true after the first image push
$env:OPSPILOT_CLOUD = "aws"; $env:VECTOR_BUCKET = terraform -chdir=infra-aws output -raw vector_bucket
python rag/ingest.py
python scripts/aws_call.py health         # signed (SigV4) request to the Lambda function URL
```

Deployments to Lambda run from GitHub Actions (`aws.yml`) after approval. The function URL rejects unsigned requests.

## ML

```
pip install -r requirements-ml.txt
python ml/simulate.py          # synthetic node metrics + incident tickets into data/
python ml/train_triage.py      # trains, checks the quality bar, saves models/triage.joblib
python ml/train_anomaly.py     # same for models/anomaly.joblib
mlflow ui --backend-store-uri sqlite:///mlflow.db    # local run history at http://localhost:5000
```

Set `MLFLOW_TRACKING_URI` to the Terraform output `mlflow_tracking_uri` to record runs in Azure Machine Learning instead.

## Azure vs AWS

| Measure | Azure | AWS | How measured |
| --- | --- | --- | --- |
| Retrieval hit rate | 100% (12/12) | 100% (12/12) | `evaluate.py` on each cloud |
| Citation rate | 92% (11/12) | 92% (11/12) | same |
| Fallback rate | 100% (3/3) | 100% (3/3) | same |
| Tokens for 15 questions | 9,495 | 9,512 | same |
| Time for one `/ask` (warm) | 7 s | 4 s | `Measure-Command`, second call (single sample) |
| First call after idle | always warm | 7.6 s | Lambda `Init Duration` in CloudWatch |
| Cost while idle, per month | $73.73 if always on (D2s_v6, Pricing Calculator); $2 actually paid, cluster mostly stopped | ~$0 | Azure Cost Management / AWS Bills |

**Conclusion.** With the same prompt and the same quality gate, both clouds scored the same: 100% retrieval, 92% citations and 100% correct refusals, at nearly the same token count. Getting there took one prompt change: Nova first refused answerable questions under a rule gpt-5-mini read correctly, and the gate caught it before any deploy. AWS costs almost nothing while idle, but its first request after a quiet period waits about 7.6 s for Lambda's cold start; AKS is always warm but bills for its node whenever it runs. For steady traffic I would choose AKS or ECS; for spiky, low traffic like an on-call assistant, Lambda.

*Note on speed:* AWS looked faster when warm (4 s vs 7 s), but the comparison is not controlled: different models (gpt-5-mini is a reasoning model), a `kubectl port-forward` tunnel on the Azure side, and one sample each. Most of the time per question is the model, so this gap says more about the models than the clouds. A fair test would time search and model separately over many requests.

## Security

- No keys in code, images or pipelines: workload identity (AKS), IAM role (Lambda), OIDC for GitHub Actions to both clouds, scoped to this repo's `main` branch and `production` environment.
- Least-privilege roles: the app may only call its two models and read its search index.
- The AWS function URL uses `AWS_IAM` auth; unsigned requests get 403.
- Production deploys need manual approval; `main` is protected by a branch ruleset.
- All runbooks, tickets and metrics in this repo are synthetic, written for this project.

## Cost and cleanup

- Azure: `az aks stop ...` when not in use; `terraform -chdir=infra destroy` removes everything.
- AWS: idle Lambda costs nothing; a $10 budget alarm is configured. Before `terraform -chdir=infra-aws destroy`, run `terraform -chdir=infra-aws state rm aws_iam_openid_connect_provider.github` (the provider existed before this project).

## Roadmap

- [x] Day 1: local RAG with cited answers
- [x] Day 2: FastAPI + Docker + Terraform
- [x] Day 3: AKS with Helm and workload identity (no keys)
- [x] Day 4: GitHub Actions CI/CD with OIDC
- [x] Day 5: App Insights, KQL dashboards, answer-quality checks
- [x] Day 6: ML anomaly detection + incident triage with MLflow
- [x] Day 7: the same app on AWS (lean port)
- [ ] Next: hybrid (keyword + vector) search on S3 Vectors; OpenTelemetry traces on AWS

## Screenshots

### Application Insights workbook (Day 5)

<img width="517" height="335" alt="OpsPilot health workbook in Application Insights" src="https://github.com/user-attachments/assets/9ef2570d-bcea-480c-a9ef-1ef3317a9aaf" />

### Monitoring in Application Insights

<img width="518" height="295" alt="Application Insights query results" src="https://github.com/user-attachments/assets/5391dacc-4ba1-42a5-8fcd-c9bd0081b021" />

<img width="506" height="295" alt="Application Insights chart" src="https://github.com/user-attachments/assets/0513d74d-ecf0-4570-92cb-35e5e90ad7af" />

<img width="710" height="365" alt="Application Insights end-to-end transaction" src="https://github.com/user-attachments/assets/dd6a029b-3759-48b6-9e75-66fce4a9fe74" />

### Comparing ML training runs in Azure Machine Learning (Day 6)

<img width="478" height="257" alt="Azure ML run comparison" src="https://github.com/user-attachments/assets/4df38c5a-dd6b-45ce-89a6-a05f0c14ec5f" />

<img width="472" height="206" alt="Azure ML run metrics" src="https://github.com/user-attachments/assets/aa223674-706a-4d33-ad5c-21d3d003d321" />

### AWS workflow: quality check and Lambda deploy (Day 7)

<img width="958" height="200" alt="AWS GitHub Actions workflow with both jobs green" src="https://github.com/user-attachments/assets/9df1f44a-889f-448c-ba9f-d1b198777713" />

### AWS CloudWatch logs for the Lambda function

<img width="743" height="396" alt="CloudWatch logs for the opspilot-api Lambda function" src="https://github.com/user-attachments/assets/f8018733-a216-49c4-8078-87ab4b858736" />
