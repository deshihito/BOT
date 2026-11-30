# -*- coding: utf-8 -*-
"""人狼の AI補完: 空き席を AI プレイヤーが埋める仕組み（MVP）。

設計の正は docs ではなく仕様書（ai-jinrou-min-spec.md）だが、要点はここにも残す:

- 新規ゲームではなく、既存人狼の募集オプション。AI補完 ON の試合は
  7人固定（人間最低2人）で、不足分を仮想プレイヤー（AI席）が埋める。
- AI席は実在ユーザーの ID を使わない内部 ID を持つ。DM・メンション・
  発言制限などの Discord 権限制御の対象にはならず、私的情報（役職・
  占い結果など）は ``game.ai_private`` に直接書く。誰が AI かは表示名と
  メンション（🤖付き）で常時分かるようにする（実在ユーザーに化けない）。
- 生成は DeepAI Code ルート（free-only はルート側が担保）。AI ごとに
  個別コールして並列実行し、文脈は「公開情報＋その AI の私的情報だけ」
  に隔離する。一括生成（1コールで全 AI 分を書く）は情報漏洩のため禁止。
- LLM が失敗・タイムアウト・不正な JSON を返しても、定型フォールバック
  （§6.4）でその場面を済ませ、試合は止めない。
- 既存の d1 代打ち（core/game/hub/autoplay.py）とは別物で、混ぜない。
  代打ち側は AI席をスキップする（autoplay.py 側の対応参照）。
"""
from __future__ import annotations

import asyncio
import json
import logging
import random
import re
from collections import Counter

from core.game.jinrou import jinrou_review
from core.game.jinrou.common import uranai_color

logger = logging.getLogger("cogs.jinrou")

# ----------------------------------------------------------------------
# 確定した設計値（仕様 §10、2026-12-01 ユーザー承認）
# ----------------------------------------------------------------------
TARGET_PLAYERS = 7
MIN_HUMANS = 2
ROLE_PRESET = ["人狼", "人狼", "占い師", "霊媒師", "騎士",
               "一般通過あごむに", "一般通過あごむに"]
SPEECH_MAX_CHARS = 120
MEMO_MAX_CHARS = 80
GLOBAL_CALL_LIMIT = 8
_PREFERRED_MODEL_HINT = "claude-haiku"

#: AI席の内部 ID（実在ユーザーの ID と衝突しない負数帯）
AI_ID_BASE = -(10 ** 18)

NIGHT_ROLES = ("人狼", "占い師", "騎士")

#: ペルソナ（名前・口調・推理スタイル）。強さは fill_seats で分散させる。
PERSONAS = [
    {"name": "ルル", "style": "論理派", "tone": "冷静で簡潔。根拠を挙げて話す"},
    {"name": "ゴン", "style": "大胆", "tone": "強気で短文。早めに疑いを口にする"},
    {"name": "ミミ", "style": "感情派", "tone": "やわらかく、相手の反応をよく見る"},
    {"name": "タロ", "style": "慎重", "tone": "断定を避け、様子を見ながら話す"},
    {"name": "ハナ", "style": "論理派", "tone": "投票の流れを重視して整理する"},
    {"name": "ジロ", "style": "便乗しがち", "tone": "場の空気に乗りやすく、同意が多い"},
    {"name": "キキ", "style": "感情派", "tone": "明るく率直。思ったことをすぐ言う"},
    {"name": "ポポ", "style": "慎重", "tone": "おっとり。確認しながら進める"},
    {"name": "サブ", "style": "大胆", "tone": "自信家。リードを取りたがる"},
]
#: AI席の強さ配分（先頭から人数分使い、シャッフルして割り当てる）
_STRENGTH_PATTERN = ["強", "中", "弱", "中", "弱", "強", "中"]


class VirtualPlayer:
    """AI席の仮想プレイヤー。Member の代わりに game.players へ入る。

    エンジンが使うのは id / display_name / mention / name だけなので、
    その4つに絞る。mention は実在ユーザーへのメンションにならないよう
    「🤖名前」のプレーンテキストを返す（誰が AI か常時分かる）。
    """

    def __init__(self, player_id: int, display_name: str):
        self.id = player_id
        self.display_name = display_name
        self.name = display_name
        self.bot = False

    @property
    def mention(self) -> str:
        return f"🤖{self.display_name}"

    def __repr__(self):  # pragma: no cover - デバッグ用
        return f"<VirtualPlayer id={self.id} name={self.display_name!r}>"


# ----------------------------------------------------------------------
# 基本ヘルパー
# ----------------------------------------------------------------------

def is_ai(game, player_id) -> bool:
    return player_id in (getattr(game, "ai_players", None) or {})


def ai_seat_ids(game) -> list:
    return list((getattr(game, "ai_players", None) or {}).keys())


def has_ai_seats(game) -> bool:
    return bool(getattr(game, "ai_players", None))


def player_name(game, player_id) -> str:
    for p in getattr(game, "players", []):
        if p.id == player_id:
            return getattr(p, "display_name", None) or str(player_id)
    return str(player_id)


def _alive(game):
    return list(getattr(game, "alive_players", []))


def _name_map(game):
    """表示名 → プレイヤーID（生存者）。同名がいたら先勝ち。"""
    out = {}
    for p in _alive(game):
        out.setdefault(getattr(p, "display_name", str(p.id)), p.id)
    return out


# ----------------------------------------------------------------------
# 席の補充と役職プリセット
# ----------------------------------------------------------------------

def fill_seats(game, rng: random.Random | None = None) -> list:
    """目標人数まで AI席を補充する。補充した VirtualPlayer のリストを返す。"""
    rng = rng or random.Random()
    humans = list(game.players)
    need = TARGET_PLAYERS - len(humans)
    if need <= 0:
        return []
    if not hasattr(game, "ai_players") or game.ai_players is None:
        game.ai_players = {}
    if not hasattr(game, "ai_private") or game.ai_private is None:
        game.ai_private = {}
    personas = list(PERSONAS)
    rng.shuffle(personas)
    strengths = list(_STRENGTH_PATTERN[:need])
    rng.shuffle(strengths)
    used_names = {getattr(p, "display_name", "") for p in humans}
    created = []
    for i in range(need):
        persona = next((p for p in personas if p["name"] not in used_names), personas[i % len(personas)])
        used_names.add(persona["name"])
        pid = AI_ID_BASE - (i + 1)
        while pid in game.ai_players or any(p.id == pid for p in game.players):
            pid -= 1
        vp = VirtualPlayer(pid, persona["name"])
        game.players.append(vp)
        game.ai_players[pid] = {
            "name": persona["name"], "style": persona["style"],
            "tone": persona["tone"], "strength": strengths[i],
        }
        game.ai_private[pid] = {"divine": [], "guard": [], "reibai": [], "memo": ""}
        created.append(vp)
    return created


def assign_preset_roles(game, rng) -> None:
    """AI補完戦専用の固定役職配布（仕様 §4）。通常戦の assign_roles から呼ばれる。"""
    pool = list(ROLE_PRESET)
    rng.shuffle(pool)
    for i, p in enumerate(game.players):
        game.roles[p.id] = pool[i]
        game.display_roles[p.id] = pool[i]
        game.ura_reveal_triggers[p.id] = False


# ----------------------------------------------------------------------
# 文脈構築（情報隔離の核: 純関数としてテスト可能に保つ）
# ----------------------------------------------------------------------

def build_context(game, player_id, scene: str) -> dict:
    """その AI に渡してよい文脈だけを組み立てる。

    他人の役職・他人の私的結果は絶対に含めない。人狼同士の仲間情報だけは
    ルール上公開範囲（人狼は互いを知っている）として自分の分に含める。
    """
    alive = _alive(game)
    alive_ids = {p.id for p in alive}
    dead_names = [getattr(p, "display_name", str(p.id))
                  for p in game.players if p.id not in alive_ids]
    composition = dict(Counter(game.roles.get(p.id) for p in game.players))
    private = (getattr(game, "ai_private", None) or {}).get(player_id, {})
    persona = (getattr(game, "ai_players", None) or {}).get(player_id, {})
    role = game.roles.get(player_id)

    wolf_partners = []
    if role == "人狼":
        wolf_partners = [getattr(p, "display_name", str(p.id)) for p in alive
                         if p.id != player_id and game.roles.get(p.id) == "人狼"]

    if scene == "night" and role == "人狼":
        legal = [getattr(p, "display_name", str(p.id)) for p in alive
                 if p.id != player_id and game.roles.get(p.id) != "人狼"]
    else:
        legal = [getattr(p, "display_name", str(p.id)) for p in alive if p.id != player_id]

    return {
        "scene": scene,
        "day": int(getattr(game, "day_count", 0)),
        "public": {
            "role_composition": composition,
            "alive": [getattr(p, "display_name", str(p.id)) for p in alive],
            "dead": dead_names,
            "claims": list(getattr(game, "ai_claims", []) or []),
            "public_log": list((getattr(game, "ai_public_log", []) or [])[-30:]),
        },
        "self": {
            "name": player_name(game, player_id),
            "role": role,
            "persona": persona,
            "memo": private.get("memo", ""),
            "divine_results": list(private.get("divine", [])),
            "guard_history": list(private.get("guard", [])),
            "reibai_results": list(private.get("reibai", [])),
            "wolf_partners": wolf_partners,
        },
        "legal_targets": legal,
    }


_SCENE_INSTRUCTIONS = {
    "discussion": ("昼の議論です。発言を1つ返してください。speech は120字以内、"
                   "誰を怪しんでいるか・どう動くつもりかを含めてください。"
                   "役職を名乗る（CO）場合は claim にその内容を書いてください。"),
    "vote": "投票フェーズです。追放したい相手を target_name で1人選んでください（自分以外）。",
    "night": "夜フェーズです。自分の役職の夜行動の対象を target_name で1人選んでください（自分以外）。",
}


def build_messages(game, player_id, scene: str) -> list[dict]:
    ctx = build_context(game, player_id, scene)
    persona = ctx["self"]["persona"]
    system = (
        "あなたは Discord の人狼ゲームに参加しているプレイヤーです。"
        f"あなたの名前は「{ctx['self']['name']}」、役職は「{ctx['self']['role']}」です。"
        f"性格・話し方: {persona.get('tone', '')}（{persona.get('style', '')}）。"
        "自分が知り得ない他人の役職や、他人の占い結果などの非公開情報は知らない前提で話してください。"
        "知っているのは、下に渡される公開情報と自分の私的情報だけです。"
        "答えは JSON オブジェクトだけにしてください。キーは speech（発言、議論のときだけ）, "
        "target_name（対象の名前、夜と投票のときだけ。legal_targets の中から正確に1つ）, "
        "claim（役職COの内容、任意）, memo（次回に持ち越す自分の主観メモ、80字以内）です。"
    )
    user = json.dumps({"instruction": _SCENE_INSTRUCTIONS[scene], **ctx}, ensure_ascii=False)
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


# ----------------------------------------------------------------------
# DeepAI Code 呼び出し（TRPG の gm.py と同じ作法）
# ----------------------------------------------------------------------

_semaphore: asyncio.Semaphore | None = None
_semaphore_loop = None


def _global_semaphore() -> asyncio.Semaphore:
    global _semaphore, _semaphore_loop
    loop = asyncio.get_running_loop()
    if _semaphore is None or _semaphore_loop is not loop:
        _semaphore = asyncio.Semaphore(GLOBAL_CALL_LIMIT)
        _semaphore_loop = loop
    return _semaphore


async def _pick_model() -> str | None:
    try:
        from core.general.ai import ai_deepai_code

        models = await ai_deepai_code.fetch_models()
    except Exception:
        logger.debug("人狼AI: モデル一覧の取得に失敗しました", exc_info=True)
        return None
    ids = [str(m.get("id") or "") for m in models if m.get("id")]
    for model_id in ids:
        if _PREFERRED_MODEL_HINT in model_id:
            return model_id
    return ids[0] if ids else None


async def _chat(messages: list[dict]) -> str | None:
    model = await _pick_model()
    if not model:
        return None
    try:
        from core.general.ai import ai_deepai_code

        async with _global_semaphore():
            return await ai_deepai_code.chat(model, messages, max_tokens=500)
    except Exception:
        logger.info("人狼AI: 生成の呼び出しに失敗したため定型処理に落とします", exc_info=True)
        return None


def parse_response(text: str | None, scene: str, legal_names: list) -> dict | None:
    """LLM 応答を検証して正規化する。不正なら None（=フォールバックへ）。

    target_name は legal_names と完全一致したときだけ採用し、それ以外は
    不正として扱う（夜・投票では応答全体を None にする）。
    """
    if not text:
        return None
    stripped = re.sub(r"```(?:json)?", "", text)
    start, end = stripped.find("{"), stripped.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(stripped[start:end + 1])
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    out = {"speech": None, "target_name": None, "claim": None, "memo": None}
    speech = data.get("speech")
    if isinstance(speech, str) and speech.strip():
        out["speech"] = speech.strip()[:SPEECH_MAX_CHARS]
    claim = data.get("claim")
    if isinstance(claim, str) and claim.strip():
        out["claim"] = claim.strip()[:SPEECH_MAX_CHARS]
    memo = data.get("memo")
    if isinstance(memo, str) and memo.strip():
        out["memo"] = memo.strip()[:MEMO_MAX_CHARS]
    target = data.get("target_name")
    if scene in ("night", "vote"):
        if target not in legal_names:
            return None
        out["target_name"] = target
    if scene == "discussion" and not out["speech"]:
        return None
    return out


async def call_ai(game, player_id, scene: str) -> dict | None:
    """1人の AI への個別コール。失敗は全部 None に潰す（呼び出し側で定型処理）。"""
    ctx = build_context(game, player_id, scene)
    text = await _chat(build_messages(game, player_id, scene))
    return parse_response(text, scene, ctx["legal_targets"])


# ----------------------------------------------------------------------
# フォールバック（仕様 §6.4: 純関数、公開情報ベースの固定規則）
# ----------------------------------------------------------------------

def suspicion_counts(game, exclude_id=None) -> Counter:
    """公開発言で名前が挙がった回数 = 場の疑われ度合い（単純集計）。"""
    counts: Counter = Counter()
    names = {getattr(p, "display_name", str(p.id)): p.id for p in _alive(game)}
    for entry in getattr(game, "ai_public_log", []) or []:
        text = entry.get("text", "")
        for name, pid in names.items():
            if pid != exclude_id and name and name in text:
                counts[pid] += 1
    return counts


def _claimed_seer_ids(game) -> list:
    out = []
    names = _name_map(game)
    for claim in getattr(game, "ai_claims", []) or []:
        if "占い師" in str(claim.get("claim", "")):
            pid = names.get(claim.get("name"))
            if pid is not None:
                out.append(pid)
    return out


def fallback_target(game, player_id, scene: str):
    """場面ごとの合法な対象を公開情報だけで決める。対象なしなら None。"""
    alive = _alive(game)
    role = game.roles.get(player_id)
    others = [p.id for p in alive if p.id != player_id]
    if not others:
        return None
    counts = suspicion_counts(game, exclude_id=player_id)

    def most_suspected(candidates):
        ranked = sorted(candidates, key=lambda pid: (-counts.get(pid, 0), candidates.index(pid)))
        return ranked[0] if ranked else None

    if scene == "night" and role == "人狼":
        non_wolves = [pid for pid in others if game.roles.get(pid) != "人狼"]
        if not non_wolves:
            return None
        seers = [pid for pid in _claimed_seer_ids(game) if pid in non_wolves]
        return seers[0] if seers else most_suspected(non_wolves)
    if scene == "night" and role == "占い師":
        divined = {d.get("target") for d in
                   (getattr(game, "ai_private", {}) or {}).get(player_id, {}).get("divine", [])}
        fresh = [pid for pid in others if player_name(game, pid) not in divined]
        return (fresh or others)[0]
    if scene == "night" and role == "騎士":
        seers = [pid for pid in _claimed_seer_ids(game) if pid in others]
        return seers[0] if seers else others[0]
    # vote（および想定外の夜役職）
    return most_suspected(others)


_SPEECH_TEMPLATES = [
    "{suspect}さんの動きが少し気になっています。投票の流れを見ても引っかかりました。",
    "私は{suspect}さんが怪しいと思っています。昨日の発言と票の入り方が合っていません。",
    "{suspect}さん、もう少し自分の考えを聞かせてください。今のままだと疑います。",
    "決めきれていませんが、現時点では{suspect}さんが一番怪しく見えます。",
]


def fallback_speech(game, player_id, rng: random.Random | None = None) -> str:
    """疑い先を必ず含む定型発言（相槌だけの発言はしない）。"""
    rng = rng or random.Random()
    target = fallback_target(game, player_id, "vote")
    suspect = player_name(game, target) if target is not None else "誰か"
    return rng.choice(_SPEECH_TEMPLATES).format(suspect=suspect)[:SPEECH_MAX_CHARS]


def _record_fallback(game, player_id, scene: str) -> None:
    if not hasattr(game, "ai_fallbacks") or game.ai_fallbacks is None:
        game.ai_fallbacks = []
    game.ai_fallbacks.append(
        f"第{int(getattr(game, 'day_count', 0))}日 {scene} {player_name(game, player_id)}")
    logger.info("人狼AI: 定型処理で進めました (player=%s scene=%s)", player_id, scene)


def _save_memo(game, player_id, memo) -> None:
    if memo:
        private = (getattr(game, "ai_private", None) or {}).get(player_id)
        if private is not None:
            private["memo"] = memo


# ----------------------------------------------------------------------
# 夜行動
# ----------------------------------------------------------------------

def _set_seer_action(game, seer_id, target_id) -> None:
    game.night_actions[seer_id] = target_id
    role = game.roles.get(target_id)
    res = "白" if role == "デカ狼" else uranai_color(role)
    jinrou_review.note_divine(game, seer_id, target_id, res)
    private = (getattr(game, "ai_private", None) or {}).get(seer_id)
    if private is not None:
        private.setdefault("divine", []).append(
            {"day": int(getattr(game, "day_count", 0)),
             "target": player_name(game, target_id), "result": res})


def _set_knight_action(game, knight_id, target_id) -> None:
    game.night_actions[knight_id] = target_id
    private = (getattr(game, "ai_private", None) or {}).get(knight_id)
    if private is not None:
        private.setdefault("guard", []).append(
            {"day": int(getattr(game, "day_count", 0)), "target": player_name(game, target_id)})


def apply_night_fallbacks(game) -> None:
    """夜行動が未確定の AI席を定型処理で埋める（同期・即時）。"""
    names = _name_map(game)
    wolf_proposals = []
    for p in list(_alive(game)):
        if not is_ai(game, p.id) or p.id in game.night_actions:
            continue
        role = game.roles.get(p.id)
        if role == "人狼":
            t = fallback_target(game, p.id, "night")
            if t is not None:
                wolf_proposals.append(t)
        elif role == "占い師":
            t = fallback_target(game, p.id, "night")
            if t is not None:
                _set_seer_action(game, p.id, t)
                _record_fallback(game, p.id, "night")
        elif role == "騎士":
            t = fallback_target(game, p.id, "night")
            if t is not None:
                _set_knight_action(game, p.id, t)
                _record_fallback(game, p.id, "night")
    if wolf_proposals:
        first_wolf = next(p.id for p in _alive(game)
                          if is_ai(game, p.id) and game.roles.get(p.id) == "人狼"
                          and p.id not in game.night_actions)
        game.night_actions[first_wolf] = Counter(wolf_proposals).most_common(1)[0][0]
        _record_fallback(game, first_wolf, "night")
    _ = names  # 名前解決は fallback_target 内で完結している


async def ai_night_actions(game) -> None:
    """AI席の夜行動を並列に決める。人狼は候補の多数決で襲撃先を1つに絞る。"""
    actors = [p for p in _alive(game)
              if is_ai(game, p.id) and game.roles.get(p.id) in NIGHT_ROLES]
    if not actors:
        return
    results = await asyncio.gather(*(call_ai(game, p.id, "night") for p in actors),
                                   return_exceptions=True)
    names = _name_map(game)
    wolf_votes: list = []
    wolf_actor_ids: list = []
    for p, res in zip(actors, results):
        if isinstance(res, Exception):
            res = None
        role = game.roles.get(p.id)
        if res is not None:
            _save_memo(game, p.id, res.get("memo"))
        target_id = names.get(res["target_name"]) if res and res.get("target_name") else None
        if role == "人狼":
            wolf_actor_ids.append(p.id)
            if target_id is None:
                _record_fallback(game, p.id, "night")
                target_id = fallback_target(game, p.id, "night")
            if target_id is not None:
                wolf_votes.append(target_id)
        elif role == "占い師":
            if target_id is None:
                _record_fallback(game, p.id, "night")
                target_id = fallback_target(game, p.id, "night")
            if target_id is not None:
                _set_seer_action(game, p.id, target_id)
        elif role == "騎士":
            if target_id is None:
                _record_fallback(game, p.id, "night")
                target_id = fallback_target(game, p.id, "night")
            if target_id is not None:
                _set_knight_action(game, p.id, target_id)
    if wolf_votes and wolf_actor_ids:
        consensus = Counter(wolf_votes).most_common(1)[0][0]
        game.night_actions[wolf_actor_ids[0]] = consensus


# ----------------------------------------------------------------------
# 昼議論
# ----------------------------------------------------------------------

async def ai_discussion_round(game, round_no: int) -> None:
    """AI席の発言を並列生成し、数秒ずらして順に投稿する（最大2ラウンド/日）。"""
    actors = [p for p in _alive(game) if is_ai(game, p.id)]
    if not actors:
        return
    results = await asyncio.gather(*(call_ai(game, p.id, "discussion") for p in actors),
                                   return_exceptions=True)
    channel = getattr(game, "game_channel", None)
    for p, res in zip(actors, results):
        if isinstance(res, Exception):
            res = None
        if not getattr(game, "is_running", False):
            return
        if res is not None:
            _save_memo(game, p.id, res.get("memo"))
            speech = res.get("speech") or fallback_speech(game, p.id)
            claim = res.get("claim")
            if claim and claim not in speech:
                speech = f"{speech} {claim}"[:SPEECH_MAX_CHARS + 40]
            if claim:
                if not hasattr(game, "ai_claims") or game.ai_claims is None:
                    game.ai_claims = []
                game.ai_claims.append({"name": p.display_name, "claim": claim})
        else:
            _record_fallback(game, p.id, "discussion")
            speech = fallback_speech(game, p.id)
        if not hasattr(game, "ai_public_log") or game.ai_public_log is None:
            game.ai_public_log = []
        game.ai_public_log.append({"name": p.display_name, "text": speech})
        if channel is not None and getattr(game, "in_discussion", False):
            try:
                await channel.send(f"{p.mention}：{speech}")
            except Exception:
                logger.debug("人狼AI: 発言の投稿に失敗しました", exc_info=True)
            await asyncio.sleep(2.5)


# ----------------------------------------------------------------------
# 投票
# ----------------------------------------------------------------------

def apply_vote_fallbacks(game) -> None:
    """投票が未確定の AI席を定型処理で埋める（同期・即時）。"""
    for p in list(_alive(game)):
        if not is_ai(game, p.id) or p.id in game.voted_count:
            continue
        t = fallback_target(game, p.id, "vote")
        if t is not None:
            game.voted_count[p.id] = str(t)
            _record_fallback(game, p.id, "vote")


async def ai_votes(game) -> None:
    """AI席の投票先を並列に決める（議論とは独立コール）。"""
    actors = [p for p in _alive(game) if is_ai(game, p.id)]
    if not actors:
        return
    results = await asyncio.gather(*(call_ai(game, p.id, "vote") for p in actors),
                                   return_exceptions=True)
    names = _name_map(game)
    for p, res in zip(actors, results):
        if isinstance(res, Exception):
            res = None
        if res is not None:
            _save_memo(game, p.id, res.get("memo"))
        target_id = names.get(res["target_name"]) if res and res.get("target_name") else None
        if target_id is None:
            _record_fallback(game, p.id, "vote")
            target_id = fallback_target(game, p.id, "vote")
        if target_id is not None:
            game.voted_count[p.id] = str(target_id)
