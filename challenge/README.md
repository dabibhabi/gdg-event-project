# Challenge: build a function with just enough permission

You have 30 minutes. Build your own Cloud Run function and give it exactly the permissions it needs: no more, no less. Then prove it with the checker.

## What you need

- A Google Cloud project with billing linked (your own, or a Google Skills Boost lab).
- Free credits for it: [g.dev/credits/build-your-first-cloud-run-function](https://g.dev/credits/build-your-first-cloud-run-function).
- Cloud Shell, or `gcloud` on your laptop signed in to that project.
- The console guide in the slides (steps 1–17) if you get stuck.

Use only your own project. Never call or probe anyone else's function.

## The brief

Build a function called anything you like. It must:

1. **Run as its own service account.** Not the default compute account.
2. **Hold no project-wide roles.** The account gets access to one secret, on that secret only.
3. **Require authentication.** No `allUsers`.
4. **Have one caller.** A second service account gets `roles/run.invoker`. Nobody else.
5. **Read a secret from Secret Manager** as an env var. No secret values in plain env vars.
6. **Cap scaling** at 10 instances or fewer.
7. **Refuse anonymous calls** with 403.

The code can stay the console's `hello_http` sample. This challenge is about the permissions, not the code.

## Check it

In Cloud Shell:

```bash
git clone https://github.com/dabibhabi/gdg-event-project && cd gdg-event-project/challenge
```

```bash
bash check.sh YOUR_SERVICE YOUR_REGION
```

Each rule prints `PASS` or `FAIL` with a fix. The checker only reads your settings and makes one call to your URL without signing in.

## Share it

All 7 passed? Post a screenshot of the checker in the event Discord. Stuck? Ask there too.

## Bonus

Call your function as the caller account and get a 200:

```bash
gcloud auth print-identity-token --impersonate-service-account=CALLER_SA --audiences=YOUR_URL
```

Pass that token as `Authorization: Bearer ...`. You need `roles/iam.serviceAccountTokenCreator` on the caller account to impersonate it.

## Clean up

Delete the function, the secret and both service accounts when you're done.
