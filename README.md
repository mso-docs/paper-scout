# Paper Scout

Chat with Paper explains what is inside the paper. Claim Investigator checks what is outside it.

Paper Scout is a Chrome extension and a small Python backend that help you read research papers critically without leaving the page. You can ask a question about the HTML paper you are reading and get an answer drawn only from that paper, or highlight a claim and see which published work supports, contradicts, or qualifies it.

We built it in five hours at AI Tinkerers Atlanta in September 2026. It is a working prototype, not a finished product.

- Project page: https://mso-docs.github.io/paper-scout/ (once GitHub Pages is enabled)
- Demo video: https://www.youtube.com/watch?v=6dA8gCW3Khk
- Hackathon entry: https://atlanta.aitinkerers.org/hackathons/h_pS99rSfunCc/entries/ht_2Jg-9I5IifE

![Paper Scout sidebar answering two questions about the Mixtral paper with a local model](docs/assets/sidebar-chat.png)

## What it does

Claim Investigator starts from a highlight. Select a sentence in a paper, choose how much surrounding text to send (the highlight, its paragraph, or its section), and click Investigate claim, or right-click the selection and choose Scout this claim. The backend searches arXiv, Semantic Scholar, OpenAlex, and Hugging Face Papers, removes duplicates, and asks a language model to sort the results into supporting, contradicting, qualifying, and related evidence, each with a one-line reason and a link. The model may only discuss the papers the search returned, and an empty result says so instead of guessing.

Chat with Paper starts from a question. The sidebar reads the visible text of the current HTML page and the model answers from that text alone. Each answer is labeled either "Grounded in this paper" or "Not established by this paper", so an absent detail is reported as absent.

Both modes work on HTML papers, such as arXiv's HTML versions and abstract pages. PDFs are not supported yet.

## Quick start (free, runs on your computer)

The default setup uses [Ollama](https://ollama.com) for the language model, so you do not need a paid API key. The search providers are free as well.

1. Install Ollama and pull a model:

   ```sh
   ollama pull llama3.2
   ```

   `llama3.2` runs on most laptops. A larger model, such as `qwen3:8b` or `gemma3:12b`, may help with evidence classification if your computer can run it (quality needs evaluation); set `OLLAMA_MODEL` to match.

2. Install Python 3.14, then set up the backend from the repository folder:

   ```sh
   python3.14 -m venv .venv
   source .venv/bin/activate          # Windows: .\.venv\Scripts\activate
   python -m pip install -r requirements.txt
   cp backend/.env.example backend/.env
   ```

3. Start the backend:

   ```sh
   cd backend
   uvicorn app.main:app --port 8787
   ```

   Check it at http://localhost:8787/health, which should return `{"status":"ok","apiVersion":"1.0"}`.

4. Load the extension. Open `chrome://extensions`, turn on Developer mode, click Load unpacked, and choose the `extension` folder (the one with `manifest.json`). Pin Paper Scout from the extensions menu.

5. Open an HTML paper, for example https://arxiv.org/html/2401.04088v1, click the Paper Scout icon, and choose Open sidebar / Chat with Paper. Under Connection settings, save `http://localhost:8787` and accept Chrome's permission prompt. Ask a question, or highlight a claim and click Capture current selection, then Investigate claim.

[QUICKSTART.md](QUICKSTART.md) covers testers who connect to someone else's backend, and the extension's own notes are in [extension/README.md](extension/README.md).

## Configuration

All settings live in `backend/.env`; [`backend/.env.example`](backend/.env.example) lists each one with a comment. The main choices are:

| Setting | Default | What it does |
| --- | --- | --- |
| `LLM_PROVIDER` | `ollama` in the example | `ollama` (free, local), `openai`, or `anthropic`. If the line is missing, older setups keep using `anthropic`. |
| `OLLAMA_MODEL` | `llama3.2` | Any model you have pulled. |
| `OLLAMA_NUM_CTX` | `16384` | Context window in tokens. Long papers are trimmed to fit and the answer carries a warning saying so. |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` | empty | Needed only for the paid providers. |
| `SEMANTIC_SCHOLAR_API_KEY`, `OPENALEX_API_KEY`, `HUGGINGFACE_API_KEY` | empty | Optional free keys that raise search rate limits. Search works without them. |
| `BACKEND_TOKEN` | empty | Optional shared secret the extension sends as `Authorization: Bearer <token>`. Set one if anyone else can reach the backend. |
| `ALLOWED_ORIGINS` | Chrome extension pages | Pin the API to your copy of the extension with `chrome-extension://<id>`. |
| `HOST`, `PORT` | `127.0.0.1`, `8787` | Where the backend listens. |

Restart the backend after editing `.env`. Variables already set in your shell take precedence over the file.

### Docker

```sh
cd backend
docker compose up --build
```

Compose publishes the backend on `127.0.0.1:8787` only and points it at Ollama on your computer through `host.docker.internal`. Docker Desktop on macOS and Windows reaches a local Ollama without extra setup. On Linux, running the backend without Docker is simpler, because Ollama normally listens only on loopback.

### Paid providers

To use OpenAI instead, set `LLM_PROVIDER=openai`, `OPENAI_API_KEY`, and optionally `OPENAI_MODEL` (default `gpt-4.1-mini`). The backend calls the Responses API in JSON mode and validates the output. Anthropic works the same way with `LLM_PROVIDER=anthropic` and `ANTHROPIC_API_KEY`. Keys stay in the backend; the extension never sees them.

## Privacy and security

Paper text, highlights, and questions go only to the backend you configure, and from there to the language model it uses. With Ollama, nothing leaves your computer except the search queries sent to the four scholarly indexes. The backend listens on `127.0.0.1` by default, answers browser requests only from extension pages (ordinary websites get no CORS access), compares the optional backend token in constant time, rejects oversized requests before any search or model call, and keeps search text and API keys out of its logs. Provider error details are replaced with short, actionable messages.

The extension asks for host access only to the backend you save, keeps keys in session storage unless you choose to remember them, renders every response as plain text, and drops evidence links that are not ordinary `http` or `https` URLs.

## Development

Install the development tools and run the offline tests, which make no network or model calls:

```sh
python -m pip install -r requirements-dev.txt
PYTHONPATH=backend python -m pytest backend/tests -q
ruff check backend
node --test extension/tests/*.test.cjs extension/tests/*.test.mjs
```

The Chromium checks drive the real extension against local API doubles (Node 22+ and a recent Chromium; set `CHROMIUM` to its path):

```sh
node extension/tests/browser-smoke.mjs
node extension/tests/sidebar-smoke.mjs
```

To check a live model end to end, start the backend and run `python -m app.smoke_ai` from `backend/`. It sends three requests to the configured provider (free with Ollama, billed with OpenAI or Anthropic) covering a grounded answer, an absent detail, and evidence classification.

Design notes are in [`docs/plan.md`](docs/plan.md), [`docs/business-logic.md`](docs/business-logic.md), and [`docs/integrations.md`](docs/integrations.md). The API contract between the extension and the backend is [`extension/BACKEND_HANDOFF.md`](extension/BACKEND_HANDOFF.md).

## Project layout

```
paper-scout/
├── backend/            FastAPI service: search providers, model calls, API
│   ├── app/
│   └── tests/
├── extension/          Chrome extension (Manifest V3, no build step)
│   └── tests/
├── docs/               Design notes and the GitHub Pages site (index.html)
├── requirements.txt    Runtime dependencies
└── requirements-dev.txt
```

## Credits

Paper Scout was built by Mackenzie O'Brien ([Mac Labs AI](https://github.com/mso-docs)) and Ruben Arevalo ([@DevRubenArevalo](https://github.com/DevRubenArevalo), [Hugging Face](https://huggingface.co/DevRubenArevalo)) at AI Tinkerers Atlanta 2026. Ruben built the backend: the search providers, rate limiting, the investigation and chat API, and the Docker setup. Mackenzie built the Chrome extension, OpenAI support, the tests, and the documentation. We wrote the plan, the business logic, and the API contract together.

## License

[MIT](LICENSE)
