// HoYoWiki ランダムリンク（/hoyo）の純粋ロジックと配線を確かめる。
// - lib/hoyo-random.ts: 公式 API から取得したキャラ図鑑データと抽選
// - app/hoyo/route.ts: 全作品プールから 302（no-store）
// - app/hoyo/[game]/route.ts: 作品別プールから 302、未知の作品は 404
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import ts from "typescript";

const webRoot = path.join(import.meta.dirname, "..");
const src = fs.readFileSync(path.join(webRoot, "lib", "hoyo-random.ts"), "utf8");
const js = ts.transpileModule(src, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const m = await import("data:text/javascript;base64," + Buffer.from(js).toString("base64"));

test("プールは 3 作品とも空でなく、ID が作品内で一意", () => {
  for (const game of m.HOYO_GAMES) {
    const list = m.HOYO_CHARACTERS[game];
    assert.ok(list.length > 50, `${game} should have >50 characters`);
    assert.equal(new Set(list.map((c) => c.id)).size, list.length);
    for (const c of list) {
      assert.match(c.id, /^\d+$/);
      assert.ok(c.name.length > 0);
    }
  }
});

test("hoyoWikiUrl は pc 版エントリの日本語 URL を作る", () => {
  assert.equal(m.hoyoWikiUrl("genshin", "3719"), "https://wiki.hoyolab.com/pc/genshin/entry/3719?lang=ja-jp");
  assert.equal(m.hoyoWikiUrl("zzz", "1229"), "https://wiki.hoyolab.com/pc/zzz/entry/1229?lang=ja-jp");
});

test("pickRandomCharacter は rng の端で先頭と末尾を返す", () => {
  const first = m.pickRandomCharacter("genshin", () => 0);
  assert.equal(first.game, "genshin");
  assert.equal(first.id, m.HOYO_CHARACTERS.genshin[0].id);
  assert.equal(first.url, m.hoyoWikiUrl("genshin", first.id));

  const last = m.pickRandomCharacter("genshin", () => 0.999999);
  assert.equal(last.id, m.HOYO_CHARACTERS.genshin[m.HOYO_CHARACTERS.genshin.length - 1].id);

  // rng が 1 を返しても範囲外にならない
  const clamped = m.pickRandomCharacter("hsr", () => 1);
  assert.equal(clamped.id, m.HOYO_CHARACTERS.hsr[m.HOYO_CHARACTERS.hsr.length - 1].id);
});

test("作品省略時は全作品の合算プールから選ぶ", () => {
  const total = m.HOYO_GAMES.reduce((n, g) => n + m.HOYO_CHARACTERS[g].length, 0);
  const pick = m.pickRandomCharacter(undefined, () => 0.999999);
  assert.ok(m.HOYO_GAMES.includes(pick.game));
  assert.equal(pick.url, m.hoyoWikiUrl(pick.game, pick.id));
  assert.ok(total >= 250);
});

test("isHoyoGame は既知の作品だけを通す", () => {
  assert.ok(m.isHoyoGame("genshin"));
  assert.ok(m.isHoyoGame("hsr"));
  assert.ok(m.isHoyoGame("zzz"));
  assert.ok(!m.isHoyoGame("honkai3rd"));
  assert.ok(!m.isHoyoGame(""));
});

test("route は force-dynamic + 302 + no-store で配線されている", () => {
  const mixed = fs.readFileSync(path.join(webRoot, "app", "hoyo", "route.ts"), "utf8");
  assert.match(mixed, /force-dynamic/);
  assert.match(mixed, /NextResponse\.redirect\(pick\.url, 302\)/);
  assert.match(mixed, /Cache-Control", "no-store"/);

  const perGame = fs.readFileSync(path.join(webRoot, "app", "hoyo", "[game]", "route.ts"), "utf8");
  assert.match(perGame, /force-dynamic/);
  assert.match(perGame, /isHoyoGame/);
  assert.match(perGame, /status: 404/);
  assert.match(perGame, /Cache-Control", "no-store"/);
});
