import type { Metadata } from "next";
import Breadcrumbs from "../Breadcrumbs";
import CopyUrlButton from "./CopyUrlButton";

const EXTENSION_PATH = "/tact-aim/tact-ai/extension.js";
const EXTENSION_URL = `https://agobot.app${EXTENSION_PATH}`;
const TURBOWARP_EDITOR_URL = `https://turbowarp.org/editor?extension=${encodeURIComponent(EXTENSION_URL)}`;

export const metadata: Metadata = {
  title: "TACT-AI TurboWarp 拡張機能",
  description:
    "TACT-AIM 専用 AI（RAG Q&A・.sb3 解析/編集・AI コンテンツ生成・ライブ戦況取得）を TurboWarp エディタから使えるカスタム拡張機能の導入ガイドです。",
  alternates: { canonical: "/tact-ai" },
};

export default function TactAiExtensionPage() {
  return (
    <article className="legal-page">
      <Breadcrumbs items={[{ label: "TACT-AI TurboWarp 拡張機能" }]} />
      <h1>TACT-AI TurboWarp 拡張機能</h1>

      <p>
        TACT-AIM 専用 AI（TACT-AI）の検索・質問応答、プロジェクト（<code>.sb3</code>）の解析・編集、
        武器・キャラ・弾・アイテムの AI 生成、およびリアルタイム戦況取得を TurboWarp のブロックから
        直接呼び出せるカスタム拡張機能です。
      </p>

      <h2>導入方法</h2>
      <p>
        通常（サンドボックス）で使う場合は、以下の URL を TurboWarp の「拡張機能を追加 → カスタム拡張機能 → URL」から読み込むか、
        下の「TurboWarp エディタで開く（サンドボックス）」ボタンから起動してください。
        プロジェクト（<code>.sb3</code>）の解析・編集やコスチューム直接追加を使う場合は、TurboWarp の仕様上 URL 読み込みでは非サンドボックスにできないため、
        下のボタンから <code>tact-ai-extension.js</code> をダウンロードし、カスタム拡張機能ダイアログの
        <strong>「ファイル」または「テキスト」</strong>タブで<strong>「サンドボックスなしで実行」</strong>にチェックを入れて読み込んでください。
      </p>
      <pre style={{ overflowX: "auto", padding: "10px 12px", borderRadius: 6 }}>
        <code>{EXTENSION_URL}</code>
      </pre>
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", margin: "12px 0 20px" }}>
        <CopyUrlButton url={EXTENSION_URL} />
        <a
          href={EXTENSION_PATH}
          download="tact-ai-extension.js"
          style={{
            padding: "8px 14px",
            borderRadius: 6,
            border: "1px solid currentColor",
            textDecoration: "none",
            fontWeight: 600,
          }}
        >
          拡張機能 JS をダウンロード
        </a>
        <a
          href={TURBOWARP_EDITOR_URL}
          target="_blank"
          rel="noreferrer"
          style={{
            padding: "8px 14px",
            borderRadius: 6,
            background: "#E5484D",
            color: "#fff",
            textDecoration: "none",
            fontWeight: 600,
          }}
        >
          TurboWarp エディタで開く（サンドボックス）
        </a>
      </div>

      <h2>サンドボックス / 非サンドボックスの違い</h2>
      <ul>
        <li>
          <strong>通常読み込み（サンドボックス）</strong>: TACT-AI への質問（RAG）、AI コンテンツ生成（テキスト・SVG 文字列取得）、ライブ戦況取得が利用できます。上の「TurboWarp エディタで開く」ボタンからすぐ試せます。
        </li>
        <li>
          <strong>サンドボックスなしで実行</strong>: ダウンロードした <code>tact-ai-extension.js</code> をカスタム拡張機能ダイアログの「ファイル」または「テキスト」タブから<strong>「サンドボックスなしで実行」</strong>を有効にして読み込むと、開いているプロジェクトの <code>.sb3</code> 直接解析・AI 編集・再適用／ダウンロード、および生成した SVG のコスチューム直接追加が利用できます。
        </li>
      </ul>

      <h2>主なブロック一覧</h2>
      <ul>
        <li><strong>TACT-AI 会話・RAG</strong>: <code>TACT-AIに質問 […]</code> / <code>会話履歴をリセット</code> / <code>TACT-AI処理状況</code></li>
        <li><strong>プロジェクト (.sb3) 解析・編集</strong>: <code>現在のプロジェクトをTACT-AIで解析/編集 […]</code> / <code>編集済み.sb3をダウンロード</code> / <code>編集済み.sb3を現在のプロジェクトへ適用</code></li>
        <li><strong>AI コンテンツ生成</strong>: <code>[種類] を生成 説明:[…] 推論:[…]</code> / <code>最後に生成したSVGをコスチュームに追加</code></li>
        <li><strong>TACT-AIM ライブ戦況</strong>: <code>ライブ戦況を更新</code> / <code>オンライン人数</code> / <code>現在のマップ番号</code> / <code>フェス開催中か</code> / <code>オンラインプレイヤーJSON</code></li>
      </ul>
    </article>
  );
}
