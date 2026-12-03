# System Design: Commit Tracker

Every push to [dabibhabi/score](https://github.com/dabibhabi/score) runs a GitHub Actions job that signs in to Google without a stored key and sends the pushed commits to a private Cloud Function. Google's IAM lets only one service account call it; the function then checks a shared token and writes one structured log entry per commit to Cloud Logging, then posts one summary message per push to a Discord channel webhook.

```mermaid
graph LR
  Dev[Developer] -->|git push| GH[GitHub: dabibhabi/score]
  GH -->|push event| GHA[GitHub Actions: commit-tracker.yml]
  GHA -->|OIDC| WIF[Workload Identity Federation]
  WIF -->|Google ID token as tracker-invoker| IAM{IAM: run.invoker}
  IAM -->|403| NO1[rejected]
  IAM -->|POST JSON + X-Tracker-Token| CF[Cloud Run function discord-notification-bot, entry track_commit]
  CF -->|401| NO2[rejected]
  SM[Secret Manager] -.->|TRACKER_TOKEN, DISCORD_WEBHOOK_URL| CF
  CF -->|one JSON line per commit| LOG[Cloud Logging]
  CF -->|one message per push| DC[Discord #commits webhook]
  You[You] -->|gcloud logs read / Logs Explorer| LOG
```

## Components

| Part | Where | Job |
|------|-------|-----|
| Workflow | `score/.github/workflows/commit-tracker.yml` | On every push, gets a Google ID token via `google-github-actions/auth@v3`, builds a small JSON payload with `jq` and POSTs it |
| Identity | Workload Identity pool `github-pool` | Trusts only GitHub runs of `dabibhabi/score`; they act as `tracker-invoker` |
| Setup | [scripts/setup_lab.sh](../scripts/setup_lab.sh) | Secures and deploys `discord-notification-bot` (europe-west1); `DRY_RUN=1` previews |
| Function | [main.py](../main.py) `track_commit` | Rejects non-POST (405), bad token (401), bad body (400); logs each commit |
| Chat | Discord channel webhook | One message per push, up to 10 commits listed, then one roast line from Gemini on Vertex AI (rule-based if Gemini fails); mentions disabled |
| Store | Cloud Logging | Keeps entries 30 days by default; searchable by field |

## Payload

```json
{
  "repo": "dabibhabi/score",
  "ref": "refs/heads/master",
  "pusher": "dabibhabi",
  "commits": [
    {"id": "d4e514b...", "message": "create database interface", "author": "dabibhabi", "timestamp": "...", "url": "..."}
  ]
}
```

`author` is the GitHub login (`.author.username`), falling back to the git name only for commits with no linked account.

## Security

| Layer | Control | Failure |
|---|---|---|
| Who may call | Deployed with `--no-allow-unauthenticated --invoker-iam-check`, `allUsers` binding removed; only `tracker-invoker` has `roles/run.invoker` | 403, before any code runs |
| Keyless sign-in | GitHub OIDC token → Workload Identity Federation, attribute condition `assertion.repository == 'dabibhabi/score'` | Auth step fails in Actions |
| Shared secret | `X-Tracker-Token` compared with `hmac.compare_digest` | 401 |
| Secrets at rest | `TRACKER_TOKEN`, `DISCORD_WEBHOOK_URL` in Secret Manager; only `track-commit-runtime` has `secretAccessor` | Function can't start |
| Runtime identity | Function runs as `track-commit-runtime`, not the default compute account | — |

- No service-account key file exists anywhere. GitHub stores the token as a repo secret; the pool, account and URL are plain repo variables.
- Commit text can't ping `@everyone` because `allowed_mentions` is empty.
- A Discord failure is logged as `discord_failed` and does not fail the GitHub job.
- `score` is public. Fork PRs get no secrets and no OIDC token for this pool, and the workflow runs on `push` only.

## Setup

Step by step, with a check after each part: [TUTORIAL.md](../TUTORIAL.md).

## Limits

- shortcut: Cloud Logging is the only store, kept 30 days by default. If you need history, totals or a dashboard, write to Firestore or BigQuery instead.
- GitHub sends at most 2048 commits per push event; huge pushes get cut off.
- Deleting a branch also fires `push` with an empty commit list; the function logs nothing and returns `{"received": 0}`.
