# -*- coding: utf-8 -*-
"""AI TRPG（d100 技能％型、本家 TRPG 寄り）の Discord 層。

進行はセッション専用スレッドで行い、スレッドの発言そのものがプレイ
ログになる。プレイヤーは文章で自由に宣言し、「GM進行」でまとめて
AI GM が解決する。判定は GM の要求 → 本人がダイスボタン → コードが
成功度を確定 → 次の GM 解決に渡す、という本家の手順で回す。
状態は TrpgSession（コード側）が正を持ち、game_restore にチェック
ポイントを保存して再起動から復帰する。
"""
from __future__ import annotations

import logging
import random

import discord
from discord.ext import commands

from core.game.hub import game_restore
from core.game.hub.game_v2 import GamePanelView, preview_notice_line, text_panel
from core.game.trpg import gm, system
from core.game.trpg.packs import PACK_ORDER, PACKS, get_pack
from core.game.trpg.session import MAX_PLAYERS, TrpgSession
from core.game.trpg.store import get_store
from core.support.auto_defer import defer_if_not_done

logger = logging.getLogger(__name__)

GAME_ID = "trpg"
GAME_NAME = "AI TRPG"


# ----------------------------------------------------------------------
# キャラ作成（能力値ロール＋振り直し → 職業・興味技能 → 名前/背景
#             → 詳細シートで確認してから保存）
# ----------------------------------------------------------------------

class _CharacterNameModal(discord.ui.Modal, title="キャラクター作成"):
    name_input = discord.ui.TextInput(label="名前", max_length=32)
    background_input = discord.ui.TextInput(
        label="背景（任意）", style=discord.TextStyle.paragraph, required=False, max_length=200)

    def __init__(self, view: "_CharacterCreateView"):
        super().__init__()
        self._view = view

    async def on_submit(self, interaction: discord.Interaction):
        await self._view.finish(interaction, str(self.name_input), str(self.background_input))


class _CharacterConfirmView(discord.ui.View):
    """作成ドラフトの確認。保存ボタンで初めて store に書く。"""

    def __init__(self, user_id: int, character: dict):
        super().__init__(timeout=600)
        self.user_id = user_id
        self.character = character

        save_button = discord.ui.Button(label="保存する", style=discord.ButtonStyle.primary)
        save_button.callback = self._on_save
        self.add_item(save_button)
        cancel_button = discord.ui.Button(label="やめる", style=discord.ButtonStyle.secondary)
        cancel_button.callback = self._on_cancel
        self.add_item(cancel_button)

    async def _on_save(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("本人のシートだけ保存できます。", ephemeral=True)
        get_store().put(self.user_id, self.character)
        await interaction.response.edit_message(
            content="保存しました。\n" + system.sheet_text(self.character), view=None)
        self.stop()

    async def _on_cancel(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("本人のシートだけ操作できます。", ephemeral=True)
        await interaction.response.edit_message(content="保存をやめました。", view=None)
        self.stop()


class _CharacterCreateView(discord.ui.View):
    def __init__(self, cog: "TrpgCog", user_id: int, pack: dict):
        super().__init__(timeout=600)
        self.cog = cog
        self.user_id = user_id
        self.pack = pack
        self.occupation: str | None = None
        self.interests: list[str] = []
        rng = getattr(cog, "rng", None)
        self.abilities: dict[str, int] = system.roll_abilities(rng)
        self.rerolls_left: int = system.MAX_REROLLS

        occupation_select = discord.ui.Select(
            placeholder="職業を選ぶ",
            options=[discord.SelectOption(label=name, value=name) for name in pack["occupations"]],
        )
        occupation_select.callback = self._on_occupation
        self.add_item(occupation_select)

        table = system.skill_table_for_pack(pack)
        interest_select = discord.ui.Select(
            placeholder="興味技能を2つまで選ぶ（任意）",
            min_values=0, max_values=2,
            options=[discord.SelectOption(label=name, value=name) for name in list(table)[:25]],
        )
        interest_select.callback = self._on_interests
        self.add_item(interest_select)

        self.reroll_button = discord.ui.Button(
            label=f"能力値を振り直す（残り{self.rerolls_left}回）",
            style=discord.ButtonStyle.secondary)
        self.reroll_button.callback = self._on_reroll
        self.add_item(self.reroll_button)

        create_button = discord.ui.Button(label="名前を決めて作成", style=discord.ButtonStyle.primary)
        create_button.callback = self._on_create
        self.add_item(create_button)

    def preview_text(self) -> str:
        hp = system.max_hp_for(self.abilities)
        dodge = system.dodge_for(self.abilities)
        line = f"能力: {system.abilities_text(self.abilities)}\nHP {hp}　回避 {dodge}"
        if self.pack.get("mental"):
            line += f"　精神 {self.abilities.get('精神', 0)}"
        return line

    async def _check_owner(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id == self.user_id:
            return True
        await interaction.response.send_message("本人のシートだけ作れます。", ephemeral=True)
        return False

    async def _on_occupation(self, interaction: discord.Interaction):
        if not await self._check_owner(interaction):
            return
        self.occupation = interaction.data["values"][0]  # type: ignore[index]
        await interaction.response.defer()

    async def _on_interests(self, interaction: discord.Interaction):
        if not await self._check_owner(interaction):
            return
        self.interests = list(interaction.data["values"])  # type: ignore[index]
        await interaction.response.defer()

    async def _on_reroll(self, interaction: discord.Interaction):
        if not await self._check_owner(interaction):
            return
        if self.rerolls_left <= 0:
            return await interaction.response.send_message("振り直しはもう使えません。", ephemeral=True)
        self.abilities = system.roll_abilities(getattr(self.cog, "rng", None))
        self.rerolls_left -= 1
        if self.rerolls_left <= 0:
            self.reroll_button.label = "振り直し済み"
            self.reroll_button.disabled = True
        else:
            self.reroll_button.label = f"能力値を振り直す（残り{self.rerolls_left}回）"
        await interaction.response.edit_message(content=self.preview_text(), view=self)

    async def _on_create(self, interaction: discord.Interaction):
        if not await self._check_owner(interaction):
            return
        if not self.occupation:
            return await interaction.response.send_message("先に職業を選んでください。", ephemeral=True)
        await interaction.response.send_modal(_CharacterNameModal(self))

    async def finish(self, interaction: discord.Interaction, name: str, background: str):
        draft = system.create_character(
            name=name, occupation=self.occupation or "", background=background,
            pack=self.pack, interest_skills=self.interests, abilities=self.abilities)
        view = _CharacterConfirmView(self.user_id, draft)
        await interaction.response.send_message(
            content=system.full_sheet_text(draft), view=view, ephemeral=True)
        self.stop()


# ----------------------------------------------------------------------
# シート管理（募集パネルから: 見る / 編集 / 作り直し / 削除）
# ----------------------------------------------------------------------

class _CharacterEditModal(discord.ui.Modal, title="名前・背景を編集"):
    def __init__(self, view: "_CharacterManageView"):
        super().__init__()
        self._view = view
        character = view.character or {}
        self.name_input = discord.ui.TextInput(
            label="名前", max_length=32, default=str(character.get("name", "")))
        self.add_item(self.name_input)
        self.background_input = discord.ui.TextInput(
            label="背景（任意）", style=discord.TextStyle.paragraph, required=False,
            max_length=200, default=str(character.get("background", "")))
        self.add_item(self.background_input)

    async def on_submit(self, interaction: discord.Interaction):
        await self._view.apply_edit(
            interaction, str(self.name_input), str(self.background_input))


class _CharacterDeleteConfirmView(discord.ui.View):
    def __init__(self, user_id: int, pack: dict):
        super().__init__(timeout=300)
        self.user_id = user_id
        self.pack = pack

        delete_button = discord.ui.Button(label="削除する", style=discord.ButtonStyle.danger)
        delete_button.callback = self._on_delete
        self.add_item(delete_button)
        cancel_button = discord.ui.Button(label="やめる", style=discord.ButtonStyle.secondary)
        cancel_button.callback = self._on_cancel
        self.add_item(cancel_button)

    async def _on_delete(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("本人のシートだけ削除できます。", ephemeral=True)
        deleted = get_store().delete(self.user_id, self.pack["id"])
        await interaction.response.edit_message(
            content="削除しました。" if deleted else "シートはすでにありません。", view=None)
        self.stop()

    async def _on_cancel(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("本人のシートだけ操作できます。", ephemeral=True)
        await interaction.response.edit_message(content="削除をやめました。", view=None)
        self.stop()


class _CharacterManageView(discord.ui.View):
    """募集テーマ1つ分のシート管理（本人 ephemeral）。"""

    def __init__(self, cog: "TrpgCog", user_id: int, pack: dict):
        super().__init__(timeout=600)
        self.cog = cog
        self.user_id = user_id
        self.pack = pack
        self.character: dict | None = get_store().get(user_id, pack["id"])

        if self.character is None:
            create_button = discord.ui.Button(label="作成する", style=discord.ButtonStyle.primary)
            create_button.callback = self._on_create
            self.add_item(create_button)
        else:
            edit_button = discord.ui.Button(label="名前・背景を編集", style=discord.ButtonStyle.secondary)
            edit_button.callback = self._on_edit
            self.add_item(edit_button)
            recreate_button = discord.ui.Button(label="作り直す", style=discord.ButtonStyle.primary)
            recreate_button.callback = self._on_create
            self.add_item(recreate_button)
            delete_button = discord.ui.Button(label="削除する", style=discord.ButtonStyle.danger)
            delete_button.callback = self._on_delete
            self.add_item(delete_button)

    def body_text(self) -> str:
        if self.character is None:
            return f"「{self.pack['name']}」のキャラクターはまだありません。"
        return system.full_sheet_text(self.character)

    async def _check_owner(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id == self.user_id:
            return True
        await interaction.response.send_message("本人のシートだけ操作できます。", ephemeral=True)
        return False

    async def _on_create(self, interaction: discord.Interaction):
        if not await self._check_owner(interaction):
            return
        view = _CharacterCreateView(self.cog, self.user_id, self.pack)
        await interaction.response.send_message(
            content=view.preview_text(), view=view, ephemeral=True)

    async def _on_edit(self, interaction: discord.Interaction):
        if not await self._check_owner(interaction):
            return
        if self.character is None:
            return await interaction.response.send_message("シートがありません。", ephemeral=True)
        await interaction.response.send_modal(_CharacterEditModal(self))

    async def _on_delete(self, interaction: discord.Interaction):
        if not await self._check_owner(interaction):
            return
        if self.character is None:
            return await interaction.response.send_message("シートがありません。", ephemeral=True)
        view = _CharacterDeleteConfirmView(self.user_id, self.pack)
        await interaction.response.send_message(
            content=f"「{self.character['name']}」を削除しますか？", view=view, ephemeral=True)

    async def apply_edit(self, interaction: discord.Interaction, name: str, background: str):
        character = get_store().get(self.user_id, self.pack["id"])
        if character is None:
            return await interaction.response.send_message("シートがありません。", ephemeral=True)
        character["name"] = name.strip()[:32] or character["name"]
        character["background"] = background[:200]
        get_store().put(self.user_id, character)
        self.character = character
        await interaction.response.send_message(
            content="編集しました。\n" + system.full_sheet_text(character), ephemeral=True)


# ----------------------------------------------------------------------
# 本体
# ----------------------------------------------------------------------

class TrpgCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.lobbies: dict[int, dict] = {}
        self.sessions: dict[int, TrpgSession] = {}  # thread_id -> session
        self.rng = random.Random()

    # ------------------------------------------------------------------
    # 募集（/game ハブから呼ばれる）
    # ------------------------------------------------------------------
    async def start_recruit(self, interaction: discord.Interaction):
        channel = interaction.channel
        if channel.id in self.lobbies:
            return await interaction.response.send_message("このチャンネルではすでに募集中です。", ephemeral=True)
        lobby = {
            "host_id": interaction.user.id,
            "pack_id": PACK_ORDER[0],
            "players": [interaction.user.id],
        }
        self.lobbies[channel.id] = lobby
        panel = self._lobby_panel(lobby)

        async def on_pack(inter: discord.Interaction):
            lobby["pack_id"] = inter.data["values"][0]  # type: ignore[index]
            panel.set_content(body=self._lobby_body(lobby))
            await inter.response.edit_message(view=panel)

        async def on_join(inter: discord.Interaction):
            pack = get_pack(lobby["pack_id"])
            if get_store().get(inter.user.id, pack["id"]) is None:
                view = _CharacterCreateView(self, inter.user.id, pack)
                return await inter.response.send_message(
                    f"まず「{pack['name']}」のキャラクターを作ってください。作り終わったらもう一度「参加する」を押してください。\n\n"
                    + view.preview_text(),
                    view=view, ephemeral=True)
            if inter.user.id not in lobby["players"]:
                if len(lobby["players"]) >= MAX_PLAYERS:
                    return await inter.response.send_message("満員です。", ephemeral=True)
                lobby["players"].append(inter.user.id)
            panel.set_content(body=self._lobby_body(lobby))
            await inter.response.edit_message(view=panel)

        async def on_start(inter: discord.Interaction):
            if inter.user.id != lobby["host_id"]:
                return await inter.response.send_message("開始できるのはホストだけです。", ephemeral=True)
            # シナリオ生成は時間がかかるため、応答は自動 defer 基盤に任せる。
            await self._start_session(inter, channel, lobby, anchor=getattr(inter, "message", None))
            self.lobbies.pop(channel.id, None)
            try:
                if inter.response.is_done():
                    await inter.followup.send("開始しました。", ephemeral=True)
                else:
                    await inter.response.send_message("開始しました。", ephemeral=True)
            except Exception:
                logger.debug("TRPG: 開始の確認送信に失敗しました", exc_info=True)

        pack_select = discord.ui.Select(
            placeholder="テーマを選ぶ",
            options=[discord.SelectOption(label=PACKS[pid]["name"], value=pid) for pid in PACK_ORDER],
        )
        async def on_sheet(inter: discord.Interaction):
            pack = get_pack(lobby["pack_id"])
            view = _CharacterManageView(self, inter.user.id, pack)
            await inter.response.send_message(
                content=view.body_text(), view=view, ephemeral=True)

        pack_select.callback = on_pack
        join_btn = discord.ui.Button(label="参加する", style=discord.ButtonStyle.success)
        join_btn.callback = on_join
        sheet_btn = discord.ui.Button(label="キャラ作成・シート", style=discord.ButtonStyle.secondary)
        sheet_btn.callback = on_sheet
        start_btn = discord.ui.Button(label="開始する（ホスト）", style=discord.ButtonStyle.primary)
        start_btn.callback = on_start
        panel.add_row(pack_select)
        panel.add_row(join_btn, sheet_btn, start_btn)
        await interaction.response.send_message(view=panel)

    def _lobby_body(self, lobby: dict) -> str:
        pack = get_pack(lobby["pack_id"])
        players = " ".join(f"<@{uid}>" for uid in lobby["players"])
        return (f"テーマ: **{pack['name']}**\n"
                f"AIがGMを務めるTRPGです。参加にはテーマごとのキャラクターが必要です（「キャラ作成・シート」から作成できます）。\n"
                f"参加者（{len(lobby['players'])}/{MAX_PLAYERS}名）: {players}")

    def _lobby_panel(self, lobby: dict) -> GamePanelView:
        return GamePanelView(f"🎲 {GAME_NAME} 参加者募集", self._lobby_body(lobby),
                             timeout=None, notice=preview_notice_line(GAME_ID))

    # ------------------------------------------------------------------
    # セッション開始
    # ------------------------------------------------------------------
    async def _start_session(self, interaction: discord.Interaction, channel, lobby: dict, *, anchor=None):
        pack = get_pack(lobby["pack_id"])
        characters = {}
        for uid in lobby["players"]:
            sheet = get_store().get(uid, pack["id"])
            if sheet is not None:
                characters[uid] = sheet
        if not characters:
            return await interaction.followup.send("参加者のキャラクターがまだありません。", ephemeral=True)
        scenario = await gm.generate_scenario(pack)
        thread = None
        if anchor is not None and hasattr(anchor, "create_thread"):
            try:
                thread = await anchor.create_thread(
                    name=f"TRPG「{scenario.get('title', pack['name'])}」", auto_archive_duration=10080)
            except Exception:
                logger.debug("TRPG: スレッド作成に失敗したためチャンネル内で進行します", exc_info=True)
        session_channel = thread or channel
        session = TrpgSession(
            channel_id=channel.id,
            thread_id=getattr(thread, "id", None),
            host_id=lobby["host_id"],
            pack=pack,
            scenario=scenario,
            characters=characters,
        )
        key = session.thread_id or session.channel_id
        self.sessions[key] = session
        intro = (
            f"## {scenario.get('title', '')}\n{scenario.get('premise', '')}\n\n"
            f"**ハンドアウト**\n{scenario.get('handout', '')}\n\n"
            + "\n".join(f"<@{uid}>" for uid in characters)
            + "\n行動や発言はこのスレッドにそのまま書いてください。"
              "キャラ外の発言は行頭に `//` を付けてください。"
              "全員の宣言が揃ったら「GM進行」を押してください。"
        )
        await session_channel.send(view=text_panel(f"🎲 {GAME_NAME}", intro))
        await session_channel.send(view=self._gm_panel(session))
        self._save(session)

    def _gm_panel(self, session: TrpgSession) -> GamePanelView:
        panel = GamePanelView(f"🎲 {GAME_NAME}", session.party_status_text(),
                              timeout=None, notice=preview_notice_line(GAME_ID))
        resolve_btn = discord.ui.Button(label="GM進行", style=discord.ButtonStyle.primary)
        resolve_btn.callback = self._on_resolve
        dice_btn = discord.ui.Button(label="判定を振る", style=discord.ButtonStyle.success)
        dice_btn.callback = self._on_roll
        status_btn = discord.ui.Button(label="状態を見る", style=discord.ButtonStyle.secondary)
        status_btn.callback = self._on_status
        end_btn = discord.ui.Button(label="終了する（ホスト）", style=discord.ButtonStyle.danger)
        end_btn.callback = self._on_end
        panel.add_row(resolve_btn, dice_btn, status_btn, end_btn)
        panel.trpg_session_key = session.thread_id or session.channel_id  # type: ignore[attr-defined]
        return panel

    def _session_for(self, interaction: discord.Interaction) -> TrpgSession | None:
        channel_id = getattr(interaction.channel, "id", None)
        return self.sessions.get(channel_id)

    # ------------------------------------------------------------------
    # 進行
    # ------------------------------------------------------------------
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return
        session = self.sessions.get(getattr(message.channel, "id", None))
        if session is not None:
            session.add_declaration(message.author.id, message.content)

    async def _on_resolve(self, interaction: discord.Interaction):
        session = self._session_for(interaction)
        if session is None or session.phase != "playing":
            return await interaction.response.send_message("進行中のセッションがありません。", ephemeral=True)
        if interaction.user.id not in session.player_ids:
            return await interaction.response.send_message("参加者だけが進行できます。", ephemeral=True)
        if session.resolving:
            return await interaction.response.send_message("GMが考え中です。", ephemeral=True)
        if not session.declarations and not session.check_results:
            return await interaction.response.send_message("宣言がまだありません。行動や発言を書いてから押してください。", ephemeral=True)
        session.resolving = True
        await defer_if_not_done(interaction)
        try:
            declarations = list(session.declarations)
            results = list(session.check_results)
            session.declarations.clear()
            session.check_results.clear()
            outcome = await gm.resolve_turn(session, declarations, results)
            session.round += 1
            applied = session.apply_deltas(outcome.get("deltas", []))
            revealed = session.reveal(outcome.get("reveals", []))
            session.set_pending_checks(outcome.get("check_requests", []))
            lines = [outcome.get("narration", "")]
            for npc in outcome.get("npc_lines", []):
                if isinstance(npc, dict) and npc.get("line"):
                    lines.append(f"**{npc.get('name', 'NPC')}**: {npc['line']}")
            for text in revealed:
                lines.append(f"🔎 {text}")
            for line in applied:
                lines.append(f"・{line}")
            if session.pending_checks:
                checks = "、".join(
                    f"<@{c['user_id']}> {c['skill']}" + (f"（{c['reason']}）" if c["reason"] else "")
                    for c in session.pending_checks)
                lines.append(f"🎲 判定: {checks} — 対象者は「判定を振る」を押してください")
            session.log.append(outcome.get("narration", "")[:120])
            channel = interaction.channel
            await channel.send(view=text_panel("GM", "\n".join(x for x in lines if x)))
            if outcome.get("ended"):
                session.phase = "ended"
                epilogue = str(outcome.get("epilogue") or "セッションは終了しました。")
                await channel.send(view=text_panel("エピローグ", epilogue))
                self._clear(session)
                self.sessions.pop(session.thread_id or session.channel_id, None)
            else:
                panel = self._gm_panel(session)
                await channel.send(view=panel)
                self._save(session)
            try:
                await interaction.followup.send("進行しました。", ephemeral=True)
            except Exception:
                logger.debug("TRPG: 進行の確認送信に失敗しました", exc_info=True)
        finally:
            session.resolving = False

    async def _on_roll(self, interaction: discord.Interaction):
        session = self._session_for(interaction)
        if session is None:
            return await interaction.response.send_message("進行中のセッションがありません。", ephemeral=True)
        result = session.roll_pending_check(interaction.user.id, self.rng)
        if result is None:
            return await interaction.response.send_message("あなた宛の判定はありません。", ephemeral=True)
        await interaction.response.send_message(
            f"🎲 {result['name']} の{result['skill']}判定: 出目 **{result['roll']}** / 実効値 {result['effective']} → **{result['level_label']}**")
        self._save(session)

    async def _on_status(self, interaction: discord.Interaction):
        session = self._session_for(interaction)
        if session is None:
            return await interaction.response.send_message("進行中のセッションがありません。", ephemeral=True)
        character = session.character_of(interaction.user.id)
        body = session.party_status_text()
        if character is not None:
            body += "\n\n" + system.full_sheet_text(character)
        await interaction.response.send_message(view=GamePanelView("状態", body), ephemeral=True)

    async def _on_end(self, interaction: discord.Interaction):
        session = self._session_for(interaction)
        if session is None:
            return await interaction.response.send_message("進行中のセッションがありません。", ephemeral=True)
        if interaction.user.id != session.host_id:
            return await interaction.response.send_message("終了できるのはホストだけです。", ephemeral=True)
        session.phase = "ended"
        self._clear(session)
        self.sessions.pop(session.thread_id or session.channel_id, None)
        await interaction.response.send_message(view=text_panel(f"🎲 {GAME_NAME}", "ホストによりセッションを終了しました。"))

    # ------------------------------------------------------------------
    # 永続化（game_restore）
    # ------------------------------------------------------------------
    def _save(self, session: TrpgSession):
        key = session.thread_id or session.channel_id
        game_restore.save_session(GAME_ID, key, None, session.to_dict())

    def _clear(self, session: TrpgSession):
        game_restore.clear_session(GAME_ID, session.thread_id or session.channel_id)

    async def restore_after_restart(self) -> None:
        """再起動前に進行中だったセッションを復旧する（main.py の復旧ディスパッチから呼ばれる）。"""
        for key, entry in game_restore.session_entries(GAME_ID).items():
            state = entry.get("state") or {}
            restored = False
            try:
                if state.get("phase") == "playing":
                    channel = self.bot.get_channel(key)
                    if channel is None:
                        channel = await self.bot.fetch_channel(key)
                    session = TrpgSession.from_dict(state, get_pack(state.get("pack_id", "")))
                    self.sessions[key] = session
                    await channel.send(view=text_panel(f"🎲 {GAME_NAME}", "Bot の再起動からセッションを復旧しました。"))
                    await channel.send(view=self._gm_panel(session))
                    restored = True
            except Exception:
                logger.exception("TRPG: セッション（channel %s）の復旧に失敗しました", key)
            if not restored:
                game_restore.clear_session(GAME_ID, key)
        game_restore.flush_store()


async def setup(bot):
    await bot.add_cog(TrpgCog(bot))
