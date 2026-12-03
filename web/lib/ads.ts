// 広告申請システムのサーバー側処理（bot_kv の partner_ads 読み書き、オーナー判定）
// 仕様: ~/workspace/goals/ago-bot-2/files/ad-application-system-spec-2026-11-10.md
import { NextResponse } from "next/server";
import { getRequestSession } from "./auth";
import { kvGet, kvList, kvSet } from "./bot-api";
import { getDashboardContext, type DashboardContext } from "./dashboard";
import {
  isOwnerUser,
  normalizeApplication,
  unavailableScreening,
  type AdApplication,
  type AdScreening,
  type ScreeningInput,
} from "./ads-core";

export const PARTNER_ADS_NAMESPACE = "partner_ads";

/** bot_kv の partner_ads を全件読む。形式が壊れているレコードは落とす。 */
export async function loadAllApplications(): Promise<AdApplication[]> {
  const rows = await kvList(PARTNER_ADS_NAMESPACE);
  const apps: AdApplication[] = [];
  for (const [key, value] of rows) {
    const app = normalizeApplication(key, value);
    if (app) apps.push(app);
  }
  apps.sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  return apps;
}

export async function loadApplication(id: string): Promise<AdApplication | null> {
  const raw = await kvGet(PARTNER_ADS_NAMESPACE, id);
  return raw === null ? null : normalizeApplication(id, raw);
}

export async function saveApplication(app: AdApplication): Promise<void> {
  await kvSet(PARTNER_ADS_NAMESPACE, app.id, app);
}

/** スクリーニングは decision API の提供終了に伴い廃止済み。常に「未実施」を返し、申請はオーナー審査に回る。 */
export async function runScreening(_input: ScreeningInput): Promise<AdScreening> {
  return unavailableScreening(new Date().toISOString());
}

/** オーナーの Discord ID（環境変数 OWNER_DISCORD_ID）。未設定なら審査は誰にも開かない。 */
export function ownerDiscordId(): string | null {
  const value = process.env.OWNER_DISCORD_ID?.trim();
  return value && /^\d+$/.test(value) ? value : null;
}

export function isOwner(userId: string): boolean {
  return isOwnerUser(userId, ownerDiscordId());
}

type Authorized = { context: DashboardContext };
type Denied = { error: NextResponse };

/** ダッシュボード用ログイン（sid 付き）＋権限再検証を通した文脈を返す。 */
export async function authorizeAdsRequest(request: Request): Promise<Authorized | Denied> {
  const session = getRequestSession(request);
  if (!session) return { error: NextResponse.json({ error: "ログインが必要です" }, { status: 401 }) };
  if (!session.sid) return { error: NextResponse.json({ error: "再ログインが必要です" }, { status: 401 }) };
  const context = await getDashboardContext(session);
  if (!context) {
    return { error: NextResponse.json({ error: "セッションを確認できませんでした。再ログインしてください" }, { status: 401 }) };
  }
  return { context };
}

/** オーナー専用。OWNER_DISCORD_ID 未設定の環境では存在しないものとして 404 を返す。 */
export async function authorizeOwnerRequest(request: Request): Promise<Authorized | Denied> {
  if (!ownerDiscordId()) {
    return { error: NextResponse.json({ error: "見つかりません" }, { status: 404 }) };
  }
  const authorized = await authorizeAdsRequest(request);
  if ("error" in authorized) return authorized;
  if (!isOwner(authorized.context.user.id)) {
    return { error: NextResponse.json({ error: "権限がありません" }, { status: 403 }) };
  }
  return authorized;
}
