# Server Monitor Bot

A Discord slash-command bot that reports server CPU, RAM, disk, container stats, uptime, and more using Prometheus + cAdvisor + node_exporter.

## Commands
- /status
- /containers
- /uptime
- /ping
- /speedtest

## Setup
1. Create `.env` with:
   DISCORD_BOT_TOKEN=
   DISCORD_GUILD_ID=
   PROM_URL=
2. Install requirements via:
   pip install -r requirements.txt
3. Run with:
   python3 bot.py

