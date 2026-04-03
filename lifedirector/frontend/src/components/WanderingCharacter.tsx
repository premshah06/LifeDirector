import { useState, useEffect, useRef, useCallback } from 'react';

// ── SVG Character ─────────────────────────────────────────────────────────────

interface CharacterProps {
  frame: number;   // 0 or 1 — walking step
  walking: boolean;
}

function DirectorCharacter({ frame, walking }: CharacterProps) {
  // Legs swing opposite phase
  const legLAngle = walking ? (frame === 0 ? -14 : 14) : 0;
  const legRAngle = walking ? (frame === 0 ? 14 : -14) : 0;

  // Arms swing with legs
  const armLdx = walking ? (frame === 0 ? -2 : 1) : 0;
  const armRdx = walking ? (frame === 0 ? 1 : -2) : 0;

  // Body bobs slightly while walking
  const bodyDy = walking ? (frame === 0 ? -1 : 0) : 0;

  return (
    <svg
      viewBox="0 0 40 56"
      width="52"
      height="73"
      style={{ overflow: 'visible' }}
      aria-hidden="true"
    >
      {/* Drop shadow */}
      <ellipse cx="20" cy="55" rx="9" ry="2.5" fill="rgba(5,9,20,0.35)" />

      {/* ── Beret ── */}
      <ellipse cx="20" cy="9.5" rx="11" ry="5" fill="#d4a853" />
      <ellipse cx="20" cy="7.5" rx="8.5" ry="3" fill="#c49030" />
      <circle cx="20" cy="5" r="1.5" fill="#d4a853" />

      {/* ── Head ── */}
      <g transform={`translate(0, ${bodyDy})`}>
        <circle cx="20" cy="19" r="9.5" fill="#fcd5a5" />

        {/* Hair peeking under beret */}
        <path d="M11 16 Q12 10 20 9.5 Q28 10 29 16" fill="#8B6346" opacity="0.6" />

        {/* Eyes */}
        <circle cx="16.5" cy="18" r="2" fill="#1a1628" />
        <circle cx="23.5" cy="18" r="2" fill="#1a1628" />
        {/* Eye shine */}
        <circle cx="17.3" cy="17.2" r="0.75" fill="white" />
        <circle cx="24.3" cy="17.2" r="0.75" fill="white" />

        {/* Brows */}
        <path d="M15 15 L18 14.2" stroke="#8B6346" strokeWidth="1.1" strokeLinecap="round" />
        <path d="M22 14.2 L25 15" stroke="#8B6346" strokeWidth="1.1" strokeLinecap="round" />

        {/* Mouth — small smile */}
        <path d="M17 22.5 Q20 25.5 23 22.5" stroke="#8B6346" fill="none" strokeWidth="1.1" strokeLinecap="round" />

        {/* Neck */}
        <rect x="17.5" y="27.5" width="5" height="3.5" fill="#fcd5a5" />
      </g>

      {/* ── Body ── */}
      <g transform={`translate(0, ${bodyDy})`}>
        <rect x="12" y="30" width="16" height="13" rx="3" fill="#0f2044" />

        {/* Gold scarf accent */}
        <path
          d="M15 30 L20 35 L25 30"
          stroke="#d4a853"
          strokeWidth="2.5"
          fill="none"
          strokeLinecap="round"
          strokeLinejoin="round"
        />

        {/* Jacket buttons */}
        <circle cx="20" cy="37" r="0.8" fill="#1a3060" />
        <circle cx="20" cy="40" r="0.8" fill="#1a3060" />
      </g>

      {/* ── Left arm ── */}
      <g transform={`translate(0, ${bodyDy})`}>
        <line
          x1="12" y1="33"
          x2={7 + armLdx} y2="40"
          stroke="#fcd5a5" strokeWidth="3" strokeLinecap="round"
        />
      </g>

      {/* ── Right arm + notebook ── */}
      <g transform={`translate(0, ${bodyDy})`}>
        <line
          x1="28" y1="33"
          x2={33 + armRdx} y2="40"
          stroke="#fcd5a5" strokeWidth="3" strokeLinecap="round"
        />
        {/* Notebook */}
        <rect x={32 + armRdx} y="38" width="8" height="9" rx="1.5" fill="#d4a853" />
        <line x1={33.5 + armRdx} y1="40.5" x2={38.5 + armRdx} y2="40.5" stroke="#b8901f" strokeWidth="0.9" />
        <line x1={33.5 + armRdx} y1="42.5" x2={38.5 + armRdx} y2="42.5" stroke="#b8901f" strokeWidth="0.9" />
        <line x1={33.5 + armRdx} y1="44.5" x2={38.5 + armRdx} y2="44.5" stroke="#b8901f" strokeWidth="0.9" />
      </g>

      {/* ── Left leg (rotates around hip point 17, 43) ── */}
      <g transform={`rotate(${legLAngle}, 17, 43)`}>
        <line x1="17" y1="43" x2="15.5" y2="53" stroke="#0a1628" strokeWidth="4" strokeLinecap="round" />
        <ellipse cx="14" cy="53.5" rx="4" ry="2" fill="#0a1628" />
      </g>

      {/* ── Right leg (rotates around hip point 23, 43) ── */}
      <g transform={`rotate(${legRAngle}, 23, 43)`}>
        <line x1="23" y1="43" x2="24.5" y2="53" stroke="#0a1628" strokeWidth="4" strokeLinecap="round" />
        <ellipse cx="26" cy="53.5" rx="4" ry="2" fill="#0a1628" />
      </g>
    </svg>
  );
}

// ── Occasional speech bubbles ──────────────────────────────────────────────────

const QUIPS = [
  'Lights, camera…',
  'Writing my story ✨',
  'Every day is a scene',
  'Direct your life!',
  'Scene 1, take 1',
  'The plot thickens…',
  'Feeling cinematic',
  'Roll film!',
];

function SpeechBubble({ text }: { text: string }) {
  return (
    <div
      className="absolute -top-10 left-1/2 -translate-x-1/2 whitespace-nowrap
                 bg-navy-800 border border-amber-film/50 text-amber-film
                 text-[10px] font-mono px-2 py-1 rounded-lg shadow-lg
                 pointer-events-none select-none"
      style={{ animation: 'speechFadeInOut 3s ease forwards' }}
    >
      {text}
      {/* Tail */}
      <span
        className="absolute left-1/2 -translate-x-1/2 -bottom-[5px]
                   border-l-4 border-r-4 border-t-4
                   border-l-transparent border-r-transparent border-t-navy-800"
      />
    </div>
  );
}

// ── Main component ─────────────────────────────────────────────────────────────

export function WanderingCharacter() {
  const [pos, setPos] = useState({ x: -100, y: -100 });
  const [facingRight, setFacingRight] = useState(true);
  const [frame, setFrame] = useState(0);
  const [walking, setWalking] = useState(false);
  const [quip, setQuip] = useState<string | null>(null);

  const posRef = useRef({ x: -100, y: -100 });
  const walkTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const frameTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const quipTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const moveTo = useCallback((newX: number, newY: number) => {
    const dx = newX - posRef.current.x;
    setFacingRight(dx >= 0);
    posRef.current = { x: newX, y: newY };
    setPos({ x: newX, y: newY });
    setWalking(true);

    if (walkTimerRef.current) clearTimeout(walkTimerRef.current);
    walkTimerRef.current = setTimeout(() => {
      setWalking(false);
      // Occasionally show a quip when stopping
      if (Math.random() < 0.35) {
        const text = QUIPS[Math.floor(Math.random() * QUIPS.length)];
        setQuip(text);
        quipTimerRef.current = setTimeout(() => setQuip(null), 3200);
      }
    }, 2100);
  }, []);

  // Walking frame animation
  useEffect(() => {
    if (!walking) {
      if (frameTimerRef.current) clearInterval(frameTimerRef.current);
      setFrame(0);
      return;
    }
    frameTimerRef.current = setInterval(() => setFrame((f) => (f + 1) % 2), 220);
    return () => {
      if (frameTimerRef.current) clearInterval(frameTimerRef.current);
    };
  }, [walking]);

  // Random walk scheduler
  useEffect(() => {
    const margin = 70;
    let timeoutId: ReturnType<typeof setTimeout>;

    const schedule = () => {
      const delay = 4000 + Math.random() * 6000;
      timeoutId = setTimeout(() => {
        const w = window.innerWidth;
        const h = window.innerHeight;
        // Prefer lower half of screen so character doesn't block nav
        const newX = margin + Math.random() * (w - margin * 2);
        const newY = 120 + Math.random() * (h - 200);
        moveTo(newX, newY);
        schedule();
      }, delay);
    };

    // Init position
    const w = window.innerWidth;
    const h = window.innerHeight;
    const initX = 120 + Math.random() * (w - 240);
    const initY = 150 + Math.random() * (h - 300);
    posRef.current = { x: initX, y: initY };
    setPos({ x: initX, y: initY });

    schedule();

    return () => {
      clearTimeout(timeoutId);
      if (walkTimerRef.current) clearTimeout(walkTimerRef.current);
      if (frameTimerRef.current) clearInterval(frameTimerRef.current);
      if (quipTimerRef.current) clearTimeout(quipTimerRef.current);
    };
  }, [moveTo]);

  // Don't render on small screens
  if (typeof window !== 'undefined' && window.innerWidth < 640) return null;

  return (
    <div
      className="fixed z-30 pointer-events-none select-none"
      style={{
        left: pos.x,
        top: pos.y,
        transition: 'left 2.1s cubic-bezier(0.4, 0, 0.2, 1), top 2.1s cubic-bezier(0.4, 0, 0.2, 1)',
        transform: `scaleX(${facingRight ? 1 : -1})`,
        transformOrigin: 'center center',
        opacity: pos.x < 0 ? 0 : 1,
      }}
    >
      <div className="relative">
        {quip && <SpeechBubble text={quip} />}
        <DirectorCharacter frame={frame} walking={walking} />
      </div>
    </div>
  );
}
