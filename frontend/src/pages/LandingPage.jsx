import { useEffect } from "react";
import AboutSection from "../components/landing/AboutSection";
import ActivitiesSection from "../components/landing/ActivitiesSection";
import CallToAction from "../components/landing/CallToAction";
import FeaturesSection from "../components/landing/FeaturesSection";
import Footer from "../components/landing/Footer";
import HeroSection from "../components/landing/HeroSection";
import HowItWorksSection from "../components/landing/HowItWorksSection";
import ImpactSection from "../components/landing/ImpactSection";
import Navbar from "../components/landing/Navbar";
import "../styles/landing.css";

export default function LandingPage() {
  useEffect(() => {
    const elements = document.querySelectorAll(".landing-reveal");
    if (!elements.length) return;

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (prefersReduced || typeof IntersectionObserver === "undefined") {
      elements.forEach((el) => el.classList.add("is-visible"));
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.02, rootMargin: "120px 0px 120px 0px" }
    );

    elements.forEach((el) => observer.observe(el));

    // Ensure any elements scrolled past rapidly always reveal cleanly
    const fallbackTimer = setTimeout(() => {
      elements.forEach((el) => el.classList.add("is-visible"));
    }, 900);

    return () => {
      clearTimeout(fallbackTimer);
      observer.disconnect();
    };
  }, []);

  return (
    <div className="landing-root min-h-screen flex flex-col">
      <Navbar />
      <main className="flex-1">
        <HeroSection />
        <AboutSection />
        <FeaturesSection />
        <HowItWorksSection />
        <ActivitiesSection />
        <ImpactSection />
        <CallToAction />
      </main>
      <Footer />
    </div>
  );
}
