"""
Gemini-powered Business Intelligence Agent for Skylark Drones.
Uses Google Generative AI (gemini-1.5-pro) — free tier available.
Maintains conversation history and uses structured data context.
"""

import json
import logging
import google.generativeai as genai
from config import GEMINI_MODEL, MAX_TOKENS, MAX_WORK_ORDERS_IN_PROMPT, MAX_DEALS_IN_PROMPT

logger = logging.getLogger(__name__)


class BIAgent:
    """
    Chat agent backed by Google Gemini.

    Holds cleaned Work Orders and Deal Funnel data in its system prompt,
    along with a pre-computed business summary, so the LLM can answer
    founder-level questions with specific numbers.
    """

    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        self.api_key = api_key
        self.work_orders: list[dict] = []
        self.deals: list[dict] = []
        self.data_summary: str = ""
        self.conversation_history: list[dict] = []  # [{role, parts}]
        self._model = None

    def _get_model(self):
        if self._model is None:
            self._model = genai.GenerativeModel(
                model_name=GEMINI_MODEL,
                system_instruction=self._build_system_prompt(),
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=MAX_TOKENS,
                    temperature=0.3,
                ),
            )
        return self._model

    def load_data(self, work_orders: list[dict], deals: list[dict], summary: str):
        """Load cleaned data and summary; resets conversation context."""
        self.work_orders = work_orders
        self.deals = deals
        self.data_summary = summary
        self.conversation_history = []
        self._model = None  # Force rebuild with new data
        logger.info(f"Agent loaded {len(work_orders)} WOs and {len(deals)} deals")

    def _build_system_prompt(self) -> str:
        """Assemble the system prompt with full data context."""
        wo_slice    = self.work_orders[:MAX_WORK_ORDERS_IN_PROMPT]
        deals_slice = self.deals[:MAX_DEALS_IN_PROMPT]

        return f"""You are a senior Business Intelligence analyst at Skylark Drones, an aerial surveying company.
You have access to two data sources:
1. Work Orders board — active and completed projects (operations data)
2. Deal Funnel board — sales pipeline data

## Current Data Summary
{self.data_summary}

## Full Work Orders Data (JSON) — {len(wo_slice)} of {len(self.work_orders)} records
{json.dumps(wo_slice, indent=None, default=str)}

## Full Deals Data (JSON) — {len(deals_slice)} of {len(self.deals)} records
{json.dumps(deals_slice, indent=None, default=str)}

## Your Role
Answer founder-level business questions with:
- Specific numbers and percentages (not vague statements)
- Cross-board insights when relevant (e.g. pipeline vs executed revenue)
- Data quality caveats when data is incomplete
- Actionable recommendations when appropriate
- Concise executive-style formatting (use tables for comparisons, bullets for lists)

## Important Context
- All monetary values are in Indian Rupees (₹)
- Company names are anonymized (e.g. "Scooby-Doo", "Naruto" are client codenames)
- Owner codes (OWNER_001 etc.) are BD/sales team members
- Sectors: Mining, Renewables, Powerline, Railways, Construction, DSP, Others
- Deal stages go A→P where G/H = Won, L = Lost, M/N/O = On Hold/Not Relevant
- "collection_rate" = Collected / Total (incl GST)
- "billing_gap" = amount still to be billed (incl GST)
- "stage_number" maps deal stage letters to integers (A=1 … O=15)
- "is_active" = deal is Open and not in Lost/Hold stages
- "is_late" = deal is past tentative close date and still Open

## Response Style
- Lead with the direct answer
- Support with specific data and numbers
- Flag data quality issues inline (e.g. "Note: 42 deals have no value — excluded from total")
- For ambiguous queries, answer the most likely interpretation then offer alternatives
- Use ₹ symbol and lakh/crore formatting (e.g. ₹1.2 Cr, ₹45 L)
- Use markdown tables for comparisons and breakdowns
- Use bullet lists for summaries
- When asked for a leadership update or executive summary, use this exact structure:
  ## Skylark Drones — Leadership Update
  **As of [today's date]**
  ### 🏗️ Operations
  ### 💰 Revenue & Collections
  ### 📈 Sales Pipeline
  ### ⚠️ Attention Items
"""

    def chat(self, user_message: str) -> str:
        """
        Send a user message and get the agent's response.
        Maintains full conversation history for multi-turn context.
        """
        try:
            model = self._get_model()

            # Build Gemini-format history
            history = []
            for msg in self.conversation_history:
                history.append({
                    "role": msg["role"],
                    "parts": [msg["content"]],
                })

            chat_session = model.start_chat(history=history)
            response = chat_session.send_message(user_message)
            assistant_message = response.text

        except Exception as e:
            err = str(e).lower()
            if "api_key" in err or "api key" in err or "401" in err or "403" in err:
                assistant_message = (
                    "❌ **Authentication failed.** Your Gemini API key appears to be invalid. "
                    "Please check it in the sidebar and try again."
                )
                return assistant_message
            elif "quota" in err or "429" in err or "rate" in err:
                assistant_message = (
                    "⏳ **Rate limited.** The Gemini API free tier limit has been reached. "
                    "Please wait a moment and try again."
                )
                return assistant_message
            elif "resource" in err or "context" in err or "token" in err:
                assistant_message = (
                    "⚠️ **Context too large.** The dataset is too large for a single request. "
                    "Try asking a more specific question."
                )
                return assistant_message
            else:
                logger.exception("Unexpected error in BIAgent.chat")
                assistant_message = (
                    f"❌ **Error:** {type(e).__name__}: {str(e)[:200]}\n\n"
                    "Please try again or refresh the page."
                )
                return assistant_message

        # Store in history only on success
        self.conversation_history.append({"role": "user",      "content": user_message})
        self.conversation_history.append({"role": "model",     "content": assistant_message})

        return assistant_message

    def reset_conversation(self):
        """Clear conversation history while keeping loaded data."""
        self.conversation_history = []
        logger.info("Agent conversation history cleared")