/**
 * The hero graphic: a ball spinning inside a papaya orbit, echoing the Qlutch logo.
 * Pure SVG + CSS animation (see .ball-spin / .orbit-dash), no JavaScript.
 */
export default function HeroBall({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="-300 -300 600 600" className={className} aria-hidden="true" focusable="false">
      <defs>
        <radialGradient id="ball-shade" cx="-0.35" cy="-0.4" r="1.3">
          <stop offset="0" stopColor="#ffffff" />
          <stop offset="0.35" stopColor="#d9dbdf" />
          <stop offset="0.7" stopColor="#7d8187" />
          <stop offset="1" stopColor="#1d1f22" />
        </radialGradient>
        <linearGradient id="orbit-fade" x1="-1" x2="1" y1="0" y2="0" gradientUnits="objectBoundingBox">
          <stop offset="0" stopColor="#ff6a13" stopOpacity="0" />
          <stop offset="0.5" stopColor="#ff6a13" />
          <stop offset="1" stopColor="#ffb07a" />
        </linearGradient>
      </defs>

      <g transform="rotate(-18)">
        {/* back half of the orbit, behind the ball */}
        <path d="M -270 0 A 270 78 0 0 1 270 0" fill="none" stroke="#ff6a13" strokeOpacity="0.35" strokeWidth="2" />
      </g>

      {/* ball */}
      <circle r="150" fill="url(#ball-shade)" />
      <circle r="150" fill="none" stroke="#ecedef" strokeOpacity="0.14" />
      <g className="ball-spin">
        {/* invisible ring keeps the group's box centred so it spins on the ball's centre */}
        <circle r="150" fill="none" />
        {/* tennis-ball seams */}
        <path d="M -106 -106 C -40 -50, -40 50, -106 106" fill="none" stroke="#060606" strokeOpacity="0.55" strokeWidth="5" strokeLinecap="round" />
        <path d="M 106 -106 C 40 -50, 40 50, 106 106" fill="none" stroke="#060606" strokeOpacity="0.55" strokeWidth="5" strokeLinecap="round" />
        {/* tape bands, as on a taped tennis ball */}
        <path d="M -150 0 A 150 46 0 0 0 150 0" fill="none" stroke="#ff6a13" strokeWidth="14" />
      </g>
      <circle r="150" fill="none" stroke="#060606" strokeOpacity="0.5" strokeWidth="2" />

      <g transform="rotate(-18)">
        {/* front half of the orbit */}
        <path d="M -270 0 A 270 78 0 0 0 270 0" fill="none" stroke="url(#orbit-fade)" strokeWidth="7" strokeLinecap="round" />
        <path
          className="orbit-dash"
          d="M -270 0 A 270 78 0 0 0 270 0"
          fill="none"
          stroke="#ffe0c9"
          strokeWidth="3"
          strokeLinecap="round"
          strokeDasharray="40 960"
        />
      </g>
    </svg>
  );
}
