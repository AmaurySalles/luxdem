# Run the backend for the demo on your laptop

This guide starts the real backend on your laptop, so the Next.js front end shows real data. It takes about 1 hour the first time.

**Local only.** The read API has no login and allows any origin (CORS). Do not expose its ports to the internet. Login and CORS come with the beta server (#152).

## What you get

A bundle: one folder, `<stamp>/`, about 2 GB.

| File | Contains |
| --- | --- |
| `db.dump` | The database: dossiers, summaries, votes, promises, verdicts and answers |
| `chroma/` | The embeddings (one vector per text chunk), for search |
| `keyword_index.sqlite` | The keyword index, for search |
| `manifest.json` | The checksums of each file and the pinned embedding model |

Only verdicts and answers that pass the automatic source check are served. A shown verdict has `review: { level: "auto", organisation: null }` (« vérifié automatiquement — revue d'expert en attente »). A promise whose verdict did not pass is still listed, with `assessment`, `review` and `conclusion` set to `null` (« verdict à venir »).

## Before you start

| Need | Check |
| --- | --- |
| Docker Desktop | `docker ps` works |
| `main` with the read API (PR "Public read API") | `git log --oneline -1` |
| Ollama.app with the pinned embedding model | `ollama pull snowflake-arctic-embed2`, then `ollama list` shows `30685f516da4` |
| Your `secrets/nonprod.yaml` | It has `ollama: base_url: http://host.docker.internal:11434` |

The backend refuses the bundle if your embedding model has another digest. Search then does not work.

## Steps

1. Copy the bundle folder to `luxdem-app/data/beta_bundles/<stamp>/`.
2. Start the database and the backend:
   ```
   docker compose up -d
   ```
3. Load the database. **This replaces your local database.** Make a backup first if you need it.
   ```
   docker exec -i luxdem_db pg_restore --clean --if-exists --no-owner -U luxdem_admin -d luxdem_db < data/beta_bundles/<stamp>/db.dump
   ```
4. Point the backend at the bundle. Add this to `secrets/nonprod.yaml`:
   ```yaml
   beta:
     bundle_dir: beta_bundles/<stamp>
   ```
5. Restart the backend, then check the bundle:
   ```
   docker restart luxdem_backend
   docker exec luxdem_backend python3 -m app.typer_app verify-beta-bundle-command data/beta_bundles/<stamp>
   ```
   Expected: `BUNDLE OK: … chunks, snowflake-arctic-embed2 30685f…`.
6. Check the 9 routes:
   ```
   docker exec luxdem_backend python3 -m app.typer_app check-read-api-command
   ```
   Expected: `12/12 routes as expected`.
7. Point the front end at the backend. Add these lines to `.env`:
   ```
   luxdem_api_url=http://luxdem_backend:80
   web_url=localhost
   ```
8. Start the front end:
   ```
   docker compose --profile web up -d --build
   ```
   Open http://localhost:3000. The yellow "Démo" banner must be gone.

## Go back to the demo fixtures

Remove `luxdem_api_url` from `.env`, then run `docker compose --profile web up -d --build`. The banner comes back.

## Notes for the front end

| Topic | Detail |
| --- | --- |
| Review status | `review` follows #176: `level` is `"auto"` for every shown verdict today. `"expert"` with `organisation` comes after an observatory review. |
| Questions | The « état des lieux » answer is hidden for now: it cites none of its expected sources. `/api/questions` is empty and `/api/questions/etat-des-lieux` returns 404. |
| Law summaries | `summary` is Markdown (for example `**Résumé…**`). Render it as Markdown. |
| Passage pages | `page` is always `null`: the parsed chunks have no page number. |
| Coalition citations | `official_url` is the official PDF on gouvernement.lu. |
| Laws without an author | `author` is `""` when the source gives no clean name (for example, some proposals with several authors). |
| ONH box | `onh` is `null` when the law's verdict did not pass the automatic check. |
| Feedback | Stored in `site_feedback` (from #177). The API creates the table at start. |
