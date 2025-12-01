import os
import discord
from discord import app_commands

class ClearBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        print("Clearing GLOBAL application commands...")
        # Remove all global commands in Discord
        self.tree.clear_commands(guild=None)
        await self.tree.sync(guild=None)
        print("Done. Closing bot.")
        await self.close()

def main():
    token = os.getenv("DISCORD_BOT_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_BOT_TOKEN not set")
    bot = ClearBot()
    bot.run(token)

if __name__ == "__main__":
    main()
