#!/usr/bin/env bash
# Sets up the commit tracker on a Cloud Run function (a Cloud Run service built from
# source with a function entry point), in your own project or a Skills Boost lab.
# Re-runnable: existing resources are reused; an existing service gets a new revision.
#
# Run from the repo root (on your Mac with gcloud, or in Cloud Shell):
#   gcloud config set project YOUR_PROJECT_ID
#   GITHUB_REPO=dabibhabi/score bash scripts/setup_lab.sh
# Preview every command without changing anything:
#   DRY_RUN=1 GITHUB_REPO=dabibhabi/score bash scripts/setup_lab.sh
set -euo pipefail

GITHUB_REPO="${GITHUB_REPO:?set GITHUB_REPO, e.g. dabibhabi/score}"
REGION="${REGION:-europe-west1}"
SERVICE="${SERVICE:-discord-notification-bot}"
ENTRY_POINT="track_commit"
BASE_IMAGE="${BASE_IMAGE:-python312}"
POOL="github-pool"
PROVIDER="github-provider"
RUNTIME_SA_NAME="track-commit-runtime"
CALLER_SA_NAME="tracker-invoker"
DRY_RUN="${DRY_RUN:-0}"
GEMINI_MODEL="${GEMINI_MODEL:-gemini-3.5-flash-lite}"  # writes the Discord roast; rules take over if it fails

if [[ ! "$GITHUB_REPO" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]]; then
  echo "GITHUB_REPO must look like owner/repo" >&2; exit 1
fi

run() {
  echo "+ $*"
  if [[ "$DRY_RUN" != "1" ]]; then "$@"; fi
}
# exists <cmd...>: true if a describe command succeeds (always false in dry run).
exists() {
  [[ "$DRY_RUN" != "1" ]] && "$@" >/dev/null 2>&1
}

if [[ "$DRY_RUN" == "1" ]]; then
  PROJECT_ID="${PROJECT_ID:-demo-project}"
  PROJECT_NUMBER="123456789"
else
  PROJECT_ID="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null)}"
  [[ -n "$PROJECT_ID" ]] || { echo "No project set: gcloud config set project PROJECT_ID" >&2; exit 1; }
  PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"
fi
RUNTIME_SA="${RUNTIME_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
CALLER_SA="${CALLER_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
echo "Project: $PROJECT_ID ($PROJECT_NUMBER), region: $REGION, repo: $GITHUB_REPO"

echo "== 1/6 Enable APIs"
run gcloud services enable cloudbuild.googleapis.com run.googleapis.com \
  artifactregistry.googleapis.com logging.googleapis.com secretmanager.googleapis.com \
  iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com aiplatform.googleapis.com \
  --project="$PROJECT_ID"

echo "== 2/6 Service accounts: one runs the function, one may call it"
created=0
for sa in "$RUNTIME_SA_NAME" "$CALLER_SA_NAME"; do
  if ! exists gcloud iam service-accounts describe "${sa}@${PROJECT_ID}.iam.gserviceaccount.com" --project="$PROJECT_ID"; then
    run gcloud iam service-accounts create "$sa" --project="$PROJECT_ID"
    created=1
  fi
done
# New service accounts take a few seconds before IAM bindings can name them.
if [[ "$created" == "1" && "$DRY_RUN" != "1" ]]; then sleep 20; fi

echo "== 3/6 Secrets in Secret Manager (readable only by the runtime account)"
add_secret() {  # add_secret <name> <value>
  if ! exists gcloud secrets describe "$1" --project="$PROJECT_ID"; then
    run gcloud secrets create "$1" --replication-policy=automatic --project="$PROJECT_ID"
  fi
  echo "+ gcloud secrets versions add $1 --data-file=- (value hidden)"
  if [[ "$DRY_RUN" != "1" ]]; then
    printf '%s' "$2" | gcloud secrets versions add "$1" --data-file=- --project="$PROJECT_ID" >/dev/null
  fi
  run gcloud secrets add-iam-policy-binding "$1" --project="$PROJECT_ID" \
    --member="serviceAccount:${RUNTIME_SA}" --role=roles/secretmanager.secretAccessor
}
if [[ "$DRY_RUN" == "1" ]]; then
  TRACKER_TOKEN="dry-run-token"; DISCORD_WEBHOOK_URL="https://discord.example/webhook"
else
  TRACKER_TOKEN="${TRACKER_TOKEN:-$(openssl rand -hex 32)}"
  if [[ -z "${DISCORD_WEBHOOK_URL:-}" ]]; then
    read -r -s -p "Paste the Discord webhook URL (hidden): " DISCORD_WEBHOOK_URL; echo
  fi
  DISCORD_WEBHOOK_URL="$(printf '%s' "$DISCORD_WEBHOOK_URL" | tr -d '[:space:]')"
  if [[ ! "$DISCORD_WEBHOOK_URL" =~ ^https://(discord\.com|discordapp\.com)/api/webhooks/ ]]; then
    echo "That doesn't look like a Discord webhook URL (https://discord.com/api/webhooks/...). Nothing stored." >&2
    exit 1
  fi
fi
add_secret tracker-token "$TRACKER_TOKEN"
add_secret discord-webhook "$DISCORD_WEBHOOK_URL"

# The roast calls Gemini as the runtime account. Vertex AI has no per-model grant, so this is the one project role.
run gcloud projects add-iam-policy-binding "$PROJECT_ID" --condition=None \
  --member="serviceAccount:${RUNTIME_SA}" --role=roles/aiplatform.user

echo "== 4/6 Deploy $SERVICE: private, runs as its own account, secrets from Secret Manager"
run gcloud run deploy "$SERVICE" --source=. --function="$ENTRY_POINT" --base-image="$BASE_IMAGE" \
  --region="$REGION" --project="$PROJECT_ID" \
  --no-allow-unauthenticated --invoker-iam-check --service-account="$RUNTIME_SA" \
  --set-secrets="TRACKER_TOKEN=tracker-token:latest,DISCORD_WEBHOOK_URL=discord-webhook:latest" \
  --update-env-vars="GEMINI_MODEL=${GEMINI_MODEL}"
# A service first made with "Allow public access" may still carry an allUsers binding.
echo "+ gcloud run services remove-iam-policy-binding $SERVICE --member=allUsers --role=roles/run.invoker (if present)"
if [[ "$DRY_RUN" != "1" ]]; then
  gcloud run services remove-iam-policy-binding "$SERVICE" --region="$REGION" --project="$PROJECT_ID" \
    --member=allUsers --role=roles/run.invoker >/dev/null 2>&1 || true
fi

echo "== 5/6 Only the caller account may invoke (roles/run.invoker)"
run gcloud run services add-iam-policy-binding "$SERVICE" --region="$REGION" \
  --project="$PROJECT_ID" --member="serviceAccount:${CALLER_SA}" --role=roles/run.invoker

echo "== 6/6 Workload Identity Federation: only $GITHUB_REPO may act as the caller"
if ! exists gcloud iam workload-identity-pools describe "$POOL" --location=global --project="$PROJECT_ID"; then
  run gcloud iam workload-identity-pools create "$POOL" --location=global \
    --display-name="GitHub Actions" --project="$PROJECT_ID"
fi
if ! exists gcloud iam workload-identity-pools providers describe "$PROVIDER" \
    --workload-identity-pool="$POOL" --location=global --project="$PROJECT_ID"; then
  run gcloud iam workload-identity-pools providers create-oidc "$PROVIDER" \
    --workload-identity-pool="$POOL" --location=global --project="$PROJECT_ID" \
    --issuer-uri="https://token.actions.githubusercontent.com" \
    --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository" \
    --attribute-condition="assertion.repository == '${GITHUB_REPO}'"
fi
POOL_ID="projects/${PROJECT_NUMBER}/locations/global/workloadIdentityPools/${POOL}"
run gcloud iam service-accounts add-iam-policy-binding "$CALLER_SA" --project="$PROJECT_ID" \
  --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/${POOL_ID}/attribute.repository/${GITHUB_REPO}"

if [[ "$DRY_RUN" == "1" ]]; then
  URL="https://${SERVICE}-xxxx.a.run.app"
else
  URL="$(gcloud run services describe "$SERVICE" --region="$REGION" --project="$PROJECT_ID" \
    --format='value(status.url)')"
fi

cat <<EOF

Done. Set these on GitHub from your own machine. The token goes straight from Secret Manager, never on screen.

gh variable set TRACKER_URL -R $GITHUB_REPO --body "$URL"
gh variable set WIF_PROVIDER -R $GITHUB_REPO --body "${POOL_ID}/providers/${PROVIDER}"
gh variable set WIF_SERVICE_ACCOUNT -R $GITHUB_REPO --body "$CALLER_SA"
gcloud secrets versions access latest --secret=tracker-token --project=$PROJECT_ID | gh secret set TRACKER_TOKEN -R $GITHUB_REPO

EOF
if [[ "$DRY_RUN" != "1" ]]; then
  code="$(curl -s -o /dev/null -w '%{http_code}' -X POST "$URL")"
  echo "Unauthenticated call returned $code (expect 403)."
  [[ "$code" == "403" ]] || { echo "WARNING: the service still answers without sign-in." >&2; exit 1; }
fi
