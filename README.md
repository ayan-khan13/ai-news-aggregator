# AI Updates

A portfolio reader for official AI announcements. Search the collected text, filter by source, topic or publication date, bookmark in the browser and request a grounded summary. The featured story is the latest dated result. The briefing shows up to six recent items from the past 24 hours, falling back to the past seven days when no stories match. Dashboard counts cover the last seven days of collection.

## Local setup

Use Python 3.11, Node 22.12+ or 26, and a fresh PostgreSQL database. Copy .env.example to .env in the project root. Set DATABASE_URL to a PostgreSQL connection string. For hosted PostgreSQL use TLS and a direct connection or session pooler. Use a dedicated database owner for schema setup and access. The schema enables row-level security with no public policies.

Set REFRESH_SECRET to a random value generated locally, for example with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Set GROQ_API_KEY locally when ready. Without it the feed and cached summaries work. Keep secrets out of Git and Vite variables.

Run from the project root in PowerShell.

```powershell
Copy-Item .env.example .env
# Edit .env before continuing
python -m venv .venv
cd backend
..\.venv\Scripts\python -m pip install -r requirements.txt -r model-requirements.txt
..\.venv\Scripts\python embedding.py
..\.venv\Scripts\python main.py
..\.venv\Scripts\python -m uvicorn main:app --port 8000
```

In another terminal run `cd frontend`, `npm ci`, then `npm run dev`. Open http://localhost:5173 and click Refresh. For POSIX shells use ../.venv/bin/python. To run without model downloads skip model-requirements.txt and embedding.py and set GROUPING=lexical.

## Structure and behavior

- frontend/src.jsx and style.css provide React, Tailwind, responsive navigation, a canvas illustration and localStorage bookmarks. VITE_API_URL defaults to http://localhost:8000. FRONTEND_ORIGIN must match the browser origin exactly.
- backend/main.py serves the API and initializes schema.sql when run directly. config.py loads configuration. PostgreSQL stores source health, articles, story groups, summaries, processing status and usage. Run main.py again to apply the idempotent initialization on an existing compatible schema.
- news.py fetches up to 40 entries per source with four workers. HTTPS requests check the resolved address, pin the connection, verify certificates and refuse redirects. The 5 MB feed limit and 10-second socket timeout bound individual downloads. Source-scoped identifiers and normalized URLs prevent duplicates. Existing articles survive outages. A session advisory lock and five-minute shared cooldown protect both refresh routes. A partial refresh records successful sources and lists failures. Last success means at least one source succeeded.
- embedding.py uses all-MiniLM-L6-v2 through CPU ONNX, mean pooling and normalized cosine similarity. Candidates must share at least three useful title tokens and exceed 0.35 lexical cosine. The default GROUP_THRESHOLD is 0.82. The fallback uses title overlap with a minimum of 0.55 and the configured threshold. Compare against up to 500 recent articles from other sources collected within 14 days. Matches can miss paraphrases or join related but distinct announcements. Official announcements do not establish independent reporting.
- ai.py checks saved summaries first, then uses at least 65 words of feed text. For shorter entries, extraction requires a reviewed, exact feed hostname in comma-separated EXTRACTION_HOSTS, a permitting robots.txt and an article element. Leave this empty until you confirm site terms. Extraction failures produce an unavailable message. The server sends untrusted text in a separate user message and validates structured JSON. AI output can miss context or introduce mistakes. Read the linked original for important details. Topic filters use keyword classification until a validated summary supplies a topic.
- GROQ_MODEL defaults to openai/gpt-oss-20b with low reasoning. Check model compatibility with JSON mode and max_completion_tokens before switching. INPUT_TOKENS defaults to 2800. The conservative UTF-8 byte cap subtracts prompt bytes and 120 for framing, so excerpts are often much shorter than 2800 tokens. OUTPUT_TOKENS defaults to 900 including reasoning. Summaries target 120 to 180 words when supported. Older summaries can be upgraded once with Explain in depth. The app reserves both limits and replaces the reservation with reported total usage when available. Missing usage retains the reservation. Provider framing and actual tokenization can differ.
- RPM, RPD, TPM and TPD default to 5, 20, 4000 and 30000. Rolling windows expire each attempt after 60 seconds or 24 hours. One database session lock serializes new summaries across instances. A busy browser retries up to ten times at four-second intervals. Each provider retry requires another reservation. A 429 pauses new requests using Retry-After or 60 seconds. Only short waits of up to three seconds and server errors get one automatic retry. Failed or truncated responses remain uncached. Check your account limits before live use. Shared quota and provider reset rules can still cause 429s.
- SUMMARY_PER_MINUTE limits fresh requests to three per hashed client address. Proxy configuration affects this. Public visitors can consume the shared budget. CORS controls browser access and the scheduled route requires a bearer secret. For wider use add gateway throttling and authentication.

## Sources and verification

Edit backend/sources.txt and restart the API. Each line contains a name with underscores for spaces and an HTTPS feed URL. Check official ownership, permitted usage, canonical URLs and useful entries before adding sources. The table links to the publisher websites. The live collector returned 217 usable entries in the local check. Counts reflect the configured cap.

| Publisher | Parsed | At least 65 words |
|---|---:|---:|
| [OpenAI](https://openai.com/news/) | 40 | 0 |
| [Google Research](https://research.google/blog/) | 40 | 0 |
| [Google AI](https://blog.google/innovation-and-ai/technology/ai/) | 20 | 0 |
| [Hugging Face](https://huggingface.co/blog) | 40 | 0 |
| [Microsoft Research](https://www.microsoft.com/en-us/research/blog/) | 10 | 10 |
| [NVIDIA](https://blogs.nvidia.com/blog/category/deep-learning/) | 18 | 16 |
| [AWS AI](https://aws.amazon.com/blogs/machine-learning/) | 20 | 20 |
| [BAIR](https://bair.berkeley.edu/blog/) | 10 | 10 |
| [Apple](https://machinelearning.apple.com/) | 10 | 10 |
| [MIT CSAIL](https://www.csail.mit.edu/news) | 9 | 9 |

Some blogs cover broader technology or company news. The Google AI feed needed its canonical path. Allen AI returned 404. Meta and Stanford HAI candidates failed XML parsing. DeepMind results varied across checks. These candidates were omitted.

## Deployment

1. Create a Supabase project and use its direct or IPv4 session pooler URL. Transaction pooling breaks session locks. Run the schema initialization once. Free projects have 500 MB database storage and can pause after a week of inactivity. Monitor growth because articles and usage records accumulate. [Pricing](https://supabase.com/pricing) · [Connections](https://supabase.com/docs/guides/database/connecting-to-postgres)
2. Set Render root to backend and configure the server environment from .env.example. Use build command `pip install -r requirements.txt -r model-requirements.txt && python embedding.py` and start command `uvicorn main:app --host 0.0.0.0 --port $PORT`. Use one worker to limit memory. Keep persistent data in Supabase. Free instances can sleep after 15 minutes of inactivity and cold starts can delay requests. If memory is constrained, use the smaller build `pip install -r requirements.txt` and GROUPING=lexical. [Render free services](https://render.com/docs/free)
3. Set Vercel root to frontend, build command to `npm run build`, output to dist and VITE_API_URL to the HTTPS backend origin. Set FRONTEND_ORIGIN on Render to the deployed frontend URL. Hobby is intended for personal noncommercial projects. [Vercel Hobby](https://vercel.com/docs/plans/hobby)
4. Add GitHub Actions secrets API_URL and REFRESH_SECRET. The workflow on the default branch calls /scheduled at minutes 7 and 37 UTC, with manual dispatch available. Runs can be delayed or dropped. Inactive public repositories can have schedules disabled after 60 days. [GitHub schedules](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)

For an empty feed check database connectivity, schema setup and the refresh status. For browser network errors check both origins and cold starts. For missing summaries check feed length, extraction permissions, provider credentials and limits. Never paste credentials into chat or browser code.

## Tests and limitations

Run `python -m pytest -q` from backend with the environment activated. Set TEST_DATABASE_URL to a disposable PostgreSQL database for the integration test, which creates a unique test schema. Run `npm run build` from frontend.

Local results included 11 passing tests with temporary PostgreSQL, mocked Groq and mocked extraction. Live feed ingestion succeeded for all ten sources. Edge checks covered search, source selection, bookmark persistence, dashboard and page width at 375, 820 and 1440 pixels. The production build passed with lucide-react directive warnings. No full accessibility audit was performed.

The 90.4 MB ONNX model ran locally with FastAPI loaded. A synthetic 32 × 32 token batch peaked at 233,525,248 bytes of Windows process working set. This is a local feasibility check, not a hosted load test. Two representative title pairs scored 0.891 and 0.798. [Model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)

Live Groq calls and tokens used were both zero. Account limits, live extraction, output quality, hosted memory, scheduled execution and deployment remain unverified. Coverage is limited to official sources. Bookmarks stay in one browser and do not sync across devices. Free hosting and shared Groq limits can interrupt updates and summaries.

Future improvements include independent technology publications, optional accounts and bookmark sync, better grouping and source comparisons, personalized preferences, optional email digests and more reliable hosting.
