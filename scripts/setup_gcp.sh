#!/usr/bin/env bash
# Creates everything the app needs on Google Cloud, then deploys it. Safe to run again.
#
#   PROJECT_ID=my-project USER_EMAIL=me@example.com bash scripts/setup_gcp.sh
set -euo pipefail
cd "$(dirname "$0")/.."

: "${PROJECT_ID:?Set PROJECT_ID}"
: "${USER_EMAIL:?Set USER_EMAIL to the Google account that may open the app}"
REGION="${REGION:-asia-south1}"
BUCKET="${BUCKET:-${PROJECT_ID}-product-matrix}"
DATASET="${DATASET:-product_matrix}"
SERVICE="${SERVICE:-matrix-assistant}"
MODEL="${GEMINI_MODEL:-gemini-3.8-flash}"
SA="${SERVICE}@${PROJECT_ID}.iam.gserviceaccount.com"
NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"
gcloud() { command gcloud --project="$PROJECT_ID" --quiet "$@"; }

echo "1. Turning on the services"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
  bigquery.googleapis.com storage.googleapis.com aiplatform.googleapis.com \
  firestore.googleapis.com iap.googleapis.com

echo "2. Creating the bucket, dataset and chat database"
gcloud storage buckets describe "gs://$BUCKET" >/dev/null 2>&1 ||
  gcloud storage buckets create "gs://$BUCKET" --location="$REGION" \
    --uniform-bucket-level-access --public-access-prevention
bq --project_id="$PROJECT_ID" show --dataset "$PROJECT_ID:$DATASET" >/dev/null 2>&1 ||
  bq --project_id="$PROJECT_ID" --location="$REGION" mk --dataset "$PROJECT_ID:$DATASET"
gcloud firestore databases describe --database='(default)' >/dev/null 2>&1 ||
  gcloud firestore databases create --location="$REGION" --type=firestore-native

echo "3. Creating a service account with only the access the app needs"
gcloud iam service-accounts describe "$SA" >/dev/null 2>&1 || {
  gcloud iam service-accounts create "$SERVICE" --display-name="Matrix Assistant"
  sleep 15  # New accounts take a moment to become visible.
}
for role in roles/bigquery.jobUser roles/aiplatform.user roles/datastore.user; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$SA" \
    --role="$role" --condition=None >/dev/null
done
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member="serviceAccount:$SA" --role=roles/storage.objectUser >/dev/null
bq --project_id="$PROJECT_ID" --location="$REGION" query --use_legacy_sql=false \
  "GRANT \`roles/bigquery.dataEditor\` ON SCHEMA \`$PROJECT_ID.$DATASET\` TO \"serviceAccount:$SA\"" >/dev/null
# Cloud Build uses this account to build the container.
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:${NUMBER}-compute@developer.gserviceaccount.com" \
  --role=roles/run.builder --condition=None >/dev/null

echo "4. Deploying to Cloud Run, behind Google sign-in"
command gcloud beta run deploy "$SERVICE" --project="$PROJECT_ID" --quiet --source=. --region="$REGION" \
  --service-account="$SA" --no-allow-unauthenticated --iap --memory=1Gi --max-instances=3 \
  --set-env-vars="BACKEND=gcp,BEHIND_IAP=true,GOOGLE_CLOUD_PROJECT=$PROJECT_ID,GCS_BUCKET=$BUCKET,BQ_DATASET=$DATASET,BQ_LOCATION=$REGION,GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_LOCATION=global,GEMINI_MODEL=$MODEL"
command gcloud beta services identity create --service=iap.googleapis.com --project="$PROJECT_ID" >/dev/null
gcloud run services add-iam-policy-binding "$SERVICE" --region="$REGION" \
  --member="serviceAccount:service-${NUMBER}@gcp-sa-iap.iam.gserviceaccount.com" \
  --role=roles/run.invoker >/dev/null
command gcloud beta iap web add-iam-policy-binding --project="$PROJECT_ID" --member="user:$USER_EMAIL" \
  --role=roles/iap.httpsResourceAccessor --region="$REGION" \
  --resource-type=cloud-run --service="$SERVICE" >/dev/null

echo
echo "Done. Open: $(gcloud run services describe "$SERVICE" --region="$REGION" --format='value(status.url)')"
echo "Upload files in the app, or copy them to gs://$BUCKET/mother_matrix/ and gs://$BUCKET/av/"
echo "and select \"Check directories for changes\" on the Files page."
