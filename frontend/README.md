# LuxDem web front end

The new public UI for LuxDem, built from the approved UX prototype. It runs beside Dash; Dash stays the live site until the backend read routes exist.

Stack: Next.js (App Router, TypeScript), TanStack Query, Tailwind CSS, shadcn/ui-style components on Radix. The UI is in French.

## Run it

| Goal | Command |
| --- | --- |
| Develop with hot reload | `npm install && npm run dev`, then open http://localhost:3000 |
| Production build | `npm run build && node .next/standalone/server.js` (copy `.next/static` and `public` next to it first, as the Dockerfile does) |
| Docker, from the repo root | `docker compose --profile web up -d --build` |
| Type check and lint | `npm run typecheck && npm run lint` |

Without `LUXDEM_API_URL` the app reads the demo fixtures in `src/lib/api/fixtures/` and shows a "Démo" banner. The law, Legilux and ONH quotes in the fixtures are real (copied from `eval/`); verdicts, dates and votes are illustrative.

## Screens

| Route | Screen |
| --- | --- |
| `/` | Home: search, how a verdict is made, the tracker (one square per promise, per chapter) |
| `/chapitres/[slug]` | A coalition-agreement chapter: status totals, sub-topic grids, filterable promise list |
| `/promesses/[id]` | A promise: verdict, why, what is missing, laws, cited sources beside the text |
| `/lois`, `/lois/[number]` | Laws: summary, coalition tags, stage stepper, votes by party or by deputy |
| `/questions`, `/questions/[id]` | Citizen questions with cited answers, or "no trace in the documents" |
| `/recherche?q=` | Search across promises, laws and questions |

## Data layer

Every page reads through `LuxdemApi` (`src/lib/api/contract.ts`). It has two implementations:

- `mock.ts` serves the fixtures.
- `http.ts` calls the FastAPI read routes from the design doc: `GET /api/topics`, `/api/topics/{slug}`, `/api/statements/{id}`, `/api/laws`, `/api/laws/{number}`, `/api/questions`, `/api/questions/{id}`, `/api/search?q=`, `POST /api/feedback`.

Set `LUXDEM_API_URL` (for example `http://luxdem_backend:80`) to switch to the HTTP one. The server reads it per request, not at build. So one build (or one Docker image) serves the fixtures when the variable is unset and the real API when it is set: restart the server to switch, no rebuild. Only the Next.js server calls the backend. The browser calls this app's own `/api/search` and `/api/feedback`, so the backend needs no CORS for it.

The response shapes are in `src/lib/api/types.ts`. When the routes exist, run `npm run gen:api` to generate `schema.d.ts` from FastAPI's `/openapi.json` and replace the hand-written types.

## Verdicts and reviews

- A promise is listed even when no verdict passed the automatic source check. Then `assessment`, `review` and `conclusion` are `null`, and the page says "Verdict à venir".
- `review.level` is `auto` (shown as "Vérifié automatiquement — revue d’expert en attente") or `expert` (shown as "Revu par l’ONH", from `review.organisation`). `review.reviewed_at` is an ISO date.
- A coalition passage links to the agreement's PDF on gouvernement.lu. The link opens at the cited page (`#page=N`).
