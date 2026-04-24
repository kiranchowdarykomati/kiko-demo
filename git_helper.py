# git_helper.py
# Shared git sync functions used by all routines.

import subprocess

REPO_PATH = r"C:\Users\kiran\Desktop\kikotrading-agent"

def git_pull():
    """Pull latest files from GitHub before running."""
    try:
        result = subprocess.run(
            ["git", "pull"],
            cwd=REPO_PATH,
            capture_output=True,
            text=True
        )
        print(f"Git pull: {result.stdout.strip()}")
    except Exception as e:
        print(f"Git pull failed: {e}")

def git_push(message: str):
    """Push updated files back to GitHub after running."""
    try:
        subprocess.run(
            ["git", "add", "."],
            cwd=REPO_PATH
        )
        subprocess.run(
            ["git", "commit", "-m", message],
            cwd=REPO_PATH,
            capture_output=True
        )
        subprocess.run(
            ["git", "push"],
            cwd=REPO_PATH
        )
        print(f"Git push: '{message}' done")
    except Exception as e:
        print(f"Git push failed: {e}")