# bot/github_sync.py
# Reads and writes .md files to GitHub

import base64
import json
from datetime import datetime
from github import Github
from config.settings import GITHUB_TOKEN, GITHUB_REPO, GITHUB_BRANCH

# File paths in GitHub repo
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
    """Returns authenticated GitHub client and repo."""
    g = Github(GITHUB_TOKEN)
    repo = g.get_repo(GITHUB_REPO)
    return repo

def read_file(file_key: str) -> str:
    """Read a .md file from GitHub. Returns content as string."""
    try:
        repo = get_github_client()
        path = MD_FILES.get(file_key)
        if not path:
            return f"Error: Unknown file key '{file_key}'"
        content = repo.get_contents(path, ref=GITHUB_BRANCH)
        return base64.b64decode(content.content).decode("utf-8")
    except Exception as e:
        return f"Error reading {file_key}: {str(e)}"

def write_file(file_key: str, new_content: str, commit_message: str) -> bool:
    """Write updated content back to GitHub. Returns True on success."""
    try:
        repo = get_github_client()
        path = MD_FILES.get(file_key)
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
    """Append a new row to 8_trade_log.md."""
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
    """Add a new restriction row to 9_compliance.md."""
    try:
        current = read_file("compliance")
        new_row = f"| {ticker} | {action} | {trade_date} | {unlock_date} | ⏳ Active |\n"
        # Insert before the "## Restriction History" section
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
    """Read a JSON file from GitHub. Returns parsed dict, or {} on error."""
    try:
        repo = get_github_client()
        path = JSON_FILES.get(filename)
        if not path:
            return {}
        content = repo.get_contents(path, ref=GITHUB_BRANCH)
        raw = base64.b64decode(content.content).decode("utf-8")
        return json.loads(raw)
    except Exception as e:
        print(f"GitHub read_json error ({filename}): {e}")
        return {}

def write_json(filename: str, data: dict) -> bool:
    """Write a dict as JSON to GitHub. Creates the file if it doesn't exist."""
    try:
        repo = get_github_client()
        path = JSON_FILES.get(filename)
        if not path:
            return False
        new_content = json.dumps(data, indent=2)
        try:
            existing = repo.get_contents(path, ref=GITHUB_BRANCH)
            repo.update_file(
                path=path,
                message=f"[{datetime.now().strftime('%b %d %Y')}] Update {filename}.json",
                content=new_content,
                sha=existing.sha,
                branch=GITHUB_BRANCH
            )
        except Exception:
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
    """Load and parse 8_trade_log.md from GitHub into TRADE_LOG dict format."""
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
            # Expected: ['', date, action, ticker, shares, price, total, notes, '']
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
    """Push multiple updated .md files to GitHub at once."""
    success = True
    for file_key, content in updated_files.items():
        result = write_file(
            file_key,
            content,
            f"Auto-update: {file_key}"
        )
        if not result:
            success = False
    return success
