#!/bin/bash
set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID}"
REGION="${GCP_REGION:-us-west1}"
SERVICE_NAME="supersphere-mcp"

echo "=== Authenticating ==="
gcloud auth login slava@supersfera.online
gcloud config set project "$PROJECT_ID"

echo "=== Enabling APIs ==="
gcloud services enable run.googleapis.com
gcloud services enable artifactregistry.googleapis.com

echo "=== Deploying to Cloud Run (from source) ==="
gcloud run deploy "$SERVICE_NAME" \
    --source . \
    --region "$REGION" \
    --allow-unauthenticated \
    --port 8080 \
    --memory 256Mi \
    --cpu 1 \
    --min-instances 0 \
    --max-instances 3 \
    --timeout 60

SERVICE_URL=$(gcloud run services describe "$SERVICE_NAME" \
    --region "$REGION" \
    --format 'value(status.url)')

echo ""
echo "=== DEPLOYED ==="
echo "Service URL: $SERVICE_URL"
echo ""
echo "URL for claude.ai custom connector:"
echo "  ${SERVICE_URL}/sse"
echo ""
echo "Test with:"
echo "  curl ${SERVICE_URL}/sse"
