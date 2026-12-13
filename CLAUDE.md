# LuxDem app

Luxembourg housing-policy analysis. Scrapes chd.lu dossiers and ONH publications, embeds them in Chroma, and has a local LLM compare laws against coalition-agreement commitments.

The pipeline is open-source only (Docling, `snowflake-arctic-embed2`, `mistral-small3.2:24b` via Ollama, pinned by digest). No Anthropic API calls: `app/methodo/claude.py`, the `anthropic` requirement and `api_keys.claude` are dead leftovers. A hook blocks new `anthropic` imports.

## Pipeline

scrape (`methodo/scraper.py`, `onh_scraper.py`) → parse + chunk (`methodo/parsing/`) → embed (`methodo/chroma.py` via `OllamaEmbedEmbeddings` in `ollama_embeddings.py`; store from config `chroma`, one collection split by `doc_type`) → summarize → rerank → analyze (via `methodo/local_llm.py`). `topic_analysis_pipeline.py` runs the last three.

Verdicts on the coalition agreement come from two pipelines: `methodo/verdict_per_law/` (one dossier against the agreement) and `methodo/verdict_per_promise/` (one Statement of the agreement against the dossiers filed since 17.11.2023). See DECISIONS.md, "Two verdict pipelines".

## Commands

Everything runs in Docker (`docker compose up -d`). See `Makefile` and `python3 -m app.typer_app --help`.

- Single test: `docker exec luxdem_backend python3 -m unittest tests.unitary.<module>.<Class>.<method>`
- A hook runs flake8 on edited `app/` files; pre-commit does the rest.

## Gotchas

- Real secrets go in `secrets/local.yaml` (gitignored), layered over `config/`.
- The chat model needs the rented GPU (`ollama.chat_base_url`, an SSH tunnel on 11435); embedding runs on the Mac's Ollama.app. `get_local_llm_client` refuses a host without the pinned digest.

## Writing for people

Write PR descriptions, issue bodies and resolution comments in ASD-STE100 Simplified Technical English. Amaury and testers must understand them without the context.

- Short sentences: 20 words or fewer for instructions, 25 for descriptions. One statement per sentence.
- Active voice. Write instructions as commands ("Run …", "Merge #151 first").
- Explain each technical term in plain words the first time. Code names stay as they are, in backticks.
- PR sections: Why, What it adds, How to run it, Results, For Amaury / For Darius. Put the merge order first when PRs are stacked.
- Use tables for before/after numbers and for command lists.
- Commit messages stay short; this rule is for text that people read on GitHub.
- Merge status: say "ready to merge" only when every GitHub check on the PR's latest commit is green (`gh pr checks <n>`). With no conflicts but checks pending, say "mergeable, CI pending". Local tests do not replace CI.

## Read when relevant

- `.claude/ARCHITECTURE.md`: before adding modules or Dash pages
- `.claude/TESTING.md`: before writing tests
- `.claude/STYLE_GUIDE.md`: before writing new functions
- `.claude/DECISIONS.md`: before changing parsing, embedding, config or paths
- `.claude/DOMAIN_MODEL.md`: before naming domain concepts (dossiers, actors, analysis outputs)
