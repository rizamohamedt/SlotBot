# SlotBot

SlotBot is a self-hosted Discord bot for servers that rent out shop and advertising channels. Staff set the duration and ping allowance. Members can claim a slot with a private code, check their balance, and get a reminder before it expires.

[Setup guide](docs/setup.md) · [Commands](docs/commands.md) · [Upgrading](docs/setup.md#upgrading) · [Report a bug](https://github.com/rizamohamedt/SlotBot/issues)

### Open a shop

After [setup](docs/setup.md), a staff member can give Alex a channel for seven days with three pings per day.

```text
,create @alex 7 d 3 category1 shop
```

Everyone can read **#shop**. Alex can post, use `,ping here` or `,ping everyone`, and tap **My slot** to see the next reset and expiry.

For separate allowances, use `/limits channel:#shop here:2 everyone:1`. Set `everyone` to zero for a shop that can only ping online members.

### Let members claim a slot

Run `,createredeem 7 d 3 category1 1` to receive a single-use code by DM. Send it to the buyer after payment. They enter it with `/redeem` and get their channel. Payment stays outside the bot.

Want to offer a preview first? [Configure a trial role](docs/setup.md#optional-trial-access) so members can use `/trial` once without receiving a paid slot.

### Handle renewals

Use `/expiring` to see which slots are due this week. Owners get a DM 24 hours before expiry if their privacy settings allow it.

- `,extend @alex 7 d` adds a week to the current deadline and keeps the ping balance.
- `,renew @alex #shop 7 d` starts a new week now and refills pings. The channel history stays intact.

When time runs out, SlotBot locks posting and removes the slot roles. Staff can reopen the same channel with `,renew`.

### Setup video

[![Creating the SlotBot application in the Discord Developer Portal](image/setup.gif)](https://drive.google.com/file/d/1ESOROJ6V65hZ3IOk70nerMaDbOmP12UQ/view)

[Watch the full walkthrough ↗](https://drive.google.com/file/d/1ESOROJ6V65hZ3IOk70nerMaDbOmP12UQ/view) · 12 min 28 sec

The recording shows an earlier version. For the current setup, pick roles and categories with `/setup` as a server administrator, restart the bot, then run `/setupcheck`.

---

[rizamohamed.com](https://rizamohamed.com) · [GitHub](https://github.com/rizamohamedt) · [X](https://x.com/rizamohamedt) · [Instagram](https://instagram.com/riza.ceo) · [LinkedIn](https://linkedin.com/in/rizamohamed) · [Discord](https://discord.com/users/887532157747212370)
