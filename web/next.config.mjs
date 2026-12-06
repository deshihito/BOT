/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  experimental: {
    // ビルドワーカーの並列数を Pi の 4 コア中 2 本までに制限する。
    // 無制限だと静的生成ワーカーだけで CPU 150% 超・メモリ約 1GB を使い、
    // 同居する Bot 本体（約 950MB）と合わせてスワップスラッシングを起こし
    // Bot の応答が止まる（2026-11-26 に実測）。deploy/deploy-web.sh 側の
    // CPU 親和性・優先度制限と対で効かせる。
    cpus: 2,
  },
  // Bot のリポジトリと同居するので、web/ の外のファイルは追跡しない
  outputFileTracingRoot: import.meta.dirname,
  // 旧パス・通称パスからの流入を現行ページへ寄せる（Search Console の
  // 404 検出対策。2026-11-19 に /worldbox 等が 404 で検出された）。
  // 恒久移転は permanent、新規の正は sitemap 側にある。
  async redirects() {
    return [
      { source: "/worldbox", destination: "/games/worldbox", permanent: true },
      { source: "/games/world-box", destination: "/games/worldbox", permanent: true },
      { source: "/home", destination: "/", permanent: true },
      { source: "/support", destination: "/faq", permanent: true },
      // サポートサーバーへの外部リンクは一時リダイレクト（招待先が変わりうる）
      { source: "/discord", destination: "https://discord.gg/dCAQzJUaa9", permanent: false },
    ];
  },
  // TACT-AIM 観戦アクティビティ・TACT-AI TurboWarp 拡張機能 API（独立 Bot の
  // 内蔵サーバー :8765）を /tact-aim の独立パスで公開する中継。
  // ページ・素材・config・スナップショット・拡張機能 JS・非同期ジョブ API は
  // すべて HTTP なので rewrites のプロキシで足りる。
  // lib/subdomain.ts の 500 障害は自サーバー宛て https rewrite の話で、
  // 別サービスの http://localhost:8765 宛ては TLS を経由しないため対象外。
  async rewrites() {
    return [
      { source: "/tact-aim", destination: "http://localhost:8765/tact-aim/" },
      { source: "/tact-aim/:path*", destination: "http://localhost:8765/tact-aim/:path*" },
      // AGO CODE HARNESS（code-harness/ の Python サービス :8770）を
      // /code の独立パスで公開する中継。TACT-AIM と同じ方式で、相手側は
      // AGO_WEB_BASE_PATH=/code で自パスを認識している。
      { source: "/code", destination: "http://localhost:8770/code/" },
      { source: "/code/:path*", destination: "http://localhost:8770/code/:path*" },
    ];
  },
  // /games 配下だけは Discord アクティビティ（iframe 埋め込み）から開けるよう、
  // frame-ancestors で Discord ドメインを許可する。サイト全体のヘッダーは変えない。
  // /tact-aim も観戦アクティビティの埋め込み先なので同じ許可を与える。
  async headers() {
    const frameAncestors = {
      key: "Content-Security-Policy",
      value:
        "frame-ancestors 'self' https://discord.com https://*.discord.com https://*.discordsays.com",
    };
    const tactAiCors = [
      { key: "Access-Control-Allow-Origin", value: "*" },
      { key: "Access-Control-Allow-Methods", value: "GET, POST, OPTIONS" },
      { key: "Access-Control-Allow-Headers", value: "Content-Type, X-TACT-AI-Key" },
    ];
    return [
      { source: "/games", headers: [frameAncestors] },
      { source: "/games/:path*", headers: [frameAncestors] },
      { source: "/tact-aim", headers: [frameAncestors] },
      { source: "/tact-aim/:path*", headers: [frameAncestors] },
      { source: "/tact-aim/tact-ai/:path*", headers: tactAiCors },
    ];
  },
};
export default nextConfig;
