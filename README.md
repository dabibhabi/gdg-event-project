# gdg-event-project

Minimal Python HTTP function for Google Cloud Functions (2nd gen), built for a GDG event demo.

## Run locally

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt pytest
pytest -q
functions-framework --target=hello --port=8080
```

In another terminal:

```bash
curl "http://localhost:8080/?name=GDG"
curl -X POST -H "Content-Type: application/json" -d '{"name":"Ada"}' http://localhost:8080/
```

## Deploy

The commit tracker (`track_commit`) deploys private, behind IAM, with secrets in Secret Manager and keyless GitHub sign-in. One script sets it all up in a fresh project; preview it first:

```bash
DRY_RUN=1 GITHUB_REPO=dabibhabi/score bash scripts/setup_lab.sh
```

Full walkthrough: [TUTORIAL.md](TUTORIAL.md). Design: [docs/system-design.md](docs/system-design.md).
