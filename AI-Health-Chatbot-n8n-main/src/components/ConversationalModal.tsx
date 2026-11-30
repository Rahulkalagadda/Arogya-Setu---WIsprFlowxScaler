import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Mic,
  MicOff,
  Volume2,
  VolumeX,
  X,
  Globe,
  Send,
  AlertTriangle,
  Gauge,
  PhoneOff,
  PhoneCall,
  ChevronDown,
  MessageCircle,
  ClipboardCheck,
  CheckCircle2,
  Building2,
  BellRing,
  Clock,
  ExternalLink,
  ShieldCheck,
  ArrowRight,
  Loader2
} from 'lucide-react';
import {
  ClinicHandoffRecord,
  ConversationalStatus,
  IntakeSummary,
  VoiceTurn
} from '../hooks/useConversationalVoice';

interface ConversationalModalProps {
  isOpen: boolean;
  onClose: () => void;
  status: ConversationalStatus;
  transcript: string;
  audioLevel: number;
  engine: string;
  ttsEngine: string;
  language: string;
  detectedLanguage?: string;
  lastLatencyMs?: number | null;
  isMuted?: boolean;
  voicePreference?: string;
  turns?: VoiceTurn[];
  micError?: string | null;
  silenceHint?: string | null;
  isEmergency?: boolean;
  emergencyFacility?: any;
  intakeSummary?: IntakeSummary | null;
  clinicHandoff?: ClinicHandoffRecord | null;
  isProcessingLocked?: boolean;
  groqConfigured?: boolean;
  onLanguageChange: (lang: string) => void;
  onVoicePreferenceChange?: (pref: string) => void;
  onToggleMute?: () => void;
  onReplayTurn?: (text: string, lang?: string) => void;
  onSendQuickPrompt?: (text: string, lang?: string) => void;
  onConfirmClinicSummary?: () => void;
  onRefreshHandoff?: () => void;
  onBargeIn: () => void;
  onTriggerFinish: () => void;
  onRetryMic?: () => void;
  lastAssistantText?: string;
}

export const INDIAN_LANGUAGE_OPTIONS: Array<{ code: string; native: string; english: string }> = [
  { code: 'auto', native: 'Auto-Detect', english: 'All Indic' },
  { code: 'hi', native: 'हिन्दी', english: 'Hindi' },
  { code: 'mr', native: 'मराठी', english: 'Marathi' },
  { code: 'te', native: 'తెలుగు', english: 'Telugu' },
  { code: 'ta', native: 'தமிழ்', english: 'Tamil' },
  { code: 'bn', native: 'বাংলা', english: 'Bengali' },
  { code: 'gu', native: 'ગુજરાતી', english: 'Gujarati' },
  { code: 'kn', native: 'ಕನ್ನಡ', english: 'Kannada' },
  { code: 'ml', native: 'മലയാളം', english: 'Malayalam' },
  { code: 'pa', native: 'ਪੰਜਾਬੀ', english: 'Punjabi' },
  { code: 'or', native: 'ଓଡ଼ିଆ', english: 'Odia' },
  { code: 'ur', native: 'اردو', english: 'Urdu' },
  { code: 'as', native: 'অসমীয়া', english: 'Assamese' },
  { code: 'en', native: 'English IN', english: 'Indian English' }
];

const STARTER_PROMPTS = [
  { lang: 'hi', label: 'हिन्दी', text: 'मेरे बेटे को कल से तेज बुखार है, घर पर क्या देखभाल करूँ?' },
  { lang: 'mr', label: 'मराठी', text: 'मला कालपासून ताप आणि सर्दी आहे, काय काळजी घ्यावी?' },
  { lang: 'te', label: 'తెలుగు', text: 'నాకు నిన్నటి నుండి జ్వరం మరియు దగ్గు ఉంది, ఏం చేయాలి?' },
  { lang: 'en', label: 'English IN', text: 'Mujhe kal se high fever hai, can I take Dolo 650?' }
];

const LANG_LABEL_MAP: Record<string, string> = INDIAN_LANGUAGE_OPTIONS.reduce(
  (acc, item) => ({ ...acc, [item.code]: `${item.native} (${item.english})` }),
  {} as Record<string, string>
);

const SHORT_LANG_MAP: Record<string, string> = INDIAN_LANGUAGE_OPTIONS.reduce(
  (acc, item) => ({ ...acc, [item.code]: item.native }),
  {} as Record<string, string>
);

type StageKey = 'emergency' | 'muted' | 'listening' | 'speaking' | 'processing' | 'idle';

interface StageStyle {
  label: string;
  cue: string;
  dotBg: string;
  pillClass: string;
  orbBg: string;
  orbRing: string;
  barBg: string;
}

const STAGE_STYLES: Record<StageKey, StageStyle> = {
  emergency: {
    label: 'Emergency 108',
    cue: 'Call 108',
    dotBg: 'bg-red-600',
    pillClass: 'bg-red-50 text-red-700 border-red-200',
    orbBg: 'bg-red-600 hover:bg-red-700 shadow-red-600/20',
    orbRing: 'ring-red-100',
    barBg: 'bg-red-500'
  },
  muted: {
    label: 'Mic Paused',
    cue: 'Paused',
    dotBg: 'bg-slate-400',
    pillClass: 'bg-slate-100 text-slate-600 border-slate-200',
    orbBg: 'bg-slate-600 hover:bg-slate-700 shadow-slate-500/15',
    orbRing: 'ring-slate-200',
    barBg: 'bg-slate-300'
  },
  listening: {
    label: 'Listening',
    cue: 'Listening',
    dotBg: 'bg-teal-600',
    pillClass: 'bg-teal-50 text-teal-700 border-teal-200',
    orbBg: 'bg-teal-600 hover:bg-teal-700 shadow-teal-600/20',
    orbRing: 'ring-teal-100',
    barBg: 'bg-teal-600'
  },
  speaking: {
    label: 'Speaking',
    cue: 'Tap to Stop',
    dotBg: 'bg-blue-600',
    pillClass: 'bg-blue-50 text-blue-700 border-blue-200',
    orbBg: 'bg-blue-600 hover:bg-blue-700 shadow-blue-600/20',
    orbRing: 'ring-blue-100',
    barBg: 'bg-blue-600'
  },
  processing: {
    label: 'Understanding',
    cue: 'Thinking',
    dotBg: 'bg-amber-500',
    pillClass: 'bg-amber-50 text-amber-700 border-amber-200',
    orbBg: 'bg-amber-500 shadow-amber-500/20',
    orbRing: 'ring-amber-100',
    barBg: 'bg-amber-500'
  },
  idle: {
    label: 'Ready',
    cue: 'Ready',
    dotBg: 'bg-slate-400',
    pillClass: 'bg-slate-100 text-slate-700 border-slate-200',
    orbBg: 'bg-slate-800 hover:bg-slate-900 shadow-slate-700/15',
    orbRing: 'ring-slate-200',
    barBg: 'bg-slate-400'
  }
};

const HARMONIC_BAR_COUNT = 18;

const JOURNEY_STEPS = [
  { id: 'speak', label: 'Speak symptoms' },
  { id: 'clarify', label: 'Add details & age' },
  { id: 'review', label: 'Review summary' },
  { id: 'slot', label: 'Clinic queue slot' }
] as const;

function getActiveJourneyStep(
  turnsCount: number,
  intakeSummary?: IntakeSummary | null,
  clinicHandoff?: ClinicHandoffRecord | null
): number {
  if (clinicHandoff) return 3;
  if (intakeSummary?.ready_for_summary) return 2;
  if (turnsCount >= 1) return 1;
  return 0;
}

export const ConversationalModal: React.FC<ConversationalModalProps> = ({
  isOpen,
  onClose,
  status,
  transcript,
  audioLevel,
  ttsEngine,
  language,
  detectedLanguage,
  lastLatencyMs,
  isMuted = false,
  voicePreference = 'auto',
  turns = [],
  micError,
  silenceHint,
  isEmergency = false,
  emergencyFacility,
  intakeSummary,
  clinicHandoff,
  isProcessingLocked = false,
  groqConfigured = true,
  onLanguageChange,
  onVoicePreferenceChange,
  onToggleMute,
  onReplayTurn,
  onSendQuickPrompt,
  onConfirmClinicSummary,
  onRefreshHandoff,
  onBargeIn,
  onTriggerFinish,
  onRetryMic,
  lastAssistantText
}) => {
  const [animPhase, setAnimPhase] = useState(0);
  const [smoothedLevel, setSmoothedLevel] = useState(0);
  const [quickInput, setQuickInput] = useState('');
  const [isSendingClinic, setIsSendingClinic] = useState(false);

  const turnsEndRef = useRef<HTMLDivElement>(null);
  const audioLevelRef = useRef(audioLevel);
  audioLevelRef.current = audioLevel;

  const isSpeakingPhase = status === 'speaking' || status === 'greeting';

  const stageKey: StageKey = isEmergency
    ? 'emergency'
    : isMuted
      ? 'muted'
      : status === 'listening'
        ? 'listening'
        : isSpeakingPhase
          ? 'speaking'
          : status === 'processing'
            ? 'processing'
            : 'idle';

  const style = STAGE_STYLES[stageKey];

  // Smooth 60fps acoustic damping for waveform and mic level indicator
  useEffect(() => {
    if (!isOpen) return;
    let rafId = 0;
    let lastTime = performance.now();

    const step = (now: number) => {
      const dt = Math.min(0.05, (now - lastTime) / 1000);
      lastTime = now;

      const targetLevel = isMuted || status !== 'listening' ? 0 : audioLevelRef.current;
      setSmoothedLevel((prev) => prev + (targetLevel - prev) * Math.min(1, dt * 14));

      if (!isMuted && (isSpeakingPhase || status === 'processing' || status === 'listening')) {
        const speed = isSpeakingPhase ? 5.6 : status === 'processing' ? 4.0 : 2.5;
        setAnimPhase((p) => (p + dt * speed) % (Math.PI * 200));
      }
      rafId = requestAnimationFrame(step);
    };

    rafId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(rafId);
  }, [isMuted, isOpen, isSpeakingPhase, status]);

  useEffect(() => {
    turnsEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [turns, transcript, clinicHandoff]);

  // Keyboard shortcuts: Esc closes modal, Space interrupts playback (<150ms) or sends when listening
  useEffect(() => {
    if (!isOpen) return;
    const handleKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName?.toLowerCase();
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
      } else if (e.code === 'Space' && tag !== 'input' && tag !== 'textarea' && tag !== 'select') {
        e.preventDefault();
        if (isSpeakingPhase) onBargeIn();
        else if (status === 'listening' && !isProcessingLocked) onTriggerFinish();
      }
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [isOpen, isProcessingLocked, isSpeakingPhase, onBargeIn, onClose, onTriggerFinish, status]);

  const orbDynamicScale = useMemo(() => {
    if (isMuted) return 1;
    if (status === 'listening') return 1 + Math.min(0.14, (smoothedLevel / 100) * 0.16);
    if (isSpeakingPhase) return 1.03 + Math.sin(animPhase * 1.2) * 0.02;
    return 1;
  }, [animPhase, isMuted, isSpeakingPhase, smoothedLevel, status]);

  if (!isOpen) return null;

  const effectiveLangCode = detectedLanguage && detectedLanguage !== 'auto' ? detectedLanguage : language;
  const effectiveLangNative =
    effectiveLangCode && effectiveLangCode !== 'auto'
      ? SHORT_LANG_MAP[effectiveLangCode] || effectiveLangCode
      : 'Auto-Detect';

  const activeVoiceLabel =
    voicePreference === 'indian_male'
      ? 'Male Calm Voice'
      : ttsEngine.includes('svara')
        ? 'Svara Indic Voice'
        : 'Female Warm Voice';

  const activeStepIdx = getActiveJourneyStep(turns.length, intakeSummary, clinicHandoff);
  const showAppointmentFlow = Boolean(!isEmergency && (intakeSummary?.appointment_requested || clinicHandoff));
  const showClinicCard = Boolean(
    !isEmergency && ((intakeSummary?.appointment_requested && intakeSummary?.ready_for_summary) || clinicHandoff)
  );
  const showStarterChips = Boolean((micError || turns.length <= 1) && onSendQuickPrompt);

  const liveCaption = isMuted
    ? 'Microphone paused. Tap Resume Mic when you are ready to speak.'
    : silenceHint && status === 'listening'
      ? silenceHint
      : status === 'listening'
        ? transcript || `Speak naturally in ${LANG_LABEL_MAP[language] || 'any Indian language'}…`
        : status === 'processing'
          ? 'Understanding your message and preparing a short reply…'
          : isSpeakingPhase
            ? lastAssistantText || `Speaking in ${effectiveLangNative} — tap to interrupt anytime`
            : micError
              ? 'Mic blocked. Tap any sample prompt below or type directly.'
              : 'Connecting voice assistant…';

  const handleSubmitQuickInput = (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickInput.trim() || !onSendQuickPrompt || isProcessingLocked || status === 'processing') return;
    onSendQuickPrompt(quickInput.trim(), language);
    setQuickInput('');
  };

  const handleConfirmClinic = async () => {
    if (!onConfirmClinicSummary || isSendingClinic) return;
    setIsSendingClinic(true);
    try {
      await onConfirmClinicSummary();
    } finally {
      setIsSendingClinic(false);
    }
  };

  const handleOrbAction = () => {
    if (isSpeakingPhase) {
      onBargeIn();
    } else if (isMuted && onToggleMute) {
      onToggleMute();
    } else if (status === 'listening' && !isProcessingLocked) {
      onTriggerFinish();
    }
  };

  const renderMicIcon = (sizeClass: string) => {
    if (isMuted) return <MicOff className={sizeClass} />;
    if (status === 'processing') return <Loader2 className={`${sizeClass} animate-spin`} />;
    if (isSpeakingPhase) return <Volume2 className={sizeClass} />;
    return <Mic className={sizeClass} />;
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="SevaSetu Awaaz Voice AI"
      className="fixed inset-0 z-[500] flex items-center justify-center md:p-4 lg:p-6 bg-slate-900/55 backdrop-blur-sm animate-in fade-in duration-150"
    >
      <div className="relative w-full h-[100dvh] md:h-[88vh] md:max-h-[780px] max-w-5xl bg-slate-50 md:rounded-2xl md:border md:border-slate-200 shadow-2xl flex flex-col overflow-hidden">
        {/* 1. Clean Clinical Top Header */}
        <header className="shrink-0 bg-white border-b border-slate-200 px-3.5 sm:px-5 py-3 flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex items-center gap-2.5 min-w-0">
            <span className="relative flex h-2.5 w-2.5 shrink-0" title={`Status: ${status}`}>
              {!isMuted && status !== 'idle' && (
                <span className={`animate-ping absolute inline-flex h-full w-full rounded-full opacity-60 ${style.dotBg}`} />
              )}
              <span className={`relative inline-flex rounded-full h-2.5 w-2.5 ${style.dotBg}`} />
            </span>

            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <h2 className="text-sm sm:text-base font-bold text-slate-900 tracking-tight">
                  SevaSetu Awaaz
                </h2>
                <span className={`px-2 py-0.5 rounded-md text-[11px] font-semibold border ${style.pillClass}`}>
                  {status === 'connecting' ? 'Connecting' : style.label}
                </span>
                <span className="px-2 py-0.5 rounded-md text-[11px] font-semibold bg-slate-100 text-slate-700 border border-slate-200">
                  {effectiveLangNative}
                </span>
                {lastLatencyMs !== null && lastLatencyMs !== undefined && (
                  <span
                    className="hidden sm:inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium bg-slate-100 text-slate-600 border border-slate-200 tabular-nums"
                    title="Response latency"
                  >
                    <Gauge className="w-3 h-3 text-teal-600" />
                    {(lastLatencyMs / 1000).toFixed(1)}s
                  </span>
                )}
              </div>
              <p className="hidden sm:block text-[11px] text-slate-500 mt-0.5">{activeVoiceLabel}</p>
            </div>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            {onVoicePreferenceChange && (
              <div
                className="inline-flex items-center bg-slate-100 p-0.5 rounded-lg border border-slate-200"
                role="group"
                aria-label="Voice Persona"
              >
                {[
                  { id: 'auto', short: 'Female', full: 'Female Warm' },
                  { id: 'indian_male', short: 'Male', full: 'Male Calm' }
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => onVoicePreferenceChange(opt.id)}
                    className={`px-2.5 py-1.5 rounded-md text-[11px] font-semibold transition-all cursor-pointer ${
                      voicePreference === opt.id
                        ? 'bg-white text-teal-700 shadow-xs border border-slate-200/80'
                        : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    <span className="sm:hidden">{opt.short}</span>
                    <span className="hidden sm:inline">{opt.full}</span>
                  </button>
                ))}
              </div>
            )}

            <div className="relative inline-flex items-center">
              <Globe className="w-3.5 h-3.5 text-teal-600 absolute left-2.5 pointer-events-none" />
              <select
                value={language}
                onChange={(e) => onLanguageChange(e.target.value)}
                aria-label="Select Indian Language"
                className="appearance-none bg-white hover:bg-slate-50 text-slate-800 text-xs font-medium pl-8 pr-7 py-1.5 rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-teal-500/30 focus:border-teal-500 cursor-pointer transition-all"
              >
                {INDIAN_LANGUAGE_OPTIONS.map((opt) => (
                  <option key={opt.code} value={opt.code}>
                    {opt.code === 'auto' ? 'Auto-Detect (13 Indic)' : `${opt.native} — ${opt.english}`}
                  </option>
                ))}
              </select>
              <ChevronDown className="w-3.5 h-3.5 text-slate-400 absolute right-2 pointer-events-none" />
            </div>

            <button
              type="button"
              onClick={onClose}
              aria-label="Close Voice AI"
              className="p-2 text-slate-500 hover:text-slate-900 bg-slate-100 hover:bg-slate-200 rounded-lg transition-colors active:scale-95 cursor-pointer"
              title="Close Voice Mode (Esc)"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </header>

        {/* System / Safety Banners */}
        {(!groqConfigured || micError || isEmergency) && (
          <div className="shrink-0 px-3.5 sm:px-5 pt-2.5 space-y-2 bg-slate-50">
            {!groqConfigured && (
              <div className="bg-amber-50 border border-amber-200 rounded-xl px-3.5 py-2 flex items-center gap-2 text-amber-900 text-xs">
                <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600" />
                <span>
                  <strong>GROQ_API_KEY not set</strong> — keyless mode active (108 emergency guardrails, phonetic cleanup &amp; clinic summary handoff remain active).
                </span>
              </div>
            )}

            {micError && (
              <div className="bg-rose-50 border border-rose-200 rounded-xl px-3.5 py-2.5 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-rose-900 text-xs">
                  <AlertTriangle className="w-4 h-4 shrink-0 text-rose-600" />
                  <span>{micError}</span>
                </div>
                {onRetryMic && (
                  <button
                    type="button"
                    onClick={onRetryMic}
                    className="px-3 py-1.5 bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold rounded-lg shrink-0 transition-colors active:scale-[0.98] cursor-pointer"
                  >
                    Retry Mic
                  </button>
                )}
              </div>
            )}

            {isEmergency && (
              <div className="bg-red-50 border-2 border-red-300 rounded-xl p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
                <div className="flex items-start gap-2.5 text-red-950">
                  <AlertTriangle className="w-5 h-5 text-red-600 shrink-0 mt-0.5" />
                  <div className="text-xs">
                    <p className="font-bold uppercase tracking-wide text-red-700">
                      Emergency Danger Sign — Call 108 Now
                    </p>
                    <p className="text-red-900 mt-0.5">
                      {emergencyFacility
                        ? `Nearest Emergency Center: ${emergencyFacility.name} (${emergencyFacility.district || 'Local'})`
                        : 'Stop consultation and dial 108 immediately for 24×7 ambulance support.'}
                    </p>
                  </div>
                </div>
                <a
                  href="tel:108"
                  className="px-4 py-2 bg-red-600 hover:bg-red-700 text-white text-xs font-bold rounded-lg flex items-center justify-center gap-1.5 shrink-0 shadow-xs transition-colors"
                >
                  <PhoneCall className="w-3.5 h-3.5" />
                  Call 108 Now
                </a>
              </div>
            )}
          </div>
        )}

        {/* 2. Responsive Workspace: Desktop 2-Column Split + Mobile Top Voice Bar & Open Thread */}
        <div className="flex-1 min-h-0 flex flex-col md:flex-row overflow-hidden">
          {/* Voice Control Studio (Compact horizontal bar on mobile, calm sidebar on desktop) */}
          <aside className="shrink-0 md:w-[330px] lg:w-[360px] bg-white md:bg-slate-50 border-b md:border-b-0 md:border-r border-slate-200 px-3.5 py-3 md:p-5 flex flex-col justify-between gap-3">
            {/* Desktop Appointment Progress (shown ONLY when user requests an appointment/clinic visit) */}
            {showAppointmentFlow ? (
              <div className="hidden md:block bg-white border border-slate-200 rounded-xl p-3 space-y-2 animate-msg-spring">
                <div className="flex items-center justify-between text-[11px] font-semibold text-slate-600">
                  <span>Clinic Visit Progress</span>
                  <span className="inline-flex items-center gap-1 text-teal-700">
                    <ShieldCheck className="w-3.5 h-3.5" />
                    Private
                  </span>
                </div>
                <div className="grid grid-cols-4 gap-1.5">
                  {JOURNEY_STEPS.map((step, idx) => {
                    const done = idx < activeStepIdx;
                    const active = idx === activeStepIdx;
                    return (
                      <div key={step.id} className="space-y-1">
                        <div
                          className={`h-1.5 rounded-full transition-colors duration-300 ${
                            done ? 'bg-teal-600' : active ? 'bg-teal-400' : 'bg-slate-200'
                          }`}
                        />
                        <p
                          className={`text-[10px] leading-tight ${
                            active ? 'font-semibold text-slate-900' : done ? 'text-teal-700 font-medium' : 'text-slate-400'
                          }`}
                        >
                          {step.label}
                        </p>
                      </div>
                    );
                  })}
                </div>
              </div>
            ) : (
              <div className="hidden md:flex items-center justify-between bg-white border border-slate-200 rounded-xl px-3 py-2.5 text-[11px] text-slate-600">
                <span className="inline-flex items-center gap-1.5 font-medium text-slate-700">
                  <ShieldCheck className="w-3.5 h-3.5 text-teal-600 shrink-0" />
                  Natural Health Q&amp;A
                </span>
                <span className="text-slate-400">13 Indian Languages</span>
              </div>
            )}

            {/* Voice Orb + Harmonic Bars + Live Caption */}
            <div className="flex flex-row md:flex-col items-center gap-3.5 md:gap-4 md:my-auto">
              <div className="relative flex items-center justify-center shrink-0">
                {status === 'listening' && !isMuted && !isEmergency && (
                  <span className="absolute inset-0 rounded-full border-2 border-teal-400/50 animate-clinical-ripple pointer-events-none" />
                )}
                <button
                  type="button"
                  onClick={handleOrbAction}
                  style={{ transform: `scale(${orbDynamicScale})` }}
                  title={isSpeakingPhase ? 'Tap to Interrupt' : status === 'listening' ? 'Tap to Send Now' : 'Voice Mic'}
                  aria-label={style.cue}
                  className={`relative h-14 w-14 md:h-24 md:w-24 rounded-full ${style.orbBg} text-white flex flex-col items-center justify-center shadow-lg ring-4 ${style.orbRing} transition-[transform,background-color] duration-150 active:scale-95 cursor-pointer select-none`}
                >
                  {renderMicIcon('w-5 h-5 md:w-7 md:h-7')}
                  <span className="hidden md:block text-[10px] font-bold uppercase tracking-wider mt-1">
                    {style.cue}
                  </span>
                </button>
              </div>

              {/* Acoustic Bars + Readable Caption */}
              <div className="flex-1 min-w-0 md:w-full flex flex-col md:items-center gap-1.5 md:gap-3">
                {/* 18 Smooth Equalizer Bars */}
                <div
                  className="flex items-center md:justify-center gap-1 h-5 md:h-7"
                  aria-label="Voice harmonic bars"
                >
                  {[...Array(HARMONIC_BAR_COUNT)].map((_, i) => {
                    const centerDist = Math.abs(i - (HARMONIC_BAR_COUNT - 1) / 2) / ((HARMONIC_BAR_COUNT - 1) / 2);
                    const envelope = Math.max(0.26, 1 - centerDist * 0.72);
                    let scaleY = 0.2;
                    if (!isMuted) {
                      if (status === 'listening') {
                        const voiceEnergy = Math.min(1, smoothedLevel / 52);
                        const organic = 0.35 + 0.65 * Math.abs(Math.sin(animPhase * 1.05 + i * 0.6));
                        scaleY = Math.max(0.2, Math.min(1, (0.18 + voiceEnergy * 0.85 * organic) * envelope));
                      } else if (isSpeakingPhase) {
                        scaleY = Math.max(0.24, (0.42 + 0.54 * Math.sin(animPhase * 1.3 + i * 0.55)) * envelope);
                      } else if (status === 'processing') {
                        scaleY = Math.max(0.2, (0.35 + 0.4 * Math.sin(animPhase + i * 0.45)) * envelope);
                      }
                    }
                    return (
                      <span
                        key={i}
                        style={{ transform: `scaleY(${scaleY.toFixed(3)})` }}
                        className={`w-1 h-5 md:h-7 origin-center rounded-full ${style.barBg} transition-colors duration-200`}
                      />
                    );
                  })}
                </div>

                {/* Live Caption Box */}
                <div className="w-full md:bg-white md:border md:border-slate-200 md:rounded-xl md:p-3 md:min-h-[68px] md:flex md:items-center md:justify-center md:text-center">
                  <p
                    className={`text-xs sm:text-sm leading-snug font-medium line-clamp-2 md:line-clamp-3 ${
                      silenceHint && status === 'listening'
                        ? 'text-amber-700'
                        : isSpeakingPhase
                          ? 'text-blue-800'
                          : status === 'listening'
                            ? 'text-slate-800'
                            : 'text-slate-500'
                    }`}
                  >
                    {liveCaption}
                  </p>
                </div>
              </div>

              {/* Mobile quick Interrupt chip right beside caption when AI speaks */}
              {isSpeakingPhase && (
                <button
                  type="button"
                  onClick={onBargeIn}
                  className="md:hidden px-3 py-2 rounded-lg bg-blue-50 hover:bg-blue-100 text-blue-700 border border-blue-200 text-xs font-semibold flex items-center gap-1 shrink-0 active:scale-95 cursor-pointer"
                >
                  <VolumeX className="w-3.5 h-3.5" />
                  <span>Stop</span>
                </button>
              )}
            </div>

            {/* Desktop Voice Call Action Controls */}
            <div className="hidden md:flex flex-col gap-2 pt-2 border-t border-slate-200/80">
              {isSpeakingPhase && (
                <button
                  type="button"
                  onClick={onBargeIn}
                  className="w-full py-2.5 px-4 bg-blue-50 hover:bg-blue-100 text-blue-700 text-xs font-semibold rounded-xl border border-blue-200 transition-colors flex items-center justify-center gap-2 cursor-pointer active:scale-[0.99]"
                >
                  <VolumeX className="w-4 h-4" />
                  <span>Tap to Interrupt</span>
                  <kbd className="px-1.5 py-0.5 bg-white border border-blue-200 rounded text-[10px] font-mono text-blue-600">
                    Space
                  </kbd>
                </button>
              )}

              {status === 'listening' && !isMuted && (
                <button
                  type="button"
                  disabled={isProcessingLocked}
                  onClick={onTriggerFinish}
                  className="w-full py-2.5 px-4 bg-teal-600 hover:bg-teal-700 disabled:opacity-50 text-white text-xs font-semibold rounded-xl shadow-xs transition-colors flex items-center justify-center gap-2 cursor-pointer active:scale-[0.99]"
                >
                  <Send className="w-3.5 h-3.5" />
                  <span>Send Now</span>
                  <kbd className="px-1.5 py-0.5 bg-teal-700/70 rounded text-[10px] font-mono text-teal-50">
                    Space
                  </kbd>
                </button>
              )}

              <div className="grid grid-cols-2 gap-2">
                {onToggleMute ? (
                  <button
                    type="button"
                    onClick={onToggleMute}
                    className={`py-2.5 px-3 rounded-xl text-xs font-semibold border transition-colors flex items-center justify-center gap-1.5 cursor-pointer active:scale-[0.98] ${
                      isMuted
                        ? 'bg-teal-50 hover:bg-teal-100 text-teal-800 border-teal-300'
                        : 'bg-white hover:bg-slate-100 text-slate-700 border-slate-200'
                    }`}
                  >
                    {isMuted ? <Mic className="w-3.5 h-3.5 text-teal-600" /> : <MicOff className="w-3.5 h-3.5 text-amber-600" />}
                    <span>{isMuted ? 'Resume Mic' : 'Pause Mic'}</span>
                  </button>
                ) : (
                  <div />
                )}

                <button
                  type="button"
                  onClick={onClose}
                  className="py-2.5 px-3 bg-white hover:bg-rose-50 text-rose-700 text-xs font-semibold rounded-xl border border-rose-200 transition-colors flex items-center justify-center gap-1.5 cursor-pointer active:scale-[0.98]"
                >
                  <PhoneOff className="w-3.5 h-3.5" />
                  <span>End Call</span>
                </button>
              </div>
            </div>
          </aside>

          {/* Right Panel: Conversation History + OPD Summary + Bottom Type Dock */}
          <div className="flex-1 min-h-0 flex flex-col bg-white overflow-hidden">
            {/* Scrollable Messages & Cards */}
            <div className="flex-1 min-h-0 overflow-y-auto p-3.5 sm:p-5 space-y-4 awaaz-scrollbar">
              {turns.map((turn) => {
                const isUser = turn.role === 'user';
                return (
                  <div
                    key={turn.id}
                    className={`flex flex-col animate-msg-spring ${isUser ? 'items-end' : 'items-start'}`}
                  >
                    <div className="flex items-center gap-2 mb-1 px-0.5">
                      <span
                        className={`text-[11px] font-semibold ${
                          turn.isEmergency
                            ? 'text-red-700'
                            : isUser
                              ? 'text-teal-700'
                              : 'text-slate-600'
                        }`}
                      >
                        {isUser ? 'You' : 'SevaSetu AI'}
                      </span>
                      {turn.language && (
                        <span className="text-[10px] font-medium px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 border border-slate-200">
                          {SHORT_LANG_MAP[turn.language] || turn.language}
                        </span>
                      )}
                      {turn.latencyMs !== undefined && (
                        <span className="text-[10px] text-slate-400 tabular-nums">
                          {(turn.latencyMs / 1000).toFixed(1)}s
                        </span>
                      )}
                    </div>

                    <div className={`flex flex-col sm:flex-row sm:items-end gap-2 max-w-[92%] ${isUser ? 'items-end' : 'items-start'}`}>
                      <div
                        className={`px-3.5 py-2.5 rounded-2xl text-xs sm:text-sm leading-relaxed ${
                          turn.isEmergency
                            ? 'bg-red-50 text-red-950 border border-red-200 rounded-tl-xs'
                            : isUser
                              ? 'bg-teal-600 text-white rounded-tr-xs shadow-xs'
                              : 'bg-slate-100 text-slate-800 border border-slate-200/80 rounded-tl-xs'
                        }`}
                      >
                        {turn.text}
                      </div>

                      {!isUser && onReplayTurn && (
                        <button
                          type="button"
                          onClick={() => onReplayTurn(turn.text, turn.language)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-white hover:bg-slate-50 text-slate-600 hover:text-teal-700 border border-slate-200 text-[11px] font-medium transition-colors shrink-0 active:scale-95 cursor-pointer"
                          title="Replay Voice Response"
                        >
                          <Volume2 className="w-3.5 h-3.5" />
                          <span>Replay</span>
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}

              {isSpeakingPhase && !turns.length && lastAssistantText && (
                <div className="p-3.5 rounded-2xl bg-slate-100 border border-slate-200 text-slate-800 text-xs sm:text-sm leading-relaxed">
                  {lastAssistantText}
                </div>
              )}

              {/* Clinic-Ready Intake Summary & OPD Queue Card (ONLY when user asks for clinic/appointment) */}
              {showClinicCard && (
                <div className="p-4 rounded-2xl bg-teal-50/50 border border-teal-200 space-y-3 animate-msg-spring">
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <div className="flex items-center gap-2">
                      <ClipboardCheck className="w-4 h-4 text-teal-700 shrink-0" />
                      <div>
                        <h3 className="text-xs font-bold text-slate-900 uppercase tracking-wide">
                          Clinic Receptionist Summary
                        </h3>
                        <p className="text-[11px] text-slate-500">
                          Prepared for clinic staff • Never diagnoses or prescribes
                        </p>
                      </div>
                    </div>
                    <span className="text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-white text-teal-700 border border-teal-200">
                      {clinicHandoff ? clinicHandoff.status : 'Ready to Confirm'}
                    </span>
                  </div>

                  {intakeSummary && (
                    <div className="flex flex-wrap gap-1.5">
                      <span className="px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-[11px] text-slate-700">
                        Patient: <strong className="text-slate-900">{intakeSummary.patient_label}</strong>
                        {intakeSummary.age ? ` (${intakeSummary.age})` : ''}
                      </span>
                      {intakeSummary.duration && (
                        <span className="px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-[11px] text-slate-700">
                          Duration: <strong className="text-slate-900">{intakeSummary.duration}</strong>
                        </span>
                      )}
                      {!!intakeSummary.verified_allergies?.length && (
                        <span className="px-2.5 py-1 rounded-lg bg-amber-50 border border-amber-200 text-[11px] text-amber-900">
                          Allergies: <strong>{intakeSummary.verified_allergies.join(', ')}</strong>
                        </span>
                      )}
                    </div>
                  )}

                  <p className="text-xs sm:text-sm text-slate-800 leading-relaxed bg-white rounded-xl p-3 border border-slate-200">
                    {clinicHandoff ? clinicHandoff.patient_summary : intakeSummary?.patient_summary}
                  </p>

                  <p className="text-[11px] text-slate-500 font-mono leading-relaxed">
                    {clinicHandoff ? clinicHandoff.receptionist_summary : intakeSummary?.receptionist_summary}
                  </p>

                  {clinicHandoff?.assigned_slot ? (
                    <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 flex flex-wrap items-center justify-between gap-2.5 text-xs text-emerald-950">
                      <div className="flex items-center gap-2.5">
                        <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
                        <div>
                          <span className="font-bold block text-sm">
                            Token {clinicHandoff.queue_token} • {clinicHandoff.assigned_slot}
                          </span>
                          <span className="text-[11px] text-emerald-800 block mt-0.5">
                            <BellRing className="w-3 h-3 inline mr-1" />
                            {clinicHandoff.clinic_name} • Reminder: {clinicHandoff.reminder_label || 'Before visit'}
                          </span>
                        </div>
                      </div>
                      {clinicHandoff.spoken_confirmation && onReplayTurn && (
                        <button
                          type="button"
                          onClick={() => onReplayTurn(clinicHandoff.spoken_confirmation!, clinicHandoff.language)}
                          className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold flex items-center gap-1.5 transition-colors cursor-pointer"
                        >
                          <Volume2 className="w-3.5 h-3.5" />
                          Play Confirmation
                        </button>
                      )}
                    </div>
                  ) : (
                    <div className="flex flex-wrap items-center gap-2">
                      {!clinicHandoff && onConfirmClinicSummary && (
                        <button
                          type="button"
                          onClick={handleConfirmClinic}
                          disabled={isSendingClinic}
                          className="px-4 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold flex items-center gap-1.5 shadow-xs transition-colors active:scale-[0.98] cursor-pointer"
                        >
                          <Building2 className="w-3.5 h-3.5" />
                          {isSendingClinic ? 'Sending…' : 'Confirm & Send to Clinic'}
                        </button>
                      )}
                      {clinicHandoff && onRefreshHandoff && (
                        <button
                          type="button"
                          onClick={onRefreshHandoff}
                          className="px-3.5 py-2 rounded-xl bg-white hover:bg-slate-50 text-teal-700 border border-teal-200 text-xs font-semibold flex items-center gap-1.5 transition-colors cursor-pointer"
                        >
                          <Clock className="w-3.5 h-3.5" />
                          Check Slot Confirmation
                        </button>
                      )}
                      <Link
                        to="/receptionist"
                        target="_blank"
                        className="px-3.5 py-2 rounded-xl bg-white hover:bg-slate-50 text-slate-700 border border-slate-200 text-xs font-semibold flex items-center gap-1.5 transition-colors"
                      >
                        <ExternalLink className="w-3.5 h-3.5" />
                        Receptionist Desk
                      </Link>
                    </div>
                  )}
                </div>
              )}

              {/* 4 Clean Indian Starter Prompts */}
              {showStarterChips && (
                <div className="pt-2 border-t border-slate-100">
                  <p className="text-xs font-semibold text-slate-500 mb-2.5">
                    {micError
                      ? 'Tap a sample below to continue without a microphone:'
                      : 'Speak naturally, or tap an example to try:'}
                  </p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {STARTER_PROMPTS.map((chip) => (
                      <button
                        key={chip.lang}
                        type="button"
                        disabled={isProcessingLocked || status === 'processing'}
                        onClick={() => onSendQuickPrompt?.(chip.text, chip.lang)}
                        className="text-left p-3 rounded-xl bg-slate-50 hover:bg-teal-50/60 border border-slate-200 hover:border-teal-300 disabled:opacity-50 transition-all flex items-start justify-between gap-2 group cursor-pointer active:scale-[0.99]"
                      >
                        <div className="space-y-1 min-w-0">
                          <span className="inline-block text-[10px] font-semibold px-2 py-0.5 rounded-md bg-white text-teal-700 border border-slate-200">
                            {chip.label}
                          </span>
                          <p className="text-xs text-slate-700 leading-relaxed group-hover:text-slate-900">
                            {chip.text}
                          </p>
                        </div>
                        <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-teal-600 group-hover:translate-x-0.5 shrink-0 mt-0.5 transition-all" />
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div ref={turnsEndRef} />
            </div>

            {/* Bottom Input & Mobile Call Controls */}
            <footer className="shrink-0 bg-slate-50 border-t border-slate-200 px-3.5 sm:px-5 py-3 space-y-2.5">
              {onSendQuickPrompt && (
                <form onSubmit={handleSubmitQuickInput} className="flex items-center gap-2">
                  <div className="relative flex-1">
                    <MessageCircle className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                    <input
                      type="text"
                      value={quickInput}
                      onChange={(e) => setQuickInput(e.target.value)}
                      placeholder="Type in Hindi, Marathi, Telugu, Hinglish, or Indian English…"
                      className="w-full bg-white text-slate-900 placeholder:text-slate-400 text-xs sm:text-sm pl-9 pr-3 py-2.5 rounded-xl border border-slate-200 focus:outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 transition-all"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={!quickInput.trim() || status === 'processing' || isProcessingLocked}
                    className="px-4 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 disabled:bg-slate-200 disabled:text-slate-400 text-white text-xs font-semibold transition-colors flex items-center gap-1.5 shadow-2xs active:scale-[0.98] cursor-pointer"
                  >
                    <Send className="w-3.5 h-3.5" />
                    <span>Send</span>
                  </button>
                </form>
              )}

              {/* Mobile-only Thumb Action Row (desktop uses Left Studio panel controls) */}
              <div className="flex md:hidden items-center justify-between gap-2">
                {onToggleMute ? (
                  <button
                    type="button"
                    onClick={onToggleMute}
                    className={`flex-1 py-2 px-3 rounded-xl text-xs font-semibold border transition-colors flex items-center justify-center gap-1.5 cursor-pointer ${
                      isMuted
                        ? 'bg-teal-50 text-teal-800 border-teal-300'
                        : 'bg-white text-slate-700 border-slate-200'
                    }`}
                  >
                    {isMuted ? <Mic className="w-3.5 h-3.5 text-teal-600" /> : <MicOff className="w-3.5 h-3.5 text-amber-600" />}
                    <span>{isMuted ? 'Resume Mic' : 'Pause Mic'}</span>
                  </button>
                ) : (
                  <div />
                )}

                {status === 'listening' && !isMuted && (
                  <button
                    type="button"
                    disabled={isProcessingLocked}
                    onClick={onTriggerFinish}
                    className="flex-1 py-2 px-3 bg-teal-600 hover:bg-teal-700 disabled:opacity-50 text-white text-xs font-semibold rounded-xl transition-colors flex items-center justify-center gap-1.5 cursor-pointer"
                  >
                    <Send className="w-3.5 h-3.5" />
                    <span>Send Now</span>
                  </button>
                )}

                <button
                  type="button"
                  onClick={onClose}
                  className="py-2 px-3.5 bg-white hover:bg-rose-50 text-rose-700 text-xs font-semibold rounded-xl border border-rose-200 transition-colors flex items-center justify-center gap-1.5 cursor-pointer"
                >
                  <PhoneOff className="w-3.5 h-3.5" />
                  <span>End</span>
                </button>
              </div>
            </footer>
          </div>
        </div>
      </div>
    </div>
  );
};
