#!/usr/bin/env python3
"""
CalendarBot v2.0 - Multi-service launcher

Starts all CalendarBot services:
- Streamlit web UI (port 8501)
- FastAPI backend (port 8000)
- Telegram bot (optional)

Usage:
    python run.py                    # Start all services
    python run.py --no-telegram      # Start without Telegram bot
    python run.py --streamlit-only   # Start only Streamlit
"""
import os
import sys
import subprocess
import argparse
import signal
from pathlib import Path

# Ensure we're in the correct directory
os.chdir(Path(__file__).parent)

processes = []


def signal_handler(signum, frame):
    """Handle shutdown signals gracefully."""
    print("\n🛑 Shutting down CalendarBot services...")
    for proc in processes:
        if proc.poll() is None:  # Still running
            proc.terminate()
    sys.exit(0)


def start_streamlit():
    """Start the Streamlit web UI."""
    print("🌐 Starting Streamlit web UI on http://localhost:8501")
    return subprocess.Popen(
        ["streamlit", "run", "app.py", "--server.port=8501"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT
    )


def start_api():
    """Start the FastAPI backend."""
    print("🔌 Starting FastAPI backend on http://localhost:8000")
    return subprocess.Popen(
        ["uvicorn", "api:app", "--host=0.0.0.0", "--port=8000", "--reload"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT
    )


def start_telegram():
    """Start the Telegram bot."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        print("⚠️  TELEGRAM_BOT_TOKEN not set - Telegram bot disabled")
        print("   Set it with: export TELEGRAM_BOT_TOKEN='your_token'")
        return None

    print("🤖 Starting Telegram bot...")
    return subprocess.Popen(
        ["python", "telegram_bot.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT
    )


def main():
    parser = argparse.ArgumentParser(description="CalendarBot v2.0 Launcher")
    parser.add_argument(
        "--no-telegram",
        action="store_true",
        help="Don't start Telegram bot"
    )
    parser.add_argument(
        "--streamlit-only",
        action="store_true",
        help="Start only Streamlit (no API or Telegram)"
    )
    parser.add_argument(
        "--api-only",
        action="store_true",
        help="Start only API server"
    )

    args = parser.parse_args()

    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    print("""
╔═══════════════════════════════════════════════════════════╗
║             📅 CalendarBot v2.0                           ║
║         Interactive Calendar Management                    ║
╚═══════════════════════════════════════════════════════════╝
    """)

    if args.api_only:
        proc = start_api()
        if proc:
            processes.append(proc)
    elif args.streamlit_only:
        proc = start_streamlit()
        if proc:
            processes.append(proc)
    else:
        # Start all services
        proc = start_streamlit()
        if proc:
            processes.append(proc)

        proc = start_api()
        if proc:
            processes.append(proc)

        if not args.no_telegram:
            proc = start_telegram()
            if proc:
                processes.append(proc)

    print("""
✅ Services started!

📱 Web UI:     http://localhost:8501
🔌 API:        http://localhost:8000
📚 API Docs:   http://localhost:8000/docs

Press Ctrl+C to stop all services.
    """)

    # Wait for processes to complete
    try:
        for proc in processes:
            proc.wait()
    except KeyboardInterrupt:
        signal_handler(None, None)


if __name__ == "__main__":
    main()
