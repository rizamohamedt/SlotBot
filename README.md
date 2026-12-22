# SlotBot

Give someone a Discord channel for a few days or months. Everyone can read it, the owner can post, and SlotBot locks it when the slot expires.

[Setup guide](docs/setup.md) · [Commands](docs/commands.md) · [Report a bug](https://github.com/rizamohamedt/SlotBot/issues)

### Your first slot

Once you’ve [set up the bot](docs/setup.md), use the staff role to run this in Discord. Replace `@alex` with a member mention.

```text
,create @alex 7 d 3 category1 shop
```

Alex gets **#shop** for a week and three uses of `,ping` per day. They can check their balance and expiry with `/myslot`.

To give Alex another week, use `,extend @alex 7 d`. Use `,renew @alex #shop 7 d` only if you also want to clear up to 1,000 recent messages and restart the clock.

### Setup video

[![Creating the SlotBot application in the Discord Developer Portal](image/setup.gif)](https://drive.google.com/file/d/1ESOROJ6V65hZ3IOk70nerMaDbOmP12UQ/view)

[Watch the full walkthrough ↗](https://drive.google.com/file/d/1ESOROJ6V65hZ3IOk70nerMaDbOmP12UQ/view) · 12 min 28 sec

The recording shows an earlier version. For the current setup, run `,setup` as a server administrator and restart the bot.

---

[rizamohamed.com](https://rizamohamed.com) · [GitHub](https://github.com/rizamohamedt) · [X](https://x.com/rizamohamedt) · [Instagram](https://instagram.com/riza.ceo) · [LinkedIn](https://linkedin.com/in/rizamohamed) · [Discord](https://discord.com/users/887532157747212370)
