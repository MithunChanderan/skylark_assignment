# Skylark Drones BI Agent — Configuration

MONDAY_API_URL     = "https://api.monday.com/v2"
GEMINI_MODEL       = "gemini-1.5-pro"          # Free tier available on Google AI Studio
MAX_TOKENS         = 4096

BOARD_NAMES = {
    "work_orders": "Work Orders",
    "deals":       "Deal Funnel",
}

# monday.com GraphQL API version
MONDAY_API_VERSION = "2024-01"

# Data limits for agent context (to manage token usage)
MAX_WORK_ORDERS_IN_PROMPT = 150
MAX_DEALS_IN_PROMPT       = 300