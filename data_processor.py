"""
Data cleaning, normalization, and summarization for the Skylark Drones BI Agent.
Handles messy monday.com data and prepares it for the Claude agent.
"""

import re
import logging
from datetime import datetime
from dateutil import parser as date_parser

logger = logging.getLogger(__name__)

# ─── Amount / money field names in Work Orders ────────────────────────────────
AMOUNT_FIELDS = [
    "Amount in Rupees (Excl of GST) (Masked)",
    "Amount in Rupees (Incl of GST) (Masked)",
    "Billed Value in Rupees (Excl of GST.) (Masked)",
    "Billed Value in Rupees (Incl of GST.) (Masked)",
    "Collected Amount in Rupees (Incl of GST.) (Masked)",
    "Amount to be billed in Rs. (Exl. of GST)",
    "Amount to be billed in Rs. (Incl. of GST)",
    "Amount Receivable (Masked)",
]

# ─── Quantity field names ────────────────────────────────────────────────────
QUANTITY_FIELDS = [
    "Quantity by Ops",
    "Quantities as per PO",
    "Quantity billed (till date)",
    "Balance in quantity",
]

# ─── Date field names in Work Orders ─────────────────────────────────────────
WO_DATE_FIELDS = [
    "Data Delivery Date",
    "Date of PO/LOI",
    "Probable Start Date",
    "Probable End Date",
    "Last invoice date",
    "Collection Date",
]

# ─── Date field names in Deals ───────────────────────────────────────────────
DEAL_DATE_FIELDS = [
    "Close Date (A)",
    "Tentative Close Date",
    "Created Date",
]

# ─── Deal Stage → Number Mapping ─────────────────────────────────────────────
STAGE_MAP = {
    "A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6,
    "G": 7, "H": 8, "I": 9, "J": 10, "K": 11, "L": 12,
    "M": 13, "N": 14, "O": 15, "P": 16,
}


class DataProcessor:
    """Cleans, normalizes, and summarizes monday.com board data."""

    # ─── Primitive Cleaners ──────────────────────────────────────────────────

    @staticmethod
    def clean_numeric(value: str) -> float | None:
        """
        Extract a numeric value from messy strings.

        Examples:
            '5360 HA'       → 5360.0
            '2665 HA'       → 2665.0
            '1,23,456.78'   → 123456.78
            ''              → None
            '0'             → 0.0
            'Rs. 50,000'    → 50000.0
        """
        if value is None:
            return None

        value = str(value).strip()
        if not value:
            return None

        # Find all numeric-looking parts (digits, commas, dots, minus)
        match = re.search(r'-?[\d,]+\.?\d*', value.replace(" ", ""))
        if not match:
            return None

        num_str = match.group()
        # Remove Indian/international comma formatting
        num_str = num_str.replace(",", "")

        try:
            return float(num_str)
        except ValueError:
            return None

    @staticmethod
    def clean_date(value: str) -> str | None:
        """
        Normalize a date string to YYYY-MM-DD format.

        Handles: '2025-09-27', '27/09/2025', 'Sep 2025', empty strings.
        Returns None for empty or un-parseable values.
        """
        if value is None:
            return None

        value = str(value).strip()
        if not value:
            return None

        # Try common formats first (faster than dateutil)
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%b %Y", "%B %Y"):
            try:
                return datetime.strptime(value, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue

        # Fall back to dateutil's fuzzy parser
        try:
            return date_parser.parse(value, fuzzy=True).strftime("%Y-%m-%d")
        except (ValueError, OverflowError):
            logger.debug(f"Could not parse date: {value!r}")
            return None

    # ─── Work Orders Cleaning ────────────────────────────────────────────────

    @staticmethod
    def clean_work_orders(items: list[dict]) -> list[dict]:
        """
        Clean and enrich Work Orders data.

        - Skips blank or header rows
        - Cleans all amount and quantity fields
        - Normalizes dates and status values
        - Adds computed fields: collection_rate, billing_gap
        """
        cleaned = []
        dp = DataProcessor

        for item in items:
            deal_name = item.get("Deal name masked", "").strip()
            # Skip blank rows or rows that look like headers
            if not deal_name or deal_name.lower() in ("deal name masked", "deal name"):
                continue

            row = dict(item)  # shallow copy

            # ── Clean amount fields ──
            for field in AMOUNT_FIELDS:
                if field in row:
                    row[field] = dp.clean_numeric(row[field])

            # ── Clean quantity fields ──
            for field in QUANTITY_FIELDS:
                if field in row:
                    row[field] = dp.clean_numeric(row[field])

            # ── Clean date fields ──
            for field in WO_DATE_FIELDS:
                if field in row:
                    row[field] = dp.clean_date(row[field])

            # ── Normalize status to title case ──
            for status_field in ("Execution Status", "Invoice Status", "WO Status (billed)",
                                 "Collection status", "Billing Status"):
                val = row.get(status_field, "")
                if val and isinstance(val, str):
                    row[status_field] = val.strip().title()

            # ── Computed: collection_rate ──
            total_incl = row.get("Amount in Rupees (Incl of GST) (Masked)")
            collected = row.get("Collected Amount in Rupees (Incl of GST.) (Masked)")
            if total_incl and collected and total_incl > 0:
                row["collection_rate"] = round(collected / total_incl, 4)
            else:
                row["collection_rate"] = None

            # ── Computed: billing_gap ──
            row["billing_gap"] = row.get("Amount to be billed in Rs. (Incl. of GST)")

            cleaned.append(row)

        logger.info(f"Cleaned {len(cleaned)} work orders (from {len(items)} raw items)")
        return cleaned

    # ─── Deal Funnel Cleaning ────────────────────────────────────────────────

    @staticmethod
    def clean_deals(items: list[dict]) -> list[dict]:
        """
        Clean and enrich Deal Funnel data.

        - Skips header artifact rows
        - Cleans deal values and dates
        - Adds computed fields: stage_number, is_active, is_late
        """
        cleaned = []
        dp = DataProcessor
        today_str = datetime.now().strftime("%Y-%m-%d")

        for item in items:
            deal_stage = item.get("Deal Stage", "").strip()
            # Skip header artifacts
            if deal_stage.lower() == "deal stage" or not deal_stage:
                continue

            row = dict(item)

            # ── Clean deal value ──
            row["Masked Deal value"] = dp.clean_numeric(row.get("Masked Deal value", ""))

            # ── Clean date fields ──
            for field in DEAL_DATE_FIELDS:
                if field in row:
                    row[field] = dp.clean_date(row[field])

            # ── Normalize text fields to title case ──
            for field in ("Deal Status", "Closure Probability"):
                val = row.get(field, "")
                if val and isinstance(val, str):
                    row[field] = val.strip().title()

            # ── Computed: stage_number ──
            stage_letter = deal_stage[0].upper() if deal_stage else ""
            row["stage_number"] = STAGE_MAP.get(stage_letter, 0)

            # ── Computed: is_active ──
            deal_status = row.get("Deal Status", "").lower()
            row["is_active"] = (
                deal_status == "open"
                and stage_letter not in ("L", "N", "O")
            )

            # ── Computed: is_late ──
            tent_close = row.get("Tentative Close Date")
            row["is_late"] = (
                tent_close is not None
                and tent_close < today_str
                and deal_status == "open"
            )

            cleaned.append(row)

        logger.info(f"Cleaned {len(cleaned)} deals (from {len(items)} raw items)")
        return cleaned

    # ─── Summary for Agent System Prompt ─────────────────────────────────────

    @staticmethod
    def summarize_for_agent(work_orders: list[dict], deals: list[dict]) -> str:
        """
        Build a compact markdown business summary for the agent's system prompt.

        Includes: aggregate metrics, sector breakdowns, pipeline staging,
        and data-quality warnings.
        """
        dp = DataProcessor
        lines = ["# Business Data Summary", ""]

        # ───────── Work Orders Summary ──────────
        lines.append("## Work Orders Overview")
        lines.append(f"- **Total work orders:** {len(work_orders)}")

        total_contract = sum(
            (wo.get("Amount in Rupees (Incl of GST) (Masked)") or 0)
            for wo in work_orders
        )
        total_contract_excl = sum(
            (wo.get("Amount in Rupees (Excl of GST) (Masked)") or 0)
            for wo in work_orders
        )
        total_billed = sum(
            (wo.get("Billed Value in Rupees (Incl of GST.) (Masked)") or 0)
            for wo in work_orders
        )
        total_collected = sum(
            (wo.get("Collected Amount in Rupees (Incl of GST.) (Masked)") or 0)
            for wo in work_orders
        )
        total_receivable = sum(
            (wo.get("Amount Receivable (Masked)") or 0)
            for wo in work_orders
        )

        lines.append(f"- **Total contract value (incl GST):** ₹{dp._fmt_inr(total_contract)}")
        lines.append(f"- **Total contract value (excl GST):** ₹{dp._fmt_inr(total_contract_excl)}")
        lines.append(f"- **Total billed (incl GST):** ₹{dp._fmt_inr(total_billed)}")
        lines.append(f"- **Total collected (incl GST):** ₹{dp._fmt_inr(total_collected)}")
        lines.append(f"- **Total receivable:** ₹{dp._fmt_inr(total_receivable)}")
        lines.append("")

        # ── Sector breakdown ──
        lines.append("### Work Orders by Sector")
        sector_data = {}
        for wo in work_orders:
            sector = wo.get("Sector", "Unknown") or "Unknown"
            sector = sector.strip().title()
            sector_data.setdefault(sector, {"count": 0, "value": 0})
            sector_data[sector]["count"] += 1
            sector_data[sector]["value"] += wo.get("Amount in Rupees (Incl of GST) (Masked)") or 0

        lines.append("| Sector | Count | Contract Value (Incl GST) |")
        lines.append("|--------|------:|-------------------------:|")
        for sector in sorted(sector_data, key=lambda s: sector_data[s]["value"], reverse=True):
            d = sector_data[sector]
            lines.append(f"| {sector} | {d['count']} | ₹{dp._fmt_inr(d['value'])} |")
        lines.append("")

        # ── Execution Status breakdown ──
        lines.append("### Work Orders by Execution Status")
        status_counts = {}
        for wo in work_orders:
            status = wo.get("Execution Status", "Unknown") or "Unknown"
            status_counts[status] = status_counts.get(status, 0) + 1

        for status in sorted(status_counts, key=status_counts.get, reverse=True):
            lines.append(f"- {status}: {status_counts[status]}")
        lines.append("")

        # ───────── Deal Funnel Summary ──────────
        lines.append("## Deal Funnel Overview")
        lines.append(f"- **Total deals:** {len(deals)}")

        total_pipeline = sum(
            (d.get("Masked Deal value") or 0)
            for d in deals
        )
        lines.append(f"- **Total pipeline value:** ₹{dp._fmt_inr(total_pipeline)}")

        high_prob_value = sum(
            (d.get("Masked Deal value") or 0)
            for d in deals
            if (d.get("Closure Probability", "").lower() == "high"
                and d.get("is_active"))
        )
        lines.append(f"- **High-probability pipeline:** ₹{dp._fmt_inr(high_prob_value)}")
        lines.append("")

        # ── Deal Stage buckets ──
        lines.append("### Deals by Stage Bucket")
        buckets = {
            "Early (A–C: Lead → Demo)": 0,
            "Mid (D–F: Feasibility → Negotiation)": 0,
            "Late (G–H: Won / WO Received)": 0,
            "Execution (I–K: POC → Accrued)": 0,
            "Lost / Hold / Not Relevant (L–O)": 0,
            "Completed (P+)": 0,
        }
        for d in deals:
            sn = d.get("stage_number", 0)
            if 1 <= sn <= 3:
                buckets["Early (A–C: Lead → Demo)"] += 1
            elif 4 <= sn <= 6:
                buckets["Mid (D–F: Feasibility → Negotiation)"] += 1
            elif 7 <= sn <= 8:
                buckets["Late (G–H: Won / WO Received)"] += 1
            elif 9 <= sn <= 11:
                buckets["Execution (I–K: POC → Accrued)"] += 1
            elif 12 <= sn <= 15:
                buckets["Lost / Hold / Not Relevant (L–O)"] += 1
            else:
                buckets["Completed (P+)"] += 1

        for bucket, count in buckets.items():
            lines.append(f"- {bucket}: {count}")
        lines.append("")

        # ── Top sectors by deal value ──
        lines.append("### Top Sectors by Deal Pipeline Value")
        deal_sector_data = {}
        for d in deals:
            sector = d.get("Sector/service", "Unknown") or "Unknown"
            sector = sector.strip().title()
            deal_sector_data.setdefault(sector, 0)
            deal_sector_data[sector] += d.get("Masked Deal value") or 0

        top_sectors = sorted(deal_sector_data.items(), key=lambda x: x[1], reverse=True)[:5]
        for sector, val in top_sectors:
            lines.append(f"- {sector}: ₹{dp._fmt_inr(val)}")
        lines.append("")

        # ── Data Quality Warnings ──
        warnings = []
        missing_val_deals = sum(1 for d in deals if d.get("Masked Deal value") is None)
        if missing_val_deals:
            warnings.append(f"{missing_val_deals} deals have no deal value (excluded from pipeline totals)")

        missing_close = sum(
            1 for d in deals
            if d.get("is_active") and not d.get("Tentative Close Date")
        )
        if missing_close:
            warnings.append(f"{missing_close} active deals have no tentative close date")

        late_deals = sum(1 for d in deals if d.get("is_late"))
        if late_deals:
            warnings.append(f"{late_deals} deals are past their tentative close date and still open")

        missing_amount_wo = sum(
            1 for wo in work_orders
            if wo.get("Amount in Rupees (Incl of GST) (Masked)") is None
               or wo.get("Amount in Rupees (Incl of GST) (Masked)") == 0
        )
        if missing_amount_wo:
            warnings.append(f"{missing_amount_wo} work orders have zero/missing contract value")

        priority_ar = sum(
            1 for wo in work_orders
            if (wo.get("AR Priority account", "") or "").lower() == "priority"
        )
        if priority_ar:
            warnings.append(f"{priority_ar} work orders flagged as AR Priority accounts")

        if warnings:
            lines.append("### ⚠️ Data Quality Notes")
            for w in warnings:
                lines.append(f"- {w}")
            lines.append("")

        return "\n".join(lines)

    # ─── Helper ──────────────────────────────────────────────────────────────

    @staticmethod
    def _fmt_inr(amount: float) -> str:
        """Format an amount in Indian lakh/crore notation."""
        if amount is None or amount == 0:
            return "0"
        abs_amount = abs(amount)
        sign = "-" if amount < 0 else ""
        if abs_amount >= 1_00_00_000:
            return f"{sign}{abs_amount / 1_00_00_000:,.2f} Cr"
        elif abs_amount >= 1_00_000:
            return f"{sign}{abs_amount / 1_00_000:,.2f} L"
        else:
            return f"{sign}{abs_amount:,.0f}"
