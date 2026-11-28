# Product Video Publisher — Project 4

One Streamlit dashboard for Projects 1–4. Project 4 adds product photos,
video previews, scheduled YouTube uploads, and a publishing status dashboard.
Django and the publishing worker run alongside Streamlit.

- [Project 1 · SHEIN Sentiment Analysis](SHEIN-Project1/)
- [Project 2 · AdSpend IQ](ADSpend_IQ/)
- [Project 3 · Audience and Campaign Intelligence](ADSpend_IQ/project3/)
- [Project 4 · Product Video Publisher](Project4/)

## Run on macOS

From the repository root, run these commands with Python 3.12 installed.

    python3.12 -m venv .venv
    .venv/bin/python -m pip install -r ADSpend_IQ/requirements.txt -r ADSpend_IQ/project3/requirements-project3.txt -r Project4/requirements.txt
    .venv/bin/python -c 'import os, secrets; from pathlib import Path; os.umask(0o077); p = Path("Project4/.local-secret-key"); p.exists() or p.write_text(secrets.token_urlsafe(64))'
    .venv/bin/python Project4/manage.py migrate
    .venv/bin/python ADSpend_IQ/run-all-projects.py

Open http://127.0.0.1:8510/ and select **Project 4 → Video Publisher**.
Keep the launcher running and the Mac awake for scheduled uploads.

## YouTube

Enable YouTube Data API v3. Create a Google OAuth Web application client with
`http://127.0.0.1:8010/youtube/callback/` as its authorized redirect URI.
Save the client JSON locally as `Project4/.google-oauth-client.json`.
For an OAuth app in Testing mode, add your Google account under Test users.
Connect your channel at http://127.0.0.1:8010/youtube/.

## Verification

Local storage, private YouTube upload, and scheduled upload were verified.
Cloudflare R2 integration is implemented. Live R2, custom thumbnail, and
Public/Unlisted visibility verification are pending.
