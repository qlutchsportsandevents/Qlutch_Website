import type { SVGProps } from "react";
import type { IconName } from "@/content/site";

type P = SVGProps<SVGSVGElement> & { size?: number };

/** Base matches Lucide: 24 grid, 1.75 stroke, round caps. */
function Svg({ size = 24, children, ...rest }: P) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      {...rest}
    >
      {children}
    </svg>
  );
}

export function InstagramIcon(p: P) {
  return (
    <Svg {...p}>
      <rect x="3" y="3" width="18" height="18" rx="5" />
      <circle cx="12" cy="12" r="4" />
      <circle cx="17.5" cy="6.5" r="0.6" fill="currentColor" />
    </Svg>
  );
}

export function GoogleG(p: P) {
  return (
    <Svg {...p}>
      <path d="M20.5 12.2c0-.6-.1-1.2-.2-1.7H12v3.3h4.8a4.2 4.2 0 0 1-1.8 2.7" />
      <path d="M15 16.5A6.5 6.5 0 1 1 16.4 7" />
    </Svg>
  );
}

function Cricket(p: P) {
  return (
    <Svg {...p}>
      {/* bat */}
      <path d="M14.5 3.5l2 2-8.8 8.8a1.4 1.4 0 0 1-2 0l0 0a1.4 1.4 0 0 1 0-2z" />
      <path d="M5.7 14.3L3 17" />
      {/* ball */}
      <circle cx="17.5" cy="17.5" r="3" />
    </Svg>
  );
}

function Football(p: P) {
  return (
    <Svg {...p}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7.5l3.6 2.6-1.4 4.2H9.8L8.4 10.1z" />
      <path d="M12 7.5V3M15.6 10.1l4.3-1.4M14.2 14.3l2.6 3.7M9.8 14.3l-2.6 3.7M8.4 10.1L4.1 8.7" />
    </Svg>
  );
}

function Badminton(p: P) {
  return (
    <Svg {...p}>
      {/* shuttlecock */}
      <circle cx="7" cy="17" r="2.5" />
      <path d="M8.8 15.2L17 4l3 3-11.2 8.2" />
      <path d="M12 10.8l3.2 3.2M14.6 7.3l2.1 2.1" />
    </Svg>
  );
}

function Pickleball(p: P) {
  return (
    <Svg {...p}>
      {/* paddle */}
      <rect x="4" y="3" width="11" height="12" rx="5" transform="rotate(-35 9.5 9)" />
      <path d="M12.6 13.7l3.4 4.8" />
      {/* ball */}
      <circle cx="19" cy="6" r="2.2" />
    </Svg>
  );
}

function Basketball(p: P) {
  return (
    <Svg {...p}>
      <circle cx="12" cy="12" r="9" />
      <path d="M3 12h18M12 3v18M5.6 5.6a12 12 0 0 1 0 12.8M18.4 5.6a12 12 0 0 0 0 12.8" />
    </Svg>
  );
}

function Volleyball(p: P) {
  return (
    <Svg {...p}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 12a8 8 0 0 0-7.6-5.4M12 12a8 8 0 0 1 8.6 1.8M12 12a8 8 0 0 0-1 8.9M12 3a9 9 0 0 1 3 9" />
    </Svg>
  );
}

const SPORT: Record<IconName, (p: P) => React.JSX.Element> = {
  cricket: Cricket,
  football: Football,
  badminton: Badminton,
  pickleball: Pickleball,
  volleyball: Volleyball,
  basketball: Basketball,
};

export function SportIcon({ name, ...p }: P & { name: IconName }) {
  const Cmp = SPORT[name];
  return <Cmp {...p} />;
}
