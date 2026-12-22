[← SlotBot](../README.md)

# Commands

Use `,help` in Discord for the command list. Durations use `d` for days or `m` for 30-day months. Choose `category1` or `category2` when creating a slot.

| for members | what it does |
| --- | --- |
| `/myslot` or `,myslot` | check your slot, expiry, and remaining pings |
| `,ping here` or `,ping everyone` | spend one ping in your slot |
| `/trial` | claim a one-time preview role if the server offers it |
| `/ping` | check bot latency without sending a mention |
| `/redeem` | claim a slot with a code from staff |
| `,nuke` | clear your slot’s messages except the bot’s embeds |

## Channel controls

Administrators can use `/channelrule` to block, allow or list commands in a text channel. A block applies to both prefix and slash commands with the same name and to threads under that channel. Buttons are separate. Blocked slash commands can still appear in Discord’s menu.

```text
/channelrule channel:#general action:block command:stats
/channelrule channel:#general action:list
/channelrule channel:#general action:allow command:stats
```

Setup, setup checks and channel rules stay available to administrators. Rules are stored in `channel_rules.json`.

## Staff

Use `/limits channel:#shop here:2 everyone:1` to switch a slot from one shared balance to two separate allowances. This immediately refills both counts. A zero disables that mention. Renewal and scheduled resets refill each allowance separately. Existing slots keep their shared balance until staff use this command.

Use `/expiring` for a private list of up to 20 upcoming renewals. Set `days` from 1 to 90 to change the default seven-day window. Administrators can run `/setupcheck` to check roles, categories and bot permissions.

The last argument of `,createredeem` sets the number of claims. Each member can use a code once. The bot sends new codes and code lists by DM. Run `,deleteredeem` in a staff-only channel since the command contains the code.


| task | examples |
| --- | --- |
| create or extend a slot | `,create @alex 7 d 3 category1 shop` · `,extend @alex 7 d` |
| renew without deleting messages or revoke | `,renew @alex #shop 7 d` · `,revoke @alex #shop` |
| change the owner | `,transfer @alex @sam` |
| pause or resume posting in the current slot | `,hold` · `,unhold` |
| inspect slots | `,slots` · `,slotinfo #shop` |
| manage the slot role | `,add @alex` · `,remove @alex` |
| moderate members | `,warn @alex reason` · `,blacklist @alex reason` · `,unblacklist @alex` |
| publish a ticket panel or close a ticket | `,ticket` · `,closeticket` |
| generate a single-use code | `,createredeem 7 d 3 category1 1` |
| manage codes | `,redeems` · `,deleteredeem CODE` |
| send an announcement | `,announce slots are open` |
| delete the current managed slot channel | `,delete` |

## Tickets

Use `,ticket` to publish a support panel. The opener or staff can close the ticket. The transcript is a text file with timestamps, messages and attachment names. The bot leaves tickets open if the transcript exceeds 8 MiB. If the owner blocks DMs, a staff member can close the ticket and receive the transcript instead.

## Server stats and activity

Use `/slotinfo` to inspect a channel, `/leaderboard` to rank slots by time left, and `/stats` or `/serverinfo` for a server overview. The last three also work with the comma prefix. `,history` shows recent activity and `,uptime` shows how long the bot has been running.
