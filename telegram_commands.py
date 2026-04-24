# telegram_commands.py
# Listens for commands from your Telegram bot
# Run this once: python telegram_commands.py
# It stays running in the background waiting for commands

import os
import time
import subprocess
from dotenv import load_dotenv
import requests

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID   = int(os.getenv("TELEGRAM_CHAT_ID"))
BASE_URL  = f"https://api.telegram.org/bot{BOT_TOKEN}"
REPO_PATH = r"C:\Users\kiran\Desktop\kikotrading-agent"

last_update_id = 0


def get_updates():
    global last_update_id
    try:
        r = requests.get(
            f"{BASE_URL}/getUpdates",
            params={"offset": last_update_id + 1, "timeout": 30},
            timeout=35
        )
        updates = r.json().get("result", [])
        if updates:
            last_update_id = updates[-1]["update_id"]
        return updates
    except Exception as e:
        print(f"Error getting updates: {e}")
        return []


def reply(text: str):
    """Send a message back to Telegram."""
    requests.post(
        f"{BASE_URL}/sendMessage",
        json={
            "chat_id": CHAT_ID,
            "text": text,
            "parse_mode": "Markdown"
        }
    )


def run_script(script_name: str):
    """Run a Python script from the repo folder."""
    try:
        reply(f"▶️ Running `{script_name}`...")
        result = subprocess.run(
            ["python", script_name],
            cwd=REPO_PATH,
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )
        if result.returncode == 0:
            reply(f"✅ `{script_name}` completed successfully")
        else:
            reply(
                f"❌ `{script_name}` failed\n\n"
                f"Error:\n`{result.stderr[-500:]}`"
            )
    except subprocess.TimeoutExpired:
        reply(f"⏱ `{script_name}` timed out after 5 minutes")
    except Exception as e:
        reply(f"❌ Failed to run `{script_name}`: {e}")


def handle(text: str):
    """Handle incoming commands."""
    cmd = text.strip().lower()

    if cmd == "/research":
        reply("🔍 Starting pre-market research...")
        run_script("research_routine.py")

    elif cmd == "/execute":
        reply("⚡ Starting execution routine...")
        run_script("execution_routine.py")

    elif cmd == "/status":
        try:
            state = open(
                f"{REPO_PATH}\\portfolio-state.md",
                "r", encoding="utf-8"
            ).read()
            reply(f"📋 *Portfolio State*\n\n```\n{state[:3000]}\n```")
        except Exception as e:
            reply(f"❌ Could not read portfolio state: {e}")

    elif cmd == "/research_status":
        try:
            research = open(
                f"{REPO_PATH}\\research.md",
                "r", encoding="utf-8"
            ).read()
            reply(f"🔍 *Latest Research*\n\n```\n{research[:3000]}\n```")
        except Exception as e:
            reply(f"❌ Could not read research: {e}")

    elif cmd == "/pause":
        open(f"{REPO_PATH}\\.paused", "w").close()
        reply("⏸ *Execution paused*\nNext trade window will be skipped.\nSend /resume to re-enable.")

    elif cmd == "/resume":
        try:
            os.remove(f"{REPO_PATH}\\.paused")
        except FileNotFoundError:
            pass
        reply("▶️ *Execution resumed*\nNext 9:35 AM window is active.")

    elif cmd == "/help":
        reply(
            "📖 *Available Commands*\n\n"
            "/research — run pre-market research now\n"
            "/execute — run execution routine now\n"
            "/status — show current portfolio state\n"
            "/research\\_status — show latest research scores\n"
            "/pause — skip next execution window\n"
            "/resume — re-enable execution\n"
            "/help — this message"
        )

    else:
        reply("Unknown command. Send /help for options.")


def main():
    print("Telegram command listener started...")
    print(f"Listening for commands from chat ID: {CHAT_ID}")
    print("Send /help to your bot to see available commands")
    print("Press Ctrl+C to stop")
    print("")

    while True:
        try:
            for update in get_updates():
                msg     = update.get("message", {})
                chat_id = msg.get("chat", {}).get("id")
                text    = msg.get("text", "")

                # Only respond to your chat ID
                if chat_id == CHAT_ID and text:
                    print(f"Received: {text}")
                    handle(text)

        except KeyboardInterrupt:
            print("Listener stopped.")
            break
        except Exception as e:
            print(f"Error: {e}")

        time.sleep(1)


if __name__ == "__main__":
    main()