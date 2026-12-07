import Intro from "@/components/chrome/Intro";
import Nav from "@/components/chrome/Nav";
import ScrollProgress from "@/components/chrome/ScrollProgress";
import Cursor from "@/components/chrome/Cursor";
import Footer from "@/components/chrome/Footer";
import Hero from "@/components/sections/Hero";
import Marquee from "@/components/sections/Marquee";
import About from "@/components/sections/About";
import Founder from "@/components/sections/Founder";
import Goal from "@/components/sections/Goal";
import Season1 from "@/components/sections/Season1";
import ComingUp from "@/components/sections/ComingUp";
import Reviews from "@/components/sections/Reviews";
import Sports from "@/components/sections/Sports";
import Vision from "@/components/sections/Vision";
import FinalCta from "@/components/sections/FinalCta";

export default function Home() {
  return (
    <>
      <Intro />
      <ScrollProgress />
      <Cursor />
      <Nav />
      <main id="main">
        <Hero />
        <Marquee />
        <About />
        <Founder />
        <Goal />
        <Season1 />
        <ComingUp />
        <Reviews />
        <Sports />
        <Vision />
        <FinalCta />
      </main>
      <Footer />
    </>
  );
}
