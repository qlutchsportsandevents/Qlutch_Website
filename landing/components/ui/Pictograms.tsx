import type { CSSProperties } from "react";
import type { FigureName } from "@/content/site";

/**
 * Sport pictograms for the marquee: solid heads, thick round-cap limbs.
 * Each figure has one moving part (.pg-move) that loops its action with CSS
 * (see .pg-* in globals.css), pivoting on a joint set by --ox/--oy in viewBox units.
 * Reduced motion holds every figure still mid-action.
 */
const W = 9; // limb thickness
const TORSO = 14;

function Fig({ children, label }: { children: React.ReactNode; label: string }) {
  return (
    <svg
      viewBox="0 0 100 100"
      className="pg h-full w-auto overflow-visible"
      fill="none"
      stroke="currentColor"
      strokeWidth={W}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      data-figure={label}
    >
      {children}
    </svg>
  );
}

const pivot = (x: number, y: number) => ({ "--ox": `${x}px`, "--oy": `${y}px` }) as CSSProperties;

function Batsman() {
  return (
    <Fig label="batsman">
      <circle cx="40" cy="15" r="9.5" fill="currentColor" stroke="none" />
      <path d="M42 27 L48 55" strokeWidth={TORSO} />
      <path d="M48 55 L61 71 L70 92" />
      <path d="M48 55 L41 74 L33 92" />
      {/* arms + bat swing round the shoulders */}
      <g className="pg-move pg-bat" style={pivot(43, 31)}>
        <path d="M43 31 L60 40" />
        <path d="M60 40 L88 26" strokeWidth={7} />
        <path d="M80 30 L90 25" strokeWidth={11} />
      </g>
      <circle className="pg-ball pg-ball-bat" cx="90" cy="44" r="4" fill="currentColor" stroke="none" />
    </Fig>
  );
}

function Bowler() {
  return (
    <Fig label="bowler">
      <circle cx="52" cy="13" r="9.5" fill="currentColor" stroke="none" />
      <path d="M51 25 L47 53" strokeWidth={TORSO} />
      <path d="M47 53 L60 70 L68 92" />
      <path d="M47 53 L36 68 L22 76" />
      <path d="M51 29 L68 22" />
      {/* bowling arm windmills over the top */}
      <g className="pg-move pg-bowl" style={pivot(51, 29)}>
        <path d="M51 29 L51 7" />
        <circle cx="51" cy="2" r="4.5" fill="currentColor" stroke="none" />
      </g>
    </Fig>
  );
}

function Smash() {
  return (
    <Fig label="badminton smash">
      <circle cx="47" cy="22" r="9.5" fill="currentColor" stroke="none" />
      <path d="M47 34 L44 60" strokeWidth={TORSO} />
      <path d="M44 60 L57 72 L50 88" />
      <path d="M44 60 L35 74 L28 86" />
      <path d="M47 38 L62 22" />
      {/* racket arm comes over and down */}
      <g className="pg-move pg-smash" style={pivot(47, 38)}>
        <path d="M47 38 L34 22" />
        <path d="M34 22 L29 12" strokeWidth={4} />
        <ellipse cx="26" cy="4" rx="6" ry="8.5" strokeWidth={4} transform="rotate(-28 26 4)" />
      </g>
      <path className="pg-ball pg-shuttle" d="M78 6 l6 -3 l-1 7 z" fill="currentColor" strokeWidth={2} />
    </Fig>
  );
}

function Kick() {
  return (
    <Fig label="football kick">
      <circle cx="40" cy="14" r="9.5" fill="currentColor" stroke="none" />
      <path d="M42 26 L46 53" strokeWidth={TORSO} />
      <path d="M46 53 L41 72 L38 92" />
      <path d="M43 30 L26 40" />
      <path d="M43 30 L60 38" />
      {/* kicking leg swings from the hip */}
      <g className="pg-move pg-kick" style={pivot(46, 53)}>
        <path d="M46 53 L50 72 L49 90" />
      </g>
      <circle className="pg-ball pg-ball-kick" cx="70" cy="90" r="6" fill="currentColor" stroke="none" />
    </Fig>
  );
}

function Spike() {
  return (
    <Fig label="volleyball spike">
      <circle cx="44" cy="20" r="9.5" fill="currentColor" stroke="none" />
      <path d="M45 32 L47 58" strokeWidth={TORSO} />
      <path d="M47 58 L58 68 L54 84" />
      <path d="M47 58 L37 70 L40 86" />
      <path d="M45 36 L58 24" />
      <g className="pg-move pg-spike" style={pivot(45, 36)}>
        <path d="M45 36 L32 16" />
      </g>
      <circle className="pg-ball pg-ball-spike" cx="30" cy="4" r="6" fill="currentColor" stroke="none" />
    </Fig>
  );
}

const FIGURES: Record<FigureName, () => React.JSX.Element> = {
  batsman: Batsman,
  bowler: Bowler,
  smash: Smash,
  kick: Kick,
  spike: Spike,
};

export function Pictogram({ name }: { name: FigureName }) {
  const Cmp = FIGURES[name];
  return <Cmp />;
}
