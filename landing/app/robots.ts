import type { MetadataRoute } from "next";
import { site } from "@/content/site";

export const dynamic = "force-static";

/** Keeps search engines out of the pages that need a sign-in. It hides nothing: those pages check who you are. */
export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: "*", allow: "/", disallow: ["/admin/", "/staff/", "/score/", "/accounts/", "/me/"] },
    sitemap: `${site.brand.siteUrl}/sitemap.xml`,
  };
}
