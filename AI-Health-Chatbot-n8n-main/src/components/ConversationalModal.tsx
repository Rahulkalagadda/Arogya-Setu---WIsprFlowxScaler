import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Mic,
  MicOff,
  Volume2,
  VolumeX,
  X,
  Sparkles,
  Globe,
  RefreshCw,
  Send,
  AlertTriangle,
  RotateCcw,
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
  ExternalLink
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
  { lang: 'hi', label: 'हिन्दी', text: 'मेरे बेटे को कल से तेज बुखार और सर दर्द है, डॉक्टर को दिखाना है' },
  { lang: 'mr', label: 'मराठी', text: 'मला कालपासून ताप आणि सर्दी आहे, क्लिनिकला दाखवायचे आहे' },
  { lang: 'te', label: 'తెలుగు', text: 'నాకు నిన్నటి నుండి జ్వరం మరియు దగ్గు ఉంది, డాక్టర్‌ను కలవాలి' },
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
  const [pulseScale, setPulseScale] = useState(1);
  const [animTick, setAnimTick] = useState(0);
  const [quickInput, setQuickInput] = useState('');
  const [isSendingClinic, setIsSendingClinic] = useState(false);
  const turnsEndRef = useRef<HTMLDivElement>(null);

  const isSpeakingPhase = status === 'speaking' || status === 'greeting';

  useEffect(() => {
    if (isMuted) {
      setPulseScale(1);
    } else if (status === 'listening') {
      const scale = 1 + Math.min(0.45, (audioLevel / 100) * 0.45);
      setPulseScale(scale);
    } else if (isSpeakingPhase) {
      setPulseScale(1.1);
    } else {
      setPulseScale(1);
    }
  }, [audioLevel, isMuted, isSpeakingPhase, status]);

  useEffect(() => {
    if (!isSpeakingPhase && status !== 'processing') return;
    const interval = setInterval(() => {
      setAnimTick((t) => (t + 1) % 1000);
    }, 85);
    return () => clearInterval(interval);
  }, [isSpeakingPhase, status]);

  useEffect(() => {
    turnsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [turns, transcript, clinicHandoff]);

  // Keyboard shortcuts: Esc closes modal, Space interrupts AI playback (<150ms) or sends when listening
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

  if (!isOpen) return null;

  const effectiveLangCode = detectedLanguage && detectedLanguage !== 'auto' ? detectedLanguage : language;
  const activeVoiceLabel =
    voicePreference === 'indian_male'
      ? 'Male Calm (Prabhat / Madhur / Manohar)'
      : ttsEngine.includes('svara')
        ? 'Svara Indic Neural Voice'
        : 'Female Warm (Neerja / Swara / Aarohi / Shruti)';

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

  const showStarterChips = Boolean((micError || turns.length <= 1) && onSendQuickPrompt);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="SevaSetu Awaaz Voice AI"
      className="fixed inset-0 z-[500] flex items-center justify-center sm:p-4 bg-slate-950/95 backdrop-blur-2xl animate-in fade-in duration-150"
    >
      <div className="relative w-full h-full sm:h-auto sm:max-h-[94vh] max-w-4xl bg-gradient-to-b from-slate-900/95 via-slate-900/95 to-slate-950/95 border border-slate-800/90 sm:rounded-[28px] shadow-2xl shadow-black/70 flex flex-col overflow-hidden">
        {/* Ambient Background Glows */}
        <div
          className={`pointer-events-none absolute -top-24 left-1/2 -translate-x-1/2 w-[28rem] h-56 rounded-full blur-3xl transition-colors duration-500 ${
            isEmergency
              ? 'bg-red-500/20'
              : status === 'listening'
                ? 'bg-emerald-500/15'
                : isSpeakingPhase
                  ? 'bg-cyan-500/15'
                  : status === 'processing'
                    ? 'bg-amber-500/15'
                    : 'bg-slate-700/10'
          }`}
        />

        {/* 1. Top Bar: status dot, language badge, latency timer (<2.5s), Female/Male toggle, language selector, close */}
        <div className="relative z-10 px-4 sm:px-6 py-3.5 border-b border-slate-800/80 flex flex-wrap items-center justify-between gap-2.5 bg-slate-900/70 backdrop-blur-md">
          <div className="flex items-center gap-3">
            <div className="relative flex h-3 w-3 shrink-0" title={`Status: ${status}`}>
              {!isMuted && status !== 'idle' && (
                <span
                  className={`animate-ping absolute inline-flex h-full w-full rounded-full opacity-75 ${
                    isEmergency
                      ? 'bg-red-400'
                      : status === 'listening'
                        ? 'bg-emerald-400'
                        : isSpeakingPhase
                          ? 'bg-cyan-400'
                          : 'bg-amber-400'
                  }`}
                />
              )}
              <span
                className={`relative inline-flex rounded-full h-3 w-3 ${
                  isEmergency
                    ? 'bg-red-500'
                    : isMuted
                      ? 'bg-slate-500'
                      : status === 'listening'
                        ? 'bg-emerald-500'
                        : isSpeakingPhase
                          ? 'bg-cyan-500'
                          : status === 'processing'
                            ? 'bg-amber-500'
                            : 'bg-slate-500'
                }`}
              />
            </div>

            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h2 className="text-sm sm:text-base font-bold text-white tracking-tight">
                  SevaSetu Awaaz
                </h2>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                  {effectiveLangCode && effectiveLangCode !== 'auto'
                    ? SHORT_LANG_MAP[effectiveLangCode] || effectiveLangCode
                    : 'Auto-Detect'}
                </span>
                {lastLatencyMs !== null && lastLatencyMs !== undefined && (
                  <span
                    className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold border ${
                      lastLatencyMs <= 2500
                        ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
                        : 'bg-slate-800 text-slate-300 border-slate-700'
                    }`}
                    title="End-to-end turn latency (target < 2.5s)"
                  >
                    <Gauge className="w-2.5 h-2.5" />
                    {(lastLatencyMs / 1000).toFixed(1)}s
                  </span>
                )}
              </div>
              <p className="text-[11px] text-slate-400 mt-0.5">{activeVoiceLabel}</p>
            </div>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            {onVoicePreferenceChange && (
              <div className="inline-flex items-center bg-slate-800/90 p-0.5 rounded-xl border border-slate-700/80">
                {[
                  { id: 'auto', label: 'Female Warm' },
                  { id: 'indian_male', label: 'Male Calm' }
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => onVoicePreferenceChange(opt.id)}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold transition-all ${
                      voicePreference === opt.id
                        ? 'bg-gradient-to-r from-emerald-500 to-teal-500 text-slate-950 shadow-sm'
                        : 'text-slate-300 hover:text-white'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            )}

            <div className="relative inline-flex items-center">
              <Globe className="w-3.5 h-3.5 text-teal-400 absolute left-2.5 pointer-events-none" />
              <select
                value={language}
                onChange={(e) => onLanguageChange(e.target.value)}
                aria-label="Select Indian Language"
                className="appearance-none bg-slate-800/90 text-slate-100 text-xs font-medium pl-8 pr-7 py-1.5 rounded-xl border border-slate-700/80 hover:border-teal-500/50 focus:outline-none focus:ring-2 focus:ring-teal-500/40 cursor-pointer transition-all"
              >
                {INDIAN_LANGUAGE_OPTIONS.map((opt) => (
                  <option key={opt.code} value={opt.code} className="bg-slate-900 text-slate-100">
                    {opt.code === 'auto' ? 'Auto-Detect (13 Indic + EN-IN)' : `${opt.native} — ${opt.english}`}
                  </option>
                ))}
              </select>
              <ChevronDown className="w-3.5 h-3.5 text-slate-400 absolute right-2 pointer-events-none" />
            </div>

            <button
              type="button"
              onClick={onClose}
              aria-label="Close Voice AI"
              className="p-2 text-slate-400 hover:text-white bg-slate-800/80 hover:bg-slate-700 rounded-xl transition-all"
              title="Close Voice Mode (Esc)"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Key-Not-Set Notice (when running without GROQ_API_KEY) */}
        {!groqConfigured && (
          <div className="mx-4 sm:mx-6 mt-3 bg-amber-500/10 border border-amber-500/35 rounded-2xl px-3.5 py-2.5 flex items-center gap-2 text-amber-200 text-xs z-10">
            <AlertTriangle className="w-4 h-4 shrink-0 text-amber-400" />
            <span>
              <strong>GROQ_API_KEY not set</strong> — running in keyless mode (108 emergency detection, phonetic normalization &amp; clinic summary handoff remain active).
            </span>
          </div>
        )}

        {/* Mic Blocked / Retry Mic Banner */}
        {micError && (
          <div className="mx-4 sm:mx-6 mt-3 bg-red-500/10 border border-red-500/35 rounded-2xl p-3 flex items-center justify-between gap-3 z-10">
            <div className="flex items-center gap-2 text-red-200 text-xs">
              <AlertTriangle className="w-4 h-4 shrink-0 text-red-400" />
              <span>{micError}</span>
            </div>
            {onRetryMic && (
              <button
                type="button"
                onClick={onRetryMic}
                className="px-3 py-1.5 bg-red-600 hover:bg-red-500 text-white text-xs font-semibold rounded-xl shrink-0 transition-all"
              >
                Retry Mic
              </button>
            )}
          </div>
        )}

        {/* Emergency 108 SOS Banner */}
        {isEmergency && (
          <div className="mx-4 sm:mx-6 mt-3 bg-red-600/20 border-2 border-red-500/70 rounded-2xl p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 z-10 animate-pulse">
            <div className="flex items-start gap-2.5 text-red-100">
              <AlertTriangle className="w-5 h-5 text-red-400 shrink-0 mt-0.5" />
              <div className="text-xs space-y-0.5">
                <p className="font-bold uppercase tracking-wider text-red-300">
                  Emergency Danger Sign — Call 108 Now
                </p>
                <p className="text-red-100/90">
                  {emergencyFacility
                    ? `Nearest Emergency Center: ${emergencyFacility.name} (${emergencyFacility.district || 'Local'})`
                    : 'Stop intake and dial 108 immediately for free 24x7 ambulance dispatch.'}
                </p>
              </div>
            </div>
            <a
              href="tel:108"
              className="px-4 py-2 bg-red-600 hover:bg-red-500 text-white text-xs font-bold rounded-xl flex items-center justify-center gap-1.5 shrink-0 shadow-lg"
            >
              <PhoneCall className="w-3.5 h-3.5" />
              Call 108 Now
            </a>
          </div>
        )}

        {/* 2. Center Interactive Voice Stage: Glowing Orb + 18 Harmonic Bars + Live Caption Strip */}
        <div className="relative z-10 px-4 sm:px-6 pt-4 pb-2.5 flex flex-col items-center shrink-0">
          <div className="relative flex items-center justify-center h-28 w-28 sm:h-32 sm:w-32">
            {/* Outer Breathing Glow */}
            <div
              style={{ transform: `scale(${pulseScale * 1.38})` }}
              className={`absolute inset-0 rounded-full transition-transform duration-100 opacity-25 blur-xl ${
                isEmergency
                  ? 'bg-red-500'
                  : isMuted
                    ? 'bg-slate-700'
                    : status === 'listening'
                      ? 'bg-emerald-500'
                      : isSpeakingPhase
                        ? 'bg-cyan-400'
                        : status === 'processing'
                          ? 'bg-amber-400'
                          : 'bg-slate-700'
              }`}
            />
            <div
              style={{ transform: `scale(${pulseScale * 1.15})` }}
              className={`absolute inset-1.5 rounded-full transition-transform duration-100 opacity-35 ${
                isEmergency
                  ? 'bg-gradient-to-tr from-red-500 to-rose-500'
                  : isMuted
                    ? 'bg-slate-800'
                    : status === 'listening'
                      ? 'bg-gradient-to-tr from-emerald-500 to-teal-400'
                      : isSpeakingPhase
                        ? 'bg-gradient-to-tr from-cyan-400 to-blue-500'
                        : status === 'processing'
                          ? 'bg-gradient-to-tr from-amber-400 to-orange-500'
                          : 'bg-slate-800'
              }`}
            />

            {/* Primary Interactive Orb Button */}
            <button
              type="button"
              onClick={() => {
                if (isSpeakingPhase) {
                  onBargeIn();
                } else if (isMuted && onToggleMute) {
                  onToggleMute();
                } else if (status === 'listening' && !isProcessingLocked) {
                  onTriggerFinish();
                }
              }}
              className={`relative h-22 w-22 sm:h-24 sm:w-24 rounded-full flex flex-col items-center justify-center shadow-2xl transition-all active:scale-95 cursor-pointer ${
                isEmergency
                  ? 'bg-gradient-to-br from-red-600 to-rose-700 text-white shadow-red-500/40 ring-4 ring-red-400/30'
                  : isMuted
                    ? 'bg-slate-800 text-slate-300 ring-4 ring-slate-700/70 hover:bg-slate-700'
                    : status === 'listening'
                      ? 'bg-gradient-to-br from-emerald-500 to-teal-600 text-white shadow-emerald-500/30 ring-4 ring-emerald-400/30'
                      : isSpeakingPhase
                        ? 'bg-gradient-to-br from-cyan-500 to-blue-600 text-white shadow-cyan-500/30 ring-4 ring-cyan-400/30'
                        : status === 'processing'
                          ? 'bg-gradient-to-br from-amber-500 to-orange-600 text-white shadow-amber-500/30 ring-4 ring-amber-400/30'
                          : 'bg-slate-800 text-slate-300 ring-4 ring-slate-700/50'
              }`}
              title={
                isSpeakingPhase
                  ? 'Tap to Interrupt & Speak'
                  : status === 'listening'
                    ? 'Tap to Send Now'
                    : isMuted
                      ? 'Tap to Resume Microphone'
                      : 'Voice Assistant Ready'
              }
            >
              {isMuted ? (
                <>
                  <MicOff className="w-6 h-6 text-slate-300" />
                  <span className="text-[10px] font-bold tracking-wider mt-1 uppercase">Paused</span>
                </>
              ) : status === 'listening' ? (
                <>
                  <Mic className="w-6 h-6" />
                  <span className="text-[10px] font-bold tracking-wider mt-1 uppercase">Listening</span>
                </>
              ) : isSpeakingPhase ? (
                <>
                  <Volume2 className="w-6 h-6 animate-pulse" />
                  <span className="text-[10px] font-bold tracking-wider mt-1 uppercase">
                    {status === 'greeting' ? 'Greeting' : 'Speaking'}
                  </span>
                </>
              ) : status === 'processing' ? (
                <>
                  <RefreshCw className="w-6 h-6 animate-spin" />
                  <span className="text-[10px] font-bold tracking-wider mt-1 uppercase">Thinking</span>
                </>
              ) : (
                <>
                  <Sparkles className="w-6 h-6 text-teal-400 animate-pulse" />
                  <span className="text-[10px] font-bold tracking-wider mt-1 uppercase">
                    {status === 'connecting' ? 'Connecting' : 'Ready'}
                  </span>
                </>
              )}
            </button>
          </div>

          {/* 18 Harmonic Amplitude Bars */}
          <div className="flex items-center justify-center gap-1.5 h-6 mt-2.5" aria-label="Voice harmonic bars">
            {[...Array(18)].map((_, i) => {
              const barHeight = isMuted
                ? 4
                : status === 'listening'
                  ? Math.max(4, Math.min(24, Math.abs(Math.sin((i + 1) * 0.65)) * (audioLevel * 0.34) + audioLevel * 0.14))
                  : isSpeakingPhase
                    ? Math.max(5, Math.round((Math.sin(animTick * 0.48 + i * 0.6) * 0.5 + 0.5) * 18 + 5))
                    : status === 'processing'
                      ? Math.max(4, Math.round((Math.sin(animTick * 0.35 + i * 0.5) * 0.5 + 0.5) * 10 + 4))
                      : 4;

              return (
                <span
                  key={i}
                  style={{ height: `${barHeight}px` }}
                  className={`w-1 rounded-full transition-all duration-75 ${
                    isEmergency
                      ? 'bg-red-400'
                      : isMuted
                        ? 'bg-slate-700'
                        : status === 'listening'
                          ? 'bg-emerald-400'
                          : isSpeakingPhase
                            ? 'bg-cyan-400'
                            : status === 'processing'
                              ? 'bg-amber-400/80'
                              : 'bg-slate-700'
                  }`}
                />
              );
            })}
          </div>

          {/* Tap to Interrupt button visible right on cyan speaking wave */}
          {isSpeakingPhase && (
            <button
              type="button"
              onClick={onBargeIn}
              className="mt-2 px-3.5 py-1 rounded-full bg-cyan-500/20 hover:bg-cyan-500/30 border border-cyan-400/50 text-cyan-200 text-xs font-semibold flex items-center gap-1.5 transition-all active:scale-95"
            >
              <VolumeX className="w-3.5 h-3.5" />
              Tap to Interrupt
            </button>
          )}

          {/* Live Caption Status Strip */}
          <div className="mt-1.5 min-h-[22px] text-center max-w-xl px-3">
            {isMuted ? (
              <p className="text-xs text-slate-400">
                Microphone paused. Tap the orb or Resume Mic below when ready to speak.
              </p>
            ) : silenceHint && status === 'listening' ? (
              <p className="text-xs sm:text-sm text-amber-300 font-medium animate-in fade-in">
                {silenceHint}
              </p>
            ) : status === 'listening' ? (
              <p className="text-xs sm:text-sm text-emerald-200 font-medium">
                {transcript || `Speak naturally in ${LANG_LABEL_MAP[language] || 'any Indian language'}…`}
              </p>
            ) : status === 'processing' ? (
              <p className="text-xs sm:text-sm text-amber-300 font-medium">
                Understanding your symptoms &amp; preparing response…
              </p>
            ) : isSpeakingPhase ? (
              <p className="text-xs text-cyan-300 font-medium">
                Speaking in {SHORT_LANG_MAP[effectiveLangCode] || 'Indian Voice'} — tap orb or press Space to interrupt
              </p>
            ) : micError ? (
              <p className="text-xs text-slate-400">
                Use the starter chips or text box below, or allow mic and tap Retry Mic.
              </p>
            ) : null}
          </div>
        </div>

        {/* 3. Scrollable Chat History + Clinic Intake Summary Card + Starter Chips */}
        <div className="relative z-10 mx-4 sm:mx-6 bg-slate-950/65 border border-slate-800/80 rounded-2xl p-3.5 sm:p-4 flex-1 min-h-[150px] overflow-y-auto space-y-3">
          {turns.map((turn) => (
            <div
              key={turn.id}
              className={`flex flex-col ${turn.role === 'user' ? 'items-end' : 'items-start'}`}
            >
              <div className="flex items-center gap-2 mb-1 px-1">
                <span
                  className={`text-[10px] font-bold uppercase tracking-wider ${
                    turn.isEmergency
                      ? 'text-red-400'
                      : turn.role === 'user'
                        ? 'text-emerald-400'
                        : 'text-cyan-400'
                  }`}
                >
                  {turn.role === 'user' ? 'You' : 'SevaSetu AI'}
                </span>
                {turn.language && (
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700/70">
                    {SHORT_LANG_MAP[turn.language] || turn.language}
                  </span>
                )}
                {turn.latencyMs !== undefined && (
                  <span className="text-[10px] text-slate-400">
                    {(turn.latencyMs / 1000).toFixed(1)}s
                  </span>
                )}
              </div>

              <div className="flex items-end gap-2 max-w-[92%]">
                <div
                  className={`px-3.5 py-2.5 rounded-2xl text-xs sm:text-sm leading-relaxed ${
                    turn.isEmergency
                      ? 'bg-red-950/70 text-red-100 border border-red-500/50 rounded-tl-xs'
                      : turn.role === 'user'
                        ? 'bg-emerald-600/20 text-emerald-50 border border-emerald-500/30 rounded-tr-xs'
                        : 'bg-slate-800/90 text-slate-100 border border-slate-700/70 rounded-tl-xs'
                  }`}
                >
                  {turn.text}
                </div>

                {turn.role === 'assistant' && onReplayTurn && (
                  <button
                    type="button"
                    onClick={() => onReplayTurn(turn.text, turn.language)}
                    className="p-1.5 rounded-xl bg-slate-800/80 hover:bg-slate-700 text-slate-400 hover:text-cyan-300 border border-slate-700/60 transition-all shrink-0"
                    title="Replay Voice Response"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            </div>
          ))}

          {isSpeakingPhase && !turns.length && lastAssistantText && (
            <p className="text-slate-200 text-xs sm:text-sm leading-relaxed">{lastAssistantText}</p>
          )}

          {/* Clinic-Ready Intake Summary & Receptionist Queue Card */}
          {!isEmergency && (intakeSummary?.ready_for_summary || clinicHandoff) && (
            <div className="mt-2 p-3.5 rounded-2xl bg-gradient-to-r from-slate-900 via-teal-950/40 to-slate-900 border border-teal-500/35 space-y-2.5">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <div className="flex items-center gap-2">
                  <ClipboardCheck className="w-4 h-4 text-teal-400" />
                  <span className="text-xs font-bold text-teal-200 uppercase tracking-wider">
                    Clinic Receptionist Summary (No Diagnosis / No Rx)
                  </span>
                </div>
                <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-teal-500/15 text-teal-300 border border-teal-500/30">
                  {clinicHandoff ? clinicHandoff.status : 'Ready to Confirm'}
                </span>
              </div>

              <p className="text-xs text-slate-200 leading-relaxed">
                {clinicHandoff ? clinicHandoff.patient_summary : intakeSummary?.patient_summary}
              </p>
              <p className="text-[11px] text-slate-400 font-mono">
                {clinicHandoff ? clinicHandoff.receptionist_summary : intakeSummary?.receptionist_summary}
              </p>

              {clinicHandoff?.assigned_slot ? (
                <div className="p-2.5 rounded-xl bg-emerald-500/15 border border-emerald-500/35 flex flex-wrap items-center justify-between gap-2 text-xs text-emerald-200">
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                    <div>
                      <span className="font-bold">
                        Token {clinicHandoff.queue_token} • {clinicHandoff.assigned_slot}
                      </span>
                      <span className="block text-[11px] text-emerald-300/80">
                        <BellRing className="w-3 h-3 inline mr-1" />
                        {clinicHandoff.clinic_name} • Reminder: {clinicHandoff.reminder_label || 'Before visit'}
                      </span>
                    </div>
                  </div>
                  {clinicHandoff.spoken_confirmation && onReplayTurn && (
                    <button
                      type="button"
                      onClick={() => onReplayTurn(clinicHandoff.spoken_confirmation!, clinicHandoff.language)}
                      className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-[11px] font-semibold flex items-center gap-1"
                    >
                      <Volume2 className="w-3 h-3" />
                      Play Confirmation
                    </button>
                  )}
                </div>
              ) : (
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  {!clinicHandoff && onConfirmClinicSummary && (
                    <button
                      type="button"
                      onClick={handleConfirmClinic}
                      disabled={isSendingClinic}
                      className="px-3 py-1.5 rounded-xl bg-teal-500 hover:bg-teal-400 text-slate-950 text-xs font-bold flex items-center gap-1.5 transition-all"
                    >
                      <Building2 className="w-3.5 h-3.5" />
                      {isSendingClinic ? 'Sending…' : 'Confirm & Send to Clinic'}
                    </button>
                  )}
                  {clinicHandoff && onRefreshHandoff && (
                    <button
                      type="button"
                      onClick={onRefreshHandoff}
                      className="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-cyan-300 border border-cyan-500/30 text-xs font-semibold flex items-center gap-1.5"
                    >
                      <Clock className="w-3.5 h-3.5" />
                      Check Slot Confirmation
                    </button>
                  )}
                  <Link
                    to="/receptionist"
                    target="_blank"
                    className="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-xs font-semibold flex items-center gap-1.5"
                  >
                    <ExternalLink className="w-3.5 h-3.5" />
                    Receptionist Desk
                  </Link>
                </div>
              )}
            </div>
          )}

          {/* 4 Clickable Indian Starter Chips (shown initially AND whenever mic is blocked) */}
          {showStarterChips && (
            <div className="pt-2 border-t border-slate-800/70">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-2">
                {micError
                  ? 'Tap any Indian starter prompt below (hands-free voice fallback):'
                  : 'Speak naturally or tap a quick Indian consultation prompt:'}
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                {STARTER_PROMPTS.map((chip) => (
                  <button
                    key={chip.lang}
                    type="button"
                    disabled={isProcessingLocked || status === 'processing'}
                    onClick={() => onSendQuickPrompt?.(chip.text, chip.lang)}
                    className="text-left px-3 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-800 hover:border-teal-500/40 disabled:opacity-50 transition-all flex items-center justify-between gap-2 group"
                  >
                    <span className="text-xs text-slate-200 truncate">{chip.text}</span>
                    <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-slate-800 text-teal-300 shrink-0">
                      {chip.label}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}

          <div ref={turnsEndRef} />
        </div>

        {/* 4. Bottom Dock: text input, Pause Mic, Send / Interrupt, End Call */}
        <div className="relative z-10 px-4 sm:px-6 py-3.5 space-y-2.5 bg-slate-950/85 border-t border-slate-800/80 mt-2.5">
          {onSendQuickPrompt && (
            <form onSubmit={handleSubmitQuickInput} className="flex items-center gap-2">
              <div className="relative flex-1">
                <MessageCircle className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  value={quickInput}
                  onChange={(e) => setQuickInput(e.target.value)}
                  placeholder="Type in Hindi, Marathi, Telugu, Hinglish, or Indian English…"
                  className="w-full bg-slate-900 text-slate-100 placeholder:text-slate-500 text-xs sm:text-sm pl-9 pr-3 py-2 rounded-xl border border-slate-800 focus:outline-none focus:border-teal-500/60 transition-all"
                />
              </div>
              <button
                type="submit"
                disabled={!quickInput.trim() || status === 'processing' || isProcessingLocked}
                className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-teal-600 text-slate-200 hover:text-white disabled:opacity-40 text-xs font-semibold border border-slate-700 transition-all flex items-center gap-1.5"
              >
                <Send className="w-3.5 h-3.5" />
                Send
              </button>
            </form>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2">
            {onToggleMute ? (
              <button
                type="button"
                onClick={onToggleMute}
                className={`px-3.5 py-2 rounded-xl text-xs font-semibold border transition-all flex items-center gap-1.5 ${
                  isMuted
                    ? 'bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border-emerald-500/40'
                    : 'bg-slate-800 hover:bg-slate-700 text-slate-200 border-slate-700'
                }`}
              >
                {isMuted ? <Mic className="w-3.5 h-3.5" /> : <MicOff className="w-3.5 h-3.5 text-amber-400" />}
                {isMuted ? 'Resume Mic' : 'Pause Mic'}
              </button>
            ) : (
              <div />
            )}

            <div className="flex items-center gap-2">
              {isSpeakingPhase && (
                <button
                  type="button"
                  onClick={onBargeIn}
                  className="px-4 py-2 bg-cyan-600/20 hover:bg-cyan-600/30 text-cyan-200 text-xs font-semibold rounded-xl border border-cyan-500/40 transition-all flex items-center gap-1.5"
                >
                  <VolumeX className="w-3.5 h-3.5" />
                  Tap to Interrupt
                </button>
              )}

              {status === 'listening' && !isMuted && (
                <button
                  type="button"
                  disabled={isProcessingLocked}
                  onClick={onTriggerFinish}
                  className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-xs font-bold rounded-xl shadow-lg shadow-emerald-600/25 transition-all flex items-center gap-1.5"
                >
                  <Send className="w-3.5 h-3.5" />
                  Send Now
                </button>
              )}

              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2 bg-red-500/15 hover:bg-red-500/25 text-red-300 text-xs font-semibold rounded-xl border border-red-500/30 transition-all flex items-center gap-1.5"
              >
                <PhoneOff className="w-3.5 h-3.5" />
                End Call
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
