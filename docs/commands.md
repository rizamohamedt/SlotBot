[← SlotBot](../README.md)

# Commands

Use `,help` in Discord for the command list. Durations use `d` for days or `m` for 30-day months. Choose `category1` or `category2` when creating a slot.

| for members | what it does |
| --- | --- |
| `/myslot` or `,myslot` | check your slot, expiry, and remaining pings |
| `,ping here` or `,ping everyone` | spend one ping in your slot |
| `/ping` | check bot latency without sending a mention |
| `/redeem` | claim a slot with a code from staff |
| `,nuke` | clear your slot’s messages except the bot’s embeds |

## Staff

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
