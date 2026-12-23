"use client";

import "./welcome.css";
import { useEffect, useRef, useState, type CSSProperties } from "react";

/** Milliseconds the finished greeting stays, and how long it stays for people who asked for less motion. */
const HOLD = 250;
const STILL = 1300;
/** Opens by then even if the server hasn't answered. The page behind it then says that RetainIQ is waking up. */
const LIMIT = 3200;
const OPEN = 650;

/** Traced from public/retainiq-logo.png, one shape for each part that moves. */
const BARS = [
  "M146 243L145 170Q146 164 152 164L183 164Q189 165 189 171L189 238Z",
  "M216 232L216 137Q217 130 224 130L253 130Q260 131 260 138L260 219Z",
  "M286 210L286 105Q287 98 294 98L323 98Q330 99 330 106L330 191Z",
];
const LETTER = "M371 170C405 135 403 81 368 64C357 58 357 58 274 58L196 58L196 105C173 114 156 125 135 141L135 35C135 12 146 1 168 1L345 1C412 1 458 48 458 112C437 132 405 153 371 170Z";
const LEG = "M383 318L331 261C360 248 389 232 414 214L513 318Z";
const ORBIT = "M97 310C75 308 54 297 44 284C24 257 43 220 93 187C105 179 106 180 94 192C49 237 71 269 144 264C251 257 410 185 500 103L511 93L519 97C466 160 407 203 326 244C226 295 153 316 97 310Z";

const order = (index: number) => ({ "--i": index }) as CSSProperties;

function Mark() {
  return (
    <svg viewBox="16 -20 560 350" className="welcome-mark" aria-hidden>
      <defs>
        <linearGradient id="welcome-ink" gradientUnits="userSpaceOnUse" x1="120" y1="60" x2="470" y2="250">
          <stop offset="0" stopColor="var(--ink-one)" />
          <stop offset="0.5" stopColor="var(--ink-two)" />
          <stop offset="1" stopColor="var(--ink-three)" />
        </linearGradient>
        {/* A thick line that is drawn along the orbit and uncovers it. */}
        <mask id="welcome-orbit" maskUnits="userSpaceOnUse" x="0" y="-20" width="600" height="380">
          <path className="welcome-draw" pathLength={1} d="M118 160C30 215 10 300 110 292C250 284 430 200 540 72" fill="none" stroke="#fff" strokeWidth="84" />
        </mask>
      </defs>
      <g fill="url(#welcome-ink)">
        <path className="welcome-letter" d={LETTER} />
        <path className="welcome-leg" d={LEG} />
        {BARS.map((bar, index) => <path key={bar} className="welcome-bar" style={order(index)} d={bar} />)}
        <path mask="url(#welcome-orbit)" d={ORBIT} />
      </g>
      <circle className="welcome-ring" cx="531" cy="61" r="23" />
      <circle className="welcome-dot" cx="531" cy="61" r="23" />
    </svg>
  );
}

/**
 * Plays when the website is opened, then opens from the logo's dot onto the login page or the dashboard.
 * A script in the root layout decides whether it plays, by setting data-welcome before first paint. It is part of the
 * first HTML and moves with CSS alone, so it starts before the rest of the website has loaded.
 * A tap or any key opens it at once.
 */
export function Welcome({ isReady }: { isReady: boolean }) {
  const screen = useRef<HTMLDivElement>(null);
  const [hasPlayed, setHasPlayed] = useState(false);
  const [isLate, setIsLate] = useState(false);
  const [isSkipped, setIsSkipped] = useState(false);
  const isOpening = isSkipped || (hasPlayed && (isReady || isLate));

  useEffect(() => {
    if (!document.documentElement.dataset.welcome) return;
    let hold: ReturnType<typeof setTimeout>;
    let isGone = false;
    const moving = screen.current?.getAnimations({ subtree: true }) ?? [];
    void Promise.allSettled(moving.map((animation) => animation.finished)).then(() => {
      if (!isGone) hold = setTimeout(() => setHasPlayed(true), moving.length ? HOLD : STILL);
    });
    const late = setTimeout(() => setIsLate(true), LIMIT);
    const skip = () => setIsSkipped(true);
    window.addEventListener("keydown", skip);
    return () => {
      isGone = true;
      clearTimeout(hold);
      clearTimeout(late);
      window.removeEventListener("keydown", skip);
    };
  }, []);

  useEffect(() => {
    if (!isOpening) return;
    const dot = screen.current?.querySelector(".welcome-dot")?.getBoundingClientRect();
    if (dot) {
      screen.current?.style.setProperty("--x", `${dot.x + dot.width / 2}px`);
      screen.current?.style.setProperty("--y", `${dot.y + dot.height / 2}px`);
    }
    const timer = setTimeout(() => delete document.documentElement.dataset.welcome, OPEN);
    return () => clearTimeout(timer);
  }, [isOpening]);

  return (
    <div ref={screen} aria-hidden data-print="hide" data-opening={isOpening} className="welcome" onClick={() => setIsSkipped(true)}>
      <Mark />
      <p className="welcome-title">
        {["Welcome", "to", "RetainIQ"].map((word, index) => <span key={word}><span className="welcome-word" style={order(index)}>{word}</span> </span>)}
      </p>
      <p className="welcome-text">Customer intelligence and retention</p>
    </div>
  );
}
