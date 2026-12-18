#!/usr/bin/env bash
# Puts the play-along score scanner on Google Cloud Run (free tier). Paste into Google Cloud Shell:
#   curl -fsSL https://raw.githubusercontent.com/villaincellist/play-along/main/omr/cloudrun.sh | bash
set -euo pipefail
REGION=us-central1
say(){ printf '\n\033[1;34m== %s\033[0m\n' "$*"; }
say "1/5 Finding your billing account"
BILL=$(gcloud billing accounts list --filter=open=true --format='value(name)' | head -1)
if [ -z "$BILL" ]; then
  echo "No billing account yet. Open https://console.cloud.google.com/billing/create , add it, then paste the command again."; exit 1
fi
PROJECT=$(gcloud projects list --filter='name=play-along-scanner' --format='value(projectId)' | head -1)
if [ -z "$PROJECT" ]; then
  PROJECT="play-along-scanner-$(date +%s | tail -c 7)"
  say "2/5 Making the project $PROJECT"
  gcloud projects create "$PROJECT" --name=play-along-scanner --quiet
else
  say "2/5 Using the project $PROJECT"
fi
gcloud config set project "$PROJECT" --quiet >/dev/null
gcloud billing projects link "$PROJECT" --billing-account="$BILL" --quiet >/dev/null
say "3/5 Turning on Cloud Run and Cloud Build (takes a minute)"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com --quiet
PN=$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')
gcloud projects add-iam-policy-binding "$PROJECT" --member="serviceAccount:$PN-compute@developer.gserviceaccount.com" --role=roles/run.builder --condition=None --quiet >/dev/null 2>&1 || true
say "4/5 Building and starting the scanner (about 5 minutes)"
rm -rf ~/play-along-omr && git clone -q --depth 1 https://github.com/villaincellist/play-along ~/play-along-omr
gcloud run deploy omr --source ~/play-along-omr/omr --region "$REGION" --allow-unauthenticated \
  --memory 4Gi --cpu 2 --concurrency 1 --max-instances 1 --min-instances 0 --timeout 300 --quiet
URL=$(gcloud run services describe omr --region "$REGION" --format='value(status.url)')
say "5/5 Checking it"
curl -fsS "$URL/" && echo
printf '\n\033[1;32mDone. Your scanner address is:\n%s\033[0m\n\nSend this address to Claude, or open this link on your iPad:\nhttps://villaincellist.github.io/play-along/#omr=%s\n' "$URL" "$URL"
