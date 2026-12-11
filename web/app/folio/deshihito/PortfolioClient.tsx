"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import styles from "./portfolio.module.css";

// 承認済み4画面（Home / Works / Develop Products / Links）。
// 遷移は LUNA タイルが中央へ出て淡い wash が画面を奪い、その裏（中点）で
// 画面が入れ替わり、wash が次の定位置へ収縮して新画面が現れる。
// ドラッグ中は進捗が wash の成長を駆動し、逆向きに戻せば縮む。

const SCREEN_COUNT = 4;
// LUNA タイルの定位置（left/top は %、size は vmin）
const MOON_REST = [
  { x: 76, y: 34, size: 34 },
  { x: 86, y: 16, size: 15 },
  { x: 86, y: 16, size: 15 },
  { x: 86, y: 16, size: 15 },
];
const MOON_CENTER = { x: 50, y: 50, size: 52 };

function lerp(a: number, b: number, t: number) {
  return a + (b - a) * t;
}
// 長い減衰（しっとり）。ポップ／オーバーシュートなし。
function easeOutLong(t: number) {
  return 1 - Math.pow(1 - t, 4);
}
function easeInOutSoft(t: number) {
  return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
}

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

const PRODUCTS: { name: string; href?: string }[] = [
  { name: "AGOBOT", href: "https://github.com/deshihito/AGOBOT" },
  { name: "Lunati V1" },
  { name: "TYPETA" },
  { name: "Babelea" },
  { name: "Fatrag", href: "https://github.com/deshihito/fatrag" },
  { name: "Neveremem" },
  { name: "any AI skills" },
];

export default function PortfolioClient() {
  const [displayed, setDisplayed] = useState(0);
  const [progress, setProgress] = useState(0);
  const [direction, setDirection] = useState(1);
  const [target, setTarget] = useState(0);
  const [worksRun, setWorksRun] = useState(0);
  const [reduced, setReduced] = useState(false);

  const stageRef = useRef<HTMLDivElement>(null);
  const stateRef = useRef({ displayed: 0, progress: 0, target: 0, animating: false });
  const rafRef = useRef(0);
  const dragRef = useRef<{
    pointerId: number;
    startY: number;
    lastY: number;
    lastT: number;
    velocity: number;
    dragging: boolean;
  } | null>(null);
  const suppressClickRef = useRef(false);
  const wheelAccRef = useRef(0);
  const wheelLockRef = useRef(0);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(mq.matches);
    const onChange = (e: MediaQueryListEvent) => setReduced(e.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  const setProgressBoth = useCallback((p: number) => {
    stateRef.current.progress = p;
    setProgress(p);
  }, []);

  const finishAt = useCallback(
    (index: number) => {
      stateRef.current.displayed = index;
      stateRef.current.target = index;
      stateRef.current.animating = false;
      setDisplayed(index);
      setTarget(index);
      setProgressBoth(0);
      if (index === 1) setWorksRun((n) => n + 1);
    },
    [setProgressBoth],
  );

  const animateTo = useCallback(
    (to: number, fromProgress: number, duration: number) => {
      cancelAnimationFrame(rafRef.current);
      if (reduced) {
        finishAt(to);
        return;
      }
      stateRef.current.animating = true;
      stateRef.current.target = to;
      setTarget(to);
      setDirection(to >= stateRef.current.displayed ? 1 : -1);
      let swapped = stateRef.current.displayed === to;
      const start = performance.now();
      const tick = (now: number) => {
        const t = Math.min(1, (now - start) / duration);
        const p = fromProgress + (1 - fromProgress) * easeOutLong(t);
        setProgressBoth(p);
        if (!swapped && p >= 0.5) {
          swapped = true;
          stateRef.current.displayed = to;
          setDisplayed(to);
          if (to === 1) setWorksRun((n) => n + 1);
        }
        if (t < 1) {
          rafRef.current = requestAnimationFrame(tick);
        } else {
          finishAt(to);
        }
      };
      rafRef.current = requestAnimationFrame(tick);
    },
    [finishAt, reduced, setProgressBoth],
  );

  const animateBack = useCallback(() => {
    cancelAnimationFrame(rafRef.current);
    const from = stateRef.current.progress;
    if (reduced || from <= 0) {
      setProgressBoth(0);
      return;
    }
    stateRef.current.animating = true;
    const start = performance.now();
    const duration = 650;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / duration);
      setProgressBoth(from * (1 - easeOutLong(t)));
      if (t < 1) rafRef.current = requestAnimationFrame(tick);
      else {
        stateRef.current.animating = false;
        setProgressBoth(0);
      }
    };
    rafRef.current = requestAnimationFrame(tick);
  }, [reduced, setProgressBoth]);

  const go = useCallback(
    (to: number) => {
      const clamped = Math.max(0, Math.min(SCREEN_COUNT - 1, to));
      if (stateRef.current.animating || clamped === stateRef.current.displayed) return;
      animateTo(clamped, 0, 1350);
    },
    [animateTo],
  );

  // ホイール（ページスクロールは奪う）
  useEffect(() => {
    const el = stageRef.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const now = performance.now();
      if (stateRef.current.animating || now < wheelLockRef.current) return;
      wheelAccRef.current += e.deltaY;
      if (Math.abs(wheelAccRef.current) >= 42) {
        const dir = wheelAccRef.current > 0 ? 1 : -1;
        wheelAccRef.current = 0;
        wheelLockRef.current = now + 500;
        go(stateRef.current.displayed + dir);
      }
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [go]);

  // キーボード
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const cur = stateRef.current.displayed;
      if (e.key === "ArrowDown" || e.key === "PageDown") {
        e.preventDefault();
        go(cur + 1);
      } else if (e.key === "ArrowUp" || e.key === "PageUp") {
        e.preventDefault();
        go(cur - 1);
      } else if (e.key === "Home") {
        e.preventDefault();
        go(0);
      } else if (e.key === "End") {
        e.preventDefault();
        go(SCREEN_COUNT - 1);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go]);

  const onPointerDown = (e: React.PointerEvent) => {
    if (stateRef.current.animating) return;
    dragRef.current = {
      pointerId: e.pointerId,
      startY: e.clientY,
      lastY: e.clientY,
      lastT: performance.now(),
      velocity: 0,
      dragging: false,
    };
  };

  const onPointerMove = (e: React.PointerEvent) => {
    const drag = dragRef.current;
    if (!drag || e.pointerId !== drag.pointerId || stateRef.current.animating) return;
    const dy = e.clientY - drag.startY;
    if (!drag.dragging) {
      if (Math.abs(dy) <= 7) return;
      drag.dragging = true;
      suppressClickRef.current = true;
      // 閾値を超えてからキャプチャするのでタップ（リンク）は生きる
      stageRef.current?.setPointerCapture(e.pointerId);
    }
    const now = performance.now();
    const dt = Math.max(1, now - drag.lastT);
    drag.velocity = (e.clientY - drag.lastY) / dt;
    drag.lastY = e.clientY;
    drag.lastT = now;

    const cur = stateRef.current.displayed;
    const dir = dy < 0 ? 1 : -1;
    const to = cur + dir;
    setDirection(dir);
    if (to < 0 || to >= SCREEN_COUNT) {
      setTarget(cur);
      stateRef.current.target = cur;
      setProgressBoth(Math.min(0.1, Math.abs(dy) / 2400));
      return;
    }
    setTarget(to);
    stateRef.current.target = to;
    // ドラッグ進捗が wash の成長を駆動（中点手前で頭打ち）
    setProgressBoth(Math.min(0.48, Math.abs(dy) / 540));
  };

  const endDrag = (cancelled: boolean) => {
    const drag = dragRef.current;
    dragRef.current = null;
    if (!drag || !drag.dragging) return;
    const cur = stateRef.current.displayed;
    const to = stateRef.current.target;
    const flick = Math.abs(drag.velocity) > 0.45;
    if (!cancelled && to !== cur && (stateRef.current.progress > 0.13 || flick)) {
      animateTo(to, stateRef.current.progress, 1150);
    } else {
      animateBack();
    }
    // click イベントが過ぎてから解除
    window.setTimeout(() => {
      suppressClickRef.current = false;
    }, 80);
  };

  const onClickCapture = (e: React.MouseEvent) => {
    if (suppressClickRef.current) {
      e.preventDefault();
      e.stopPropagation();
    }
  };

  // 視覚計算
  const p = progress;
  const cover = p < 0.5 ? easeInOutSoft(p * 2) : easeInOutSoft((1 - p) * 2);
  const contentOpacity = p === 0 ? 1 : Math.max(0, 1 - cover * 0.96);
  const contentShift = direction * cover * 26;
  const moonPos =
    p < 0.5
      ? {
          x: lerp(MOON_REST[displayed].x, MOON_CENTER.x, cover),
          y: lerp(MOON_REST[displayed].y, MOON_CENTER.y, cover),
          size: lerp(MOON_REST[displayed].size, MOON_CENTER.size, cover),
        }
      : {
          x: lerp(MOON_CENTER.x, MOON_REST[target].x, 1 - cover),
          y: lerp(MOON_CENTER.y, MOON_REST[target].y, 1 - cover),
          size: lerp(MOON_CENTER.size, MOON_REST[target].size, 1 - cover),
        };

  const panelStyle = (index: number): React.CSSProperties => ({
    opacity: index === displayed ? contentOpacity : 0,
    visibility: index === displayed ? "visible" : "hidden",
    transform:
      index === displayed
        ? `translateY(${p < 0.5 ? -contentShift : contentShift}px)`
        : undefined,
    filter: index === displayed && cover > 0.02 ? `blur(${cover * 7}px)` : undefined,
    pointerEvents: index === displayed && p === 0 ? "auto" : "none",
  });

  return (
    <div
      ref={stageRef}
      className={`folio-dh ${styles.stage}`}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={() => endDrag(false)}
      onPointerCancel={() => endDrag(true)}
      onClickCapture={onClickCapture}
    >
      {/* Home */}
      <section className={styles.panel} style={panelStyle(0)} aria-hidden={displayed !== 0}>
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
      <section className={styles.panel} style={panelStyle(1)} aria-hidden={displayed !== 1}>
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
      <section className={styles.panel} style={panelStyle(2)} aria-hidden={displayed !== 2}>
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
      <section className={styles.panel} style={panelStyle(3)} aria-hidden={displayed !== 3}>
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

      {/* wash：遷移を奪う淡い月明かり */}
      <div
        className={styles.wash}
        aria-hidden="true"
        style={{
          transform: `translate(-50%, -50%) scale(${Math.max(0.001, cover)})`,
          opacity: cover <= 0.001 ? 0 : 0.55 + cover * 0.45,
        }}
      />
      {/* LUNA タイル：全画面共通の親和要素 */}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        className={styles.moon}
        src="/folio/deshihito/luna.jpg"
        alt=""
        aria-hidden="true"
        draggable={false}
        style={{
          left: `${moonPos.x}%`,
          top: `${moonPos.y}%`,
          width: `${moonPos.size}vmin`,
          height: `${moonPos.size}vmin`,
        }}
      />
    </div>
  );
}
