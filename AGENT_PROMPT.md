# Drop-in prompt — wire the shared outage page onto THIS app

Copy everything in the box below into your coding agent (Claude Code, etc.) while it's
working in the repo of the app you want to protect. Fill in the three values at the top.

---

```
Wire up the shared Grant 4-D Farms outage page on this ngrok-deployed app, using the kit at
https://github.com/zpeedd3mon/ngrok-outage-page  (the "outage kit").

VALUES FOR THIS APP (fill these in):
- PUBLIC_DOMAIN  = <e.g. safety.grant4dfarms.com>   (the live ngrok domain people visit)
- LOCAL_PORT     = <e.g. 8000>                        (the port this app's server listens on)
- INTERNAL_NAME  = <e.g. safety>                      (short name; the internal endpoint will be https://<INTERNAL_NAME>.internal)

BACKGROUND (how it works):
A down machine can't serve its own "I'm down" page, so the page is served by ngrok's
always-up cloud. We turn PUBLIC_DOMAIN into an ngrok CLOUD ENDPOINT whose traffic policy
forwards to this app's INTERNAL endpoint and falls back to the outage page when the app is
unreachable (power/internet out, or app restarting).

DO THE FOLLOWING:

1. Get the kit:
   git clone https://github.com/zpeedd3mon/ngrok-outage-page /tmp/outage-kit   (or `git -C /tmp/outage-kit pull` if present)

2. Find how this app starts its ngrok agent (a run script / launchd plist / Procfile / docker
   command — search the repo for "ngrok"). It almost certainly forwards the public domain today,
   e.g.  `ngrok http <PORT> --url=https://PUBLIC_DOMAIN`.

3. Change that agent command to serve the INTERNAL endpoint instead of the public domain:
   `ngrok http LOCAL_PORT --url=https://INTERNAL_NAME.internal`
   Commit that change to this app's repo. Do NOT restart the agent yet if the site must stay up
   until step 4 — there will be a brief gap between releasing the public domain and creating the
   cloud endpoint, so do steps 3-restart and 4 back-to-back.

4. Create/refresh the cloud endpoint with the outage policy (idempotent — safe to re-run):
   export NGROK_API_KEY=<an ngrok API key — Dashboard → Your Profile → API Keys; never commit it>
   python3 /tmp/outage-kit/apply_outage.py --domain PUBLIC_DOMAIN --internal-url https://INTERNAL_NAME.internal

5. Restart this app's ngrok agent so it claims the internal endpoint.

6. VERIFY:
   - Normal: PUBLIC_DOMAIN loads the app as usual.
   - Outage: stop this app's ngrok agent briefly → PUBLIC_DOMAIN should return HTTP 503 with the
     bilingual "System temporarily unavailable / Sistema no disponible" page → start the agent
     again → the app returns. (The page auto-refreshes every 30s.)

If anything fails mid-cutover, point the agent back at --url=https://PUBLIC_DOMAIN and restart so
the site stays up, then debug.

Report: the endpoint id created/updated, and the result of the outage verification.
```

---

## Notes for whoever runs this
- **ngrok API key**: shared across the account. Get one at Dashboard → Your Profile → API Keys.
  Pass it via the `NGROK_API_KEY` env var — never put it in a repo.
- **One page for everyone**: the wording/branding lives only in `outage.html` in the kit. To change
  it for all apps, edit `outage.html`, then re-run `apply_outage.py` for each domain (or
  `--from apps.json`).
- **Requires** an ngrok paid plan (cloud endpoints) and a reserved/custom domain already pointing
  at ngrok (CNAME), which these apps already have.
