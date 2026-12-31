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

    async def test_setup_selectors(self):
        staff, buyer, holder = [Mock(id=i) for i in (30, 40, 50)]
        for role in (staff, buyer, holder):
            role.is_default.return_value = False
            role.permissions = discord.Permissions.none()
        self.guild.get_role.side_effect = {30: staff, 40: buyer, 50: holder}.get
        self.guild.categories = [Mock(id=20), Mock(id=21)]
        interaction = Mock(guild=self.guild, guild_id=10, user=self.member, response=AsyncMock())
        await bot.slash_setup.callback(interaction, staff, buyer, holder, *self.guild.categories)
        self.assertEqual(load_json("config.json")["guildid"], 10)
        buyer.permissions.administrator = True
        await bot.slash_setup.callback(interaction, staff, buyer, holder, *self.guild.categories, 8)
        self.assertEqual(load_json("config.json")["default_ping_count"], 3)

    async def test_filtered_commands(self):
        interaction = Mock(
            guild_id=10, user=self.member, response=AsyncMock(), channel=self.channel, data={"name": "ping"}
        )
        await bot.channelrule.callback(interaction, self.channel, "block", ",ping")
        self.ctx.command.name = "ping"
        with self.assertRaises(bot.ChannelDisabled):
            await bot.configured_server(self.ctx)
        self.assertFalse(await bot.configured_interaction(interaction))
        self.assertTrue(bot.blocked(Mock(id=9, parent_id=2), "ping"))
        self.assertFalse(bot.blocked(Mock(id=9, parent_id=None), "ping"))
        await bot.channelrule.callback(interaction, self.channel, "allow", "/ping")
        self.assertTrue(await bot.configured_interaction(interaction))

    async def test_channel_rules_admin_and_recovery(self):
        interaction = Mock(user=self.member, response=AsyncMock())
        self.member.guild_permissions.administrator = False
        await bot.channelrule.callback(interaction, self.channel, "block", "help")
        self.member.guild_permissions.administrator = True
        await bot.channelrule.callback(interaction, self.channel, "block", "channelrule")
        self.assertFalse(load_json("channel_rules.json"))

    async def test_split_balances_and_reset(self):
        save_json("pingcount.json", [self.slot])
        self.member.roles = [Mock(id=30)]
        interaction = Mock(user=self.member, response=AsyncMock())
        await bot.limits.callback(interaction, self.channel, 2, 0)
        await bot.ping.callback(self.ctx, "@everyone")
        self.assertEqual(bot.get_user_slot(1)["ping_count"], 2)
        await bot.ping.callback(self.ctx, "@here")
        self.assertEqual(bot.get_user_slot(1)["remaining"], {"here": 1, "everyone": 0})
        reset_deadline(int(time.time()) + 86401, 24)
        self.assertEqual(bot.get_user_slot(1)["remaining"], {"here": 2, "everyone": 0})

    async def test_one_trial_per_account(self):
        role = Mock(id=888, permissions=discord.Permissions.none())
        self.guild.get_role.side_effect = None
        self.guild.get_role.return_value = role
        with patch.dict(bot.config, trial_role_id=888, trial_hours=1):
            await asyncio.gather(*(bot.claim_trial(self.guild, self.member) for _ in range(2)))
            self.member.add_roles.assert_awaited_once()
            self.member.roles = [role]
            with patch("main.time.time", return_value=int(time.time()) + 3601):
                await bot.expire_trials()
            self.member.remove_roles.assert_awaited_once()
            self.member.roles = []
            self.assertIn("already", await bot.claim_trial(self.guild, self.member))

    def expired_trials(self, *member_ids):
        """Set up expired trials with an uncached member and a dedicated role."""
        role = Mock(id=888)
        self.guild.get_role.side_effect = {role.id: role}.get
        save_json("trials.json", {str(uid): {"role": role.id, "end": 0} for uid in member_ids})
        self.guild.get_member.return_value = None
        self.member.roles = [role]
        return role

    async def test_trial_expiry_fetches_uncached_member_once(self):
        role = self.expired_trials(1)
        self.guild.fetch_member = AsyncMock(return_value=self.member)

        await bot.expire_trials()
        await bot.expire_trials()

        self.guild.fetch_member.assert_awaited_once_with(1)
        self.member.remove_roles.assert_awaited_once_with(role, reason="Trial ended")
        self.assertTrue(load_json("trials.json")["1"]["closed"])
        self.assertEqual([e["action"] for e in load_json("history.json")], ["trial_ended"])

    async def test_trial_expiry_closes_for_departed_member(self):
        self.expired_trials(1)
        self.guild.fetch_member = AsyncMock(
            side_effect=discord.NotFound(Mock(status=404, reason="Not Found"), "Unknown Member")
        )

        await bot.expire_trials()

        self.guild.fetch_member.assert_awaited_once_with(1)
        self.member.remove_roles.assert_not_awaited()
        self.assertTrue(load_json("trials.json")["1"]["closed"])

    async def test_trial_expiry_retries_failed_lookup_without_blocking_other_trials(self):
        self.expired_trials(1, 2)
        self.guild.get_member.side_effect = {2: Mock(roles=[])}.get
        self.guild.fetch_member = AsyncMock(
            side_effect=[
                discord.HTTPException(Mock(status=503, reason="Unavailable"), "Try again"),
                self.member,
            ]
        )

        await bot.expire_trials()
        records = load_json("trials.json")
        self.assertFalse(records["1"].get("closed"))
        self.assertTrue(records["2"]["closed"])
        self.assertEqual([e["userid"] for e in load_json("history.json")], [2])

        await bot.expire_trials()
        self.member.remove_roles.assert_awaited_once()
        self.assertTrue(load_json("trials.json")["1"]["closed"])
        self.assertEqual([e["userid"] for e in load_json("history.json")], [2, 1])

    async def test_trial_expiry_retries_failed_role_removal(self):
        self.expired_trials(1)
        self.guild.fetch_member = AsyncMock(return_value=self.member)
        self.member.remove_roles.side_effect = [
            discord.Forbidden(Mock(status=403, reason="Forbidden"), "Missing permissions"),
            None,
        ]

        await bot.expire_trials()
        self.assertFalse(load_json("trials.json")["1"].get("closed"))
        self.assertEqual(load_json("history.json"), [])

        await bot.expire_trials()
        self.assertTrue(load_json("trials.json")["1"]["closed"])
        self.assertEqual(self.member.remove_roles.await_count, 2)
        self.assertEqual(len(load_json("history.json")), 1)

    async def test_trial_opt_in(self):
        with patch.dict(bot.config, trial_role_id=0):
            self.assertIn("disabled", await bot.claim_trial(self.guild, self.member))
        with patch.dict(bot.config, trial_role_id=30):
            self.guild.get_role.side_effect = None
            self.guild.get_role.return_value = Mock(id=30)
            await bot.claim_trial(self.guild, self.member)
        self.member.add_roles.assert_not_awaited()

    async def test_help_fallback(self):
        self.ctx.send.side_effect = [
            discord.HTTPException(Mock(status=400, reason="invalid"), "bad embed"),
            None,
        ]
        await bot.help.callback(self.ctx)
        self.assertNotIn("thumbnail", self.ctx.send.await_args_list[0].kwargs["embed"].to_dict())
        self.assertIn("/setup", self.ctx.send.await_args.args[0])

    async def test_wrong_channel_redirect(self):
        save_json("pingcount.json", [self.slot])
        self.ctx.channel.id = 999
        await bot.ping.callback(self.ctx, "@everyone")
        self.assertIn("<#2>", self.ctx.send.await_args.args[0])
        self.assertEqual(bot.get_user_slot(1)["ping_count"], 1)
