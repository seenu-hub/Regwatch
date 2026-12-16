# RegWatch: Indian regulatory updates in one place

Sources: CDSCO, DGFT, BIS, PESO, Department of Revenue (DoR/CBIC), CBN, NCB, CWC (Chemical Weapons Convention / NACWC),
MSIHC (via MoEFCC and CPCB).
Disabled until confirmed: Indian Railways ("IR").

## Setup (once)
    pip install -r requirements.txt
    python -m regwatch test            # dry-run every source, shows what it finds
    python -m regwatch run             # first run = baseline load (saved, NOT in digest)
    streamlit run app.py               # dashboard: search, filter by regulator/topic, source health

From the second run onward, only genuinely new items appear in the digest (`digests/YYYY-MM-DD.html`).

## Fixing a source (expected on first run)
Run `python -m regwatch test --only DGFT`. If it shows 0 items or menu junk, open the page, right-click the
list of notices > Inspect, and add a `selector:` (e.g. `table.notices` or `div#content`) to that entry in
`config/sources.yaml`. Other options per source: `link_pattern` (regex a link must match), `js: true`
(for Angular/React sites; needs `pip install playwright && playwright install chromium`), `verify_ssl: false`.

## Daily automation
- **GitHub Actions** (included): `.github/workflows/daily.yml` runs at 07:00 IST and commits the database back.
  Add repo secrets for email/Slack/API key as needed.
- **Or cron** on any server: `30 7 * * * cd /path/regwatch && python -m regwatch run`

## Notifications (environment variables)
Email: `SMTP_HOST SMTP_PORT SMTP_USER SMTP_PASSWORD DIGEST_TO` (comma-separated recipients).
Slack: `SLACK_WEBHOOK_URL`.

## Optional LLM summaries
`pip install anthropic` and set `ANTHROPIC_API_KEY`. New items get a 2-3 line summary (PDF text is read where
possible). Set `REGWATCH_LLM=0` to switch off. Summaries are triage aids: always verify against the original.

## Topic tags and priority flags
Rule-based, in `config/keywords.yaml` (hazardous chemicals, explosives, NDPS, import/export, customs, QCO...).
Items with words like "with immediate effect" or "prohibited" get a red flag in the digest.

## Health monitoring
A source that fails, or returns 0 items three runs in a row, is flagged at the top of the digest and in the
dashboard's "Source health" tab. Layout changes are the usual cause.

## Tests
    python tests/test_offline.py

## Running on GitHub (no installation)
See the step-by-step guide given in chat. In short: create a GitHub repo, upload these files, add secrets
(optional), enable Pages from the /docs folder, and click Actions > daily-regwatch > Run workflow.
Output: `docs/index.html` (searchable page), `digests/LATEST.md` (readable in the repo), optional email.
