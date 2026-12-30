# RepoPilot AI: GitHub Repository Analyst Agent

A Streamlit app with one CrewAI agent (`RepositoryAnalystAgent`) powered by Gemini. It analyzes public GitHub repositories using three tools: repository info, language analyzer and README reader.

It reads metadata, language statistics and the README. It does **not** read source files.

## Deploy using only your browser

1. **Get a Gemini key:** open https://aistudio.google.com/apikey and create an API key. Keep it private.
2. **Unzip** `RepoPilot_AI.zip` on your computer.
3. **Create a repository:** on https://github.com select **+ → New repository**, name it `repopilot-ai`, then **Create repository**.
4. **Upload:** select **uploading an existing file**, drag in all seven files (not the ZIP), then **Commit changes**.
5. **Deploy:** sign in at https://share.streamlit.io with GitHub, select **Create app**, and choose your repository, branch `main` and file `app.py`.
6. Open **Advanced settings**, choose **Python 3.12**, then select **Deploy**.
7. In the app's sidebar, paste your Gemini key and select **Validate key**.

## Optional long-term memory (MongoDB Atlas)

1. At https://www.mongodb.com/atlas create a free cluster and a database user.
2. Under **Network Access**, allow your app to connect. Streamlit Cloud has no fixed IP, so this usually means `0.0.0.0/0`. That opens the cluster to any address, so use a strong password and a user limited to the `repopilot` database.
3. Copy the connection string from **Connect → Drivers**.
4. Paste it in the sidebar, or add it under the app's **Settings → Secrets**:

```toml
MONGODB_URI = "mongodb+srv://USER:PASSWORD@CLUSTER/"
```

5. Choose a private passphrase and select **Connect**. It separates your memory from other users'. It is not a full login system.

Stored: explanation level, preferred model and the last 20 repository names. Chats and API keys are not stored.

## Limits
- Without a token, GitHub allows 60 requests per hour per IP address. Streamlit Cloud addresses are shared, so you may hit this early. Optionally add `GITHUB_TOKEN = "..."` in Secrets (a token with public read access only).
- Gemini free-tier quotas and model names change. On 429, 500 or 503 the app retries with exponential backoff, then tries another model. Update `MODELS` in `agent.py` if models are retired.
- Open issues count includes pull requests.
- AI answers can be wrong; check important points in the repository.

## Run locally (optional, Python 3.12)
```bash
pip install -r requirements.txt
streamlit run app.py
```

Never commit API keys or connection strings.
