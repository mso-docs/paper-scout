# Chrome Web Store listing draft

Not submitted or published. Use the unpacked install in QUICKSTART.md for now.

## Short description

Ask questions about HTML papers and investigate highlighted claims against scholarly sources from a Chrome sidebar.

## Description

Paper Scout helps you critically read HTML research papers. Ask about the page you are reading, or select a claim and search arXiv, Semantic Scholar, OpenAlex, and Hugging Face Papers for relevant evidence. Results include explanations and source links. Model answers can be wrong; always check the paper and its sources.

Requires a running Paper Scout Python backend. Run it locally with Ollama for free, or configure your own paid AI provider. No hosted backend is provided. PDF support is not available. Built by Mackenzie O'Brien, Mac Labs AI, and Ruben Arevalo (@DevRubenArevalo).

## Permission rationale

- activeTab and scripting: read the HTML page after a user gesture.
- sidePanel: show investigation and chat beside the paper.
- contextMenus: investigate selected text from a right-click action.
- storage: save connection settings and optional session/local backend credentials.
- optional host permissions: request access to the specific backend the user chooses.

## Data handling (verify before submission)

Submitted questions send visible paper text and metadata to the saved backend. Investigations send the selected claim and context there, and search queries to scholarly indexes. A local Ollama configuration keeps model inference on the user's computer; a hosted provider receives the submitted content. Keys stored by the extension are session-only unless remembering them is enabled. Local storage is not encrypted. The backend does not maintain a conversation database.

## Before submitting

- Publish a reviewed privacy policy with accurate provider and data-retention details.
- Confirm permission disclosures and data-use answers in the store dashboard.
- Test installation and permissions in stable Chrome on Mac, Windows, and Linux.
- Package extension/ with manifest.json at the zip root, excluding tests and docs.
- Capture current screenshots, verify credits, and make a versioned GitHub release.
- Review hosting/auth/usage limits if offering a shared backend. Do not ship credentials.
