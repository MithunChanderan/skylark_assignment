# 🚁 Skylark Drones — Business Intelligence Agent

A production-ready conversational BI agent that lets founders ask natural language
business questions and get data-driven answers pulled live from monday.com boards —
powered by Claude AI.

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│               Streamlit Chat UI  (app.py)                │
│  Sidebar: monday.com token   │   Chat + Metrics Dashboard│
└──────────────────┬──────────────────────────────────────┘
                   │
┌──────────────────▼──────────────────────────────────────┐
│              BIAgent  (agent.py)                         │
│  claude-opus-4-6 · conversation history · system prompt  │
└──────────────────┬──────────────────────────────────────┘
                   │
┌──────────────────▼──────────────────────────────────────┐
│           DataProcessor  (data_processor.py)             │
│  Numeric cleaning · Date normalisation · Summaries       │
└──────────────────┬──────────────────────────────────────┘
                   │
┌──────────────────▼──────────────────────────────────────┐
│         monday.com GraphQL Client  (monday_client.py)    │
│  Board discovery · Paginated item fetch · Error handling  │
└──────────────────┬──────────────────────────────────────┘
                   │ HTTPS GraphQL
             ┌─────▼──────┐
             │ monday.com │
             └────────────┘
```

---

## monday.com Board Setup

### 1. Import Work Orders CSV
1. Click **+** → **New Board** → name it exactly **"Work Orders"**
2. Board menu (⋮) → **Import** → **CSV** → upload `Work_Order_Tracker_Data.csv`
3. Skip row 1 (blank) — use row 2 as headers

### 2. Import Deal Funnel CSV
1. Click **+** → **New Board** → name it exactly **"Deal Funnel"**
2. Board menu (⋮) → **Import** → **CSV** → upload `Deal_funnel_Data.csv`

> **Tip:** The app auto-detects boards by partial name match. "Work Order" will match
> "Work Orders", "deal" will match "Deal Funnel" etc.

### 3. Get your monday.com API Token
1. Click your **avatar** (bottom-left) → **Administration** → **API**
2. Click **Generate** or copy your existing token (starts with `eyJ…`)

---

## Run Locally

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set environment variables (or use .streamlit/secrets.toml below)
export ANTHROPIC_API_KEY="sk-ant-..."

# 3. Run
streamlit run app.py
```

### Local secrets file
Create `.streamlit/secrets.toml`:
```toml
ANTHROPIC_API_KEY = "sk-ant-api03-..."
MONDAY_API_TOKEN  = "eyJhbGci..."   # optional: pre-fill the sidebar token
```

---

## Deploy to Streamlit Cloud (Hosted Prototype)

### Step 1 — Push to GitHub
```bash
git init
git add .
git commit -m "Skylark BI Agent"
git remote add origin https://github.com/YOUR_USERNAME/skylark-bi-agent.git
git push -u origin main
```

### Step 2 — Deploy
1. Go to [share.streamlit.io](https://share.streamlit.io) → **New app**
2. Select your repo, branch `main`, file `app.py`
3. Click **Deploy**

### Step 3 — Add Secrets
In Streamlit Cloud dashboard → **Settings** → **Secrets**:
```toml
ANTHROPIC_API_KEY = "sk-ant-api03-..."
```

> **Note:** The Anthropic API key is loaded from deployment secrets only.
> Evaluators only need to enter their own monday.com API token in the sidebar.

---

## File Structure

```
skylark-bi-agent/
├── app.py              # Streamlit UI — chat, sidebar, metrics dashboard
├── monday_client.py    # monday.com GraphQL API wrapper with pagination
├── agent.py            # Claude-powered BIAgent with conversation memory
├── data_processor.py   # Cleaning, normalisation & agent summary builder
├── config.py           # Constants (model, board names, token limits)
├── requirements.txt    # Python dependencies
└── README.md
```

---

## Example Questions

| Category | Question |
|---|---|
| Revenue | "Show me revenue breakdown by sector" |
| Collections | "What's our total receivables and priority accounts?" |
| Pipeline | "How's our energy sector pipeline this quarter?" |
| Risk | "Which deals are overdue and what's the value at risk?" |
| Team | "Who are our top BD performers?" |
| Leadership | "Prepare a leadership update summary" |

---

## Data Quality Handling

| Issue | How It's Handled |
|---|---|
| Blank first CSV row | Skipped — header detected from row 2 |
| `"5360 HA"` quantities | Regex strips units → `5360.0` |
| Indian number format `"1,23,456"` | Commas removed → `123456.0` |
| Multiple date formats | 6 strptime patterns + dateutil fallback |
| Header artifacts in data | Rows where stage == `"Deal Stage"` skipped |
| Missing deal values | Excluded from totals; count shown as caveat |
| Negative billed amounts | Treated as credit notes; included as-is |