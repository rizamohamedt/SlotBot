import asyncio
import json
import os
import tempfile
import time
import unittest
from unittest.mock import AsyncMock, Mock, patch

import discord
import main as bot
from storage import save_json, load_json, reset_deadline


class Slots(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        home = os.getcwd()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, home)
        os.chdir(tmp.name)
        settings = patch.multiple(
            bot,
            GUILD_ID=10,
            CATEGORY_ID_1=20,
            STAFF_ROLE_ID=30,
            PREMIUM_ROLE_ID=40,
            SLOT_ROLE_ID=50,
            LOG_CHANNEL_ID=0,
            PING_RESET_HOURS=24,
            REMINDER_HOURS=24,
            state_lock=asyncio.Lock(),
        )
        settings.start()
        self.addCleanup(settings.stop)
        self.member = Mock(
            id=1, roles=[], bot=False, add_roles=AsyncMock(), remove_roles=AsyncMock(), send=AsyncMock()
        )
        self.channel = Mock(
            id=2, set_permissions=AsyncMock(), send=AsyncMock(), delete=AsyncMock(), purge=AsyncMock()
        )
        self.guild = Mock(
            id=10,
            categories=[Mock(id=20)],
            icon=None,
            create_text_channel=AsyncMock(return_value=self.channel),
        )
        guild_patch = patch.object(bot.bot, "get_guild", return_value=self.guild)
        guild_patch.start()
        self.addCleanup(guild_patch.stop)
        self.guild.unavailable = False
        self.guild.get_channel.return_value = self.channel
        self.guild.get_member.return_value = self.member
        self.guild.get_role.side_effect = {40: Mock(id=40), 50: Mock(id=50)}.get
        self.ctx = Mock(
            guild=self.guild, author=self.member, channel=self.channel, send=AsyncMock(), reply=AsyncMock()
        )
        self.slot = dict(
            userid=1,
            channelid=2,
            ping_count=1,
            max_pings=3,
            endtime=int(time.time()) + 3600,
            managed_mentions=True,
        )
        self.code = dict(
            code="ABC",
            uses=0,
            max_uses=1,
            duration=7,
            unit="d",
            category="category1",
            pings=3,
            redeemed_by=[],
        )

    def test_reset_deadline_survives_restart(self):
        save_json("pingcount.json", [self.slot])
        self.assertEqual(reset_deadline(100, 2), 7300)
        self.assertEqual(reset_deadline(200, 2), 7300)
        self.assertEqual(bot.get_user_slot(1)["ping_count"], 1)
        self.assertEqual(reset_deadline(15000, 2), 21700)
        self.assertEqual(bot.get_user_slot(1)["ping_count"], 3)

    def test_bad_json_is_not_silently_replaced(self):
        with open("bad", "w") as f:
            f.write("[")
        with self.assertRaises(json.JSONDecodeError):
            load_json("bad")

    def test_interrupted_write(self):
        save_json("data.json", [1])
        with self.assertRaises(TypeError):
            save_json("data.json", [object()])
        self.assertEqual(load_json("data.json"), [1])

    async def test_only_one_claim(self):
        save_json("redeems.json", [self.code])

        async def create(*args, **kwargs):
            await asyncio.sleep(0)
            return self.channel

        self.guild.create_text_channel.side_effect = create
        results = await asyncio.gather(
            *(
                bot.claim_slot(self.guild, Mock(id=i, roles=[], bot=False, add_roles=AsyncMock()), "abc")
                for i in [1, 2]
            )
        )
        self.assertEqual(sum(r.startswith("Your slot is ready") for r in results), 1)
        self.guild.create_text_channel.assert_awaited_once()
        self.assertEqual(load_json("redeems.json")[0]["uses"], 1)
        self.assertNotIn("ABC", str(load_json("history.json")))
        self.assertTrue(self.channel.send.await_args.kwargs["view"].is_persistent())

    async def test_failed_setup_rolls_back(self):
        save_json("redeems.json", [self.code])
        self.channel.send.side_effect = discord.Forbidden(Mock(status=403, reason="denied"), "denied")
        with self.assertRaises(discord.Forbidden):
            await bot.claim_slot(self.guild, self.member, "ABC")
        self.assertEqual(self.member.remove_roles.await_count, 2)
        self.channel.delete.assert_awaited_once()
        self.assertFalse(bot.get_user_slot(1))
        self.assertEqual(load_json("redeems.json")[0]["uses"], 0)

    async def test_owner_overwrite(self):
        await bot.create.callback(self.ctx, self.member, 7, "d", 3)
        permissions = self.guild.create_text_channel.await_args.kwargs["overwrites"]
        self.assertFalse(permissions[self.member].mention_everyone)
        self.assertTrue(permissions[self.guild.me].mention_everyone)

    async def test_ignore_unmanaged_channels(self):
        await bot.delete.callback(self.ctx)
        await bot.renew.callback(self.ctx, self.member, self.channel, 7, "d")
        self.channel.delete.assert_not_awaited()
        self.channel.set_permissions.assert_not_awaited()

    async def test_wrong_member(self):
        save_json("pingcount.json", [self.slot])
        await bot.revoke.callback(self.ctx, Mock(id=12), self.channel)
        await bot.renew.callback(self.ctx, Mock(id=12), self.channel, 7, "d")
        self.channel.set_permissions.assert_not_awaited()
        self.assertEqual(bot.get_slot_owner(2), 1)

    async def test_hold_blocks_pings(self):
        save_json("pingcount.json", [self.slot])
        await bot.hold.callback(self.ctx)
        await bot.ping.callback(self.ctx, "everyone")
        self.assertEqual(bot.get_user_slot(1)["ping_count"], 1)
        await bot.unhold.callback(self.ctx)
        await bot.ping.callback(self.ctx, "everyone")
        await bot.ping.callback(self.ctx, "everyone")
        self.assertEqual(bot.get_user_slot(1)["ping_count"], 0)
        self.assertEqual(sum(c.args[0] == "@everyone" for c in self.ctx.send.await_args_list), 1)

    async def test_no_charge_for_failed_ping(self):
        save_json("pingcount.json", [self.slot])
        self.ctx.send.side_effect = RuntimeError()
        with self.assertRaises(RuntimeError):
            await bot.ping.callback(self.ctx, "here")
        self.assertEqual(bot.get_user_slot(1)["ping_count"], 1)

    async def test_expiry_retry_and_renewal(self):
        self.slot["endtime"] = 1
        save_json("pingcount.json", [self.slot])
        self.channel.set_permissions.side_effect = discord.Forbidden(
            Mock(status=403, reason="denied"), "denied"
        )
        with self.assertLogs(bot.logger, level="ERROR"):
            await bot.expire_slots()
        self.assertTrue(bot.get_user_slot(1))
        self.channel.set_permissions.side_effect = None
        await bot.expire_slots()
        self.assertIsNone(bot.get_user_slot(1))
        await bot.renew.callback(self.ctx, self.member, self.channel, 7, "d")
        self.channel.purge.assert_not_awaited()
        self.assertEqual(bot.get_user_slot(1)["ping_count"], 3)
        self.assertEqual(load_json("expired.json"), {})

    async def test_notify_once(self):
        save_json("pingcount.json", [self.slot])
        await bot.expire_slots()
        await bot.expire_slots()
        self.member.send.assert_awaited_once()

    async def test_staff_only_queue(self):
        interaction = Mock(user=self.member, response=AsyncMock())
        await bot.expiring.callback(interaction, 7)
        interaction.response.send_message.assert_awaited_once_with("Staff only.", ephemeral=True)

    async def test_server_boundary(self):
        self.assertTrue(await bot.configured_server(self.ctx))
        self.guild.id = 11
        self.assertFalse(await bot.configured_server(self.ctx))
        interaction = Mock(guild_id=11, response=AsyncMock())
        self.assertFalse(await bot.bot.tree.interaction_check(interaction))

    async def test_private_redemption(self):
        interaction = Mock(guild=self.guild, user=self.member, response=AsyncMock(), followup=AsyncMock())
        await bot.slash_redeem.callback(interaction, "bogus")
        interaction.response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)
        self.assertTrue(interaction.followup.send.await_args.kwargs["ephemeral"])

    async def test_transcript_keeps_long_messages(self):
        import datetime

        async def history(**kwargs):
            self.assertIsNone(kwargs["limit"])
            for _ in range(3):
                yield Mock(
                    created_at=datetime.datetime.now(), author=self.member, content="Ω" * 1800, attachments=[]
                )

        self.channel.history = history
        file = await bot.transcript_file(self.channel)
        self.assertEqual(file.fp.read().decode().count("Ω"), 5400)

    async def test_failed_delete_keeps_ticket(self):
        self.channel.guild = self.guild
        self.guild.get_member.return_value = None
        save_json("tickets.json", [dict(channelid=2, userid=1)])
        self.channel.delete.side_effect = discord.Forbidden(Mock(status=403, reason="denied"), "denied")
        with self.assertLogs(bot.logger, level="ERROR"):
            await bot.close_ticket_channel(self.channel, self.member)
        self.assertTrue(load_json("tickets.json"))
        self.assertFalse(bot.closing_tickets)

    async def test_old_channel_migration(self):
        self.slot.pop("managed_mentions")
        save_json("pingcount.json", [self.slot])
        self.channel.overwrites_for.side_effect = [
            discord.PermissionOverwrite(send_messages=False, mention_everyone=True),
            discord.PermissionOverwrite(),
        ]
        await bot.expire_slots()
        self.assertTrue(bot.get_user_slot(1)["held"])
        self.assertFalse(self.channel.set_permissions.await_args.kwargs["overwrite"].mention_everyone)

    async def test_private_code_delivery(self):
        await bot.createredeem.callback(self.ctx, 7, "d", 3, "category1", 1)
        code = load_json("redeems.json")[0]["code"]
        self.assertIn(code, str(self.member.send.await_args.kwargs["embed"].to_dict()))
        self.assertNotIn(code, str(self.ctx.reply.await_args))
        self.assertNotIn(code, str(load_json("history.json")))

    async def test_missing_category_reported_privately(self):
        interaction = Mock(guild=self.guild, user=self.member, response=AsyncMock())
        await bot.setupcheck.callback(interaction)
        result = interaction.response.send_message.await_args.kwargs
        self.assertTrue(result["ephemeral"])
        self.assertIn("Category 2", result["embed"].description)

    async def test_legacy_slot_without_max(self):
        self.slot.pop("max_pings")
        save_json("pingcount.json", [self.slot])
        reset_deadline(100, 1, 4)
        reset_deadline(3700, 1, 4)
        self.assertEqual(bot.get_user_slot(1)["ping_count"], 4)

    async def test_departed_owner(self):
        save_json("pingcount.json", [self.slot])
        self.guild.get_member.return_value = None
        interaction = Mock(guild=self.guild, channel=self.channel, response=AsyncMock())
        await bot.slash_slotinfo.callback(interaction)
        embed = interaction.response.send_message.await_args.kwargs["embed"]
        self.assertEqual(embed.fields[0].value, "<@1> (left)")
