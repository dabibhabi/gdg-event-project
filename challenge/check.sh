#!/usr/bin/env bash
# Checks a Cloud Run function against the challenge rules and prints PASS/FAIL per rule.
# Reads settings only; the one call it makes is an unauthenticated request to the function's URL.
#
# Usage (Cloud Shell or any machine with gcloud signed in to your project):
#   bash check.sh SERVICE REGION
#   bash check.sh my-fn europe-west1
set -uo pipefail

SERVICE="${1:?usage: bash check.sh SERVICE REGION}"
REGION="${2:?usage: bash check.sh SERVICE REGION}"
PROJECT="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null)}"
[[ -n "$PROJECT" ]] || { echo "No project set: gcloud config set project PROJECT_ID" >&2; exit 2; }

pass=0; fail=0
ok()  { echo "PASS  $1"; pass=$((pass + 1)); }
bad() { echo "FAIL  $1"; echo "      fix: $2"; fail=$((fail + 1)); }

desc() { gcloud run services describe "$SERVICE" --region="$REGION" --project="$PROJECT" --format="$1" 2>/dev/null; }
URL="$(desc 'value(status.url)')"
[[ -n "$URL" ]] || { echo "Service $SERVICE not found in $REGION ($PROJECT)." >&2; exit 2; }
echo "Checking $SERVICE in $REGION ($PROJECT)"; echo

# 1. Own identity, not the default compute account
SA="$(desc 'value(spec.template.spec.serviceAccountName)')"
if [[ -z "$SA" || "$SA" == *-compute@developer.gserviceaccount.com ]]; then
  bad "1 Runs as its own service account (now: ${SA:-default compute})" \
      "create one service account for this function and pick it under Security > Service account"
else
  ok "1 Runs as its own service account ($SA)"
fi

# 2. That account holds no broad project roles (log/metric writers are fine)
ROLES="$(gcloud projects get-iam-policy "$PROJECT" --flatten='bindings[].members' \
  --filter="bindings.members:serviceAccount:$SA" --format='value(bindings.role)' 2>/dev/null \
  | grep -v -E '^roles/(logging\.logWriter|monitoring\.metricWriter)$' || true)"
if [[ -n "$SA" && "$SA" != *-compute@developer.gserviceaccount.com && -z "$ROLES" ]]; then
  ok "2 No project-wide roles on that account"
else
  bad "2 No project-wide roles on that account (found: $(echo ${ROLES:-default account} | tr '\n' ' '))" \
      "remove project roles; grant access on the one secret instead"
fi

# 3. Private: no public invoker, IAM check on
POLICY="$(gcloud run services get-iam-policy "$SERVICE" --region="$REGION" --project="$PROJECT" \
  --flatten='bindings[].members' --format='value(bindings.role,bindings.members)' 2>/dev/null)"
IAM_OFF="$(desc 'value(metadata.annotations."run.googleapis.com/invoker-iam-disabled")')"
if echo "$POLICY" | grep -q -E 'allUsers|allAuthenticatedUsers' || [[ "$IAM_OFF" == "true" ]]; then
  bad "3 Requires authentication" "pick Require authentication with IAM, remove allUsers from the invoker role"
else
  ok "3 Requires authentication"
fi

# 4. Exactly the callers you chose: at least one, and only service accounts
INVOKERS="$(echo "$POLICY" | awk '$1=="roles/run.invoker"{print $2}')"
if [[ -z "$INVOKERS" ]]; then
  bad "4 One caller account has roles/run.invoker" "Security > Permissions: grant Cloud Run Invoker to one caller service account"
elif echo "$INVOKERS" | grep -q -v '^serviceAccount:'; then
  bad "4 Only service accounts may invoke (found: $(echo $INVOKERS))" "give run.invoker to a caller service account, not users or groups"
else
  ok "4 Callers: $(echo $INVOKERS | sed 's/serviceAccount://g')"
fi

# 5. Secret from Secret Manager, readable by this account on that secret only
SECRETS="$(desc 'value(spec.template.spec.containers[0].env[].valueFrom.secretKeyRef.name)' | tr ';,' '\n\n' | sed '/^$/d')"
PLAIN="$(desc 'value(spec.template.spec.containers[0].env[].name)' | tr ';,' '\n\n' \
  | grep -i -E 'TOKEN|SECRET|KEY|PASSWORD|WEBHOOK' || true)"
LEAKY=""
for n in $PLAIN; do
  v="$(desc "value(spec.template.spec.containers[0].env.filter(name=$n).value)" 2>/dev/null)"
  [[ -n "$v" ]] && LEAKY="$LEAKY $n"
done
if [[ -z "$SECRETS" ]]; then
  bad "5 Reads a secret from Secret Manager" "Containers > Variables & Secrets > Reference a secret"
elif [[ -n "$LEAKY" ]]; then
  bad "5 No secret values in plain env vars (found:$LEAKY)" "move them to Secret Manager and reference them"
else
  missing=""
  for s in $SECRETS; do
    gcloud secrets get-iam-policy "$s" --project="$PROJECT" --flatten='bindings[].members' \
      --filter="bindings.role=roles/secretmanager.secretAccessor AND bindings.members:serviceAccount:$SA" \
      --format='value(bindings.role)' 2>/dev/null | grep -q . || missing="$missing $s"
  done
  if [[ -n "$missing" ]]; then
    bad "5 Account can read its secret (no access on:$missing)" "secret > Permissions > Grant access: Secret Manager Secret Accessor"
  else
    ok "5 Secret from Secret Manager: $(echo $SECRETS)"
  fi
fi

# 6. Scaling capped
MAX="$(desc 'value(spec.template.metadata.annotations."autoscaling.knative.dev/maxScale")')"
[[ -z "$MAX" ]] && MAX="$(desc 'value(metadata.annotations."run.googleapis.com/maxScale")')"
if [[ -n "$MAX" && "$MAX" -le 10 ]]; then
  ok "6 Max instances capped at $MAX"
else
  bad "6 Max instances capped at 10 or fewer (now: ${MAX:-no cap})" "Service scaling > Maximum number of instances"
fi

# 7. The door is really locked
CODE="$(curl -s -o /dev/null -w '%{http_code}' -X POST "$URL")"
if [[ "$CODE" == "403" || "$CODE" == "401" ]]; then
  ok "7 Anonymous call refused ($CODE)"
else
  bad "7 Anonymous call refused (got $CODE)" "the function answers without sign-in: see rule 3"
fi

echo; echo "$pass passed, $fail failed"
[[ "$fail" -eq 0 ]] && echo "Just enough permission. Post this in Discord!"
exit $(( fail > 0 ))
