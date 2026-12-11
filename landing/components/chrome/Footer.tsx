import { Mail, MessageCircle, Phone } from "lucide-react";
import { site } from "@/content/site";
import { InstagramIcon } from "@/components/ui/Icons";
import Logo from "@/components/ui/Logo";
import { SECTIONS } from "./sections";

export default function Footer() {
  const { brand } = site;
  const tel = brand.phone?.replace(/[^\d+]/g, "");
  return (
    <footer className="border-t border-line bg-panel pt-16 pb-10">
      <div className="wrap grid gap-12 md:grid-cols-12">
        <div className="md:col-span-5">
          <Logo size={34} />
          <p className="display mt-6 text-3xl md:text-4xl">{brand.signoff}</p>
          <p className="mt-4 max-w-sm text-muted">
            {brand.company}: {brand.fullForm}. Tournaments and corporate sports events in {brand.city}.
          </p>
        </div>

        <nav aria-label="Footer" className="md:col-span-3">
          <h2 className="label mb-4 text-muted">Sections</h2>
          <ul className="grid grid-cols-2 gap-x-6 gap-y-1">
            {SECTIONS.map((s) => (
              <li key={s.id}>
                <a href={`#${s.id}`} className="link-sweep inline-block py-1.5 text-muted transition-colors hover:text-steel">
                  {s.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>

        <div className="md:col-span-4">
          <h2 className="label mb-4 text-muted">Contact</h2>
          <ul className="space-y-1">
            <li>
              <a href={brand.instagramUrl} target="_blank" rel="noopener noreferrer" className="group inline-flex min-h-11 items-center gap-3">
                <InstagramIcon size={18} className="text-papaya" />
                <span className="link-sweep">@{brand.instagram}</span>
              </a>
            </li>
            <li>
              {brand.phone ? (
                <a href={`tel:${tel}`} className="inline-flex min-h-11 items-center gap-3">
                  <Phone size={18} className="text-papaya" aria-hidden />
                  <span className="link-sweep">{brand.phone}</span>
                </a>
              ) : (
                <span className="text-dim">Phone: to be added</span>
              )}
            </li>
            {brand.whatsappUrl && (
              <li>
                <a href={brand.whatsappUrl} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center gap-3">
                  <MessageCircle size={18} className="text-papaya" aria-hidden />
                  <span className="link-sweep">WhatsApp us</span>
                </a>
              </li>
            )}
            <li>
              {brand.email ? (
                <a href={`mailto:${brand.email}`} className="inline-flex min-h-11 items-center gap-3 break-all">
                  <Mail size={18} className="shrink-0 text-papaya" aria-hidden />
                  <span className="link-sweep">{brand.email}</span>
                </a>
              ) : (
                <span className="text-dim">Email: to be added</span>
              )}
            </li>
          </ul>
        </div>
      </div>
      <div className="wrap mt-16 flex flex-col justify-between gap-3 border-t border-line pt-8 text-sm text-dim sm:flex-row">
        <p>© {new Date().getFullYear()} {brand.company}. All rights reserved.</p>
        <p>
          {brand.city} · Est. {brand.founded}
        </p>
      </div>
    </footer>
  );
}
