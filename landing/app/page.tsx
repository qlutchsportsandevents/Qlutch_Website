import StructuredData from "@/components/seo/StructuredData";
import Intro from "@/components/chrome/Intro";
import Nav from "@/components/chrome/Nav";
import ScrollProgress from "@/components/chrome/ScrollProgress";
import Cursor from "@/components/chrome/Cursor";
import MobileBar from "@/components/chrome/MobileBar";
import Footer from "@/components/chrome/Footer";
import { HAS_REVIEWS } from "@/components/chrome/sections";
import Hero from "@/components/sections/Hero";
import Marquee from "@/components/sections/Marquee";
import About from "@/components/sections/About";
import Corporate from "@/components/sections/Corporate";
import Founder from "@/components/sections/Founder";
import Goal from "@/components/sections/Goal";
import PastTournaments from "@/components/sections/PastTournaments";
import Reviews from "@/components/sections/Reviews";
import Sports from "@/components/sections/Sports";
import WhyUs from "@/components/sections/WhyUs";
import FinalCta from "@/components/sections/FinalCta";

export default function Home() {
  return (
    <>
      <StructuredData />
      <Intro />
      <ScrollProgress />
      <Cursor />
      <Nav />
      <main id="main">
        <Hero />
        <Marquee />
        <Corporate />
        <About />
        <Goal />
        <WhyUs />
        <PastTournaments />
        {HAS_REVIEWS && <Reviews />}
        <Sports />
        <Founder />
        <FinalCta />
      </main>
      <Footer />
      <MobileBar />
    </>
  );
}
