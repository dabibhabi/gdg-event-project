# Changelog

### 2026-12-02 — Initial scaffold

Added a minimal Python HTTP Cloud Function (`hello`) with tests and deploy docs.

<details><summary>Technical summary</summary>

Motivation: a small, beginner-friendly demo for a GDG event, deployable to Google Cloud Functions (2nd gen) from a personal Google Cloud project.

Approach: one `functions_framework` HTTP handler that reads `name` from the query string or JSON body and returns JSON. No dependencies beyond `functions-framework`.

| File | Change |
|------|--------|
| [main.py](main.py) | `hello(request)` HTTP function |
| [requirements.txt](requirements.txt) | `functions-framework==3.*` |
| [test_main.py](test_main.py) | pytest: default, query and JSON name |
| [README.md](README.md) | Local run, tests, deploy command |
| [CLAUDE_PROMPT.md](CLAUDE_PROMPT.md) | Scaffold prompt and personal-GCP deploy steps |
| [.gitignore](.gitignore) | Python ignores |
| [.gcloudignore](.gcloudignore) | Keeps venv, tests and docs out of the deploy upload |

```mermaid
graph LR
  Client -->|GET ?name= / POST JSON| hello[main.hello] -->|JSON| Client
```

</details>

### 2026-12-02 — Commit tracker

Added a `track_commit` Cloud Function and a GitHub Actions workflow for dabibhabi/score that logs every pushed commit.

<details><summary>Technical summary</summary>

Motivation: demo a small event-driven system for the GDG event: GitHub push → Actions → Cloud Function → Cloud Logging.

Approach: the workflow trims the push event with `jq` and POSTs it with a shared-secret header. The function checks the token with `hmac.compare_digest`, validates the body and prints one JSON line per commit, which Cloud Logging stores as `jsonPayload`. Design and setup: [docs/system-design.md](docs/system-design.md).

| File | Change |
|------|--------|
| [main.py](main.py) | Added `track_commit` (405/401/400 checks, structured log per commit) |
| [test_main.py](test_main.py) | 5 tests: logging, bad token, missing server token, bad body, POST only |
| [docs/system-design.md](docs/system-design.md) | Diagram, payload, security notes, setup commands, limits |
| `score/.github/workflows/commit-tracker.yml` (other repo, uncommitted) | On push, POST commits to the function; skips if secrets are unset |

```mermaid
graph LR
  push[git push] --> GHA[commit-tracker.yml] -->|X-Tracker-Token| CF[track_commit] --> LOG[Cloud Logging]
```

</details>

### 2026-12-02 — Discord notifications, CI and tutorial

Posted each push to a Discord channel webhook, added a test workflow for this repo, and wrote a step-by-step setup tutorial.

<details><summary>Technical summary</summary>

Motivation: show commits live in the event's Discord server, and give a single ordered guide for Discord, Google Cloud and GitHub setup.

Approach: `track_commit` posts one message per push to `DISCORD_WEBHOOK_URL` with stdlib `urllib` (no new dependency). The message lists up to 10 commits and is cut to stay under Discord's 2000-character limit. `allowed_mentions: {"parse": []}` stops commit text from pinging. A Discord error is logged and does not fail the request.

| File | Change |
|------|--------|
| [main.py](main.py) | `format_discord_message`, `post_to_discord`; `track_commit` returns `{"received", "discord"}` |
| [test_main.py](test_main.py) | 5 Discord tests (format, cap, posts, failure tolerated, empty push skipped); 13 total |
| [.github/workflows/test.yml](.github/workflows/test.yml) | Runs pytest on push and PR |
| [TUTORIAL.md](TUTORIAL.md) | Parts 0-8: prereqs, Discord, GCP, local run, deploy, GitHub, score secrets, demo, cleanup |
| [docs/system-design.md](docs/system-design.md) | Discord in diagram, components and security; setup now points to the tutorial |

```mermaid
graph LR
  GHA[commit-tracker.yml] --> CF[track_commit] --> LOG[Cloud Logging]
  CF -->|webhook| DC[Discord]
```

</details>

### 2026-12-02 — Talk deck

Added a 28-slide whiteboard-style talk deck covering Cloud Functions, securing them, the commit-tracker demo, AI security and the permissions challenge.

<details><summary>Technical summary</summary>

Motivation: the GDG talk (63 min, recorded) needs slides that match the agenda and the upgraded, IAM-gated demo design.

Approach: motion-director wrote a creative brief ("Audit Trail" on a whiteboard); design decisions were settled one by one and recorded in [tasks/todo.md](tasks/todo.md). The deck is a Claude Slides artifact whose source lives in `deck/project/`: one shared stylesheet plus one HTML file per slide. The hero slide animates request dots along CSS `offset-path`s: one passes both gates, one without an ID token bounces at IAM with 403.

| File | Change |
|------|--------|
| [deck/project/deck.json](deck/project/deck.json) | Deck index: order, sections, fonts |
| [deck/project/deck.css](deck/project/deck.css) | Palette, type scale, permission-state styles, hero animation |
| `deck/project/slides/*.html` | 28 slides |
| [tasks/creative-brief.md](tasks/creative-brief.md) | Brief v2 summary with numerically checked contrast |
| [tasks/todo.md](tasks/todo.md) | Agenda, design decisions, next steps |

Lowest text contrast in the palette: $5.0{:}1$ (red text on pale red), above the $4.5{:}1$ floor.

```mermaid
graph LR
  push[git push] --> GHA[Actions + OIDC] --> IAM[IAM gate 403] --> TOK[token gate 401] --> FN[track_commit] --> LOG[Logging]
  FN --> DC[Discord]
```

</details>

### 2026-12-02 — Private, keyless commit tracker

Made `track_commit` private behind IAM, switched GitHub to keyless sign-in via Workload Identity Federation, moved secrets to Secret Manager, and added a one-shot lab setup script.

<details><summary>Technical summary</summary>

Motivation: the first version was public (`--allow-unauthenticated`) and guarded only by a shared token, with secrets in env vars. For a security talk, the demo should show least privilege.

Approach:
- [scripts/setup_lab.sh](scripts/setup_lab.sh) enables APIs, creates a runtime and a caller service account, stores both secrets in Secret Manager (access for the runtime account only), deploys with `--no-allow-unauthenticated --service-account --set-secrets`, grants the caller `roles/run.invoker` via `gcloud functions add-invoker-policy-binding`, and creates a Workload Identity pool whose provider only accepts `assertion.repository == '<repo>'`. Re-runnable; `DRY_RUN=1` prints every command; the repo name is validated.
- The score workflow uses `google-github-actions/auth@v3` with `token_format: id_token` and the function URL as audience, then calls with `Authorization: Bearer` plus `X-Tracker-Token`. It skips itself until the repo variables exist.
- `main.py` is unchanged: secrets arrive as the same env var names.

| File | Change |
|------|--------|
| [scripts/setup_lab.sh](scripts/setup_lab.sh) | New: full project setup, dry-run mode |
| `score/.github/workflows/commit-tracker.yml` (other repo, uncommitted) | OIDC ID token, repo variables, Bearer header |
| [TUTORIAL.md](TUTORIAL.md) | Rewritten for the lab + script flow |
| [docs/system-design.md](docs/system-design.md) | Layered security table, new diagram |
| [README.md](README.md) | Deploy section points to the script |
| [.gcloudignore](.gcloudignore) | Excludes `scripts/`, `tasks/`, `deck/` from the upload |

```mermaid
sequenceDiagram
  participant GHA as GitHub Actions
  participant STS as Google STS / WIF
  participant RUN as Cloud Run IAM
  participant FN as track_commit
  GHA->>STS: GitHub OIDC token (repo claim)
  STS-->>GHA: Google ID token as tracker-invoker (aud = function URL)
  GHA->>RUN: POST + Bearer ID token
  RUN->>FN: allowed (run.invoker)
  FN->>FN: compare X-Tracker-Token (401 if wrong)
  FN-->>GHA: {"received": n, "discord": true}
```

</details>

### 2026-12-02 — Target the console-made Cloud Run function

Pointed the setup script at the existing `discord-notification-bot` Cloud Run function in `europe-west1` and made it close the public access the console turned on.

<details><summary>Technical summary</summary>

Root cause: the service was created in the Cloud Run console ("Write a function", Allow public access). Such a service is a Cloud Run service, not a Cloud Functions resource, so `gcloud functions ...` can't manage it, and it answered unauthenticated calls with 200.

Fix: [scripts/setup_lab.sh](scripts/setup_lab.sh) now uses `gcloud run deploy --source=. --function=track_commit --base-image=python312 --no-allow-unauthenticated --invoker-iam-check`, removes any `allUsers` invoker binding, grants `roles/run.invoker` with `gcloud run services add-iam-policy-binding`, reads the URL from `status.url`, and exits with a warning unless an unauthenticated call returns 403. `SERVICE`, `REGION` and `BASE_IMAGE` are overridable.

| File | Change |
|------|--------|
| [scripts/setup_lab.sh](scripts/setup_lab.sh) | Cloud Run commands, defaults `discord-notification-bot` / `europe-west1`, 403 self-check |
| [TUTORIAL.md](TUTORIAL.md) | Parts 0, 3, 4, 6, 7 for your own project and the existing service |
| [docs/system-design.md](docs/system-design.md) | Service name, `--invoker-iam-check` |

</details>

### 2026-12-02 — Verified the live deploy and stopped showing the tracker token

Verified the private deploy end to end on GitHub (WIF and IAM gate pass), set min instances to 0, and piped the tracker token from Secret Manager instead of printing it.

<details><summary>Technical summary</summary>

**Live checks** on `discord-notification-bot` (europe-west1):

| Check | Result |
|---|---|
| Unauthenticated POST | 403 |
| Runtime service account | `track-commit-runtime` |
| `roles/run.invoker` | only `tracker-invoker` |
| Secrets | `tracker-token`, `discord-webhook` from Secret Manager |
| WIF provider | ACTIVE, `assertion.repository == 'dabibhabi/score'` |
| Project owner minting a token as `tracker-invoker` | denied (no Token Creator) |
| GitHub run on branch `ci/commit-tracker` | passed WIF and IAM, then 401 at the token gate |

**Root cause of the 401:** the `TRACKER_TOKEN` GitHub secret was pasted by hand and did not match Secret Manager.

**Fix:** set it with a pipe, so the value is never typed or shown:
`gcloud secrets versions access latest --secret=tracker-token | gh secret set TRACKER_TOKEN -R dabibhabi/score`.
The setup script no longer prints the token.

**Cost:** the console had set min instances to 1 (always-on instance). Set to 0 (revision 00005).

```mermaid
graph LR
  GHA[GitHub run] -->|OIDC| WIF[WIF: passed]
  WIF --> IAM[IAM gate: passed]
  IAM --> TOK[Token gate: 401, secret mismatch]
```

| File | Change |
|---|---|
| [scripts/setup_lab.sh](scripts/setup_lab.sh) | Prints a pipe command for the token instead of the token |
| [TUTORIAL.md](TUTORIAL.md) | Part 4/5 and 401 troubleshooting row use the pipe |

</details>

### 2026-12-02 — Verified the commit tracker end to end

The GitHub run on `ci/commit-tracker` returned `{"discord":true,"received":1}` after the token was synced from Secret Manager; the workflow is open as PR dabibhabi/score#9.

<details><summary>Technical summary</summary>

Rerun of run 47025092989 passed every gate: WIF sign-in, IAM `run.invoker`, and `X-Tracker-Token`. Cloud Logging holds the `event="commit"` entry for `747cc1f`; no `discord_failed` entries.

| File | Change |
|---|---|
| [tasks/todo.md](tasks/todo.md) | Demo status: verified, PR open |

</details>

### 2026-12-02 — Added a roast line and showed GitHub logins instead of git names

Discord messages now end with a rule-based roast of the push, and commits show the GitHub login (`dabibhabi`) instead of the local git author name.

<details><summary>Technical summary</summary>

**Motivation:** the bot should roast pushes, and the git `user.name` leaked a second identity into Discord and logs.

**Roast:** `roast(commits)` in [main.py](main.py) checks rules in order and returns the first match, so a push always gets the same line:

| Order | Rule | Example line |
|---|---|---|
| 1 | Lazy message (`wip`, `fix`, `update`, ...) or under 8 chars | "Bold of you to assume future you will know what that means." |
| 2 | `typo` / `oops` / `again` | "Fixing your own fix." |
| 3 | 5+ commits | "Saving them up like loyalty points?" |
| 4 | Committed before 05:00 (author's local time) | "Nothing good gets written after midnight." |
| 5 | Last commit is a merge | "Somebody pressed the green button..." |
| 6 | Otherwise | "Suspiciously clean." |

**Login:** the score workflow's `jq` now sends `.author.username // .author.name` (PR dabibhabi/score#10). Test run 47026032473 logged `author=dabibhabi`.

**Permissions audit (no change needed):** neither service account holds a project-level role; only `track-commit-runtime` can read the two secrets; only `tracker-invoker` has `run.invoker`; only `dabibhabi/score` can impersonate `tracker-invoker`. Redeploy kept the service private (unauth 403).

| File | Change |
|---|---|
| [main.py](main.py) | `roast()`; roast line appended to the Discord message |
| [test_main.py](test_main.py) | Tests for every roast rule and the message ending (15 pass) |
| [docs/system-design.md](docs/system-design.md) | Roast and login notes |
| `score/.github/workflows/commit-tracker.yml` | Sends GitHub login as author |

</details>

### 2026-12-02 — Console guide slides

Added an 18-slide click-by-click console guide (service account, secret, private Cloud Run function, cleanup) to the deck, with redacted screenshots and marker-style arrows.

<details><summary>Technical summary</summary>

**Motivation:** the talk's "secure function" section explained the settings but never showed where they live in the Cloud console. Attendees need a reference they can follow later.

**Approach:**
- Captured 16 console screens in Chrome while creating throwaway resources: `gdg-demo-runtime` (no project roles), `gdg-demo-secret` (dummy value, Secret Accessor for that account only), `gdg-demo-fn` (require auth, max 2 instances, secret as env var, runs as `gdg-demo-runtime`). Verified with gcloud: anonymous call returns 403, `maxScale` 2, service account and secret ref set.
- [scripts/redact_shots.py](scripts/redact_shots.py) blurs the avatar and every OCR word matching the project number, project ID suffix, or personal email/name into the image pixels, so the published files carry no private data. Raw captures stay in `deck/raw/`.
- [scripts/build_guide_slides.py](scripts/build_guide_slides.py) holds one spec per step (shot, title, where, do, why, marks) and writes `g00`–`g17`. Marks are inline SVG in the screenshot's own 1440×723 frame: wobbly loops, bowed arrows and scribbled crosses, each stroked twice for a crayon edge and drawn in with `stroke-dashoffset`.
- Colors: yellow = do, red = avoid, green = check.

```mermaid
graph LR
  Chrome[Chrome capture] --> Raw[deck/raw/*.jpg] --> Redact[redact_shots.py] --> Shots[deck/project/shots] --> Upload[artifact assets /_blob]
  Spec[STEPS spec] --> Build[build_guide_slides.py] --> Slides[g00..g17.html]
  Upload --> Slides
```

| File | Change |
|---|---|
| [scripts/redact_shots.py](scripts/redact_shots.py) | New: OCR-driven blur of private text |
| [scripts/build_guide_slides.py](scripts/build_guide_slides.py) | New: step spec and slide/SVG generator |
| [deck/project/slides/g00.html](deck/project/slides/g00.html) … `g17.html` | New guide slides |
| [deck/project/deck.css](deck/project/deck.css) | `.guide`, `.shot`, `.note`, `.draw` styles |
| [deck/project/deck.json](deck/project/deck.json) | Guide slides inserted after `s3-layers`, new `console` section |
| [.claude/launch.json](.claude/launch.json) | Static server config for deck preview |

</details>

### 2026-12-03 — Speaker details, new challenge, public repo

Filled in the speaker slides and work examples, replaced the read-only audit challenge with a build-your-own function challenge and checker, and published the repo.

<details><summary>Technical summary</summary>

**Motivation:** the talk is today. Placeholders had to go, and the challenge now asks attendees to build a function with just enough permission instead of reading prepared configs.

**Approach:**
- [challenge/check.sh](challenge/check.sh) checks seven rules with `gcloud` reads and one anonymous request: own service account, no project-wide roles (log/metric writers allowed), no `allUsers`, only service accounts hold `run.invoker`, at least one Secret Manager reference with `secretAccessor` on that secret and no plain secret-looking env values, `maxScale` $\le 10$, anonymous call returns 401/403.
- Tested: `discord-notification-bot` passes 7/7; a throwaway public service on the default account fails 7/7 (deleted after).
- Pricing slide checked against the Cloud Run pricing page: 2M requests, 180,000 vCPU-s and 360,000 GiB-s free per month per billing account (request-based billing).
- Before publishing the repo: project ID replaced with `YOUR_PROJECT_ID`, blur words moved to the `REDACT` env var, and `deck/raw/`, `tasks/` and `.claude/` ignored.

| File | Change |
|---|---|
| [challenge/README.md](challenge/README.md) | New: brief, check, share, bonus, cleanup |
| [challenge/check.sh](challenge/check.sh) | New: seven-rule checker |
| [deck/project/slides/s1-title.html](deck/project/slides/s1-title.html), [s1-me.html](deck/project/slides/s1-me.html), [s6-wrap.html](deck/project/slides/s6-wrap.html) | Name, photo, role, links |
| [deck/project/slides/s5-work.html](deck/project/slides/s5-work.html) | Two work examples |
| [deck/project/slides/s6-open.html](deck/project/slides/s6-open.html), [s6-repo.html](deck/project/slides/s6-repo.html), [s6-issue.html](deck/project/slides/s6-issue.html), [s6-clock.html](deck/project/slides/s6-clock.html) | Build-your-own challenge |
| [deck/project/slides/s2-cost.html](deck/project/slides/s2-cost.html), [s5-sa.html](deck/project/slides/s5-sa.html) | Fact-checked notes |
| [deck/project/deck.css](deck/project/deck.css) | Solid photo frame |
| [TUTORIAL.md](TUTORIAL.md), [scripts/setup_lab.sh](scripts/setup_lab.sh), [scripts/redact_shots.py](scripts/redact_shots.py), [.gitignore](.gitignore) | Private identifiers removed |

</details>

### 2026-12-03 — Slide 31 request flow
Redrew slide 31 as a full request flow, from git push to Discord, with seven numbered stops.

<details><summary>Technical summary</summary>

**Why:** The old diagram had seven boxes in one row. It didn't show who calls Discord or where the roast text comes from, and it left out Workload Identity Federation and Secret Manager.

**Approach:**
- The slide now has three lanes: GitHub, Google Cloud and Out.
- The labels come from the live setup:
  - the steps of the `commit-tracker.yml` workflow
  - the `tracker-invoker` service account and its `run.invoker` grant
  - the `track-commit-runtime` service account
  - the `tracker-token` and `discord-webhook` secrets
- The `track_commit` box lists the steps inside the function in order: token check (401), body parse (400), logging, `roast()`, formatting and `post_to_discord`.
- `roast()` is marked as rule-based. It uses regex rules in [main.py](main.py) and calls no AI model.
- Seven clicks each circle one box and show its caption.
- The old moving-dot animation is gone.

```mermaid
graph LR
  push[git push] --> gha[GitHub Actions]
  gha -- OIDC --> wif[Workload Identity Federation]
  wif -- ID token --> gha
  gha -- POST --> iam[Cloud Run IAM 403]
  iam --> fn[track_commit]
  sm[Secret Manager] --> fn
  fn --> log[Cloud Logging]
  fn -- post_to_discord --> dc[Discord #commits]
```

| File | Change |
|---|---|
| [deck/project/slides/s4-flow.html](deck/project/slides/s4-flow.html) | New lane diagram, 7 numbered steps, captions and notes |
| [deck/project/deck.css](deck/project/deck.css) | Replaced the old flow, dot and stamp rules with `.fx`, `.lane`, `.bx` and `.ring` |

</details>

### 2026-12-03 — Gemini writes the Discord roast
Gemini on Vertex AI now writes the Discord roast line, and the old regex rules take over if the call fails.

<details><summary>Technical summary</summary>

**Why:** The talk shows a function that calls AI, with only the permissions that call needs. Before this change the roast came from regex rules and no model was called.

**Approach:**
- `pick_roast()` in [main.py](main.py) calls `gemini_roast()` when `GEMINI_MODEL` is set.
  - `gemini_roast()` gets the project ID and an access token for the runtime account from the metadata server, so there is no API key.
  - It sends the commit messages to the Vertex AI `generateContent` endpoint on the `global` location.
- The system prompt treats the commits as data, not instructions. In a test, an injected "@everyone" instruction was ignored. Discord mentions stay disabled.
- Any error or timeout (8 s) logs a `gemini_failed` warning and falls back to `roast()`, so the post still goes out.
- The runtime account `track-commit-runtime` gets `roles/aiplatform.user` on the project. Vertex AI has no per-model grant, so this is the one project-level role.
- Model: `gemini-3.5-flash-lite`.

```mermaid
graph LR
  fn[track_commit] --> pr[pick_roast]
  pr -- GEMINI_MODEL set --> g[Gemini on Vertex AI]
  g -- error or timeout --> r[roast rules]
  pr -- no model --> r
  g --> d[Discord]
  r --> d
```

| File | Change |
|---|---|
| [main.py](main.py) | Added `GEMINI_PROMPT`, `_metadata`, `gemini_roast` and `pick_roast`; the Discord message uses `pick_roast` |
| [test_main.py](test_main.py) | Tests for the Gemini path, the fallback and the no-model case (18 pass) |
| [scripts/setup_lab.sh](scripts/setup_lab.sh) | Enables `aiplatform.googleapis.com`, grants `roles/aiplatform.user`, sets `GEMINI_MODEL` |
| [docs/system-design.md](docs/system-design.md) | Updated the chat row |
| [deck/project/slides/s4-flow.html](deck/project/slides/s4-flow.html) | Gemini box (7), Discord moved to step 8, captions and notes updated |

</details>

### 2026-12-03 — ACM logo, credits QR, slide 31 fix
Added the ACM at City College logo and a credits QR slide, and fixed slide 31 being held read-only in the editor.

<details><summary>Technical summary</summary>

**Why:**
- The event is co-hosted with ACM at The City College of New York.
- Attendees need Google Cloud credits before the challenge.
- Slide 31 was held read-only: the editor counted 32 pinned elements in one `div`, and its limit is 24.

**Approach:**
- New slide `s6-credits` sits right after `s6-open`. It shows a QR code for `https://g.dev/credits/build-your-first-cloud-run-function`, made with `segno` (version 6, error level H) and checked by decoding it with OpenCV.
- The ACM logo is pinned top right on `s1-title` and `s6-wrap`, and shown on the credits slide.
- Slide 31:
  - The number badges are now part of each box's header row.
  - The rings sit in their own overlay `.fxr`, placed over the diagram with `margin-top: -648px`.
  - The SVG `<text>` labels are now `<p>` elements, because fonts don't load inside SVG.
  - This leaves 20 pinned elements in `.fx` and 8 in `.fxr`.

| File | Change |
|---|---|
| [deck/project/slides/s6-credits.html](deck/project/slides/s6-credits.html) | New credits slide: QR, link, ACM logo |
| [deck/project/slides/s1-title.html](deck/project/slides/s1-title.html) | ACM logo |
| [deck/project/slides/s6-wrap.html](deck/project/slides/s6-wrap.html) | ACM logo |
| [deck/project/slides/s6-open.html](deck/project/slides/s6-open.html) | Notes point to the credits slide |
| [deck/project/slides/s4-flow.html](deck/project/slides/s4-flow.html) | Under the pin limit: badges in flow, rings layer, `<p>` labels |
| [deck/project/deck.css](deck/project/deck.css) | `.bx .hd`, flow `.n`, `.fxr`, `.fx .lbl`, pinned `.fx > .tag` |
| [deck/project/deck.json](deck/project/deck.json) | `s6-credits` after `s6-open` |
| [challenge/README.md](challenge/README.md) | Credits link |

</details>

### 2026-12-03 — GDG logo
Added the Google Developer Groups logo next to the ACM logo on the title, credits and closing slides.

<details><summary>Technical summary</summary>

**Why:** The event is a GDG event co-hosted with ACM, so both logos should appear together.

**Approach:**
- The supplied logo is a dark square tile, so it is shown as a rounded badge (`border-radius` 24 to 28px) on the yellow slides.
- On the title and closing slides it is pinned at `left:1448px` beside the ACM logo.
- On the credits slide the two logos sit together in a flow row.

| File | Change |
|---|---|
| [deck/project/slides/s1-title.html](deck/project/slides/s1-title.html) | GDG badge beside ACM |
| [deck/project/slides/s6-wrap.html](deck/project/slides/s6-wrap.html) | GDG badge beside ACM |
| [deck/project/slides/s6-credits.html](deck/project/slides/s6-credits.html) | GDG and ACM logos in one row |

</details>
