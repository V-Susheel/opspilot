# 1. Start from a small official Python image
FROM python:3.12-slim

# 2. Python settings for containers: no .pyc files, logs appear immediately
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 3. All app files live in /app inside the container
WORKDIR /app

# 4. Install packages first, so this slow layer is cached when only code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5. Copy the application code, and the trained models (Day 6; the folder may hold only .gitkeep)
COPY rag/ .
COPY models/ ./models/

# 6. Day 7: AWS Lambda Web Adapter. Inside Lambda it turns Lambda events into normal HTTP calls to
#    uvicorn; anywhere else (AKS, your laptop) it does not run at all. Same image, both clouds.
COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:1.1.0 /lambda-adapter /opt/extensions/lambda-adapter
ENV AWS_LWA_PORT=8000 \
    AWS_LWA_READINESS_CHECK_PATH=/health

# 7. The version shows on /health. The pipeline passes the commit; Helm on AKS may also set it.
ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION}

# 8. Run as a normal user, not root. A numeric ID lets Kubernetes verify it is not root.
RUN useradd --create-home --uid 10001 appuser
USER 10001

# 9. Document the port and start the web server
EXPOSE 8000
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
