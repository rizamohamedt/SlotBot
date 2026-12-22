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

Run `/setupcheck` as an administrator after the restart. Test a slot with a regular member account. Discord administrators bypass channel restrictions.

## Settings

Edit [config.json](../config.json) and restart to apply changes.

- `ping_reset_hours` sets the shared reset interval. The default is 24 hours. Changing the interval starts a new window.
- `reminder_hours` sets the renewal DM lead time. The default is 24 hours. Set it to 0 to disable reminders.
- `slot_rules` replaces the default instructions on new slot cards. Use up to 1,024 characters.
- `ticket_category_id` optionally places support tickets in a separate category.

## Upgrading

Stop the old process and back up the entire bot folder before updating. Keep your existing configuration and JSON files. Run one process per server in its own writable folder. The bot reads `SLOTBOT_TOKEN` from the environment at startup.

On the first run, the bot keeps current balances and starts a shared reset clock in `schedule.json`. It updates active slot permissions so owners use the bot for mass mentions. Check that the bot can manage permissions and mention everyone. Staff can review the result with a regular owner account.

The bot checks expiries every minute. It records newly expired slots in `expired.json` for renewal. Channels that expired before this upgrade have no archive record. Keep all runtime JSON files private, including `redeems.json`. The repository tracks `config.json`, `data.json`, and `pingcount.json`, so leave local values out of commits.

Members now use `/redeem` privately. The old prefix command points to it. Renewal keeps messages, refills pings and clears warnings. To keep the existing balance and warnings, use `,extend`.

[Create your first slot →](../README.md#open-a-shop)
