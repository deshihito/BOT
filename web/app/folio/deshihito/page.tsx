import type { Metadata } from "next";
import PortfolioClient from "./PortfolioClient";

// ============================================================
// ポートフォリオ枠: deshihito の割り当てファイル（1人1ファイル）
// ------------------------------------------------------------
// このファイルが deshihito.agobot.app の実体。編集権は本人にあり、
// 中身（文章・実績・リンク等）は本人が書く。
// 専用ヘッダー/フッターはこのファイルの中で完結させる（サイト共通の
// ヘッダー/フッターは lib/site-chrome.ts の /folio 判定で出ない）。
// 2026-12-11: 本人承認済みデザイン（4画面）を本番投入後、Luna素材を
// 削除して純粋な縦スクロールへ変更。本文は本人の確定原稿のみ。
// ============================================================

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
};

// globals.css の要素セレクタ（main の中央寄せカラム等）がこのページにも
// 効いてしまうため、:has() でこのページ表示時だけ打ち消す。
const GLOBAL_CSS = `
body:has(.folio-dh){background:#eef4f6}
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
