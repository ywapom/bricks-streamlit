# Databricks Sample Data Explorer

A small Streamlit app that browses the built-in `samples` catalog in a Databricks
Free Edition workspace (e.g. `samples.nyctaxi.trips`, `samples.tpch.*`, `samples.bakehouse.*`).

Features: pick a schema and table, preview rows, filter on any column
(range sliders, date ranges, or value pickers), and chart the result
(histogram, counts by category, or line/scatter). Query results are cached for an hour.

## Files

```
app.py                          the app
requirements.txt                Python dependencies
.streamlit/secrets.toml.example template for your credentials
tests/test_app.py               tests, with a fake Databricks connection
.gitignore                      keeps the real secrets.toml out of git
```

## 1. Get your Databricks connection details

1. Log in to your Databricks Free Edition workspace.
2. In the left sidebar click **SQL Warehouses**, open the **Serverless Starter Warehouse**
   (or whichever warehouse you have), and go to the **Connection details** tab.
3. Copy **Server hostname** (looks like `dbc-12345678-1234.cloud.databricks.com`, no `https://`)
   and **HTTP path** (looks like `/sql/1.0/warehouses/abc123...`).
4. Create a personal access token: click your profile icon (top right) → **Settings** →
   **Developer** → **Access tokens** → **Manage** → **Generate new token**.
   Give it a name and a lifetime, then copy the token (it starts with `dapi`). You only see it once.

Keep the token private. Don't paste it into chats, issues, or commit it to git.

## 2. Run it locally

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# edit .streamlit/secrets.toml and fill in the three values

streamlit run app.py
```

The first query can take up to a minute while the serverless warehouse starts.

## Run the tests

```bash
pip install pytest
pytest
```

They use a fake Databricks connection, so they need no account or credentials.

## 3. Deploy free on Streamlit Community Cloud

1. Push this folder to a GitHub repo (public is fine, since secrets are not in it).
   Double-check `secrets.toml` is **not** in the repo.
2. Go to https://share.streamlit.io, sign in with GitHub, and click **Create app**.
3. Choose your repo, branch `main`, and main file `app.py`.
4. Open **Advanced settings** → **Secrets** and paste the contents of your local
   `secrets.toml` (the `[databricks]` block with your real values).
5. Click **Deploy**. Secrets can be changed later under the app's **Settings** → **Secrets**.

Note: a public Community Cloud app can be opened by anyone with the link, and every visitor's
queries run on your warehouse with your token. For a private app, set the app's sharing to
"Only specific people" in its settings.

## Troubleshooting

- **"Could not connect"**: check the hostname has no `https://` and the token hasn't expired.
- **Slow first load**: the warehouse was asleep; it auto-starts and later loads are fast.
- **Free Edition limits**: Free Edition has daily compute quotas. If queries stop working,
  the quota may be used up for the day.
