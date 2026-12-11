import type { Metadata } from "next";
import PortfolioClient from "./PortfolioClient";

// ============================================================
// ポートフォリオ枠: deshihito の割り当てファイル（1人1ファイル）
// ------------------------------------------------------------
// このファイルが deshihito.agobot.app の実体。編集権は本人にあり、
// 中身（文章・実績・リンク等）は本人が書く。
// 専用ヘッダー/フッターはこのファイルの中で完結させる（サイト共通の
// ヘッダー/フッターは lib/site-chrome.ts の /folio 判定で出ない）。
// 2026-12-11: 本人承認済みデザイン（4画面・縦スワイプ・LUNA wash遷移）を
// 本番投入。本文は本人の確定原稿のみ（旧経歴・マリンバ・通称は削除）。
// ============================================================

const MOON_ICON =
  "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Ccircle cx='32' cy='32' r='30' fill='%23111111'/%3E%3Cpath d='M42 10a24 24 0 1 0 12 32A26 26 0 0 1 42 10z' fill='%23ffffff'/%3E%3C/svg%3E";

export const metadata: Metadata = {
  title: { absolute: "deshihito / lunamOOn" },
  alternates: { canonical: "/folio/deshihito" },
  openGraph: {
    type: "website",
    url: "/folio/deshihito",
    siteName: "deshihito",
    title: "deshihito / lunamOOn",
    images: [],
  },
  twitter: { card: "summary", title: "deshihito / lunamOOn", images: [] },
  icons: { icon: MOON_ICON },
};

// globals.css の要素セレクタ（main の中央寄せカラム等）がこのページにも
// 効いてしまうため、:has() でこのページ表示時だけ打ち消す。
const GLOBAL_CSS = `
body:has(.folio-dh){background:#eef4f6;overscroll-behavior:none}
main:has(.folio-dh){max-width:none;min-height:0;margin:0;padding:0}
`;

export default function DeshihitoFolioPage() {
  return (
    <>
      <style>{GLOBAL_CSS}</style>
      <PortfolioClient />
    </>
  );
}
