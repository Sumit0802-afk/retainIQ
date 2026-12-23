"use client";

import "./welcome.css";
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { endWelcome } from "@/lib/welcome";
import type { Account } from "@/types";

/** How long the greeting stays before it opens. The page behind it is already loading. */
const STAY = 1900;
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
 * Greets someone who has just signed in, then opens from the logo's dot onto their page.
 * A tap or any key opens it at once.
 */
export function Welcome({ account: { user, organization, lastLogin } }: { account: Account }) {
  const screen = useRef<HTMLDivElement>(null);
  const [isOpening, setIsOpening] = useState(false);
  const isFirst = lastLogin === null;

  useEffect(() => {
    const open = () => setIsOpening(true);
    const timer = setTimeout(open, STAY);
    window.addEventListener("keydown", open);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("keydown", open);
    };
  }, []);

  useEffect(() => {
    if (!isOpening) return;
    const dot = screen.current?.querySelector(".welcome-dot")?.getBoundingClientRect();
    if (dot) {
      screen.current?.style.setProperty("--x", `${dot.x + dot.width / 2}px`);
      screen.current?.style.setProperty("--y", `${dot.y + dot.height / 2}px`);
    }
    const timer = setTimeout(endWelcome, OPEN);
    return () => clearTimeout(timer);
  }, [isOpening]);

  const greeting = `${isFirst ? "Welcome to RetainIQ" : "Welcome back"}, ${user.name.split(" ")[0]}`;
  return (
    <div ref={screen} role="status" data-print="hide" data-opening={isOpening} className="welcome" onClick={() => setIsOpening(true)}>
      <Mark />
      <p className="welcome-title">
        <span className="sr-only">{greeting}</span>
        <span aria-hidden>
          {greeting.split(" ").map((word, index) => <span key={index}><span className="welcome-word" style={order(index)}>{word}</span> </span>)}
        </span>
      </p>
      <p className="welcome-text">{isFirst ? "Your workspace is ready" : `Opening ${organization.name}`}</p>
    </div>
  );
}
