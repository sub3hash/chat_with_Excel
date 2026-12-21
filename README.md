# Matrix Assistant

Chat with your product data in BigQuery. Built with Google ADK's own BigQuery tools and FastAPI server.

| Directory | BigQuery dataset | Tables |
|---|---|---|
| `mother_matrix/` | `product_matrix` | `in_mother_matrix` and `in_cross_category` |
| `av/` | `product_av` | One per AV file, such as `in_av_laundry` |

File names start with a country code, which becomes the start of the table name: `IN_AV_Laundry.xlsx` becomes
`in_av_laundry`. To add a country, add its files and run `load.py`. The agent finds the new tables itself.

1. `load.py` loads each directory into its own dataset.
2. For each question, code finds the items it names in `product_matrix` (kept in memory) and follows their links.
3. It reads only those items' rows from their AV tables in `product_av`.
4. Gemini gets the question and that data, and writes the answer in one call.

| File | What it does |
|---|---|
| `matrix_agent/agent.py` | The ADK agent: the lookup in code, then one Gemini call |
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

In Cloud Shell, open the web app with Web Preview on port 8080, and start ADK Web with
`adk web --port 8000 --allow_origins "https://8000-$WEB_HOST"`. If the page is opened through any other address and
chat returns `403 Forbidden`, add `ALLOW_ORIGINS=https://that-address` to `.env` and restart.

### Gemini: Vertex AI or API key

In `.env`, keep `GOOGLE_GENAI_USE_VERTEXAI=true` to use Vertex AI, or remove it and set `GOOGLE_API_KEY` to use a
Gemini API key. If both are set, Vertex AI is used. BigQuery always uses your Google sign-in, either way.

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

- The app only reads BigQuery. A query that would read more than 1 GB is refused.
- Items are found when the question uses their name from the mother matrix (singular or plural).
- The app has the same BigQuery access as the account it runs as, so give that account only what it needs.
- The mother matrix and cross category can be two sheets in one file, or two files in `mother_matrix/`.
- Excel files need their headers in row 1. Only the first sheet of an AV file is loaded.
- `index_row` is the row of the AV file where a class starts. It ends before the next class in that file.
- Chats on Cloud Run are lost when the service restarts. Set `SESSION_URI` to a database to keep them.
