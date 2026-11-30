import { NextResponse } from "next/server";
import { isHoyoGame, pickRandomCharacter } from "@/lib/hoyo-random";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * 作品を絞った版: /hoyo/genshin | /hoyo/hsr | /hoyo/zzz
 * その作品のキャラ図鑑からランダムで 1 キャラの HoYoWiki ページへ 302。
 */
export async function GET(_request: Request, { params }: { params: Promise<{ game: string }> }) {
  const game = (await params).game;
  if (!isHoyoGame(game)) {
    return NextResponse.json({ error: "unknown game" }, { status: 404 });
  }
  const pick = pickRandomCharacter(game);
  const res = NextResponse.redirect(pick.url, 302);
  res.headers.set("Cache-Control", "no-store");
  res.headers.set("X-Hoyo-Game", pick.game);
  res.headers.set("X-Hoyo-Entry-Id", pick.id);
  return res;
}
