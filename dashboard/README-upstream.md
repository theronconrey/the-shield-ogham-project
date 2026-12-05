# Fontworks — local multi-font reporting dashboard

This package contains a standalone interactive HTML preview and a dependency-free Python reporting service. The preview is explicitly illustrative; the live database starts empty. No font files are compiled and no release approvals are granted by the dashboard.

## Start on Fedora

```sh
export FONT_DASHBOARD_TOKEN="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
python3 server.py --db dashboard.sqlite --port 8765
```
Open http://127.0.0.1:8765 in a browser. Use the same token in the agent's environment (do not put it in reports or logs). For the existing evidence database, optionally add `--evidence-db /absolute/path/evidence.sqlite` to enable hash-verified artifact downloads. The server binds to loopback only; do not expose it directly on a network. Reads are not authenticated; any local process can access them. Keep database and files private with OS permissions. No external CDN or JavaScript dependency.

## Agent integration

The existing agent evidence DB remains authoritative. Its current schema already allows multiple projects, revisions and runs. Give each font family its own stable `font_id`, policy and profile; use one project per family in that DB. Run reports are immutable snapshots in a separate dashboard SQLite database, with deduplication by SHA-256. A font's portfolio row reflects its latest **received** snapshot, not necessarily its newest revision. Publish only the selected active run when using the live overview; avoid interleaving historical replays with current updates. The history tab retains up to 200 recent snapshots per family in the UI (all remain in SQL).

After each stage, retry, finding, or operator decision, publish the current run:

```sh
python3 publish.py --db /path/to/evidence.sqlite --run 42 \
  --profile shield-ogham-profile.json --agent local-agent
```

Run `--dry-run` first to inspect output. The adapter uses `latest_passes` and `run_check_summary` from the existing Shield Ogham schema. It does not derive approval/waiver state or interpret historical reviews. Findings imported from SQL are marked UNKNOWN until the agent supplies a disposition. Release authorization is UNKNOWN by default. The dashboard should never be treated as the release controller. Its counts reflect reported checks, not independent validation. Attach current source and policy hashes; the agent must evaluate approvals against candidate artifact hashes. Configure each font's required/optional stages and release gates separately. Do not copy Ogham geometry constraints into unrelated families.

For any other agent or SQL schema, construct a JSON snapshot with the structure in `example-report.json`, and publish directly:

```sh
python3 publish.py --report /path/to/report.json
# or
curl -X POST http://127.0.0.1:8765/api/report \
 -H "Authorization: Bearer $FONT_DASHBOARD_TOKEN" \
 -H 'Content-Type: application/json' --data-binary @report.json
```

The example report is illustrative and should NOT be published into a production database. Use a separate test DB if trying it out. Different font profiles may have entirely different stage IDs. Optional stages don't inflate required progress. SKIP, WARN, NOT_RUN and UNKNOWN do not count as passed required stages. Required gates not PASS appear in the attention queue. Report producer is responsible for exhaustive gate lists. Missing gate records must not imply approval. Store raw validation outputs and approvals in the evidence DB, not only summaries in snapshots. Artifacts link by SHA-256 and only resolve when the matching BLOB exists in the configured evidence DB. Use one shared evidence DB for the built-in adapter's artifact endpoint; other storage arrangements require another resolver.

## API

- GET `/` dashboard
- GET `/api/portfolio` latest received snapshot per font
- GET `/api/history?font_id=...` latest 200 reports
- POST `/api/report` authenticated JSON snapshot, max 8 MiB; identical submissions deduplicated
- GET `/api/artifact/<sha256>` optional read-only evidence download

`reports` contains full JSON payload, receipt time and digest; transactionally inserted in SQLite with WAL. Back up the DB using SQLite backup API. The service performs input validation but is not a comprehensive schema or authorization engine. The dashboard refreshes every 15 seconds while live. Local-only MVP: no multi-user auth, no distributed queue, no live command stream, no scheduling, no remote access. The TUI remains the place for changes and approvals.

## Proposed next version

Add explicit active-run selection, report sequence ordering, per-font agents and heartbeats, immutable policy registry, cross-font comparison by comparable test categories (not raw check totals), searchable raw logs, approval evidence links, artifact previews, release history, and authenticated network access only if necessary. Keep separate project-specific requirements, evidence and release decisions. A portfolio is a monitor, not a way to override a font's quality gate.
