# RepoPilot AI — GitHub Repository Analyst Agent

RepoPilot AI is a Streamlit dashboard that analyzes **public** GitHub repositories with one CrewAI agent (`RepositoryAnalystAgent`) powered by the Groq API. GitHub's public REST API is used without a GitHub token.

## Features

- Repository metadata: full name, description, stars, forks, open issues and owner.
- Programming-language byte counts and percentage chart.
- README retrieval, Base64 decoding and agent-generated documentation summary.
- Follow-up technical chat with session-based short-term context.
- Agent Activity panel with tool execution and provider retry/fallback events.
- Optional MongoDB Atlas storage. The app works without MongoDB.
- Groq API key validation and transient 429/503 retry handling with model fallbacks.

## Project files

```text
RepoPilot_AI/
├── app.py
├── agent.py
├── tools.py
├── github_client.py
├── memory_store.py
├── requirements.txt
└── README.md
```

## Run locally (Python 3.12)

1. Install Python 3.12.
2. Extract this ZIP and open a terminal in the extracted `RepoPilot_AI` folder.
3. Create and activate a virtual environment:

   **Windows PowerShell**
   ```powershell
   py -3.12 -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

   **macOS/Linux**
   ```bash
   python3.12 -m venv .venv
   source .venv/bin/activate
   ```

4. Install dependencies:
   ```bash
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
5. Start the dashboard:
   ```bash
   streamlit run app.py
   ```
6. Paste a Groq API key into the sidebar and select **Validate API key**. A key can be created from the Groq Console: https://console.groq.com/keys
7. Enter a public GitHub repository URL and select **Analyze Repository**.

No GitHub API key is required. GitHub's unauthenticated REST API rate limit still applies.

## Deploy using only your browser (GitHub + Streamlit Community Cloud)

### A. Upload the project to GitHub

1. Sign in to https://github.com and create a new **public** repository, for example `repopilot-ai`.
2. Open the new repository and choose **Add file → Upload files**.
3. Extract `RepoPilot_AI.zip` on your computer.
4. Drag the seven files from the extracted folder into GitHub's upload area. Upload the files themselves so `app.py` is at the repository root.
5. Enter a commit message such as `Add RepoPilot AI application`, then select **Commit changes**.

### B. Deploy on Streamlit Community Cloud

1. Open https://share.streamlit.io and sign in with GitHub.
2. Select **Create app** (or **New app**).
3. Select the GitHub repository you just created, branch `main`, and main file path `app.py`.
4. Open **Advanced settings** if shown and select Python **3.12**.
5. Select **Deploy** and wait for dependency installation and app startup.
6. In the deployed app's sidebar, paste your Groq API key and validate it.

### C. Recommended: store the Groq key in Streamlit Secrets

Instead of typing the key after every new browser session:

1. In Streamlit Community Cloud, open the app's settings menu.
2. Open **Secrets**.
3. Add:
   ```toml
   GROQ_API_KEY = "your_groq_api_key"
   ```
4. Save/reboot the app. Do not commit the real key to GitHub.

The app also reads `GROQ_API_KEY` from the environment. The sidebar input remains available.

## Optional MongoDB Atlas long-term memory

1. Create a free cluster at https://www.mongodb.com/atlas.
2. Create a database user and allow network access from the app's deployment environment. For production, use the narrowest practical network access rule.
3. Copy the MongoDB connection string.
4. Paste it into the **Optional long-term memory** field in the sidebar. Leave it blank to disable MongoDB.
5. The app can store a profile ID, user preferences, repository URL, analysis summary and timestamp. Reuse the same optional profile ID in later sessions to retrieve saved records. The app does not require MongoDB to run.

For a persistent deployed setup, configure a secret named `MONGODB_URI` and adapt the sidebar default if desired. The current app intentionally allows the URI to be entered in the UI and does not persist it to source control.

## Architecture

- `github_client.py`: public GitHub REST API requests, URL validation and README Base64 decoding.
- `tools.py`: exactly three CrewAI tools: Repository Info Tool, Language Analyzer Tool and README Reader Tool.
- `agent.py`: single `RepositoryAnalystAgent`, Groq LLM setup, retries and fallback models.
- `memory_store.py`: optional MongoDB Atlas storage.
- `app.py`: Streamlit UI, charts, chat and session state.

## Reliability notes

- Groq transient errors (including 429 and 503-style failures) are retried with exponential backoff and jitter. The agent then tries configured fallback model IDs. Model availability can change by account, region and provider; if Groq retires a model, update `FALLBACK_MODELS` in `agent.py` to currently available IDs from the Groq model catalogue.
- GitHub public API requests use no credential. Unauthenticated rate limits apply.
- The README Reader Tool truncates very large README files to 18,000 characters to keep context manageable.
- The agent only has the three specified GitHub tools; it does not clone repositories or inspect arbitrary source files. Answers about code not represented in repository metadata or README should be treated as hypotheses unless the README documents them.

## Security

- Never commit Groq or MongoDB credentials.
- Use Streamlit Secrets or the password-type sidebar inputs.
- Public GitHub repositories only. Do not enter private repository URLs.
