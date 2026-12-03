import type { Metadata } from "next";

// ============================================================
// ポートフォリオ枠: deshihito の割り当てファイル（1人1ファイル）
// ------------------------------------------------------------
// このファイルが deshihito.agobot.app の実体。編集権は本人にあり、
// 中身（文章・実績・リンク等）は本人が書く。
// 専用ヘッダー/フッターはこのファイルの中で完結させる（サイト共通の
// ヘッダー/フッターは lib/site-chrome.ts の /folio 判定で出ない）。
// 2026-12-03: 本人が真面目に書き始めるにあたり、装飾（星空・月・
// ガラス質カード等）を全て外し、極限までシンプルな素のUIに変更。
// （経歴・マリンバの記載は 2026-11-14 に本人が書いた文の転記。）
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

// globals.css の要素セレクタ（header/footer は白背景、main は中央寄せ
// カラム+余白）がこのページにも効いてしまうため、:has() でこのページ
// 表示時だけ打ち消す。
const CSS = `
body:has(.folio-dh){background:#fff}
main:has(.folio-dh){max-width:none;min-height:0;margin:0;padding:0}
.folio-dh{max-width:680px;margin:0 auto;padding:0 20px 48px;background:#fff;color:#111;font-family:"Hiragino Kaku Gothic ProN","Hiragino Sans","Noto Sans JP",system-ui,sans-serif;line-height:1.8}
.folio-dh *{box-sizing:border-box}
.folio-dh-header{padding:20px 0;background:transparent;position:relative;top:auto;font-size:14px}
.folio-dh h1{font-size:32px;margin:48px 0 4px;font-weight:600;line-height:1.4}
.folio-dh-alias{color:#666;margin:0 0 24px;font-size:14px}
.folio-dh-slot{color:#999;font-size:14px;margin:0}
.folio-dh section{margin-top:40px}
.folio-dh h2{font-size:18px;margin:0 0 12px;font-weight:600}
.folio-dh h3{font-size:15px;margin:20px 0 4px;font-weight:600}
.folio-dh h3:first-child{margin-top:0}
.folio-dh p{margin:4px 0;font-size:15px}
.folio-dh p.sub{color:#666;font-size:13px}
.folio-dh-career{margin:0;padding-left:20px;font-size:15px}
.folio-dh-footer{margin-top:64px;padding:0;background:transparent;position:relative;color:#999;font-size:12px}
`;

function Slot({ label }: { label: string }) {
  return <p className="folio-dh-slot">{`（${label}：本人が記入）`}</p>;
}

export default function DeshihitoFolioPage() {
  return (
    <div className="folio-dh">
      <style>{CSS}</style>
      <header className="folio-dh-header">deshihito</header>

      <h1>deshihito / lunamOOn</h1>
      <p className="folio-dh-alias">通称：でし</p>
      <Slot label="キャッチコピー" />

      <section>
        <h2>About</h2>
        <Slot label="自己紹介" />
      </section>

      <section>
        <h2>Works</h2>
        <Slot label="作品・実績" />
      </section>

      <section>
        <h2>経歴</h2>
        <ul className="folio-dh-career">
          {[
            "10代",
            "ハードウェア歴 6年",
            "投資歴 3年",
            "マーケティングの研究を行う",
            "数千人規模のDiscordサーバーの鯖主経験 4回",
            "30000人のユーザーカウントを誇るAGOBOTを運営。",
            "TakasumiBOT サポーター/デベロッパー",
          ].map((text, i) => (
            <li key={i}>{text}</li>
          ))}
        </ul>
      </section>

      <section>
        <h2>マリンバ</h2>
        <h3>国際音楽コンクール受賞歴</h3>
        <p>1位：1回</p>
        <p>2位：2回</p>
        <p className="sub">以下入賞省略</p>
        <h3>全国</h3>
        <p>2位：2回</p>
        <p className="sub">以下入賞省略</p>
      </section>

      <section>
        <h2>Skills</h2>
        <Slot label="スキル" />
      </section>

      <section>
        <h2>Links</h2>
        <Slot label="リンク" />
      </section>

      <footer className="folio-dh-footer">© deshihito</footer>
    </div>
  );
}
