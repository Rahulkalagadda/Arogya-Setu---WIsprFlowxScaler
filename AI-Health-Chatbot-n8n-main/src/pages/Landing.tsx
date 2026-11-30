import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Building2,
  Calendar,
  CalendarCheck,
  CheckCircle2,
  ChevronDown,
  FileCheck,
  FileText,
  Globe,
  Menu,
  Mic,
  PhoneCall,
  ShieldCheck,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { useLanguage } from "../contexts/LanguageContext";
import { useConversationalVoice } from "../hooks/useConversationalVoice";
import { ConversationalModal } from "../components/ConversationalModal";

type LandingLang = "en" | "hi" | "mr";

interface LangOption {
  code: LandingLang;
  label: string;
  shortLabel: string;
  sampleQuote: string;
}

const LANG_OPTIONS: LangOption[] = [
  {
    code: "en",
    label: "English",
    shortLabel: "En",
    sampleQuote: '"I have had a mild fever and body ache since yesterday morning..."',
  },
  {
    code: "hi",
    label: "हिन्दी",
    shortLabel: "हिन्दी",
    sampleQuote: '"कल सुबह से हल्का बुखार और बदन दर्द है, आगे क्या करना चाहिए?"',
  },
  {
    code: "mr",
    label: "मराठी",
    shortLabel: "मराठी",
    sampleQuote: '"काल सकाळपासून सौम्य ताप आणि अंगदुखी आहे, पुढे काय करावे?"',
  },
];

const NAV_ITEMS = [
  { label: "How It Works", href: "#how-it-works" },
  { label: "Features", href: "#capabilities" },
  { label: "About", href: "#safety" },
];

const STEP_ITEMS = [
  {
    number: "01",
    title: "Speak Naturally",
    desc: "Share your health concern in your preferred language.",
    icon: Mic,
  },
  {
    number: "02",
    title: "Review Your Summary",
    desc: "Check the captured information and correct anything that needs changing.",
    icon: FileText,
  },
  {
    number: "03",
    title: "Access Healthcare",
    desc: "Explore available hospitals and continue with appointment booking when needed.",
    icon: Building2,
  },
];

const SECONDARY_CAPABILITIES = [
  {
    tag: "CONVERSATIONAL",
    title: "Symptom intake",
    desc: "Captures concerns and prepares a clear summary without claiming to diagnose.",
    icon: FileText,
  },
  {
    tag: "CARE DIRECTORY",
    title: "Hospital discovery",
    desc: "Explore hospital locations through the connected Arogya Setu system.",
    icon: Building2,
  },
  {
    tag: "SCHEDULING",
    title: "Appointment booking",
    desc: "Find available appointment options and confirm bookings through the main experience.",
    icon: Calendar,
  },
];

const PATHWAY_STEPS = [
  {
    step: 1,
    title: "Share your concern",
    desc: "Speak naturally in Marathi, Hindi, or English",
    action: "voice" as const,
  },
  {
    step: 2,
    title: "Review & confirm summary",
    desc: "Edit or clarify any details before moving forward",
    action: "voice" as const,
  },
  {
    step: 3,
    title: "Explore hospitals & book",
    desc: "View available clinics nearby and confirm an appointment",
    action: "directory" as const,
  },
];

const SAFETY_ITEMS = [
  {
    icon: Mic,
    text: "You remain in control of your conversation.",
  },
  {
    icon: FileCheck,
    text: "Review and confirm your information.",
  },
  {
    icon: ShieldCheck,
    text: "No automatic diagnosis or prescription.",
  },
  {
    icon: PhoneCall,
    text: "Emergency warning signs are handled separately from routine conversations.",
  },
  {
    icon: CalendarCheck,
    text: "Appointment booking requires explicit confirmation.",
  },
];

const WAVEFORM_HEIGHTS = [8, 14, 18, 11, 20, 15, 9, 17, 22, 13, 16, 10, 14, 8];

const Landing: React.FC = () => {
  const { user } = useAuth();
  const { setLanguage } = useLanguage();

  const [selectedLang, setSelectedLang] = useState<LandingLang>("en");
  const [voiceLanguage, setVoiceLanguage] = useState<string>("auto");
  const [isVoiceModalOpen, setIsVoiceModalOpen] = useState(false);
  const [langMenuOpen, setLangMenuOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const langDropdownRef = useRef<HTMLDivElement>(null);

  const conversationalVoice = useConversationalVoice({
    language: voiceLanguage,
    userId: user?.id || "guest_patient",
  });

  useEffect(() => {
    document.title = "Arogya Setu | Voice-First Healthcare Access";
  }, []);

  useEffect(() => {
    const handleOutsideClick = (e: MouseEvent) => {
      if (langDropdownRef.current && !langDropdownRef.current.contains(e.target as Node)) {
        setLangMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  const currentLangOption = LANG_OPTIONS.find((item) => item.code === selectedLang) ?? LANG_OPTIONS[0];

  const handleSelectLanguage = (code: LandingLang) => {
    setSelectedLang(code);
    setVoiceLanguage(code);
    if (code === "en" || code === "hi") {
      setLanguage(code);
    }
    setLangMenuOpen(false);
  };

  const handleStartVoiceAI = () => {
    if (isVoiceModalOpen) return;
    setIsVoiceModalOpen(true);
    void conversationalVoice.startConversation(voiceLanguage, true);
  };

  const handleCloseVoiceAI = () => {
    conversationalVoice.stopConversation();
    setIsVoiceModalOpen(false);
  };

  const scrollToSection = (id: string) => {
    setMobileMenuOpen(false);
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: "smooth" });
    }
  };

  return (
    <div className="min-h-screen bg-[#FAFCFB] text-[#0F172A] font-sans antialiased selection:bg-[#D5EEE9] selection:text-[#0E564E] overflow-x-hidden">
      {/* ========================================================= */}
      {/* 1. TOP NAVIGATION BAR                                     */}
      {/* ========================================================= */}
      <header className="sticky top-0 z-50 bg-white/95 backdrop-blur-md border-b border-[#E6EEEC]">
        <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          {/* Brand */}
          <a
            href="#top"
            onClick={(e) => {
              e.preventDefault();
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
            className="flex items-center gap-2.5 shrink-0 group"
          >
            <img
              src="/app-icon.png"
              alt="Arogya Setu"
              className="w-9 h-9 rounded-xl object-contain shadow-sm shrink-0 transition-transform group-hover:scale-105"
            />
            <div className="leading-tight">
              <span className="block font-headline text-[15px] font-bold tracking-tight text-[#0F172A]">
                Arogya Setu
              </span>
              <span className="block text-[9px] font-semibold uppercase tracking-[0.14em] text-[#64748B]">
                Voice-First Healthcare Access
              </span>
            </div>
          </a>

          {/* Center Navigation */}
          <nav className="hidden md:flex items-center gap-8" aria-label="Primary navigation">
            {NAV_ITEMS.map((item) => (
              <a
                key={item.href}
                href={item.href}
                className="text-[13px] font-medium text-[#475569] hover:text-[#146C63] transition-colors"
              >
                {item.label}
              </a>
            ))}
          </nav>

          {/* Right Controls */}
          <div className="flex items-center gap-2.5 sm:gap-3">
            {/* Language Dropdown */}
            <div className="relative hidden sm:block" ref={langDropdownRef}>
              <button
                type="button"
                onClick={() => setLangMenuOpen((prev) => !prev)}
                aria-expanded={langMenuOpen}
                aria-haspopup="listbox"
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium text-[#334155] hover:bg-[#F3F8F7] border border-transparent hover:border-[#E2ECE9] transition-colors cursor-pointer"
              >
                <Globe className="w-3.5 h-3.5 text-[#146C63]" />
                <span>{currentLangOption.label}</span>
                <ChevronDown className={`w-3.5 h-3.5 text-[#64748B] transition-transform ${langMenuOpen ? "rotate-180" : ""}`} />
              </button>

              {langMenuOpen && (
                <div
                  role="listbox"
                  aria-label="Select language"
                  className="absolute right-0 mt-1.5 w-36 rounded-xl bg-white border border-[#E2ECE9] shadow-lg py-1 z-50"
                >
                  {LANG_OPTIONS.map((option) => (
                    <button
                      key={option.code}
                      type="button"
                      role="option"
                      aria-selected={selectedLang === option.code}
                      onClick={() => handleSelectLanguage(option.code)}
                      className={`w-full text-left px-3.5 py-2 text-xs font-medium flex items-center justify-between transition-colors cursor-pointer ${selectedLang === option.code
                        ? "bg-[#EBF7F5] text-[#146C63] font-semibold"
                        : "text-[#334155] hover:bg-[#F8FBFA]"
                        }`}
                    >
                      <span>{option.label}</span>
                      <span className="text-[10px] text-[#64748B] uppercase">{option.code}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Primary CTA */}
            <button
              type="button"
              onClick={handleStartVoiceAI}
              className="inline-flex items-center gap-1.5 bg-[#146C63] hover:bg-[#0F5951] text-white px-4 py-2 rounded-[10px] text-xs font-semibold shadow-sm active:scale-[0.98] transition-all cursor-pointer"
            >
              <Mic className="w-3.5 h-3.5" />
              <span>Start Talking</span>
            </button>

            {/* Mobile Menu Button */}
            <button
              type="button"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
              className="md:hidden p-2 rounded-lg text-[#334155] hover:bg-[#F1F5F4] transition-colors"
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Drawer */}
        {mobileMenuOpen && (
          <div className="md:hidden border-t border-[#E6EEEC] bg-white px-4 py-4 space-y-3">
            <div className="flex flex-col gap-1">
              {NAV_ITEMS.map((item) => (
                <a
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileMenuOpen(false)}
                  className="px-3 py-2 rounded-lg text-sm font-medium text-[#334155] hover:bg-[#F4F9F8] hover:text-[#146C63]"
                >
                  {item.label}
                </a>
              ))}
              <Link
                to="/dashboard"
                onClick={() => setMobileMenuOpen(false)}
                className="px-3 py-2 rounded-lg text-sm font-medium text-[#334155] hover:bg-[#F4F9F8] hover:text-[#146C63]"
              >
                Explore Healthcare Access
              </Link>
            </div>
            <div className="pt-2 border-t border-[#EFF4F2] flex items-center gap-2">
              {LANG_OPTIONS.map((opt) => (
                <button
                  key={opt.code}
                  type="button"
                  onClick={() => {
                    handleSelectLanguage(opt.code);
                    setMobileMenuOpen(false);
                  }}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${selectedLang === opt.code
                    ? "bg-[#EBF7F5] border-[#CBE5DF] text-[#146C63] font-semibold"
                    : "bg-white border-[#E4ECE9] text-[#475569]"
                    }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>
        )}
      </header>

      <main id="top">
        {/* ========================================================= */}
        {/* 2. HERO SECTION                                           */}
        {/* ========================================================= */}
        <section className="bg-[#FAFCFB] pt-12 pb-16 sm:pt-16 sm:pb-20 lg:pt-20 lg:pb-24">
          <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-8">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
              {/* Left Column */}
              <div className="lg:col-span-6 space-y-6">
                <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-[#146C63]">
                  Speak Freely. In Your Language.
                </p>

                <h1 className="font-headline text-[38px] sm:text-[46px] lg:text-[54px] font-extrabold tracking-[-0.025em] leading-[1.08] text-[#0F172A]">
                  Your health
                  <br />
                  conversation
                  <br />
                  starts{" "}
                  <span className="text-[#146C63]">
                    with your
                    <br />
                    voice.
                  </span>
                </h1>

                <p className="text-[15px] sm:text-base text-[#52606D] leading-[1.65] max-w-[465px]">
                  Describe how you feel in Marathi, Hindi or English. Arogya Setu helps you share your concerns,
                  understand the next steps and access healthcare services through a simple voice-first experience.
                </p>

                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <button
                    type="button"
                    onClick={handleStartVoiceAI}
                    className="inline-flex items-center justify-center gap-2 bg-[#146C63] hover:bg-[#0F5951] text-white px-5 py-3 rounded-[11px] text-sm font-semibold shadow-sm active:scale-[0.98] transition-all cursor-pointer"
                  >
                    <Mic className="w-4 h-4" />
                    <span>Start a Conversation</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => scrollToSection("healthcare-access")}
                    className="inline-flex items-center justify-center gap-2 bg-white hover:bg-[#F4F9F8] text-[#0F172A] border border-[#DAE5E2] px-5 py-3 rounded-[11px] text-sm font-semibold shadow-[0_1px_2px_rgba(15,23,42,0.04)] active:scale-[0.98] transition-all cursor-pointer"
                  >
                    <span>Explore Healthcare Services</span>
                    <ArrowRight className="w-4 h-4 text-[#475569]" />
                  </button>
                </div>

                {/* Language row */}
                <div className="flex items-center gap-2.5 pt-1 text-xs text-[#64748B]">
                  <span className="w-4 h-px bg-[#CBD5E1]" aria-hidden="true" />
                  <div className="flex items-center gap-1.5">
                    {LANG_OPTIONS.map((opt, idx) => (
                      <React.Fragment key={opt.code}>
                        {idx > 0 && <span className="text-[#CBD5E1]">·</span>}
                        <button
                          type="button"
                          onClick={() => handleSelectLanguage(opt.code)}
                          className={`hover:text-[#146C63] transition-colors cursor-pointer ${selectedLang === opt.code ? "text-[#146C63] font-semibold" : "font-medium"
                            }`}
                        >
                          {opt.code === "mr" ? "मराठी" : opt.code === "hi" ? "हिन्दी" : "English"}
                        </button>
                      </React.Fragment>
                    ))}
                  </div>
                </div>
              </div>

              {/* Right Column — Voice Experience Card */}
              <div className="lg:col-span-6">
                <div className="bg-white rounded-[24px] p-3.5 sm:p-4 border border-[#E4ECE9] shadow-[0_22px_50px_-15px_rgba(15,23,42,0.08)]">
                  {/* Top Photo Container */}
                  <div className="relative rounded-[18px] overflow-hidden aspect-[16/10] bg-[#EEF4F2]">
                    <img
                      src="/hero-voice-woman.jpg"
                      alt="Woman smiling comfortably on her sofa while speaking to Arogya Setu on her phone"
                      className="w-full h-full object-cover object-center"
                    />

                    {/* Top-Left Pill */}
                    <div className="absolute top-3 left-3 inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/95 backdrop-blur-sm shadow-sm text-[11px] font-semibold text-[#0F172A]">
                      <span className="w-2 h-2 rounded-full bg-[#10B981] animate-pulse" />
                      <span>Live listening</span>
                    </div>

                    {/* Top-Right Pill */}
                    <div className="absolute top-3 right-3 inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/95 backdrop-blur-sm shadow-sm text-[11px] font-medium text-[#475569]">
                      <Globe className="w-3 h-3 text-[#146C63]" />
                      <span>मराठी · हिन्दी · En</span>
                    </div>
                  </div>

                  {/* Transcript + Waveform Preview */}
                  <div className="pt-4 px-1.5 pb-1">
                    <div className="flex items-center gap-3.5">
                      <button
                        type="button"
                        onClick={handleStartVoiceAI}
                        aria-label="Start voice conversation"
                        className="w-10 h-10 rounded-full bg-[#146C63] hover:bg-[#0F5951] text-white flex items-center justify-center shrink-0 shadow-sm transition-transform hover:scale-105 cursor-pointer"
                      >
                        <Mic className="w-4 h-4" />
                      </button>

                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex items-center gap-[3px] h-5" aria-hidden="true">
                          {WAVEFORM_HEIGHTS.map((height, idx) => (
                            <span
                              key={idx}
                              style={{
                                height: `${height}px`,
                                animationDelay: `${idx * 90}ms`,
                              }}
                              className="w-[2.5px] rounded-full bg-[#248A7E] animate-awaaz-wave"
                            />
                          ))}
                        </div>
                        <p className="text-[12px] sm:text-[13px] text-[#334155] font-medium truncate">
                          {currentLangOption.sampleQuote}
                        </p>
                      </div>
                    </div>

                    <div className="mt-3.5 pt-3 border-t border-[#F0F5F3] flex items-center justify-between gap-2 text-[11px]">
                      <span className="inline-flex items-center gap-1.5 text-[#64748B] font-medium">
                        <Sparkles className="w-3.5 h-3.5 text-[#146C63]" />
                        <span>Symptom &amp; duration captured for review</span>
                      </span>
                      <button
                        type="button"
                        onClick={handleStartVoiceAI}
                        className="inline-flex items-center gap-1 text-[#146C63] hover:text-[#0F5951] font-semibold hover:underline cursor-pointer shrink-0"
                      >
                        <FileText className="w-3.5 h-3.5" />
                        <span>Review summary</span>
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ========================================================= */}
        {/* 3. HOW IT WORKS — THREE CALM STEPS                        */}
        {/* ========================================================= */}
        <section id="how-it-works" className="bg-white border-t border-[#EFF4F2] py-20 lg:py-24">
          <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-8">
            <div className="max-w-xl">
              <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-[#146C63]">How It Works</p>
              <h2 className="font-headline text-2xl sm:text-3xl lg:text-[34px] font-bold tracking-tight text-[#0F172A] mt-2">
                Three calm steps from voice to care
              </h2>
              <p className="text-sm sm:text-[15px] text-[#52606D] mt-2.5 leading-relaxed">
                Move from speaking naturally to exploring healthcare services at your own pace.
              </p>
            </div>

            <div className="relative mt-12 grid grid-cols-1 md:grid-cols-3 gap-8 lg:gap-12">
              {/* Connecting hairline across desktop steps */}
              <div
                aria-hidden="true"
                className="hidden md:block absolute top-5 left-12 right-24 h-px bg-[#E3ECEA]"
              />

              {STEP_ITEMS.map((step) => {
                const Icon = step.icon;
                return (
                  <div key={step.number} className="relative flex flex-col">
                    <div className="flex items-center gap-3 relative z-10 bg-white pr-4 w-fit">
                      <div className="w-10 h-10 rounded-xl bg-[#EBF7F5] text-[#146C63] flex items-center justify-center">
                        <Icon className="w-[18px] h-[18px]" />
                      </div>
                      <span className="text-xs font-semibold text-[#94A3B8] tabular-nums">{step.number}</span>
                    </div>

                    <h3 className="font-headline text-base font-bold text-[#0F172A] mt-5">{step.title}</h3>
                    <p className="text-xs sm:text-[13px] text-[#52606D] mt-1.5 leading-relaxed max-w-[300px]">
                      {step.desc}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* ========================================================= */}
        {/* 4. CORE CAPABILITIES — BENTO GRID                         */}
        {/* ========================================================= */}
        <section id="capabilities" className="bg-[#FAFCFB] border-t border-[#EFF4F2] py-20 lg:py-24">
          <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-8">
            <div className="max-w-xl">
              <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-[#146C63]">Core Capabilities</p>
              <h2 className="font-headline text-2xl sm:text-3xl lg:text-[34px] font-bold tracking-tight text-[#0F172A] mt-2">
                Designed around natural human speech
              </h2>
              <p className="text-sm sm:text-[15px] text-[#52606D] mt-2.5 leading-relaxed">
                Focused capabilities that remove the friction of forms, menus, and medical jargon.
              </p>
            </div>

            <div className="mt-10 space-y-4">
              {/* Row 1: Asymmetric 7/5 Split */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                <div className="lg:col-span-7 bg-white rounded-2xl border border-[#E4ECE9] p-6 sm:p-7 flex flex-col justify-between min-h-[192px] shadow-[0_6px_20px_-10px_rgba(15,23,42,0.04)]">
                  <div className="flex items-start justify-between gap-4">
                    <div className="w-10 h-10 rounded-xl bg-[#146C63] text-white flex items-center justify-center shrink-0">
                      <Mic className="w-[18px] h-[18px]" />
                    </div>
                    <span className="px-2.5 py-1 rounded-full bg-[#EBF7F5] text-[#146C63] text-[10px] font-bold uppercase tracking-[0.12em]">
                      Voice-First
                    </span>
                  </div>

                  <div className="mt-8">
                    <h3 className="font-headline text-lg font-bold text-[#0F172A]">Voice-first interaction</h3>
                    <p className="text-xs sm:text-[13px] text-[#52606D] mt-1.5 leading-relaxed max-w-md">
                      Speak naturally instead of navigating complicated forms. Share concerns in your own words at a
                      comfortable pace.
                    </p>
                  </div>
                </div>

                <div className="lg:col-span-5 bg-[#EBF7F5] rounded-2xl border border-[#D4EAE5] p-6 sm:p-7 flex flex-col justify-between min-h-[192px]">
                  <div className="flex items-start justify-between gap-4">
                    <div className="w-10 h-10 rounded-xl bg-white text-[#146C63] flex items-center justify-center shrink-0 shadow-[0_1px_2px_rgba(15,23,42,0.05)]">
                      <Globe className="w-[18px] h-[18px]" />
                    </div>
                    <div className="flex items-center gap-1.5">
                      {["मराठी", "हिन्दी", "En"].map((badge) => (
                        <span
                          key={badge}
                          className="px-2 py-0.5 rounded-md bg-white/95 border border-[#D9ECE7] text-[10px] font-semibold text-[#1E293B]"
                        >
                          {badge}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div className="mt-8">
                    <h3 className="font-headline text-lg font-bold text-[#0F172A]">Multilingual support</h3>
                    <p className="text-xs sm:text-[13px] text-[#4A5D5A] mt-1.5 leading-relaxed">
                      Marathi, Hindi and English — switch or speak naturally in the language you are most comfortable
                      with.
                    </p>
                  </div>
                </div>
              </div>

              {/* Row 2: 3 Equal Cards */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {SECONDARY_CAPABILITIES.map((cap) => {
                  const Icon = cap.icon;
                  return (
                    <div
                      key={cap.title}
                      className="bg-white rounded-2xl border border-[#E4ECE9] p-6 flex flex-col justify-between space-y-6 shadow-[0_6px_20px_-10px_rgba(15,23,42,0.04)]"
                    >
                      <div className="flex items-center justify-between gap-3">
                        <div className="w-9 h-9 rounded-lg bg-[#EBF7F5] text-[#146C63] flex items-center justify-center">
                          <Icon className="w-4 h-4" />
                        </div>
                        <span className="text-[10px] font-bold uppercase tracking-[0.12em] text-[#64748B]">
                          {cap.tag}
                        </span>
                      </div>

                      <div>
                        <h3 className="font-headline text-[15px] font-bold text-[#0F172A]">{cap.title}</h3>
                        <p className="text-xs text-[#52606D] mt-1.5 leading-relaxed">{cap.desc}</p>
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Row 3: Full-width Accessibility Banner */}
              <div className="bg-white rounded-2xl border border-[#E4ECE9] px-6 py-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-[0_6px_20px_-10px_rgba(15,23,42,0.04)]">
                <div className="flex items-start sm:items-center gap-4">
                  <div className="w-10 h-10 rounded-xl bg-[#EBF7F5] text-[#146C63] flex items-center justify-center shrink-0">
                    <Users className="w-[18px] h-[18px]" />
                  </div>
                  <div>
                    <h3 className="font-headline text-[15px] font-bold text-[#0F172A]">Accessible experience</h3>
                    <p className="text-xs sm:text-[13px] text-[#52606D] mt-0.5">
                      Designed for patients, caregivers, and people who prefer speaking over typing.
                    </p>
                  </div>
                </div>

                <span className="self-start sm:self-center px-3 py-1 rounded-full bg-[#EBF7F5] text-[#146C63] text-[10px] font-bold uppercase tracking-[0.12em] shrink-0">
                  Inclusive Design
                </span>
              </div>
            </div>
          </div>
        </section>

        {/* ========================================================= */}
        {/* 5. HEALTHCARE ACCESS — GUIDED CARE PATHWAY                */}
        {/* ========================================================= */}
        <section id="healthcare-access" className="bg-white border-t border-[#EFF4F2] py-20 lg:py-24">
          <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-8">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-14 items-center">
              {/* Left Copy */}
              <div className="lg:col-span-5 space-y-5">
                <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-[#146C63]">Healthcare Access</p>
                <h2 className="font-headline text-2xl sm:text-3xl lg:text-[34px] font-bold tracking-tight text-[#0F172A] leading-[1.15]">
                  From a simple conversation to healthcare access.
                </h2>
                <p className="text-sm sm:text-[15px] text-[#52606D] leading-relaxed">
                  Start by sharing your concern. When you are ready, explore hospitals and available appointment options
                  through Arogya Setu.
                </p>

                <div className="pt-1">
                  <Link
                    to="/dashboard"
                    className="inline-flex items-center gap-2 bg-[#146C63] hover:bg-[#0F5951] text-white px-5 py-3 rounded-[11px] text-sm font-semibold shadow-sm active:scale-[0.98] transition-all"
                  >
                    <span>Explore Healthcare Access</span>
                    <ArrowRight className="w-4 h-4" />
                  </Link>
                </div>
              </div>

              {/* Right Guided Care Pathway Card */}
              <div className="lg:col-span-7">
                <div className="bg-white rounded-[24px] p-4 sm:p-5 border border-[#E4ECE9] shadow-[0_22px_50px_-15px_rgba(15,23,42,0.08)]">
                  <div className="rounded-[16px] overflow-hidden aspect-[16/9] bg-[#EEF4F2]">
                    <img
                      src="/clinic-consultation.jpg"
                      alt="Doctor consulting calmly with a patient in a sunlit clinic"
                      className="w-full h-full object-cover object-center"
                    />
                  </div>

                  <div className="flex items-center justify-between pt-4 pb-3 px-1">
                    <div>
                      <h3 className="font-headline text-sm font-bold text-[#0F172A]">Guided Care Pathway</h3>
                      <p className="text-[11px] text-[#64748B]">Voice-to-Clinic Workflow</p>
                    </div>
                    <div className="w-8 h-8 rounded-full bg-[#EBF7F5] text-[#146C63] flex items-center justify-center">
                      <ShieldCheck className="w-4 h-4" />
                    </div>
                  </div>

                  {/* Vertical Pathway List */}
                  <div className="relative space-y-2.5">
                    <div
                      aria-hidden="true"
                      className="absolute left-[14px] top-6 bottom-6 w-px bg-[#DCE8E5]"
                    />

                    {PATHWAY_STEPS.map((item) => {
                      const isFinalStep = item.step === 3;
                      const rowContent = (
                        <>
                          <span
                            className={`relative z-10 w-7 h-7 rounded-full flex items-center justify-center text-[11px] font-bold shrink-0 transition-colors ${isFinalStep
                              ? "bg-[#146C63] text-white shadow-sm"
                              : "bg-white border border-[#D4E2DF] text-[#146C63]"
                              }`}
                          >
                            {isFinalStep ? <Building2 className="w-3.5 h-3.5" /> : item.step}
                          </span>
                          <div className="min-w-0 flex-1">
                            <p className="text-xs font-bold text-[#0F172A]">{item.title}</p>
                            <p className="text-[11px] text-[#64748B] mt-0.5">{item.desc}</p>
                          </div>
                        </>
                      );

                      const sharedRowClasses = `flex items-center gap-3.5 p-3 rounded-xl border transition-colors ${isFinalStep
                        ? "bg-[#F4FAF8] border-[#CBE5DF] hover:border-[#146C63]/50"
                        : "bg-[#FAFCFB] border-[#EDF2F0] hover:border-[#D4E2DF]"
                        }`;

                      if (item.action === "directory") {
                        return (
                          <Link key={item.step} to="/appointment" className={sharedRowClasses}>
                            {rowContent}
                          </Link>
                        );
                      }

                      return (
                        <button
                          key={item.step}
                          type="button"
                          onClick={handleStartVoiceAI}
                          className={`${sharedRowClasses} w-full text-left cursor-pointer`}
                        >
                          {rowContent}
                        </button>
                      );
                    })}
                  </div>

                  <div className="mt-3.5 pt-3 border-t border-[#F0F5F3] px-1 flex items-center gap-2 text-[11px] text-[#64748B]">
                    <CheckCircle2 className="w-3.5 h-3.5 text-[#146C63] shrink-0" />
                    <span>Every booking requires your explicit confirmation</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ========================================================= */}
        {/* 6. SAFETY & TRUST                                         */}
        {/* ========================================================= */}
        <section id="safety" className="bg-[#FAFCFB] border-t border-[#EFF4F2] py-20 lg:py-24">
          <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-8">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-14 items-start">
              {/* Left Column */}
              <div className="lg:col-span-5 space-y-3">
                <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-[#146C63]">Safety &amp; Trust</p>
                <h2 className="font-headline text-2xl sm:text-3xl lg:text-[34px] font-bold tracking-tight text-[#0F172A] leading-[1.15]">
                  Designed with care. Built around your safety.
                </h2>
                <p className="text-sm sm:text-[15px] text-[#52606D] leading-relaxed pt-1">
                  Clear boundaries and patient control are built into every step of the experience.
                </p>
              </div>

              {/* Right Column — Guardrail Card */}
              <div className="lg:col-span-7">
                <div className="bg-white rounded-2xl border border-[#E4ECE9] divide-y divide-[#F0F5F3] shadow-[0_8px_28px_-12px_rgba(15,23,42,0.05)]">
                  {SAFETY_ITEMS.map((item) => {
                    const Icon = item.icon;
                    return (
                      <div key={item.text} className="px-5 py-4 flex items-center gap-3.5">
                        <div className="w-8 h-8 rounded-lg bg-[#EBF7F5] text-[#146C63] flex items-center justify-center shrink-0">
                          <Icon className="w-4 h-4" />
                        </div>
                        <p className="text-xs sm:text-[13px] font-medium text-[#1E293B]">{item.text}</p>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ========================================================= */}
        {/* 7. CLOSING CALL TO ACTION                                 */}
        {/* ========================================================= */}
        <section className="bg-[#EBF7F5] border-t border-[#DCECE8] py-20 lg:py-24 px-4 sm:px-6 text-center">
          <div className="max-w-xl mx-auto space-y-5">
            <h2 className="font-headline text-3xl sm:text-[38px] font-bold tracking-tight text-[#0F172A] leading-[1.15]">
              Healthcare access begins with being heard.
            </h2>
            <p className="text-sm sm:text-[15px] text-[#4A5D5A] max-w-md mx-auto leading-relaxed">
              Speak in the language you are comfortable with. Take the next step at your own pace.
            </p>

            <div className="pt-1">
              <button
                type="button"
                onClick={handleStartVoiceAI}
                className="inline-flex items-center gap-2 bg-[#146C63] hover:bg-[#0F5951] text-white px-6 py-3 rounded-[11px] text-sm font-semibold shadow-sm active:scale-[0.98] transition-all cursor-pointer"
              >
                <Mic className="w-4 h-4" />
                <span>Start Talking</span>
              </button>
            </div>

            <p className="text-xs text-[#52606D]">मराठी · हिन्दी · English</p>
          </div>
        </section>
      </main>

      {/* ========================================================= */}
      {/* 8. FOOTER                                                 */}
      {/* ========================================================= */}
      <footer className="bg-[#0F172A] text-slate-300">
        <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-8 pt-14 pb-8">
          <div className="grid grid-cols-1 md:grid-cols-12 gap-10">
            {/* Brand Column */}
            <div className="md:col-span-5 space-y-3.5">
              <div className="flex items-center gap-2.5">
                <img
                  src="/app-icon.png"
                  alt="Arogya Setu"
                  className="w-8 h-8 rounded-lg object-contain bg-white p-0.5 shrink-0"
                />
                <span className="font-headline text-base font-bold text-white tracking-tight">Arogya Setu</span>
              </div>

              <p className="text-xs text-slate-400 leading-relaxed max-w-xs">
                Voice-first healthcare access in Marathi, Hindi and English. Share your concerns, review your summary,
                and access care.
              </p>

              <p className="text-[11px] text-slate-500 pt-0.5">मराठी · हिन्दी · English</p>
            </div>

            {/* Navigation Column */}
            <div className="md:col-span-3 space-y-3">
              <h4 className="text-[10px] font-bold uppercase tracking-[0.16em] text-slate-400">Navigation</h4>
              <ul className="space-y-2 text-xs text-slate-300">
                {NAV_ITEMS.map((item) => (
                  <li key={item.href}>
                    <a href={item.href} className="hover:text-white transition-colors">
                      {item.label}
                    </a>
                  </li>
                ))}
              </ul>
            </div>

            {/* Get Started Column */}
            <div className="md:col-span-4 space-y-3.5">
              <h4 className="text-[10px] font-bold uppercase tracking-[0.16em] text-slate-400">Get Started</h4>
              <div>
                <button
                  type="button"
                  onClick={handleStartVoiceAI}
                  className="inline-flex items-center gap-2 bg-[#146C63] hover:bg-[#198278] text-white px-4 py-2.5 rounded-[10px] text-xs font-semibold shadow-sm active:scale-[0.98] transition-all cursor-pointer"
                >
                  <Mic className="w-3.5 h-3.5" />
                  <span>Start Talking</span>
                </button>
              </div>
              <p className="text-[11px] text-slate-400 leading-relaxed">
                Arogya Setu supports patient intake and healthcare appointment access. It does not provide medical
                diagnosis or prescriptions.
              </p>
            </div>
          </div>

          <div className="mt-10 pt-6 border-t border-slate-800 flex flex-col sm:flex-row items-center justify-between gap-3 text-[11px] text-slate-500">
            <p>© 2026 Arogya Setu</p>
            <p>मराठी · हिन्दी · English</p>
          </div>
        </div>
      </footer>

      <ConversationalModal
        isOpen={isVoiceModalOpen}
        onClose={handleCloseVoiceAI}
        status={conversationalVoice.status}
        transcript={conversationalVoice.transcript}
        audioLevel={conversationalVoice.audioLevel}
        engine={conversationalVoice.engine}
        ttsEngine={conversationalVoice.ttsEngine}
        language={voiceLanguage}
        detectedLanguage={conversationalVoice.detectedLanguage}
        lastLatencyMs={conversationalVoice.lastLatencyMs}
        isMuted={conversationalVoice.isMuted}
        voicePreference={conversationalVoice.voicePreference}
        onVoicePreferenceChange={conversationalVoice.setVoicePreference}
        onToggleMute={conversationalVoice.toggleMute}
        onReplayTurn={(text, lang) => conversationalVoice.speakResponse(text, lang)}
        onSendQuickPrompt={(text, lang) => conversationalVoice.submitTextPrompt(text, lang)}
        onConfirmClinicSummary={conversationalVoice.confirmAndSendToClinic}
        onRefreshHandoff={conversationalVoice.refreshClinicHandoff}
        turns={conversationalVoice.turns}
        micError={conversationalVoice.micError}
        silenceHint={conversationalVoice.silenceHint}
        isEmergency={conversationalVoice.isEmergency}
        emergencyFacility={conversationalVoice.emergencyFacility}
        intakeSummary={conversationalVoice.intakeSummary}
        clinicHandoff={conversationalVoice.clinicHandoff}
        isProcessingLocked={conversationalVoice.isProcessingLocked}
        groqConfigured={conversationalVoice.groqConfigured}
        onLanguageChange={(nextLang) => {
          setVoiceLanguage(nextLang);
          if (conversationalVoice.isSessionActive) {
            conversationalVoice.updateLanguageMidSession(nextLang);
          }
        }}
        onBargeIn={conversationalVoice.bargeIn}
        onTriggerFinish={conversationalVoice.triggerFinishSpeech}
        onRetryMic={() => conversationalVoice.startConversation(voiceLanguage, false)}
      />
    </div>
  );
};

export default Landing;
