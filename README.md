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

## Limitations

- **Limited source coverage:** The application collects updates only from
  its configured sources, so it may miss relevant AI news, tutorials,
  projects, and career opportunities published elsewhere.

- **Dependence on source availability:** Updates may be delayed or unavailable
  if a feed or website changes, becomes inaccessible, or restricts access.

- **Limited article context:** Some feeds provide only a short description.
  When full article text is unavailable, AI-generated summaries may miss
  important context.

- **AI-generated summaries may be inaccurate:** Summaries and relevance
  rankings can occasionally be incomplete or incorrect. Users should
  verify important information using the original source.

- **Groq API limits:** AI features share request and token limits.
  Summaries or digest generation may be temporarily unavailable when the
  configured budget or provider limits are reached.

- **Free-tier hosting constraints:** The backend may sleep during
  inactivity, causing delays when the application is opened. Scheduled
  updates or emails may also be delayed.

- **Browser-based bookmarks:** Bookmarks are stored in the user's browser
  and do not automatically sync across devices or browsers.

- **Limited personalization:** The prototype uses a single set of
  preferences rather than separate profiles for multiple users.

## Future Improvements

- **Expand source coverage:** Add more reliable sources for AI news,
  research, tutorials, project ideas, and career opportunities.

- **Add YouTube channel support:** Collect updates from selected channels
  and summarize them when suitable, permitted text is available.

- **Improve personalization:** Recommend content based on selected
  interests, saved stories, reading activity, and user feedback.

- **Add user accounts:** Allow users to manage their own preferences,
  bookmarks, and daily email digests across devices.

- **Improve story grouping:** Use better similarity methods to group
  related updates while reducing incorrect matches.

- **Improve career discovery:** Add more official career sources and
  filters for role, location, eligibility, and application deadline.

- **Add an AI news assistant:** Let users ask questions about a selected
  article, request simpler explanations, and explore practical examples.

- **Improve reliability:** Add monitoring, better retry handling, and
  deployment options for more consistent updates and email delivery.
