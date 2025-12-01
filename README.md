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

<img width="414" height="575" alt="image" src="https://github.com/user-attachments/assets/431cd9b5-3d54-464d-8671-46cb9ceb522b" />
