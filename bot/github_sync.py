"""
bot/github_sync.py — GitHub Data Layer
========================================
Provides read/write access to the portfolio's Markdown and JSON data files
stored in the GitHub repository (kiranchowdarykomati/kiko-portfolio-assistant).

FILE LAYOUT IN THE REPO:
  data/1_holdings.md       — current positions table
  data/2_allocations.md    — allocation percentages
  data/3_buy_limits.md     — GBM buy limit orders
  data/4_sell_rules.md     — exit criteria
  data/5_thesis.md         — investment thesis per ticker
  data/6_goal_tracker.md   — $1M progress
  data/7_watchlist.md      — stocks under observation
  data/8_trade_log.md      — every trade ever logged (Markdown table)
  data/9_compliance.md     — active and historical 30-day restrictions
  data/json/holdings.json  — machine-readable holdings (shares, avg_cost, cash)

DESIGN NOTES:
  - All file I/O goes through GitHub's API (PyGithub) rather than a local database.
    This means the portfolio state is version-controlled and accessible from any device.
  - Each write creates a GitHub commit with a timestamped message.
  - read_json / write_json handle holdings.json which is the source of truth for
    shares and cash.  The Markdown files are human-readable reports.
  - Authentication uses GITHUB_TOKEN from .env — never hardcoded.
  - Errors are caught and logged; functions return False / {} / [] rather than raising
    so that a GitHub outage doesn't crash the bot.
"""

import base64
import json
from datetime import datetime
from github import Github
from config.settings import GITHUB_TOKEN, GITHUB_REPO, GITHUB_BRANCH

# Key → GitHub file path mapping used by read_file() and write_file()
JSON_FILES = {
    "holdings": "data/json/holdings.json",
}

MD_FILES = {
    "holdings":    "data/1_holdings.md",
    "allocations": "data/2_allocations.md",
    "buy_limits":  "data/3_buy_limits.md",
    "sell_rules":  "data/4_sell_rules.md",
    "thesis":      "data/5_thesis.md",
    "goal":        "data/6_goal_tracker.md",
    "watchlist":   "data/7_watchlist.md",
    "trade_log":   "data/8_trade_log.md",
    "compliance":  "data/9_compliance.md",
}


def get_github_client():
    """Return an authenticated PyGithub Repo object.

    Called at the start of every read/write operation rather than storing a
    long-lived client, so token rotation doesn't require a bot restart.

    Returns:
        github.Repository.Repository — the authenticated repo object.

    Raises:
        github.GithubException on authentication failure or network error.
    """
    g    = Github(GITHUB_TOKEN)
    repo = g.get_repo(GITHUB_REPO)
    return repo


def read_file(file_key: str) -> str:
    """Fetch the content of a Markdown file from GitHub.

    Args:
        file_key: Logical name of the file (e.g., "thesis", "trade_log").
                  Must be a key in MD_FILES.

    Returns:
        File content as a UTF-8 string.
        Returns an error string (starting with "Error") on failure so callers
        can detect problems without try/except at the call site.
    """
    try:
        repo    = get_github_client()
        path    = MD_FILES.get(file_key)
        if not path:
            return f"Error: Unknown file key '{file_key}'"
        content = repo.get_contents(path, ref=GITHUB_BRANCH)
        return base64.b64decode(content.content).decode("utf-8")
    except Exception as e:
        return f"Error reading {file_key}: {str(e)}"


def write_file(file_key: str, new_content: str, commit_message: str) -> bool:
    """Update a Markdown file on GitHub with a timestamped commit.

    The commit message is prefixed with the current date in "[Mon DD YYYY]" format
    so the repo's commit history doubles as a chronological change log.

    Args:
        file_key:       Logical name of the file (key in MD_FILES).
        new_content:    Full replacement content as a string.
        commit_message: Short description appended after the date prefix.

    Returns:
        True on success, False on any error (GitHub API or network failure).
    """
    try:
        repo     = get_github_client()
        path     = MD_FILES.get(file_key)
        if not path:
            return False
        existing = repo.get_contents(path, ref=GITHUB_BRANCH)
        repo.update_file(
            path=path,
            message=f"[{datetime.now().strftime('%b %d %Y')}] {commit_message}",
            content=new_content,
            sha=existing.sha,
            branch=GITHUB_BRANCH
        )
        return True
    except Exception as e:
        print(f"GitHub write error: {e}")
        return False


def append_to_trade_log(entry: str) -> bool:
    """Append a new Markdown table row to 8_trade_log.md.

    Reads the current file content, appends the entry on a new line, then writes
    it back.  The entry should be a pre-formatted Markdown table row, e.g.:
        "| 2026-05-01 | BUY | NVDA | 5 | $450.00 | $2,250.00 | Manual entry |"

    Args:
        entry: A complete Markdown table row string.

    Returns:
        True on successful write, False on error.
    """
    try:
        current = read_file("trade_log")
        updated = current + f"\n{entry}"
        return write_file(
            "trade_log",
            updated,
            f"Trade logged: {entry[:50]}"
        )
    except Exception as e:
        print(f"Trade log append error: {e}")
        return False


def update_compliance(ticker: str, action: str, trade_date: str, unlock_date: str) -> bool:
    """Insert a new restriction row into 9_compliance.md.

    The row is inserted immediately after the "## Restriction History" heading
    so that new restrictions appear at the top of the history table.

    Args:
        ticker:      Ticker symbol being locked (e.g., "NVDA").
        action:      "BUY" or "SELL" — the trade that triggered the lock.
        trade_date:  ISO date string "YYYY-MM-DD" of the trade.
        unlock_date: ISO date string "YYYY-MM-DD" when the restriction lifts.

    Returns:
        True on successful write, False on error.
    """
    try:
        current = read_file("compliance")
        new_row = f"| {ticker} | {action} | {trade_date} | {unlock_date} | ⏳ Active |\n"
        updated = current.replace(
            "## Restriction History\n",
            f"## Restriction History\n{new_row}"
        )
        return write_file(
            "compliance",
            updated,
            f"Compliance: {ticker} {action} locked until {unlock_date}"
        )
    except Exception as e:
        print(f"Compliance update error: {e}")
        return False


def read_json(filename: str) -> dict:
    """Fetch and parse a JSON file from GitHub.

    Used at startup to load holdings.json, which is the source of truth for
    share counts, average costs, and the current cash balance.

    Args:
        filename: Logical file name (key in JSON_FILES, e.g., "holdings").

    Returns:
        Parsed dict on success, empty dict {} on any error.
    """
    try:
        repo    = get_github_client()
        path    = JSON_FILES.get(filename)
        if not path:
            return {}
        content = repo.get_contents(path, ref=GITHUB_BRANCH)
        raw     = base64.b64decode(content.content).decode("utf-8")
        return json.loads(raw)
    except Exception as e:
        print(f"GitHub read_json error ({filename}): {e}")
        return {}


def write_json(filename: str, data: dict) -> bool:
    """Serialize a dict to JSON and write it to GitHub.

    Creates the file if it doesn't exist yet (first-time setup); otherwise
    updates the existing file in-place.  Uses 2-space indent for readability.

    Args:
        filename: Logical file name (key in JSON_FILES).
        data:     Python dict to serialize.  Must be JSON-serializable.

    Returns:
        True on success, False on any error.
    """
    try:
        repo        = get_github_client()
        path        = JSON_FILES.get(filename)
        if not path:
            return False
        new_content = json.dumps(data, indent=2)
        # Separate the "does file exist" check from the write so that a failed
        # update_file doesn't silently fall through to create_file (which would
        # then also fail because the file exists, masking the real error).
        try:
            existing = repo.get_contents(path, ref=GITHUB_BRANCH)
            sha = existing.sha
        except Exception:
            sha = None  # file doesn't exist yet

        if sha is not None:
            repo.update_file(
                path=path,
                message=f"[{datetime.now().strftime('%b %d %Y')}] Update {filename}.json",
                content=new_content,
                sha=sha,
                branch=GITHUB_BRANCH
            )
        else:
            repo.create_file(
                path=path,
                message=f"[{datetime.now().strftime('%b %d %Y')}] Create {filename}.json",
                content=new_content,
                branch=GITHUB_BRANCH
            )
        return True
    except Exception as e:
        print(f"GitHub write_json error ({filename}): {e}")
        return False


def load_trade_log() -> list:
    """Parse 8_trade_log.md from GitHub into the in-memory TRADE_LOG format.

    The Markdown file stores trades as a pipe-delimited table:
        | 2026-05-01 | BUY | NVDA | 5.0 | $450.00 | $2,250.00 | Manual entry |

    Column positions (0-indexed after splitting on "|" and stripping whitespace):
        1: date      2: action    3: ticker
        4: shares    5: price     6: total    7: notes

    Rows that fail date parsing or share/price conversion are silently skipped
    so that malformed manual edits to the Markdown file don't crash the bot.

    Returns:
        List of trade dicts:
        [{"date": str, "action": str, "ticker": str, "shares": float,
          "price": float, "total": float}, ...]
        Returns an empty list on GitHub error or if no valid trades are found.
    """
    trades = []
    try:
        content = read_file("trade_log")
        if not content or content.startswith("Error"):
            return []

        for line in content.splitlines():
            line = line.strip()
            if not line.startswith("|"):
                continue

            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 8:
                continue

            date, action, ticker = parts[1], parts[2], parts[3]

            if action.upper() not in ("BUY", "SELL"):
                continue
            try:
                datetime.strptime(date, "%Y-%m-%d")
            except ValueError:
                continue
            try:
                shares = float(parts[4])
                price  = float(parts[5].replace("$", "").replace(",", ""))
                total  = float(parts[6].replace("$", "").replace(",", ""))
            except (ValueError, IndexError):
                continue

            trades.append({
                "date":   date,
                "action": action.lower(),
                "ticker": ticker.upper(),
                "shares": shares,
                "price":  price,
                "total":  total,
            })

    except Exception as e:
        print(f"load_trade_log error: {e}")

    return trades


def push_all_files(updated_files: dict) -> bool:
    """Push multiple Markdown file updates to GitHub in sequence.

    Args:
        updated_files: {file_key: new_content_string} mapping.

    Returns:
        True if every write succeeded, False if any write failed.
    """
    success = True
    for file_key, content in updated_files.items():
        result = write_file(file_key, content, f"Auto-update: {file_key}")
        if not result:
            success = False
    return success
