"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

const DODGES = 4;
/** How close the mouse gets, in pixels, before the button moves. */
const NERVOUS_AT = 44;
const REST_MS = 300;

/**
 * A submit button that dodges the mouse a few times, then stays still.
 * Touch, the keyboard and people who prefer less motion always get a normal button.
 */
export function ShyButton({ disabled, children }: { disabled: boolean; children: ReactNode }) {
  const play = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const [spot, setSpot] = useState<{ x: number; y: number; tilt: number } | null>(null);

  useEffect(() => {
    const canPlay = window.matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)");
    let dodges = 0;
    let movedAt = 0;
    let at = { x: 0, y: 0 };

    function onMove(event: PointerEvent) {
      if (!play.current || !button.current || button.current.disabled) return;
      if (event.pointerType !== "mouse" || event.buttons || !canPlay.matches || dodges >= DODGES || event.timeStamp - movedAt < REST_MS) return;
      const area = play.current.getBoundingClientRect();
      const { offsetWidth: width, offsetHeight: height } = button.current;
      const mouse = { x: event.clientX - area.left, y: event.clientY - area.top };
      const gapX = Math.max(at.x - mouse.x, 0, mouse.x - at.x - width);
      const gapY = Math.max(at.y - mouse.y, 0, mouse.y - at.y - height);
      if (Math.hypot(gapX, gapY) > NERVOUS_AT) return;

      // Every spot is inside the play area, so the button can't leave the card. The one furthest from the mouse wins.
      const spots = [0, 0.5, 1].flatMap((x) => [0, 1].map((y) => ({ x: x * (area.width - width), y: y * (area.height - height) })));
      const away = (s: { x: number; y: number }) => Math.hypot(s.x + width / 2 - mouse.x, s.y + height / 2 - mouse.y);
      const next = spots.reduce((best, s) => (away(s) > away(best) ? s : best));
      dodges += 1;
      movedAt = event.timeStamp;
      setSpot({ ...next, tilt: dodges === DODGES ? 0 : Math.sign(next.x - at.x) * 3 });
      at = next;
    }

    window.addEventListener("pointermove", onMove);
    return () => window.removeEventListener("pointermove", onMove);
  }, []);

  return (
    <div ref={play} className="login-play">
      <button ref={button} type="submit" disabled={disabled} className="login-submit" style={spot ? { translate: `${spot.x}px ${spot.y}px`, rotate: `${spot.tilt}deg` } : undefined}>
        {children}
      </button>
    </div>
  );
}
