/** Big display heading with a plain meta line below it (no eyebrow labels). */
export default function SectionHead({
  id,
  index,
  title,
  meta,
  className = "",
}: {
  id: string;
  index: string;
  title: React.ReactNode;
  meta?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={`flex flex-col gap-5 ${className}`}>
      <h2 id={`${id}-title`} data-reveal className="display text-[clamp(3rem,8vw,7.5rem)]">
        {title}
      </h2>
      {meta && (
        <p data-reveal className="flex max-w-xl items-baseline gap-3 text-base text-muted md:text-lg">
          <span className="font-semibold text-papaya tabular-nums">{index}</span>
          <span>{meta}</span>
        </p>
      )}
    </div>
  );
}
