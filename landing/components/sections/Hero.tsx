import { ArrowUpRight, ArrowDown } from "lucide-react";
import { site } from "@/content/site";
import { REGISTER_URL } from "@/lib/app";
import HeroStage from "./HeroStage";
import HeroVideo from "./HeroVideo";

/**
 * Server component: the headline is in the HTML and enters with CSS (.hero-line),
 * so it paints before any JavaScript runs.
 * Phones (max-sm) get a compact version: words at the bottom over the video, two-line headline,
 * and room for the orange strip below, so both buttons show without scrolling.
 */
export default function Hero() {
  const { hero, brand } = site;
  return (
    <section id="top" aria-labelledby="hero-title" className="relative isolate flex min-h-[100svh] flex-col overflow-hidden pt-24 max-sm:min-h-[calc(100svh-58px)]">
      {hero.video && (
        <div aria-hidden="true" className="absolute inset-0 -z-10 overflow-hidden">
          <HeroVideo {...hero.video} />
          {/* Shade: dark behind the words (left on laptops, everywhere on tablets, below on phones), clear on the right. */}
          <div className="absolute inset-0 bg-ground/70 max-sm:bg-transparent max-sm:bg-[linear-gradient(0deg,var(--color-ground)_30%,rgb(6_6_6/0.75)_52%,rgb(6_6_6/0.15)_85%)] lg:bg-transparent lg:bg-[linear-gradient(90deg,var(--color-ground)_18%,rgb(6_6_6/0.6)_45%,rgb(6_6_6/0.05)_78%)]" />
          <div className="absolute inset-x-0 top-0 h-40 bg-gradient-to-b from-ground/80 to-transparent" />
          <div className="absolute inset-x-0 bottom-0 h-48 bg-gradient-to-t from-ground to-transparent" />
        </div>
      )}
      <HeroStage slot="aside" />

      <div className="wrap flex flex-1 flex-col justify-center pb-10 max-sm:justify-end max-sm:pb-5 lg:pb-6">
        <h1 id="hero-title" className="display text-[clamp(4.25rem,min(18vw,15.5svh),12rem)] leading-[0.88] max-sm:flex max-sm:flex-wrap max-sm:gap-x-[0.2em] max-sm:text-[min(14.5vw,12svh)] lg:text-[clamp(4.25rem,min(18vw,12.5svh),12rem)]">
          {hero.headline.map((line, i) => (
            <span key={line} className="hero-line max-sm:last:basis-full">
              <span style={{ ["--i" as string]: i }} className={i === hero.headline.length - 1 ? "text-papaya" : undefined}>
                {line}
              </span>
            </span>
          ))}
        </h1>

        <p className="hero-fade mt-6 max-w-[34rem] text-lg leading-relaxed text-muted max-sm:mt-3 max-sm:text-base max-sm:text-steel/80 md:text-xl lg:max-w-[40rem] lg:text-lg" style={{ ["--i" as string]: 1 }}>
          <span className="sm:hidden">{hero.pitchShort}</span>
          <span className="max-sm:hidden">{hero.pitch}</span>
        </p>

        <div className="hero-fade mt-8 flex max-sm:mt-5 flex-col gap-3 sm:flex-row" style={{ ["--i" as string]: 2 }}>
          <a href={REGISTER_URL} className="btn btn-primary">
            Register a team
            <ArrowUpRight size={18} className="btn-icon" aria-hidden />
          </a>
          <a href="#corporate" className="btn btn-ghost max-sm:px-3 max-sm:text-[clamp(0.85rem,4.2vw,0.95rem)] max-sm:whitespace-nowrap">
            February corporate tournament
            <ArrowDown size={18} aria-hidden />
          </a>
        </div>
        {brand.whatsappRegisterUrl && (
          <p className="hero-fade mt-4 max-sm:hidden text-[0.9375rem] text-muted" style={{ ["--i" as string]: 2 }}>
            Sign in with Google, right here. Need a hand?{" "}
            <a href={brand.whatsappRegisterUrl} target="_blank" rel="noopener noreferrer" className="link-sweep inline-flex min-h-11 items-center font-semibold text-steel">
              WhatsApp us
            </a>
          </p>
        )}

        <HeroStage slot="inline" />
      </div>
    </section>
  );
}
