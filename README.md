# Matrix Assistant

Ask questions about your product data in plain language. A Google ADK agent finds the product class in
the mother matrix, follows the link to the right AV file, calculates from its rows and shows its sources.

```
Question
  → mother matrix      find the product class, its AV link and its index row
  → AV directory       open the linked file at the rows of that class
  → BigQuery           filter, total and rank those rows
  → answer             insights, with links to the Excel rows
```

## Run it on your computer

Use Python 3.11 or later.

```
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                   # Windows: copy .env.example .env
```

Open `.env` and fill in a Gemini API key or your Vertex AI project. Then start one or both of these:

| What | Command | Address |
|---|---|---|
| The app (FastAPI and web interface) | `uvicorn backend.main:app --reload` | http://127.0.0.1:8000 |
| ADK Web, for testing the agent | `adk web agents --port 8001` | http://127.0.0.1:8001 |

In the app, upload `sample/mother_matrix/Mother_Matrix.xlsx`, then all the files in `sample/av`.
You can also copy files into `data/mother_matrix` and `data/av`, and load them with
`python -m backend.ingest.service`. ADK Web uses the same data.

API documentation is at http://127.0.0.1:8000/docs. Run the tests with `python -m pytest`.

## Put it on Google Cloud

You need a project with billing turned on, and the `gcloud` and `bq` tools, signed in as an owner.

```
PROJECT_ID=your-project-id USER_EMAIL=you@example.com bash scripts/setup_gcp.sh
```

| Service | Used for |
|---|---|
| Cloud Storage | The original files, in `mother_matrix/` and `av/` |
| BigQuery | The rows that questions are answered from |
| Vertex AI | Gemini |
| Firestore | Conversations |
| Cloud Run with Identity-Aware Proxy | The app, behind Google sign-in |

These services can cost money. If your project is not part of a Google Cloud organization,
Identity-Aware Proxy needs a custom OAuth client before people can sign in.

To use the cloud data from your computer, run `gcloud auth application-default login` and use the
`BACKEND=gcp` lines in `.env`. ADK Web then reads from BigQuery too.

## How the files must look

- **Mother matrix:** a "Mother Matrix" sheet with Product Segment, Product Class, Link to AV, Frequency and
  Index Row. An optional "Cross Category" sheet has Attribute, Product Class 1, Product Class 2,
  Relationship and Remarks. Other names can be added at the top of `backend/ingest/parser.py`.
- **Link to AV:** a file name or a hyperlink to the file. The name must match a file in the AV directory.
- **Index Row:** the row of the AV file where the class starts. It ends where the next class in the same
  file starts. If it is empty, the whole sheet is used.
- **AV files:** any columns. The first wide row is taken as the header.

The Files page lists broken links and index rows that open the wrong class.

## Project structure

```
agents/matrix_agent/     the ADK agent (also used by ADK Web)
  agent.py  prompt.py  tools.py
backend/
  main.py                FastAPI app
  config.py              settings from .env
  storage.py             the two directories: local folders or Cloud Storage
  api/                   endpoints for files and chat
  services/chat.py       runs the agent and streams answers
  ingest/                reads Excel files and keeps the database in step
  data/repository.py     every query in the project
  data/bigquery.py       BigQuery
  data/sqlite.py         local stand-in for BigQuery
frontend/                HTML, CSS and JavaScript
sample/                  made-up files (scripts/make_sample.py creates them)
scripts/setup_gcp.sh     creates the cloud services and deploys
tests/
```

## Keeping it fast and cheap

- Only new and changed files are read again. Loading into BigQuery uses free load jobs.
- Tables are clustered by file, so a question reads only the AV file it needs.
- The database does the calculating. The model sees results, not whole files.
- A query that would read more than 1 GB is refused (`BQ_MAX_BYTES_BILLED`).

## Good to know

- Questions and the matching rows are sent to Gemini.
- When run locally there is no sign-in, so do not put that version on a public server. ADK Web has no
  sign-in either and is only for development.
