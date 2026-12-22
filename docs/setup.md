[← SlotBot](../README.md)

# Set up SlotBot

1. Create a bot in the [Discord developer portal](https://discord.com/developers/applications). Enable **Server Members Intent** and **Message Content Intent** under **Bot**. Presence Intent is optional. Invite it with the `bot` and `applications.commands` scopes.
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

Invite the bot to just one server for the first setup. As an administrator, run `/setup` and choose the staff, buyer and holder roles, both categories and an optional log channel. The buyer and holder roles must be assignable and must have neither Administrator nor Manage Roles.

If slash commands have not appeared yet, use `,setup`. Turn on **Developer Mode** in **Settings → Advanced** to copy IDs. Enter `0` to skip the log channel.

**Restart the bot** with `Ctrl+C` and `python main.py` in the same terminal. The wizard saves your settings in [config.json](../config.json). Keep the token in your environment and out of Git.

Run `/setupcheck` as an administrator after the restart. Test a slot with a regular member account. Discord administrators bypass channel restrictions.

## Troubleshooting

Run `python main.py --check` to see the config folder, whether a token is present and which settings are missing. This works offline. It exits with status 1 for incomplete setup. Start normally to configure a new server. The bot resolves files beside `main.py`, including when launched from another directory.

- **Discord rejected the token** — set `SLOTBOT_TOKEN` in the same shell or hosting panel that starts the process. A local `.env` file alone does not load it.
- **Privileged intents required** — enable both intents listed above and restart.
- **Commands do nothing** — check the server ID, the configured prefix, and whether a channel rule blocks the command. Run `/setupcheck` after restarting.
- **Ping rejected** — use the owner's account in the assigned channel. Check `/myslot` for a hold, expired slot or depleted allowance.

## Optional trial access

Create a dedicated role with no server permissions. Grant only View Channel and Read Message History in the preview channels through channel overrides. Keep it below the bot role. Check every override before enabling it, including any private categories. SlotBot checks the role's server permissions, not every channel override.

Set `trial_role_id` to that role's numeric ID in `config.json`. Set `trial_hours` to 1–720 hours (default 72). Restart and use `/trial`. Each account can claim once. Trials grant the preview role only. Keep `trials.json` when moving hosts. Set `trial_role_id` to 0 and restart to stop new claims. Existing claims expire on schedule while the bot is online.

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
