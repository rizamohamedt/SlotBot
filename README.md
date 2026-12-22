<p align="center">
  <img src="image/slotbot.svg" width="104" height="104" alt="slotbot">
</p>

<h1 align="center">slotbot</h1>

<p align="center">
  a self-hosted discord bot for temporary channels.<br>
  give a member a place to post, set a ping limit, and let slotbot lock the channel when time runs out.
</p>

<p align="center">
  <a href="#quick-start">quick start</a> &nbsp; · &nbsp;
  <a href="https://drive.google.com/file/d/1ESOROJ6V65hZ3IOk70nerMaDbOmP12UQ/view">setup video</a> &nbsp; · &nbsp;
  <a href="#commands">commands</a> &nbsp; · &nbsp;
  <a href="https://github.com/rizamohamedt/SlotBot/issues">issues</a>
</p>

### your first slot

with the staff role, mention a member in place of `@alex` and send this in discord.

```text
,create @alex 7 d 3 category1 shop
```

alex gets a channel called **#shop** for seven days. everyone can read it, and alex can post. alex can use `,ping here` or `,ping everyone` three times in total before the daily reset. `/myslot` shows how much time and how many pings are left.

- **add a week** with `,extend @alex 7 d`. the messages stay in place.
- **start fresh** with `,renew @alex #shop 7 d`. this clears up to 1,000 recent messages and starts a new week from now.

### quick start

1. create a bot in the [discord developer portal](https://discord.com/developers/applications). enable all three privileged gateway intents under **bot**. invite it with the `bot` and `applications.commands` scopes.
2. create two channel categories and three roles for staff, buyers, and slot holders. put the bot’s role above both roles it assigns. give it permission to manage channels, roles, and messages, read history, send messages, embed links, attach files, and mention everyone.
3. install the bot with python 3.10 or newer. these commands use bash on macos or linux.

```bash
git clone https://github.com/rizamohamedt/SlotBot.git
cd SlotBot
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
read -rs -p "Discord bot token: " SLOTBOT_TOKEN
export SLOTBOT_TOKEN
python main.py
```

as a server administrator, run `,setup` in discord. turn on **developer mode** under **settings → advanced** to copy role and category ids. enter `0` to skip the log channel.

**restart the bot** with `Ctrl+C` and `python main.py` in the same terminal. the wizard saves your settings in [config.json](config.json). keep the token in your environment and out of git.

### commands

use `,help` in discord for the command list. durations use `d` for days or `m` for 30-day months. choose `category1` or `category2` when creating a slot.

| for members | what it does |
| --- | --- |
| `/myslot` or `,myslot` | check your slot, expiry, and remaining pings |
| `,ping here` or `,ping everyone` | spend one ping in your slot |
| `/ping` | check bot latency without sending a mention |
| `,redeem CODE` | claim a slot with a code from staff |
| `,nuke` | clear your slot’s messages except the bot’s embeds |

<details>
<summary>staff commands</summary>

| task | examples |
| --- | --- |
| create or extend a slot | `,create @alex 7 d 3 category1 shop` · `,extend @alex 7 d` |
| reset or revoke a slot | `,renew @alex #shop 7 d` · `,revoke @alex #shop` |
| change the owner | `,transfer @alex @sam` |
| pause or resume posting in the current slot | `,hold` · `,unhold` |
| inspect slots | `,slots` · `,slotinfo #shop` |
| manage the slot role | `,add @alex` · `,remove @alex` |
| moderate members | `,warn @alex reason` · `,blacklist @alex reason` · `,unblacklist @alex` |
| publish a ticket panel or close a ticket | `,ticket` · `,closeticket` |
| generate a single-use code | `,createredeem 7 d 3 category1 1` |
| manage codes | `,redeems` · `,deleteredeem CODE` |
| send an announcement | `,announce slots are open` |
| delete the current channel | `,delete` |

</details>

<details>
<summary>server stats and activity</summary>

use `/slotinfo` to inspect a channel, `/leaderboard` to rank slots by time left, and `/stats` or `/serverinfo` for a server overview. the last three also work with the comma prefix. `,history` shows recent activity and `,uptime` shows how long the bot has been running.

</details>

### how it works

[slotbot](main.py) checks for expired slots every hour and resets all ping allowances together every 24 hours. the limit counts uses of `,ping`. slot owners also have permission to type mentions directly.

the bot stores settings, slots, tickets, and redeem codes in local json files. keep those files when you redeploy and use a separate folder for each server.

---

<p align="center">
  <a href="https://rizamohamed.com">rizamohamed.com</a> &nbsp; · &nbsp;
  <a href="https://github.com/rizamohamedt">github</a> &nbsp; · &nbsp;
  <a href="https://x.com/rizamohamedt">x</a> &nbsp; · &nbsp;
  <a href="https://instagram.com/riza.ceo">instagram</a> &nbsp; · &nbsp;
  <a href="https://linkedin.com/in/rizamohamed">linkedin</a> &nbsp; · &nbsp;
  <a href="https://discord.com/users/887532157747212370">discord</a>
  <br>
  <sub><a href="CONTRIBUTING.md">contributing</a> &nbsp; · &nbsp; <a href="LICENSE">mit license</a></sub>
</p>
