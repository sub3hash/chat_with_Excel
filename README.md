# Matrix Assistant

Chat with your product data in BigQuery. Built with Google ADK's own BigQuery tools and FastAPI server.

1. `load.py` turns the mother matrix and each AV file into BigQuery tables.
2. The agent finds the product class in `mother_matrix`, which names its AV table and rows.
3. It queries that table with SQL and explains the result.

| File | What it does |
|---|---|
| `matrix_agent/agent.py` | The ADK agent with `BigQueryToolset` |
| `load.py` | Excel to BigQuery |
| `create_tables.sql` | Optional: creates the empty BigQuery tables first |
| `main.py` | FastAPI: ADK's chat API, the web page and file upload |
| `index.html` | The web page |
| `sample/` | Made-up files for testing |

## Run it

You need Python 3.11 or later and a Google Cloud project with billing.

```
gcloud auth application-default login
gcloud services enable bigquery.googleapis.com aiplatform.googleapis.com --project=YOUR_PROJECT
pip install -r requirements.txt
cp .env.example .env        # then set GOOGLE_CLOUD_PROJECT
python load.py              # loads the sample files
```

| | Command | Address |
|---|---|---|
| Web app | `uvicorn main:app --port 8080` | http://localhost:8080 |
| ADK Web | `adk web --port 8000` | http://localhost:8000 |

## Deploy to Cloud Run

Create a bucket for the files, and a service account with these roles: BigQuery Job User, Vertex AI User,
BigQuery Data Editor and Storage Object User. Then run:

```
gcloud beta run deploy matrix-assistant --source . --region asia-south1 \
  --service-account YOUR_SERVICE_ACCOUNT --no-allow-unauthenticated --iap --memory 1Gi --max-instances 1 \
  --set-env-vars GOOGLE_CLOUD_PROJECT=YOUR_PROJECT,GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_LOCATION=global,BQ_LOCATION=asia-south1,DATA_DIR=gs://YOUR_BUCKET
```

`--iap` puts the app behind Google sign-in. Follow
[Google's steps](https://docs.cloud.google.com/run/docs/securing/identity-aware-proxy-cloud-run) to choose who can
open it. Without a sign-in, anyone with the address could read the data and upload files.

## Good to know

- The agent can only read. A query that would read more than 1 GB is refused.
- The agent has the same BigQuery access as the account it runs as, so give that account only what it needs.
- Excel files need their headers in row 1. Only the first sheet of an AV file is loaded.
- `index_row` is the row of the AV file where a class starts. It ends before the next class in that file.
- Chats on Cloud Run are lost when the service restarts. Set `SESSION_URI` to a database to keep them.
