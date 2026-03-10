"""
Skylark Drones — Business Intelligence Agent
Production build: Anthropic key pre-loaded from secrets.
Evaluators only need to enter their monday.com token.
"""

import streamlit as st
import logging
from datetime import datetime

from config import BOARD_NAMES
from monday_client import get_all_boards, get_board_items, find_board_by_name
from data_processor import DataProcessor
from agent import BIAgent

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

st.set_page_config(
    page_title="Skylark Drones — BI Agent",
    page_icon="🚁",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── CSS: Aerospace Dark Theme ────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

:root {
    --bg-base:       #080c14;
    --bg-card:       #0d1424;
    --bg-card2:      #111827;
    --border:        rgba(56,189,248,0.12);
    --border-hi:     rgba(56,189,248,0.35);
    --accent:        #38bdf8;
    --accent2:       #818cf8;
    --success:       #34d399;
    --warn:          #fbbf24;
    --danger:        #f87171;
    --txt:           #e2e8f0;
    --txt-dim:       #94a3b8;
    --txt-muted:     #64748b;
    --font:          'Space Grotesk', sans-serif;
    --mono:          'JetBrains Mono', monospace;
}
html, body, [class*="css"] { font-family: var(--font) !important; background: var(--bg-base) !important; color: var(--txt) !important; }
#MainMenu, footer, header { visibility: hidden; }
.stDeployButton { display: none; }
.main .block-container { padding: 1.5rem 2rem 5rem !important; max-width: 1100px !important; }

/* Sidebar */
section[data-testid="stSidebar"] { background: var(--bg-card) !important; border-right: 1px solid var(--border) !important; min-width: 300px !important; max-width: 340px !important; }
section[data-testid="stSidebar"] .block-container { padding: 1.5rem 1.2rem !important; }

/* Sidebar logo */
.s-logo { display:flex; align-items:center; gap:.75rem; margin-bottom:1.2rem; padding-bottom:1rem; border-bottom:1px solid var(--border); }
.s-logo-icon { width:36px; height:36px; background:linear-gradient(135deg,var(--accent),var(--accent2)); border-radius:9px; display:flex; align-items:center; justify-content:center; font-size:1.1rem; box-shadow:0 0 14px rgba(56,189,248,0.2); }
.s-logo-name { font-size:.95rem; font-weight:700; color:var(--txt); }
.s-logo-sub  { font-size:.7rem; color:var(--txt-muted); font-family:var(--mono); }
.s-section { font-size:.7rem; font-weight:700; color:var(--txt-muted); text-transform:uppercase; letter-spacing:.12em; font-family:var(--mono); margin:1.2rem 0 .6rem; padding-bottom:.4rem; border-bottom:1px solid var(--border); }

/* Sidebar data stats */
.d-stat { display:flex; justify-content:space-between; align-items:center; padding:.4rem 0; border-bottom:1px solid var(--border); font-size:.78rem; }
.d-stat-l { color:var(--txt-muted); font-family:var(--mono); }
.d-stat-v { color:var(--accent); font-weight:600; font-family:var(--mono); }

/* Inputs */
.stTextInput input { background:var(--bg-card2) !important; border:1px solid var(--border) !important; border-radius:8px !important; color:var(--txt) !important; font-family:var(--mono) !important; font-size:.82rem !important; }
.stTextInput input:focus { border-color:var(--accent) !important; box-shadow:0 0 0 2px rgba(56,189,248,0.12) !important; }
.stTextInput label { color:var(--txt-muted) !important; font-size:.72rem !important; font-weight:600 !important; text-transform:uppercase !important; letter-spacing:.08em !important; font-family:var(--mono) !important; }

/* Buttons */
.stButton > button { background:transparent !important; border:1px solid var(--border) !important; color:var(--txt-dim) !important; border-radius:8px !important; font-family:var(--font) !important; font-size:.82rem !important; font-weight:500 !important; transition:all .15s !important; }
.stButton > button:hover { border-color:var(--accent) !important; color:var(--accent) !important; background:rgba(56,189,248,0.06) !important; }
.btn-primary > button { background:linear-gradient(135deg,var(--accent),var(--accent2)) !important; border:none !important; color:#080c14 !important; font-weight:700 !important; }
.btn-primary > button:hover { opacity:.9 !important; box-shadow:0 4px 16px rgba(56,189,248,0.3) !important; color:#080c14 !important; }

/* App header */
.app-hdr { padding:.5rem 0 1.5rem; border-bottom:1px solid var(--border); margin-bottom:1.5rem; }
.app-hdr-row { display:flex; align-items:center; gap:1rem; }
.app-hdr-icon { width:44px; height:44px; background:linear-gradient(135deg,var(--accent),var(--accent2)); border-radius:12px; display:flex; align-items:center; justify-content:center; font-size:1.4rem; flex-shrink:0; box-shadow:0 0 20px rgba(56,189,248,0.25); }
.app-hdr-title { font-size:1.45rem; font-weight:700; color:var(--txt); letter-spacing:-.02em; margin:0; }
.app-hdr-sub   { font-size:.8rem; color:var(--txt-muted); font-family:var(--mono); margin:0; }

/* Metrics grid */
.metrics-grid { display:grid; grid-template-columns:repeat(4,1fr); gap:.85rem; margin-bottom:1.5rem; }
.m-card { background:var(--bg-card); border:1px solid var(--border); border-radius:12px; padding:1rem 1.2rem; position:relative; overflow:hidden; transition:border-color .2s,box-shadow .2s; }
.m-card::before { content:''; position:absolute; top:0; left:0; right:0; height:2px; background:linear-gradient(90deg,var(--accent),transparent); }
.m-card:hover { border-color:var(--border-hi); box-shadow:0 4px 24px rgba(56,189,248,0.08); }
.m-label { font-size:.7rem; font-weight:500; color:var(--txt-muted); text-transform:uppercase; letter-spacing:.08em; margin-bottom:.4rem; font-family:var(--mono); }
.m-value { font-size:1.25rem; font-weight:700; line-height:1; margin-bottom:.2rem; font-family:var(--mono); }
.m-sub   { font-size:.7rem; color:var(--txt-muted); }
.c-blue { color:var(--accent); } .c-green { color:var(--success); } .c-purple { color:var(--accent2); } .c-warn { color:var(--warn); }

/* Status chips */
.chips-row { display:flex; gap:.6rem; align-items:center; margin-bottom:1.2rem; flex-wrap:wrap; }
.chip { display:inline-flex; align-items:center; gap:.3rem; padding:.28rem .75rem; border-radius:999px; font-size:.73rem; font-weight:500; font-family:var(--mono); border:1px solid; }
.chip-g { background:rgba(52,211,153,0.08);  color:var(--success); border-color:rgba(52,211,153,0.25); }
.chip-b { background:rgba(56,189,248,0.08);  color:var(--accent);  border-color:rgba(56,189,248,0.25); }
.chip-y { background:rgba(251,191,36,0.08);  color:var(--warn);    border-color:rgba(251,191,36,0.25); }
.chip-r { background:rgba(248,113,113,0.08); color:var(--danger);  border-color:rgba(248,113,113,0.25); }

/* Starters */
.starters-lbl { font-size:.72rem; font-weight:600; color:var(--txt-muted); text-transform:uppercase; letter-spacing:.1em; font-family:var(--mono); margin-bottom:.65rem; }

/* Chat messages */
[data-testid="stChatMessageContent"] { background:var(--bg-card) !important; border:1px solid var(--border) !important; border-radius:12px !important; padding:1rem 1.25rem !important; font-size:.88rem !important; line-height:1.7 !important; }
[data-testid="stChatMessageContent"] p { color:var(--txt) !important; }
[data-testid="stChatMessageContent"] h1,[data-testid="stChatMessageContent"] h2,[data-testid="stChatMessageContent"] h3 { color:var(--accent) !important; font-weight:600 !important; }
[data-testid="stChatMessageContent"] table { width:100%; border-collapse:collapse; font-size:.82rem; font-family:var(--mono); }
[data-testid="stChatMessageContent"] th { background:rgba(56,189,248,0.08); color:var(--accent); padding:.5rem .75rem; text-align:left; font-weight:600; border-bottom:1px solid var(--border-hi); }
[data-testid="stChatMessageContent"] td { padding:.4rem .75rem; border-bottom:1px solid var(--border); color:var(--txt-dim); }
[data-testid="stChatMessageContent"] tr:hover td { background:rgba(56,189,248,0.03); }
[data-testid="stChatMessageContent"] code { background:rgba(56,189,248,0.1) !important; color:var(--accent) !important; border-radius:4px !important; padding:.1em .4em !important; font-family:var(--mono) !important; font-size:.85em !important; }
[data-testid="stChatMessageContent"] strong { color:var(--txt) !important; }
[data-testid="stChatMessageContent"] li { color:var(--txt-dim) !important; margin-bottom:.2rem; }

/* Chat input */
[data-testid="stChatInput"] textarea { background:var(--bg-card) !important; border:1px solid var(--border) !important; border-radius:12px !important; color:var(--txt) !important; font-family:var(--font) !important; font-size:.88rem !important; }
[data-testid="stChatInput"] textarea:focus { border-color:var(--accent) !important; box-shadow:0 0 0 2px rgba(56,189,248,0.12) !important; }

/* Onboarding */
.onboard { background:var(--bg-card); border:1px solid var(--border); border-radius:16px; padding:2.5rem; text-align:center; margin:2rem 0; }
.onboard-icon  { font-size:3rem; margin-bottom:1rem; }
.onboard-title { font-size:1.2rem; font-weight:700; color:var(--txt); margin-bottom:.5rem; }
.onboard-text  { font-size:.88rem; color:var(--txt-muted); line-height:1.6; }
.features { display:grid; grid-template-columns:repeat(2,1fr); gap:.75rem; margin-top:1.5rem; text-align:left; }
.feature { background:var(--bg-card2); border:1px solid var(--border); border-radius:10px; padding:.75rem 1rem; font-size:.82rem; color:var(--txt-dim); line-height:1.4; }
.feature strong { color:var(--accent); display:block; margin-bottom:.2rem; font-size:.78rem; }

/* Misc */
hr { border-color:var(--border) !important; margin:1rem 0 !important; }
.stAlert { background:var(--bg-card) !important; border-radius:10px !important; font-size:.84rem !important; }
::-webkit-scrollbar { width:5px; height:5px; }
::-webkit-scrollbar-track { background:var(--bg-base); }
::-webkit-scrollbar-thumb { background:var(--border); border-radius:999px; }
</style>
""", unsafe_allow_html=True)


# ─── Session State ─────────────────────────────────────────────────────────────
def _init():
    defs = {
        "messages": [], "agent": None, "data_loaded": False,
        "monday_token": "", "board_ids": {}, "wo_count": 0,
        "deal_count": 0, "last_refresh": None, "all_boards": [],
        "connection_error": None, "pending_starter": None, "metrics": {},
    }
    for k, v in defs.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init()


# ─── Get Anthropic key from secrets (never from user input) ───────────────────
def _get_gemini_key() -> str:
    try:
        return st.secrets["GEMINI_API_KEY"]
    except Exception:
        return ""


# ─── Metrics ───────────────────────────────────────────────────────────────────
def _compute_metrics(work_orders, deals) -> dict:
    dp = DataProcessor
    tc  = sum((w.get("Amount in Rupees (Incl of GST) (Masked)") or 0) for w in work_orders)
    col = sum((w.get("Collected Amount in Rupees (Incl of GST.) (Masked)") or 0) for w in work_orders)
    rec = sum((w.get("Amount Receivable (Masked)") or 0) for w in work_orders)
    pip = sum((d.get("Masked Deal value") or 0) for d in deals if d.get("is_active"))
    return {
        "total_contract":  dp._fmt_inr(tc),
        "total_collected": dp._fmt_inr(col),
        "total_receivable":dp._fmt_inr(rec),
        "total_pipeline":  dp._fmt_inr(pip),
        "collection_rate": f"{(col/tc*100):.1f}%" if tc else "—",
        "active_deals":    sum(1 for d in deals if d.get("is_active")),
        "late_deals":      sum(1 for d in deals if d.get("is_late")),
        "open_wo":         sum(1 for w in work_orders if (w.get("WO Status (billed)") or "").lower() == "open"),
        "priority_ar":     sum(1 for w in work_orders if (w.get("AR Priority account") or "").lower() == "priority"),
    }


# ─── Data Loading ──────────────────────────────────────────────────────────────
def load_data(monday_token, wo_id=None, deal_id=None):
    gemini_key = _get_gemini_key()
    if not gemini_key:
        st.session_state.connection_error = (
            "⚠️ Gemini API key not configured in deployment secrets. "
            "Contact the administrator."
        )
        return
    try:
        st.session_state.connection_error = None
        boards = get_all_boards(monday_token)
        st.session_state.all_boards = boards
        if not boards:
            st.session_state.connection_error = "No boards found. Check your monday.com token permissions."
            return

        if not wo_id:
            b = find_board_by_name(boards, BOARD_NAMES["work_orders"])
            wo_id = b["id"] if b else None
        if not deal_id:
            b = find_board_by_name(boards, BOARD_NAMES["deals"])
            deal_id = b["id"] if b else None

        if not wo_id and not deal_id:
            names = ", ".join(b["name"] for b in boards)
            st.session_state.connection_error = (
                f"Could not auto-detect boards. Available: **{names}**. "
                "Please select them below."
            )
            return

        raw_wo    = get_board_items(monday_token, wo_id)   if wo_id   else []
        raw_deals = get_board_items(monday_token, deal_id) if deal_id else []

        dp          = DataProcessor()
        clean_wo    = dp.clean_work_orders(raw_wo)
        clean_deals = dp.clean_deals(raw_deals)
        summary     = dp.summarize_for_agent(clean_wo, clean_deals)

        st.session_state.metrics = _compute_metrics(clean_wo, clean_deals)

        agent = BIAgent(api_key=gemini_key)
        agent.load_data(clean_wo, clean_deals, summary)

        st.session_state.agent        = agent
        st.session_state.data_loaded  = True
        st.session_state.wo_count     = len(clean_wo)
        st.session_state.deal_count   = len(clean_deals)
        st.session_state.board_ids    = {"work_orders": wo_id, "deals": deal_id}
        st.session_state.last_refresh = datetime.now()
        st.session_state.messages     = []

    except ValueError as e:
        st.session_state.connection_error = str(e)
    except Exception as e:
        logger.exception("load_data error")
        st.session_state.connection_error = f"Unexpected error: {e}"


# ─── Sidebar ───────────────────────────────────────────────────────────────────
def render_sidebar():
    with st.sidebar:
        st.markdown("""
        <div class="s-logo">
            <div class="s-logo-icon">🚁</div>
            <div>
                <div class="s-logo-name">Skylark Drones</div>
                <div class="s-logo-sub">BI Agent v1.0</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown('<div class="s-section">🔑 monday.com Connection</div>', unsafe_allow_html=True)

        default_token = ""
        try:
            default_token = st.secrets.get("MONDAY_API_TOKEN", "")
        except Exception:
            pass

        monday_token = st.text_input(
            "monday.com API Token",
            value=st.session_state.monday_token or default_token,
            type="password",
            help="Avatar (bottom-left) → Administration → API",
        )
        st.session_state.monday_token = monday_token

        # Board override (shown when auto-detect fails)
        wo_id = deal_id = None
        if st.session_state.all_boards and "auto-detect" in (st.session_state.connection_error or ""):
            st.markdown('<div class="s-section">📋 Select Boards</div>', unsafe_allow_html=True)
            opts  = {b["name"]: b["id"] for b in st.session_state.all_boards}
            names = list(opts.keys())
            wo_id   = opts[st.selectbox("Work Orders board", options=names, index=0)]
            deal_id = opts[st.selectbox("Deal Funnel board", options=names, index=min(1, len(names)-1))]

        st.markdown("")
        st.markdown('<div class="btn-primary">', unsafe_allow_html=True)
        if st.button("⚡ Connect & Load Data", disabled=not monday_token, use_container_width=True):
            with st.spinner("Connecting to monday.com…"):
                load_data(monday_token, wo_id, deal_id)
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

        if st.session_state.connection_error:
            st.error(st.session_state.connection_error)

        if st.session_state.data_loaded:
            m = st.session_state.metrics
            st.markdown('<div class="s-section">📊 Data Status</div>', unsafe_allow_html=True)
            rows = [
                ("Work Orders",  str(st.session_state.wo_count)),
                ("Deals",        str(st.session_state.deal_count)),
                ("Open WOs",     str(m.get("open_wo","—"))),
                ("Active Deals", str(m.get("active_deals","—"))),
                ("Priority AR",  str(m.get("priority_ar","—"))),
                ("Late Deals",   str(m.get("late_deals","—"))),
            ]
            st.markdown(
                "".join(f'<div class="d-stat"><span class="d-stat-l">{l}</span><span class="d-stat-v">{v}</span></div>' for l, v in rows),
                unsafe_allow_html=True,
            )
            if st.session_state.last_refresh:
                mins = max(0, int((datetime.now() - st.session_state.last_refresh).total_seconds() / 60))
                st.markdown(f'<div style="font-size:.7rem;color:var(--txt-muted);font-family:var(--mono);margin-top:.5rem;">Last synced {mins}m ago</div>', unsafe_allow_html=True)

            st.markdown('<div class="s-section">⚙️ Actions</div>', unsafe_allow_html=True)
            c1, c2 = st.columns(2)
            with c1:
                if st.button("🔄 Refresh", use_container_width=True):
                    with st.spinner("Refreshing…"):
                        load_data(
                            st.session_state.monday_token,
                            st.session_state.board_ids.get("work_orders"),
                            st.session_state.board_ids.get("deals"),
                        )
                    st.rerun()
            with c2:
                if st.button("🗑️ Clear", use_container_width=True):
                    st.session_state.messages = []
                    if st.session_state.agent:
                        st.session_state.agent.reset_conversation()
                    st.rerun()

        st.markdown("---")
        st.markdown(
            '<div style="font-size:.7rem;color:var(--txt-muted);text-align:center;font-family:var(--mono);">'
            'Skylark Drones Internal · Powered by Claude</div>',
            unsafe_allow_html=True,
        )


# ─── Metrics Dashboard ─────────────────────────────────────────────────────────
def render_metrics():
    m    = st.session_state.metrics
    late = m.get("late_deals", 0)
    late_cls = "c-warn" if late > 0 else "c-green"
    st.markdown(f"""
    <div class="metrics-grid">
        <div class="m-card">
            <div class="m-label">Total Contract Value</div>
            <div class="m-value c-blue">₹{m.get('total_contract','—')}</div>
            <div class="m-sub">Incl. GST · All work orders</div>
        </div>
        <div class="m-card">
            <div class="m-label">Total Collected</div>
            <div class="m-value c-green">₹{m.get('total_collected','—')}</div>
            <div class="m-sub">Collection rate: {m.get('collection_rate','—')}</div>
        </div>
        <div class="m-card">
            <div class="m-label">Total Receivable</div>
            <div class="m-value c-purple">₹{m.get('total_receivable','—')}</div>
            <div class="m-sub">{m.get('priority_ar',0)} priority accounts</div>
        </div>
        <div class="m-card">
            <div class="m-label">Active Pipeline</div>
            <div class="m-value c-blue">₹{m.get('total_pipeline','—')}</div>
            <div class="m-sub">{m.get('active_deals',0)} deals · <span class="{late_cls}">{late} overdue</span></div>
        </div>
    </div>
    """, unsafe_allow_html=True)


# ─── Chat ──────────────────────────────────────────────────────────────────────
STARTERS = [
    ("📊", "Revenue by sector",         "Show me revenue breakdown by sector with collection rates"),
    ("💰", "Receivables & priority ACs","What's our total receivables and who are the priority accounts?"),
    ("🔮", "Energy sector pipeline",    "How's our pipeline looking for energy sector this quarter?"),
    ("⚠️", "Overdue deals at risk",     "Which deals are overdue and what's the total value at risk?"),
    ("📋", "Leadership update",         "Prepare a leadership update summary"),
    ("👥", "Top BD performers",         "Who are our top-performing BD personnel by deal value?"),
]


def handle_user_input(user_message: str):
    st.session_state.messages.append({"role": "user", "content": user_message})
    agent: BIAgent = st.session_state.agent
    if agent is None:
        st.session_state.messages.append({"role": "assistant", "content": "⚠️ Agent not initialised. Please connect first."})
        return
    with st.spinner("🤔 Analyzing your data…"):
        response = agent.chat(user_message)
    st.session_state.messages.append({"role": "assistant", "content": response})


def render_chat():
    # Header
    st.markdown("""
    <div class="app-hdr">
        <div class="app-hdr-row">
            <div class="app-hdr-icon">🚁</div>
            <div>
                <div class="app-hdr-title">Skylark Drones BI Agent</div>
                <div class="app-hdr-sub">monday.com · gemini-1.5-pro · live data</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Onboarding
    if not st.session_state.data_loaded:
        st.markdown("""
        <div class="onboard">
            <div class="onboard-icon">🛰️</div>
            <div class="onboard-title">Connect your monday.com workspace</div>
            <div class="onboard-text">
                Paste your monday.com API token in the sidebar and click Connect.<br>
                The agent will load your Work Orders and Deal Funnel boards and answer
                any business question in plain English.
            </div>
            <div class="features">
                <div class="feature"><strong>📊 Revenue Analysis</strong>Sector-wise breakdown, billing gaps, collection rates</div>
                <div class="feature"><strong>🔮 Pipeline Health</strong>Stage funnel, overdue deals, closure probabilities</div>
                <div class="feature"><strong>💰 AR Tracking</strong>Priority accounts, receivables, collection status</div>
                <div class="feature"><strong>📋 Leadership Reports</strong>One-shot executive summaries for board updates</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        return

    # Metrics dashboard
    render_metrics()

    # Status chips
    m    = st.session_state.metrics
    late = m.get("late_deals", 0)
    late_chip = (f'<span class="chip chip-y">⚠️ {late} overdue</span>' if late
                 else '<span class="chip chip-g">✅ No overdue deals</span>')
    mins = max(0, int((datetime.now() - st.session_state.last_refresh).total_seconds() / 60)) if st.session_state.last_refresh else 0
    st.markdown(f"""
    <div class="chips-row">
        <span class="chip chip-g">✅ {st.session_state.wo_count} Work Orders</span>
        <span class="chip chip-b">📊 {st.session_state.deal_count} Deals</span>
        {late_chip}
        <span class="chip chip-b">🕐 Synced {mins}m ago</span>
    </div>
    """, unsafe_allow_html=True)

    # Chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"], avatar="🧑‍💼" if msg["role"] == "user" else "🤖"):
            st.markdown(msg["content"])

    # Starter chips (empty chat only)
    if not st.session_state.messages:
        st.markdown('<div class="starters-lbl">💡 Suggested questions — click to ask</div>', unsafe_allow_html=True)
        cols = st.columns(3)
        for i, (icon, label, question) in enumerate(STARTERS):
            with cols[i % 3]:
                if st.button(f"{icon} {label}", key=f"s_{i}", use_container_width=True):
                    st.session_state.pending_starter = question
                    st.rerun()

    # Resolve pending starter after rerun
    if st.session_state.pending_starter:
        q = st.session_state.pending_starter
        st.session_state.pending_starter = None
        handle_user_input(q)
        st.rerun()

    # Chat input
    if prompt := st.chat_input("Ask anything about your pipeline, revenue, or operations…"):
        handle_user_input(prompt)
        st.rerun()


# ─── Main ──────────────────────────────────────────────────────────────────────
def main():
    render_sidebar()
    render_chat()

if __name__ == "__main__":
    main()