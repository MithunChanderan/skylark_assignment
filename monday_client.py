"""
monday.com GraphQL API client for the Skylark Drones BI Agent.
Handles all interactions with the monday.com platform.
"""

import requests
import logging
from config import MONDAY_API_URL, MONDAY_API_VERSION

logger = logging.getLogger(__name__)


def run_query(api_token: str, query: str, variables: dict = None) -> dict:
    """
    Execute a GraphQL query against the monday.com API.

    Args:
        api_token: monday.com API token
        query: GraphQL query string
        variables: Optional dict of query variables

    Returns:
        Parsed JSON response dict

    Raises:
        requests.exceptions.RequestException: On network errors
        ValueError: On API-level errors (auth, query errors, etc.)
    """
    headers = {
        "Authorization": api_token,
        "Content-Type": "application/json",
        "API-Version": MONDAY_API_VERSION,
    }

    payload = {"query": query}
    if variables:
        payload["variables"] = variables

    try:
        response = requests.post(
            MONDAY_API_URL,
            json=payload,
            headers=headers,
            timeout=30,
        )
    except requests.exceptions.Timeout:
        raise ValueError("monday.com API request timed out. Please try again.")
    except requests.exceptions.ConnectionError:
        raise ValueError("Could not connect to monday.com. Check your internet connection.")

    if response.status_code == 401:
        raise ValueError(
            "Invalid monday.com API token. Please check your token and try again."
        )
    if response.status_code == 403:
        raise ValueError(
            "Access denied. Your monday.com token may lack the required permissions."
        )
    if response.status_code != 200:
        raise ValueError(
            f"monday.com API returned HTTP {response.status_code}: {response.text[:200]}"
        )

    data = response.json()

    if "errors" in data and data["errors"]:
        error_msgs = "; ".join(e.get("message", str(e)) for e in data["errors"])
        raise ValueError(f"monday.com GraphQL error: {error_msgs}")

    return data


def get_all_boards(api_token: str) -> list[dict]:
    """
    Fetch all boards the token has access to, with column metadata.

    Returns:
        List of dicts: [{id, name, items_count, columns: [{id, title, type}]}]
    """
    query = """
    query {
        boards(limit: 50) {
            id
            name
            items_count
            columns {
                id
                title
                type
            }
        }
    }
    """
    result = run_query(api_token, query)
    boards = result.get("data", {}).get("boards", [])
    logger.info(f"Fetched {len(boards)} boards from monday.com")
    return boards


def get_board_items(api_token: str, board_id: str, limit: int = 500) -> list[dict]:
    """
    Fetch all items from a board, flattened into simple dicts.

    Each item becomes a dict like:
        {"Item Name": "Scooby-Doo", "Sector": "Mining", "Amount": "50000", ...}

    Uses items_page for pagination. Fetches up to `limit` items per page;
    continues with cursor-based pagination if more items exist.

    Args:
        api_token: monday.com API token
        board_id: Board ID string
        limit: Max items per page (default 500)

    Returns:
        List of flat dicts with column title → text value
    """
    all_items = []
    cursor = None

    # First page query
    first_query = """
    query ($boardId: [ID!]!, $limit: Int!) {
        boards(ids: $boardId) {
            items_page(limit: $limit) {
                cursor
                items {
                    id
                    name
                    column_values {
                        text
                        column {
                            title
                        }
                    }
                }
            }
        }
    }
    """

    # Subsequent pages query
    next_query = """
    query ($cursor: String!, $limit: Int!) {
        next_items_page(cursor: $cursor, limit: $limit) {
            cursor
            items {
                id
                name
                column_values {
                    text
                    column {
                        title
                    }
                }
            }
        }
    }
    """

    # Fetch the first page
    variables = {"boardId": [board_id], "limit": limit}
    result = run_query(api_token, first_query, variables)

    boards_data = result.get("data", {}).get("boards", [])
    if not boards_data:
        logger.warning(f"No data returned for board {board_id}")
        return []

    page_data = boards_data[0].get("items_page", {})
    items = page_data.get("items", [])
    cursor = page_data.get("cursor")

    all_items.extend(items)

    # Paginate through remaining pages
    while cursor:
        variables = {"cursor": cursor, "limit": limit}
        result = run_query(api_token, next_query, variables)
        page_data = result.get("data", {}).get("next_items_page", {})
        items = page_data.get("items", [])
        cursor = page_data.get("cursor")
        all_items.extend(items)
        if not items:
            break

    # Flatten items into simple dicts
    flat_items = []
    for item in all_items:
        row = {"Item Name": item.get("name", "")}
        for cv in item.get("column_values", []):
            col_title = cv.get("column", {}).get("title", "")
            col_text = cv.get("text", "") or ""
            if col_title:
                row[col_title] = col_text
        flat_items.append(row)

    logger.info(f"Fetched {len(flat_items)} items from board {board_id}")
    return flat_items


def find_board_by_name(boards: list[dict], name_hint: str) -> dict | None:
    """
    Find a board by case-insensitive partial name match.

    Args:
        boards: List of board dicts from get_all_boards()
        name_hint: Partial name to match (e.g. "work" matches "Work Orders")

    Returns:
        Matching board dict, or None if not found
    """
    hint_lower = name_hint.lower()

    # Try exact match first
    for board in boards:
        if board.get("name", "").lower() == hint_lower:
            return board

    # Fall back to partial match
    for board in boards:
        if hint_lower in board.get("name", "").lower():
            return board

    return None
