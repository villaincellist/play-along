#!/usr/bin/env bash
# Puts the score reader (three homr readings, every doubtful bar flagged) on Google Cloud Run. Paste into Google Cloud Shell:
#   curl -fsSL https://raw.githubusercontent.com/villaincellist/play-along/main/scorereader/cloudrun.sh | bash
# Cost: Cloud Run's free tier covers about 25 photo pages a day; the reader stops itself at DAILY_PAGES a day
# (the app then reads on the device), and scales to zero when nobody uses it.
set -euo pipefail
REGION=us-central1
DAILY_PAGES=${DAILY_PAGES:-25}
say(){ printf '\n\033[1;34m== %s\033[0m\n' "$*"; }
say "1/5 Finding your billing account"
BILL=$(gcloud billing accounts list --filter=open=true --format='value(name)' | head -1)
if [ -z "$BILL" ]; then
  echo "No billing account yet. Open https://console.cloud.google.com/billing/create , add it, then paste the command again."; exit 1
fi
PROJECT=$(gcloud projects list --filter='name=play-along-reader' --format='value(projectId)' | head -1)
if [ -z "$PROJECT" ]; then
  PROJECT="play-along-reader-$(date +%s | tail -c 7)"
  say "2/5 Making the project $PROJECT"
  gcloud projects create "$PROJECT" --name=play-along-reader --quiet
else
  say "2/5 Using the project $PROJECT"
fi
gcloud config set project "$PROJECT" --quiet >/dev/null
gcloud billing projects link "$PROJECT" --billing-account="$BILL" --quiet >/dev/null
say "3/5 Turning on Cloud Run and Cloud Build (takes a minute)"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com --quiet
PN=$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')
gcloud projects add-iam-policy-binding "$PROJECT" --member="serviceAccount:$PN-compute@developer.gserviceaccount.com" --role=roles/run.builder --condition=None --quiet >/dev/null 2>&1 || true
say "4/5 Building and starting the score reader (about 10 minutes)"
rm -rf ~/play-along-reader && git clone -q --depth 1 https://github.com/villaincellist/play-along ~/play-along-reader
gcloud run deploy score-reader --source ~/play-along-reader/scorereader --region "$REGION" --allow-unauthenticated \
  --memory 8Gi --cpu 4 --concurrency 2 --max-instances 1 --min-instances 0 --timeout 600 --cpu-boost \
  --set-env-vars "DAILY_PAGES=$DAILY_PAGES,ALLOW_ORIGINS=https://villaincellist.github.io" --quiet
URL=$(gcloud run services describe score-reader --region "$REGION" --format='value(status.url)')
say "5/5 Checking it"
curl -fsS "$URL/health" && echo
printf '\n\033[1;32mDone. Your score reader address is:\n%s\033[0m\n\nCopy this address and send it to Claude.\n' "$URL"
