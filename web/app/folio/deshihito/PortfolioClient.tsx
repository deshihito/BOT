"use client";

import { useEffect, useRef, useState } from "react";
import styles from "./portfolio.module.css";

// 4画面（Home / Works / Develop Products / Links）を縦に積んだ
// 純粋なスクロール。遷移の奪取（スワイプ/ホイール/キー横取り）はしない。

function Odometer({ value, runId, reduced }: { value: string; runId: number; reduced: boolean }) {
  const [started, setStarted] = useState(false);
  useEffect(() => {
    if (runId === 0 || reduced) return;
    setStarted(false);
    const id = requestAnimationFrame(() =>
      requestAnimationFrame(() => setStarted(true)),
    );
    return () => cancelAnimationFrame(id);
  }, [runId, reduced]);

  let digitPos = -1;
  return (
    <span className={styles.odometer} role="img" aria-label={value}>
      {value.split("").map((ch, i) => {
        if (!/[0-9]/.test(ch)) {
          return (
            <span key={i} className={styles.odometerStatic} aria-hidden="true">
              {ch}
            </span>
          );
        }
        digitPos += 1;
        const target = Number(ch);
        const spins = 2 + digitPos;
        const seq = Array.from({ length: spins * 10 + target + 1 }, (_, k) => k % 10);
        const duration = 1500 + digitPos * 550;
        return (
          <span key={i} className={styles.reelWindow} aria-hidden="true">
            <span
              className={`${styles.reel} ${started && !reduced ? styles.reelSpinning : ""}`}
              style={{
                transform:
                  started && !reduced
                    ? `translateY(-${seq.length - 1}em)`
                    : reduced || runId === 0
                      ? `translateY(-${seq.length - 1}em)`
                      : "translateY(0)",
                transition:
                  started && !reduced
                    ? `transform ${duration}ms cubic-bezier(0.12, 0.72, 0.08, 1)`
                    : "none",
                animationDuration:
                  started && !reduced ? `${duration}ms` : undefined,
              }}
            >
              {seq.map((d, k) => (
                <span key={k} className={styles.reelDigit}>
                  {d}
                </span>
              ))}
            </span>
          </span>
        );
      })}
    </span>
  );
}

// リンク付きを上側に置く（公開リポジトリがあるものだけリンクする）
const PRODUCTS: { name: string; href?: string }[] = [
  { name: "AGOBOT", href: "https://github.com/deshihito/AGOBOT" },
  { name: "Fatrag", href: "https://github.com/deshihito/fatrag" },
  { name: "Babelea", href: "https://github.com/Babelea/Babelea" },
  { name: "Neveremem", href: "https://github.com/deshihito/neveremem" },
  { name: "Lunasense", href: "https://github.com/deshihito/Lunasense" },
  { name: "Mugen", href: "https://github.com/deshihito/Mugen" },
  { name: "Lunati V1" },
  { name: "TYPETA" },
  { name: "any AI skills" },
];

export default function PortfolioClient() {
  const [worksRun, setWorksRun] = useState(0);
  const [reduced, setReduced] = useState(false);
  const worksRef = useRef<HTMLElement>(null);
  const worksVisibleRef = useRef(false);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(mq.matches);
    const onChange = (e: MediaQueryListEvent) => setReduced(e.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  // Works がスクロールで見えた時に数字リールを回す
  useEffect(() => {
    const el = worksRef.current;
    if (!el) return;
    const io = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting && !worksVisibleRef.current) {
            worksVisibleRef.current = true;
            setWorksRun((n) => n + 1);
          } else if (!entry.isIntersecting) {
            worksVisibleRef.current = false;
          }
        }
      },
      { threshold: 0.35 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <div className={`folio-dh ${styles.stage}`}>
      {/* Home */}
      <section className={styles.panel}>
        <div className={styles.homeInner}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img className={styles.avatar} src="/folio/deshihito/icon.jpg" alt="deshihito" />
          <h1 className={styles.name}>deshihito / lunamOOn</h1>
          <p className={styles.catch}>Your moon</p>
          <p className={styles.aboutLabel}>About</p>
          <p className={styles.tags}>
            <span>AI</span>
            <span>/</span>
            <span>LLM</span>
            <span>/</span>
            <span>Quants</span>
            <span>/</span>
          </p>
          <p className={styles.desc}>
            エージェントAI向けのスキルや、OSS開発、AIなどを作成しています。
            <br />
            discord向けのBOTプロダクトも提供しています
          </p>
        </div>
      </section>

      {/* Works */}
      <section className={`${styles.panel} ${styles.works}`} ref={worksRef}>
        <div className={styles.inner}>
          <h2 className={styles.heading}>Works</h2>
          <a
            className={styles.workRow}
            href="https://www.takasumibot.com/"
            target="_blank"
            rel="noreferrer"
          >
            <span className={styles.workName}>
              TakasumiBOT <span className={styles.workRole}>developer</span>
              <span className={styles.arrow} aria-hidden="true">↗</span>
            </span>
            <span className={styles.workNumber}>
              <Odometer value="1.4M" runId={worksRun} reduced={reduced} />
              <span className={styles.workUnit}> user+</span>
            </span>
          </a>
          <a
            className={styles.workRow}
            href="https://agobot.app/"
            target="_blank"
            rel="noreferrer"
          >
            <span className={styles.workName}>
              AGOBOT
              <span className={styles.arrow} aria-hidden="true">↗</span>
            </span>
            <span className={styles.workNumber}>
              <Odometer value="50k" runId={worksRun} reduced={reduced} />
              <span className={styles.workUnit}> user+</span>
            </span>
          </a>
        </div>
      </section>

      {/* Develop Products */}
      <section className={styles.panel}>
        <div className={styles.inner}>
          <h2 className={styles.heading}>Develop Products</h2>
          <ul className={styles.productList}>
            {PRODUCTS.map((product) => (
              <li key={product.name}>
                {product.href ? (
                  <a href={product.href} target="_blank" rel="noreferrer">
                    {product.name}
                    <span className={styles.arrow} aria-hidden="true">↗</span>
                  </a>
                ) : (
                  <span>{product.name}</span>
                )}
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Links */}
      <section className={styles.panel}>
        <div className={styles.inner}>
          <h2 className={styles.heading}>Links</h2>
          <ul className={styles.linkList}>
            <li>
              <a href="https://x.com/deshihito_lv6" target="_blank" rel="noreferrer">
                X
                <span className={styles.arrow} aria-hidden="true">↗</span>
              </a>
            </li>
            <li>
              <a href="https://github.com/deshihito" target="_blank" rel="noreferrer">
                GitHub：deshihito
                <span className={styles.arrow} aria-hidden="true">↗</span>
              </a>
            </li>
            <li>
              <a href="https://deshihito.agobot.app/" target="_blank" rel="noreferrer">
                ポートフォリオ：deshihito.agobot.app
                <span className={styles.arrow} aria-hidden="true">↗</span>
              </a>
            </li>
          </ul>
        </div>
      </section>

    </div>
  );
}
