import { ArrowUpRight, ArrowDown } from "lucide-react";
import { site } from "@/content/site";
import CountUp from "@/components/ui/CountUp";
import HeroBall from "./HeroBall";

/**
 * Server component: the headline is in the HTML and enters with CSS (.hero-line),
 * so it paints before any JavaScript runs.
 */
export default function Hero() {
  const { hero, brand, stats } = site;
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
        <HeroBall className="hero-fade pointer-events-none absolute top-[4%] -right-[45%] -z-10 w-[105%] opacity-25 sm:top-[10%] sm:-right-[20%] sm:w-[80%] sm:opacity-40 lg:top-1/2 lg:right-[-4%] lg:w-[52%] lg:-translate-y-[55%] lg:opacity-100" />
      )}

      <div className="wrap flex flex-1 flex-col justify-center pb-10">
        <p className="hero-fade mb-6 inline-flex w-fit items-center gap-3 rounded-full bg-panel-2/80 px-4 py-2 text-sm font-medium text-steel shadow-[inset_0_0_0_1px_rgb(236_237_239/0.1)] backdrop-blur" style={{ ["--i" as string]: 0 }}>
          <span className="pulse-dot" aria-hidden="true" />
          {hero.badge}
        </p>

        <h1 id="hero-title" className="display text-[clamp(4.25rem,min(18vw,15.5svh),12rem)]">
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
          <a href="#clips" className="btn btn-ghost">
            Watch the clips
            <ArrowDown size={18} aria-hidden />
          </a>
        </div>
      </div>

      {/* Stats strip: real numbers only */}
      <div className="hero-fade border-t border-line bg-ground/60 backdrop-blur" style={{ ["--i" as string]: 3 }}>
        <dl className="wrap grid grid-cols-2 md:grid-cols-4">
          {stats.map((s, i) => (
            <div
              key={s.label}
              className={`flex flex-col-reverse gap-1 py-5 md:py-6 ${i % 2 ? "pl-5 md:pl-8" : ""} ${
                i > 0 ? "md:border-l md:border-line md:pl-8" : ""
              } ${i % 2 ? "border-l border-line" : ""} ${i > 1 ? "border-t border-line md:border-t-0" : ""}`}
            >
              <dt className="text-sm text-muted">{s.label}</dt>
              <dd className="display text-4xl tabular-nums sm:text-5xl md:text-[3.5rem]">
                <span className="sr-only">{`${s.value}${s.suffix ?? ""}`}</span>
                <CountUp to={s.value} />
                {s.suffix && <span aria-hidden="true" className="text-papaya">{s.suffix}</span>}
              </dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}
