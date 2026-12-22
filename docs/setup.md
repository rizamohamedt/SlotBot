[← SlotBot](../README.md)

# Set up SlotBot

1. Create a bot in the [Discord developer portal](https://discord.com/developers/applications). Enable all three privileged gateway intents under **bot**. Invite it with the `bot` and `applications.commands` scopes.
2. Create two channel categories and three roles for staff, buyers, and slot holders. Put the bot’s role above both roles it assigns. Give it permission to manage channels, roles, and messages, read history, send messages, embed links, attach files, and mention everyone.
3. Install the bot with Python 3.10 or newer. These commands use bash on macOS or Linux.

```bash
git clone https://github.com/rizamohamedt/SlotBot.git
cd SlotBot
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
read -rs -p "Discord bot token: " SLOTBOT_TOKEN
echo
export SLOTBOT_TOKEN
python main.py
```

As a server administrator, run `,setup` in Discord. Turn on **developer mode** under **settings → advanced** to copy role and category IDs. Enter `0` to skip the log channel.

**Restart the bot** with `Ctrl+C` and `python main.py` in the same terminal. The wizard saves your settings in [config.json](../config.json). Keep the token in your environment and out of Git.

## Storage and scheduling

[SlotBot](../main.py) checks for expired slots every hour and resets all ping allowances together every 24 hours. The limit counts uses of `,ping`. Slot owners also have permission to type mentions directly.

The bot stores settings, slots, tickets, and redeem codes in local JSON files. Keep those files when you redeploy and use a separate folder for each server.

[Create your first slot →](../README.md#your-first-slot)
