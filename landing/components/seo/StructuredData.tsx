import { site } from "@/content/site";

const { brand } = site;
const url = `${brand.siteUrl}/`;

/** Who Qlutch is, in the form search engines read (schema.org). Only facts the page itself shows. */
const data = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": `${url}#organization`,
      name: brand.company,
      alternateName: brand.name,
      url,
      logo: `${brand.siteUrl}/brand/icon-192.png`,
      description:
        "Chennai-based sports and event management company running cricket tournaments and corporate sports events.",
      slogan: brand.tagline,
      foundingDate: String(brand.founded),
      areaServed: { "@type": "City", name: brand.city },
      sameAs: [brand.instagramUrl],
      ...(brand.email && { email: brand.email }),
      ...(brand.phone && { telephone: brand.phone }),
    },
    {
      "@type": "WebSite",
      "@id": `${url}#website`,
      name: brand.company,
      alternateName: brand.name,
      url,
      inLanguage: "en-IN",
      publisher: { "@id": `${url}#organization` },
    },
  ],
};

export default function StructuredData() {
  return (
    <script
      type="application/ld+json"
      // Escaping "<" keeps any text from closing the script tag early.
      dangerouslySetInnerHTML={{ __html: JSON.stringify(data).replace(/</g, "\\u003c") }}
    />
  );
}
