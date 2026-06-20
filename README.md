# Grant 4-D Farms — shared ngrok outage page

A small, reusable kit that makes **any** of our ngrok-deployed apps show the same branded,
bilingual **"System temporarily unavailable / Sistema no disponible"** page when the app is
down — power outage, internet drop, server off, or a restart — instead of ngrok's generic
error page.

Because a down machine can't serve its own "I'm down" page, the page is served by **ngrok's
always-up cloud**: each app's public domain becomes an ngrok **Cloud Endpoint** that forwards
to the app and falls back to this page when the app is unreachable.

```
visitor ─▶ app.grant4dfarms.com   (ngrok CLOUD endpoint — always up)
              │  policy: forward-internal → https://<app>.internal
              ├─ app up    ─▶ forwards to the app's agent ─▶ your server   (normal app)
              └─ app down  ─▶ forward fails ─▶ custom-response 503 ─▶ this outage page
```

Preview the page: open `outage.html` in a browser (`__DOMAIN__` is filled in per app at deploy).

## What's here
| File | What it is |
|------|-----------|
| `outage.html` | The page itself — **the single source of truth** for wording/branding (EN + ES). |
| `apply_outage.py` | Creates/updates an app's cloud endpoint with the outage policy. Idempotent, no dependencies (Python 3 stdlib). |
| `apps.example.json` | Example registry for applying to many apps at once. Copy to `apps.json`. |
| `AGENT_PROMPT.md` | A drop-in prompt to hand a coding agent so it wires this up on any app for you. |

## Prerequisites
- ngrok **paid plan** (cloud endpoints + custom domains) — our apps already use this.
- An ngrok **API key**: Dashboard → *Your Profile → API Keys*. Export it; **never commit it**:
  ```bash
  export NGROK_API_KEY=...
  ```
- The app's ngrok **agent serves an internal endpoint** (step 2 below).

## Wire up one app
1. **Point the app's agent at an internal endpoint** instead of the public domain. Find where the
   app launches ngrok (a run script / launchd plist / docker command) and change:
   ```
   ngrok http <PORT> --url=https://app.grant4dfarms.com      # before
   ngrok http <PORT> --url=https://app.internal              # after
   ```
   Restart that agent. (Do this and step 2 back-to-back — there's a brief gap while the public
   domain is unbound.)
2. **Create the cloud endpoint with the outage policy:**
   ```bash
   export NGROK_API_KEY=...
   python3 apply_outage.py --domain app.grant4dfarms.com --internal-url https://app.internal
   ```
3. **Verify:**
   - Normal: `app.grant4dfarms.com` loads the app.
   - Outage: stop the app's ngrok agent for a few seconds → the URL shows the outage page (HTTP
     503) → start it again → the app returns.

## Wire up many apps at once
```bash
cp apps.example.json apps.json    # edit: one {domain, internal_url} per app
export NGROK_API_KEY=...
python3 apply_outage.py --from apps.json
```
(You still flip each app's agent to its internal URL once — step 1 above.)

## Change the page for everyone
Edit `outage.html`, commit, then re-run `apply_outage.py` for each domain (or `--from apps.json`).
Every app updates to the new page; nothing else to deploy.

## Notes / gotchas
- **Brief deploy restarts**: if an app restarts with its agent still up, ngrok may show a ~2s
  reconnect rather than this page (the agent is reachable; only the upstream blinked). Full
  outages (agent/server/internet down) always show this page.
- Internal endpoints (`*.internal`) need no domain reservation — only the cloud endpoint binds the
  public domain.
- The API key is used at apply-time only; it is **not** stored by anything here.
- Hand `AGENT_PROMPT.md` to a coding agent to do all of the above for a given app.
