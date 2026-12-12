import type { Metadata } from "next";
import PortfolioClient from "./PortfolioClient";

// フォント：全体は Shippori Mincho B1、「Your moon」は Cormorant Garamond
// イタリック、Works セクションのみ Zen Kaku Gothic New。
// ビルド時取得（next/font）に依存しないよう Google Fonts を実行時読み込み。
const FONT_CSS =
  "https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@1,300;1,400&family=Shippori+Mincho+B1:wght@400;500&family=Zen+Kaku+Gothic+New:wght@300;400;500&display=swap";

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

// 埋め込み（OGP）はAGO共通仕様から外す：平文は「プロフィール」のみ、
// 画像は本人のアイコン。ルートlayoutの共通description/og:imageを継承しない。
export const metadata: Metadata = {
  title: { absolute: "deshihito / lunamOOn" },
  description: "プロフィール",
  keywords: [],
  alternates: { canonical: "/folio/deshihito" },
  icons: { icon: "/folio/deshihito/icon.jpg" },
  openGraph: {
    type: "website",
    url: "/folio/deshihito",
    siteName: "deshihito",
    title: "deshihito / lunamOOn",
    description: "プロフィール",
    images: [
      { url: "/folio/deshihito/icon.jpg", width: 1024, height: 1024, alt: "deshihito" },
    ],
  },
  twitter: {
    card: "summary",
    title: "deshihito / lunamOOn",
    description: "プロフィール",
    images: ["/folio/deshihito/icon.jpg"],
  },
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
      <link rel="preconnect" href="https://fonts.googleapis.com" />
      <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
      <link rel="stylesheet" href={FONT_CSS} />
      <style>{GLOBAL_CSS}</style>
      <PortfolioClient />
    </>
  );
}
