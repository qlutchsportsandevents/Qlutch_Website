import type { Metadata, Viewport } from "next";
import { Anton, Inter } from "next/font/google";
import { site } from "@/content/site";
import { tabScript } from "@/components/chrome/tabs";
import MotionProvider from "@/components/providers/MotionProvider";
import SmoothScroll from "@/components/providers/SmoothScroll";
import "./globals.css";

const anton = Anton({ weight: "400", subsets: ["latin"], variable: "--font-anton", display: "swap" });
const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });

const title = "Qlutch Sports & Events | Cricket tournaments and corporate sports in Chennai";
const description =
  "Qlutch runs cricket tournaments for teams and sports events for companies in Chennai. Next up: the Inter-Corporate Cricket Ball Tournament, February 2027.";

export const metadata: Metadata = {
  metadataBase: new URL(site.brand.siteUrl),
  title,
  description,
  applicationName: "Qlutch",
  alternates: { canonical: "/" },
  openGraph: {
    type: "website",
    siteName: "Qlutch",
    title,
    description,
    url: "/",
    locale: "en_IN",
  },
  twitter: { card: "summary_large_image", title, description },
  icons: {
    // The large one is for Google's search results, which ask for more than 48x48.
    icon: [
      { url: "/brand/favicon-32.png", sizes: "32x32", type: "image/png" },
      { url: "/brand/icon-192.png", sizes: "192x192", type: "image/png" },
    ],
    apple: "/brand/apple-touch-icon.png",
  },
};

export const viewport: Viewport = {
  themeColor: "#060606",
  colorScheme: "dark",
};

/**
 * Runs before first paint: decides whether the intro plays (once a session,
 * never with reduced motion), so the page never flashes.
 */
const introScript = `try{var d=document.documentElement,r=matchMedia('(prefers-reduced-motion: reduce)').matches;if(!r&&!sessionStorage.getItem('qlutch-intro')){d.classList.add('intro');sessionStorage.setItem('qlutch-intro','1')}}catch(e){}`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-IN" className={`${anton.variable} ${inter.variable}`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: introScript + tabScript }} />
      </head>
      <body className="bg-ground text-steel antialiased">
        <SmoothScroll />
        <MotionProvider>{children}</MotionProvider>
      </body>
    </html>
  );
}
