/**
 * The hero graphic: a red cricket ball spinning inside a papaya orbit, echoing the Qlutch logo.
 * Pure SVG + CSS animation (see .ball-spin / .orbit-dash), no JavaScript.
 * The seam is drawn seen almost side-on (as in a photo of a ball resting on the grass):
 * a raised groove with two rows of thick, slanted stitching on each side.
 */

const R = 150; // ball radius
const SEAM_RX = 36; // how far the seam bows out from the centre line

/** A point on the seam curve, and the unit normal pointing to its right. */
function seamAt(y: number) {
  const k = Math.sqrt(Math.max(0, 1 - (y / R) ** 2));
  const x = SEAM_RX * k;
  const dxdy = k > 0.02 ? (-SEAM_RX * y) / (R * R * k) : 0;
  const len = Math.hypot(1, dxdy);
  return { x, nx: 1 / len, ny: -dxdy / len };
}

/** Stitches: short slanted strokes in rows either side of the seam, mirrored like the real thing. */
function stitchPaths() {
  const rows = [-27, -15, 15, 27];
  const lines: string[] = [];
  for (const d of rows) {
    const lean = d < 0 ? -1 : 1;
    for (let y = -140; y <= 140; y += 10.5) {
      const { x, nx, ny } = seamAt(y);
      const cx = x + nx * d;
      const cy = y + ny * d;
      // stitch runs across the row, tilted ~35° along the seam
      const ux = nx * 0.82 + -ny * 0.57 * lean;
      const uy = ny * 0.82 + nx * 0.57 * lean;
      const h = 5.5;
      lines.push(
        `M${(cx - ux * h).toFixed(1)} ${(cy - uy * h).toFixed(1)}L${(cx + ux * h).toFixed(1)} ${(cy + uy * h).toFixed(1)}`,
      );
    }
  }
  return lines.join("");
}

const STITCHES = stitchPaths();
const SEAM = `M 0 ${-R} A ${SEAM_RX} ${R} 0 0 1 0 ${R}`;

export default function HeroBall({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="-300 -300 600 600" className={className} aria-hidden="true" focusable="false">
      <defs>
        {/* glossy red leather, lit from the top left */}
        <radialGradient id="ball-leather" cx="0.34" cy="0.3" r="0.8">
          <stop offset="0" stopColor="#f04a3c" />
          <stop offset="0.38" stopColor="#c8141c" />
          <stop offset="0.78" stopColor="#7a0710" />
          <stop offset="1" stopColor="#2e0205" />
        </radialGradient>
        {/* darkens what sits near the rim, so the seam curves away with the ball */}
        <radialGradient id="ball-rim" cx="0.5" cy="0.5" r="0.5">
          <stop offset="0.62" stopColor="#1a0102" stopOpacity="0" />
          <stop offset="1" stopColor="#1a0102" stopOpacity="0.8" />
        </radialGradient>
        <radialGradient id="ball-gloss" cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#fff" stopOpacity="0.75" />
          <stop offset="0.5" stopColor="#fff" stopOpacity="0.2" />
          <stop offset="1" stopColor="#fff" stopOpacity="0" />
        </radialGradient>
        <clipPath id="ball-clip">
          <circle r={R} />
        </clipPath>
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
      <circle r={R} fill="url(#ball-leather)" />
      <g clipPath="url(#ball-clip)">
        <g className="ball-spin">
          {/* invisible ring keeps the group's box centred so it spins on the ball's centre */}
          <circle r={R} fill="none" />
          <g transform="rotate(14)">
            {/* raised seam band and its centre groove */}
            <path d={SEAM} fill="none" stroke="#8e0a12" strokeWidth="66" strokeOpacity="0.45" />
            <path d={SEAM} fill="none" stroke="#4a0308" strokeWidth="5" />
            {/* stitch shadow, then the thread */}
            <path d={STITCHES} transform="translate(1.5 2)" stroke="#3a0206" strokeOpacity="0.6" strokeWidth="5.5" strokeLinecap="round" />
            <path d={STITCHES} stroke="#f6efe1" strokeWidth="4.5" strokeLinecap="round" />
          </g>
        </g>
      </g>
      <circle r={R} fill="url(#ball-rim)" />
      <ellipse cx="-62" cy="-66" rx="46" ry="26" transform="rotate(-38 -62 -66)" fill="url(#ball-gloss)" />
      <circle r={R} fill="none" stroke="#060606" strokeOpacity="0.5" strokeWidth="2" />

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
