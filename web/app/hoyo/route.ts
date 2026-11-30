import { NextResponse } from "next/server";
import { pickRandomCharacter } from "@/lib/hoyo-random";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * ホヨバース全キャラ（原神＋スタレ＋ゼンゼロ、全 295 件）からランダムで
 * 1 キャラの HoYoWiki（公式 Wiki）ページへ 302 で送る。
 * X にこの URL を 1 本貼ると、押すたびに違うキャラに飛ぶ。
 * キャッシュされると全員同じキャラになるため no-store を明示する。
 */
export async function GET() {
  const pick = pickRandomCharacter();
  const res = NextResponse.redirect(pick.url, 302);
  res.headers.set("Cache-Control", "no-store");
  res.headers.set("X-Hoyo-Game", pick.game);
  res.headers.set("X-Hoyo-Entry-Id", pick.id);
  return res;
}
