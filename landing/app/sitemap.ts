import type { MetadataRoute } from "next";
import { site } from "@/content/site";

export const dynamic = "force-static";

/**
 * The public pages we want Google to find. All but the first are Django's (see vercel.json).
 * Tournament pages aren't listed: Google reaches them through the links on /live/.
 */
const PAGES = ["/", "/live/", "/captain/", "/corporate/"];

export default function sitemap(): MetadataRoute.Sitemap {
  return PAGES.map((path) => ({ url: `${site.brand.siteUrl}${path}` }));
}
