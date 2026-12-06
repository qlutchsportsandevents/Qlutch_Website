import Image from "next/image";

/** The Qlutch mark (chrome Q + orbit) with the wordmark set in the display face. */
export default function Logo({ size = 40 }: { size?: number }) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <Image
        src="/brand/qlutch-mark-alpha.png"
        alt=""
        width={355}
        height={132}
        priority
        style={{ height: size, width: "auto" }}
      />
      <span className="display text-[1.55rem] leading-none tracking-[0.04em]">Qlutch</span>
    </span>
  );
}
