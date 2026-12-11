import { ArrowUpRight, ArrowDown } from "lucide-react";
import { site } from "@/content/site";
import HeroStage from "./HeroStage";

/**
 * Server component: the headline is in the HTML and enters with CSS (.hero-line),
 * so it paints before any JavaScript runs.
 */
export default function Hero() {
  const { hero, brand } = site;
  return (
    <section id="top" aria-labelledby="hero-title" className="relative isolate flex min-h-[100svh] flex-col overflow-hidden pt-24">
      {hero.video ? (
        <video
          autoPlay
          muted
          loop
          playsInline
          preload="metadata"
          poster={hero.video.poster}
          aria-hidden="true"
          className="absolute inset-0 -z-10 h-full w-full object-cover opacity-40 motion-reduce:hidden"
        >
          {hero.video.webm && <source src={hero.video.webm} type="video/webm" />}
          <source src={hero.video.mp4} type="video/mp4" />
        </video>
      ) : (
        <HeroStage slot="aside" />
      )}

      <div className="wrap flex flex-1 flex-col justify-center pb-10">
        <p className="hero-fade mb-6 inline-flex w-fit items-center gap-3 rounded-full bg-panel-2/80 px-4 py-2 text-sm font-medium text-steel shadow-[inset_0_0_0_1px_rgb(236_237_239/0.1)] backdrop-blur" style={{ ["--i" as string]: 0 }}>
          <span className="pulse-dot" aria-hidden="true" />
          {hero.badge}
        </p>

        <h1 id="hero-title" className="display text-[clamp(4.25rem,min(18vw,15.5svh),12rem)] leading-[0.88]">
          {hero.headline.map((line, i) => (
            <span key={line} className="hero-line">
              <span style={{ ["--i" as string]: i }} className={i === hero.headline.length - 1 ? "text-papaya" : undefined}>
                {line}
              </span>
            </span>
          ))}
        </h1>

        <p className="hero-fade mt-6 max-w-[34rem] text-lg leading-relaxed text-muted md:text-xl" style={{ ["--i" as string]: 1 }}>
          {hero.pitch}
        </p>

        <div className="hero-fade mt-8 flex flex-col gap-3 sm:flex-row" style={{ ["--i" as string]: 2 }}>
          <a href={brand.registerUrl} target="_blank" rel="noopener noreferrer" className="btn btn-primary">
            Register a team
            <ArrowUpRight size={18} className="btn-icon" aria-hidden />
          </a>
          <a href="#season-1" className="btn btn-ghost">
            See Season 1
            <ArrowDown size={18} aria-hidden />
          </a>
        </div>
        {brand.whatsappRegisterUrl && (
          <p className="hero-fade mt-4 text-[0.9375rem] text-muted" style={{ ["--i" as string]: 2 }}>
            Opens an Instagram DM. No Instagram?{" "}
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
