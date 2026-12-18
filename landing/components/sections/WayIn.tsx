import { REGISTER_URL } from "@/lib/app";

const STEPS = ["Sign in", "Make your team", "Enter", "Get approved", "Spin"];

/** How a captain gets in, as marks along a pitch with the ball on the first. Same steps as /captain/. */
export default function WayIn() {
  return (
    <div className="border-t border-line bg-panel">
      <a href={REGISTER_URL} className="wrap group relative block py-7 lg:py-6" aria-label="How to bring your team: sign in, make your team, enter, get approved, spin for your group">
        <ol aria-hidden="true" className="relative grid gap-5 pl-12 lg:grid-cols-5 lg:gap-6 lg:pl-0">
          {/* the crease line the marks stand on: down the phone, across the laptop */}
          <li className="absolute inset-y-2 left-4 w-px bg-steel/30 lg:inset-x-0 lg:inset-y-auto lg:top-4 lg:left-0 lg:h-px lg:w-full" />
          {STEPS.map((s, i) => (
            <li
              key={s}
              className={`display relative text-2xl transition-colors duration-300 lg:pt-11 ${
                i ? "text-dim group-hover:text-muted" : "text-steel"
              }`}
            >
              {i ? (
                <span className="absolute top-1/2 -left-[2.6rem] h-0.5 w-5 bg-steel/50 lg:top-1.5 lg:left-0 lg:h-5 lg:w-0.5" />
              ) : (
                <svg viewBox="-40 -40 80 80" className="absolute top-1/2 -left-12 size-8 -translate-y-1/2 transition-transform duration-500 ease-[cubic-bezier(0.16,1,0.3,1)] group-hover:rotate-90 motion-reduce:transition-none lg:top-4 lg:left-0">
                  <defs>
                    <radialGradient id="way-ball" cx=".35" cy=".3" r=".8">
                      <stop offset="0" stopColor="#fff" />
                      <stop offset=".55" stopColor="#d3d6da" />
                      <stop offset="1" stopColor="#6d7177" />
                    </radialGradient>
                  </defs>
                  <circle r="37" fill="url(#way-ball)" />
                  <g fill="none" stroke="#26282b">
                    <path d="M-9-36C6-14 6 14-9 36M9-36C24-14 24 14 9 36" strokeWidth="2" strokeDasharray="4 3" />
                    <path d="M0-37C15-14 15 14 0 37" strokeWidth="3" />
                  </g>
                </svg>
              )}
              {s}
            </li>
          ))}
        </ol>
      </a>
    </div>
  );
}
