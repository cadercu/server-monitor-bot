import os
import requests
import discord
from discord import app_commands
import speedtest
from dotenv import load_dotenv
# Load variables from .env (only for local dev; .env should NOT be committed to GitHub)
load_dotenv()

PROM_URL = os.getenv("PROM_URL", "http://localhost:9090")

# Discord guild ID is required, so we don't give a default
GUILD_ID_STR = os.getenv("DISCORD_GUILD_ID")
if not GUILD_ID_STR:
    raise RuntimeError("DISCORD_GUILD_ID not set in environment")
GUILD_ID = int(GUILD_ID_STR)


# ---- PromQL QUERIES ----

CPU_QUERY = """
100 - (avg by (instance) (rate(node_cpu_seconds_total{job="node_exporter", mode="idle"}[5m])) * 100)
"""

MEM_QUERY = """
(1 - (node_memory_MemAvailable_bytes{job="node_exporter"}
      / node_memory_MemTotal_bytes{job="node_exporter"})) * 100
"""

DISK_QUERY = """
(1 - (node_filesystem_avail_bytes{job="node_exporter", mountpoint="/", fstype!~"tmpfs|overlay"}
      / node_filesystem_size_bytes{job="node_exporter", mountpoint="/", fstype!~"tmpfs|overlay"})) * 100
"""

CONTAINER_COUNT_QUERY = """
count(container_cpu_usage_seconds_total{job="cadvisor", image!=""})
"""

CONTAINER_CPU_QUERY = """
topk(5,
  sum by (name) (
    rate(container_cpu_usage_seconds_total{job="cadvisor", image!=""}[5m])
  )
)
"""

CONTAINER_MEM_QUERY = """
topk(5,
  sum by (name) (
    container_memory_usage_bytes{job="cadvisor", image!=""}
  )
)
"""

UPTIME_QUERY = """
node_time_seconds{job="node_exporter"} - node_boot_time_seconds{job="node_exporter"}
"""


def prom_query(query: str) -> float | None:
    """Return a single float value from a Prometheus query."""
    try:
        r = requests.get(
            f"{PROM_URL}/api/v1/query",
            params={"query": query},
            timeout=5,
        )
        r.raise_for_status()
        data = r.json()
        result = data.get("data", {}).get("result", [])
        if not result:
            return None
        return float(result[0]["value"][1])
    except Exception:
        return None


def prom_query_multi(query: str):
    """Return list of (name, value) pairs from a Prometheus query."""
    try:
        r = requests.get(
            f"{PROM_URL}/api/v1/query",
            params={"query": query},
            timeout=5,
        )
        r.raise_for_status()
        data = r.json()
        result = data.get("data", {}).get("result", [])
        out = []
        for item in result:
            metric = item.get("metric", {})
            name = metric.get("name") or metric.get("container") or "unknown"
            value = float(item["value"][1])
            out.append((name, value))
        return out
    except Exception:
        return []


class MonitorBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        guild = discord.Object(id=GUILD_ID)
        await self.tree.sync(guild=guild)


bot = MonitorBot()


@bot.tree.command(
    name="status",
    description="Get live server stats",
    guild=discord.Object(id=GUILD_ID),
)
async def status_command(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)

    cpu = prom_query(CPU_QUERY)
    mem = prom_query(MEM_QUERY)
    disk = prom_query(DISK_QUERY)
    containers = prom_query(CONTAINER_COUNT_QUERY)

    def fmt(x, suffix="%"):
        return "N/A" if x is None else f"{x:.1f}{suffix}"

    embed = discord.Embed(
        title="📊 Server Status",
        description="Live metrics from Prometheus",
        color=0x2ecc71,
    )

    embed.add_field(name="CPU Usage", value=fmt(cpu), inline=True)
    embed.add_field(name="Memory Usage", value=fmt(mem), inline=True)
    embed.add_field(name="Disk Usage (/)", value=fmt(disk), inline=True)
    embed.add_field(
        name="Running Containers",
        value="N/A" if containers is None else str(int(containers)),
        inline=True,
    )

    await interaction.followup.send(embed=embed)


@bot.tree.command(
    name="containers",
    description="Show top containers by CPU and memory",
    guild=discord.Object(id=GUILD_ID),
)
async def containers_command(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)

    cpu_list = prom_query_multi(CONTAINER_CPU_QUERY)
    mem_list = prom_query_multi(CONTAINER_MEM_QUERY)

    cpu_map = {name: val for name, val in cpu_list}
    mem_map = {name: val for name, val in mem_list}

    if not cpu_map and not mem_map:
        await interaction.followup.send("No container metrics available.")
        return

    lines = []
    names = set(cpu_map.keys()) | set(mem_map.keys())
    for name in sorted(names):
        cpu = cpu_map.get(name, 0.0) * 100  # convert to approx percent
        mem_bytes = mem_map.get(name, 0.0)
        mem_mb = mem_bytes / 1024 / 1024
        lines.append(f"`{name}` — CPU {cpu:.1f}%  RAM {mem_mb:.1f} MB")

    lines = lines[:10]

    embed = discord.Embed(
        title="🧱 Top Containers",
        description="\n".join(lines),
        color=0x3498db,
    )

    await interaction.followup.send(embed=embed)


@bot.tree.command(
    name="uptime",
    description="Show how long the server has been running",
    guild=discord.Object(id=GUILD_ID),
)
async def uptime_command(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)

    seconds = prom_query(UPTIME_QUERY)
    if seconds is None:
        await interaction.followup.send("Could not determine uptime.")
        return

    seconds = int(seconds)
    days = seconds // 86400
    seconds %= 86400
    hours = seconds // 3600
    seconds %= 3600
    minutes = seconds // 60

    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes or not parts:
        parts.append(f"{minutes}m")

    uptime_str = " ".join(parts)

    embed = discord.Embed(
        title="⏱ Uptime",
        description=f"Server has been running for **{uptime_str}**.",
        color=0xf1c40f,
    )

    await interaction.followup.send(embed=embed)


@bot.tree.command(
    name="ping",
    description="Check if the bot is responding",
    guild=discord.Object(id=GUILD_ID),
)
async def ping_command(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)
    embed = discord.Embed(
        title="🏓 Pong!",
        description="Bot is online and responding.",
        color=0x95a5a6,
    )
    await interaction.followup.send(embed=embed)


@bot.tree.command(
    name="speedtest",
    description="Run an internet speed test from the server",
    guild=discord.Object(id=GUILD_ID),
)
async def speedtest_command(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)

    try:
        st = speedtest.Speedtest()
        st.get_best_server()
        st.download()
        st.upload()
        results = st.results.dict()

        down_mbps = results["download"] / 1_000_000  # bits per second to Mbps
        up_mbps = results["upload"] / 1_000_000
        ping_ms = results["ping"]
        server = results["server"]["name"]
        country = results["server"]["country"]

        embed = discord.Embed(
            title="📡 Speedtest Result",
            description=f"Server: **{server}** ({country})",
            color=0x9b59b6,
        )
        embed.add_field(name="Download", value=f"{down_mbps:.2f} Mbps", inline=True)
        embed.add_field(name="Upload", value=f"{up_mbps:.2f} Mbps", inline=True)
        embed.add_field(name="Ping", value=f"{ping_ms:.1f} ms", inline=True)

        await interaction.followup.send(embed=embed)
    except Exception as e:
        await interaction.followup.send(
            f"Speedtest failed: `{type(e).__name__}: {e}`"
        )


def main():
    token = os.getenv("DISCORD_BOT_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_BOT_TOKEN not set")
    bot.run(token)


if __name__ == "__main__":
    main()
