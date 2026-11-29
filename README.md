# SupersphereEngine MCP Server

Backward-chaining A* planner as a remote MCP server for claude.ai.

## Tools

- `supersphere_plan` - plan a sequence of actions to reach goals from initial state
- `supersphere_analyze_domain` - analyze which goals are reachable given actions and state

## Local Run

```bash
pip install fastmcp uvicorn
python server.py
```

Server starts on http://localhost:8080/sse

## Deploy to Google Cloud Run

### Prerequisites

- Google Cloud account (slava@supersfera.online)
- gcloud CLI installed
- Docker (for local testing only, Cloud Run builds from source)

### Steps

```bash
# 1. Set project ID
export GCP_PROJECT_ID=your-project-id
export GCP_REGION=us-west1

# 2. Login
gcloud auth login slava@supersfera.online
gcloud config set project $GCP_PROJECT_ID

# 3. Enable APIs
gcloud services enable run.googleapis.com artifactregistry.googleapis.com

# 4. Deploy from source
gcloud run deploy supersphere-mcp \
    --source . \
    --region $GCP_REGION \
    --allow-unauthenticated \
    --port 8080 \
    --memory 256Mi \
    --cpu 1 \
    --min-instances 0 \
    --max-instances 3

# 5. Get URL
gcloud run services describe supersphere-mcp \
    --region $GCP_REGION \
    --format 'value(status.url)'
```

### Connect to claude.ai

1. Settings > Customize > Connectors
2. "+" > Add custom connector
3. Name: `SupersphereEngine`
4. URL: `https://supersphere-mcp-XXXXX.a.run.app/sse`
5. Add

## Test

```bash
pip install fastmcp
python test_server.py
```

## Transport

Server uses SSE transport (`/sse` endpoint).
To switch to Streamable HTTP, change last line of server.py:

```python
mcp.run(transport="streamable-http", host="0.0.0.0", port=port)
```

Endpoint becomes `/mcp` instead of `/sse`.
