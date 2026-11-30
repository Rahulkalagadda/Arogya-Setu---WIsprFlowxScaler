import { useState, useRef, useCallback, useEffect } from 'react';
import { chatService, voiceService } from '../services/api';
import { toast } from 'sonner';
import {
  clearActiveAudioElement,
  setActiveAudioElement,
  stopAllSpokenAudio,
} from '../utils/audioPlaybackManager';

export type ConversationalStatus =
  | 'idle'
  | 'connecting'
  | 'greeting'
  | 'listening'
  | 'processing'
  | 'speaking';

export interface VoiceTurn {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  language?: string;
  latencyMs?: number;
  isEmergency?: boolean;
  timestamp: Date;
}

export interface IntakeSummary {
  appointment_requested?: boolean;
  patient_label: string;
  age?: string | null;
  chief_complaints: string;
  symptoms_list?: string[];
  duration?: string | null;
  medications_mentioned?: string;
  verified_allergies?: string[];
  session_history?: string[];
  missing_fields?: string[];
  intake_stage?: string;
  ready_for_summary?: boolean;
  patient_summary: string;
  receptionist_summary: string;
}

export interface ClinicHandoffRecord {
  id: string;
  session_id: string;
  status: string;
  patient_label: string;
  patient_age?: string | null;
  language: string;
  chief_complaints: string;
  duration?: string | null;
  patient_summary: string;
  receptionist_summary: string;
  queue_token?: string | null;
  assigned_slot?: string | null;
  clinic_name?: string | null;
  spoken_confirmation?: string | null;
  reminder_label?: string | null;
}

export interface VoiceAIResponseResult {
  text: string;
  cleanedMessage?: string;
  detectedLanguage?: string;
  isEmergency?: boolean;
  emergencyFacility?: any;
  intakeSummary?: IntakeSummary | null;
  clinicHandoff?: ClinicHandoffRecord | null;
  ttsAudioB64?: string | null;
  ttsContentType?: string | null;
  ttsEngine?: string | null;
}

interface UseConversationalVoiceProps {
  language?: string;
  userId?: string;
  onTranscriptComplete?: (text: string) => void | Promise<void>;
  onAIResponseRequest?: (
    userPrompt: string,
    activeLanguage: string,
    sessionId: string,
    styleHint?: string | null
  ) => Promise<string | VoiceAIResponseResult | null | void>;
  autoRestartListeningAfterSpeaking?: boolean;
}

const AWAAZ_GREETING_EN_HI =
  'Namaste! Main Arogya Setu hoon. Aaj kaise madad kar sakti hoon?';

const WELCOME_GREETINGS: Record<string, string> = {
  auto: AWAAZ_GREETING_EN_HI,
  hi: 'नमस्ते! मैं आरोग्य सेतु हूँ। बताइए, आज क्या मदद करूँ?',
  mr: 'नमस्कार! मी आरोग्य सेतू आहे. बोला, आज कशी मदत करू?',
  te: 'నమస్కారం! నేను ఆరోగ్య సేతు. చెప్పండి, ఈ రోజు ఎలా సహాయం చేయగలను?',
  ta: 'வணக்கம்! நான் ஆரோக்கிய சேது. உங்கள் அறிகுறிகளைச் சொல்லுங்கள், மருத்துவமனைக்குத் தேவையான சுருக்கத்தைத் தயார் செய்கிறேன்.',
  bn: 'নমস্কার! আমি আরোগ্য সেতু। আপনার বা পরিবারের উপসর্গগুলো বলুন, আমি ক্লিনিকের জন্য স্পষ্ট সারাংশ তৈরি করে দেব।',
  gu: 'નમસ્તે! હું આરોગ્ય સેતુ છું. તમારા લક્ષણો જણાવો, હું ક્લિનિક માટે સ્પષ્ટ સારાંશ તૈયાર કરીશ.',
  kn: 'ನಮಸ್ಕಾರ! ನಾನು ಆರೋಗ್ಯ ಸೇತು. ನಿಮ್ಮ ರೋಗಲಕ್ಷಣಗಳನ್ನು ತಿಳಿಸಿ, ಕ್ಲಿನಿಕ್‌ಗಾಗಿ ಸ್ಪಷ್ಟ ವಿವರಗಳನ್ನು ಸಿದ್ಧಪಡಿಸುತ್ತೇನೆ.',
  ml: 'നമസ്കാരം! ഞാൻ ആരോഗ്യ സേതു ആണ്. നിങ്ങളുടെ ലക്ഷണങ്ങൾ പറയൂ, ക്ലിനിക്കിലേക്ക് വ്യക്തമായ വിവരങ്ങൾ തയ്യാറാക്കാം.',
  pa: 'ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਮੈਂ ਆਰੋਗਿਆ ਸੇਤੂ ਹਾਂ। ਆਪਣੇ ਲੱਛਣ ਦੱਸੋ, ਮੈਂ ਕਲੀਨਿਕ ਲਈ ਸਾਫ਼ ਜਾਣਕਾਰੀ ਤਿਆਰ ਕਰਾਂਗੀ।',
  or: 'ନମସ୍କାର! ମୁଁ ଆରୋଗ୍ୟ ସେତୁ। ଆପଣଙ୍କ ଲକ୍ଷଣ କୁହନ୍ତୁ, ମୁଁ କ୍ଲିନିକ୍ ପାଇଁ ସ୍ପଷ୍ଟ ସାରାଂଶ ପ୍ରସ୍ତুত କରିବି।',
  ur: 'آداب! میں آروگیہ سیتو ہوں۔ اپنی علامات بتائیے، میں کلینک کے لیے واضح خلاصہ تیار کر دوں گی۔',
  as: 'নমস্কাৰ! মই আৰোগ্য সেতু। আপোনাৰ লক্ষণবোৰ কওক, মই ক্লিনিকৰ বাবে স্পষ্ট সাৰাংশ প্ৰস্তুত কৰিম।',
  en: AWAAZ_GREETING_EN_HI,
};

const INDIC_SPEECH_LOCALES: Record<string, string> = {
  hi: 'hi-IN',
  mr: 'mr-IN',
  te: 'te-IN',
  ta: 'ta-IN',
  bn: 'bn-IN',
  gu: 'gu-IN',
  kn: 'kn-IN',
  ml: 'ml-IN',
  pa: 'pa-IN',
  or: 'or-IN',
  ur: 'ur-IN',
  as: 'as-IN',
  en: 'en-IN',
};

const LANG_NAME_MAP: Record<string, string> = {
  auto: 'Auto',
  en: 'English',
  hi: 'Hindi',
  mr: 'Marathi',
  te: 'Telugu',
  ta: 'Tamil',
  bn: 'Bengali',
  gu: 'Gujarati',
  kn: 'Kannada',
  ml: 'Malayalam',
  pa: 'Punjabi',
  ur: 'Urdu',
  or: 'Odia',
  as: 'Assamese',
};

// Resamples audio buffer from hardware sample rate (e.g. 48kHz / 44.1kHz) to 16kHz Mono Int16 PCM
function downsampleTo16k(buffer: Float32Array, inputSampleRate: number): Int16Array {
  if (inputSampleRate === 16000) {
    const result = new Int16Array(buffer.length);
    for (let i = 0; i < buffer.length; i++) {
      const s = Math.max(-1, Math.min(1, buffer[i]));
      result[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    return result;
  }

  const ratio = inputSampleRate / 16000;
  const newLength = Math.round(buffer.length / ratio);
  const result = new Int16Array(newLength);

  for (let i = 0; i < newLength; i++) {
    const start = Math.floor(i * ratio);
    const end = Math.min(buffer.length, Math.floor((i + 1) * ratio));
    let sum = 0;
    let count = 0;
    for (let j = start; j < end; j++) {
      sum += buffer[j];
      count++;
    }
    const avg = count > 0 ? sum / count : 0;
    const s = Math.max(-1, Math.min(1, avg));
    result[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  return result;
}

function isStrictIndianBrowserVoice(voice: SpeechSynthesisVoice): boolean {
  const lang = (voice.lang || '').toLowerCase();
  const name = (voice.name || '').toLowerCase();
  if (lang.includes('-us') || lang.includes('-gb') || lang.includes('-au')) {
    return false;
  }
  if (/\b(us|uk|british|american|david|zira|mark|samantha|daniel|karen)\b/i.test(name)) {
    return false;
  }
  return (
    lang.includes('-in') ||
    /india|indian|neerja|swara|prabhat|aarohi|shruti|madhur|manohar|mohan|pallavi|tanishaa|dhwani|sapna|sobhana|gul|salman|heera|ravi|rishi|veena|lekha|kalpana|hemant|हिन्दी|मराठी|తెలుగు/i.test(
      name
    )
  );
}

export const useConversationalVoice = ({
  language = 'auto',
  userId = 'guest_patient',
  onTranscriptComplete,
  onAIResponseRequest,
  autoRestartListeningAfterSpeaking = true,
}: UseConversationalVoiceProps = {}) => {
  const [isSessionActive, setIsSessionActive] = useState<boolean>(false);
  const [status, setStatus] = useState<ConversationalStatus>('idle');
  const [transcript, setTranscript] = useState<string>('');
  const [audioLevel, setAudioLevel] = useState<number>(0);
  const [engine, setEngine] = useState<string>('groq_whisper');
  const [ttsEngine, setTtsEngine] = useState<string>('neural_indic_tts');
  const [voicePreference, setVoicePreferenceState] = useState<string>('auto');
  const [detectedLanguage, setDetectedLanguage] = useState<string>(language);
  const [lastLatencyMs, setLastLatencyMs] = useState<number | null>(null);
  const [isMuted, setIsMutedState] = useState<boolean>(false);
  const [turns, setTurns] = useState<VoiceTurn[]>([]);
  const [micError, setMicError] = useState<string | null>(null);
  const [silenceHint, setSilenceHint] = useState<string | null>(null);
  const [isEmergency, setIsEmergency] = useState<boolean>(false);
  const [emergencyFacility, setEmergencyFacility] = useState<any>(null);
  const [intakeSummary, setIntakeSummary] = useState<IntakeSummary | null>(null);
  const [clinicHandoff, setClinicHandoff] = useState<ClinicHandoffRecord | null>(null);
  const [isProcessingLocked, setIsProcessingLocked] = useState<boolean>(false);
  const [groqConfigured, setGroqConfigured] = useState<boolean>(true);

  // Live mutable refs so async callbacks/WebSockets never read stale closures
  const isSessionActiveRef = useRef<boolean>(false);
  const statusRef = useRef<ConversationalStatus>('idle');
  const transcriptRef = useRef<string>('');
  const languageRef = useRef<string>(language);
  const voicePreferenceRef = useRef<string>('auto');
  const isMutedRef = useRef<boolean>(false);
  const micBlockedRef = useRef<boolean>(false);
  const processingLockRef = useRef<boolean>(false);
  const voiceSessionIdRef = useRef<string>(`ep_voice_${Date.now()}`);
  const turnStartTimeRef = useRef<number | null>(null);
  const speechTokenRef = useRef<number>(0);
  const sessionGenerationRef = useRef<number>(0);
  const greetingFallbackTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const setVoicePreference = useCallback((pref: string) => {
    voicePreferenceRef.current = pref;
    setVoicePreferenceState(pref);
    setTtsEngine(pref === 'svara' ? 'svara_tts' : 'neural_indic_tts');
  }, []);

  const autoRestartRef = useRef<boolean>(autoRestartListeningAfterSpeaking);
  const onTranscriptCompleteRef = useRef(onTranscriptComplete);
  const onAIResponseRequestRef = useRef(onAIResponseRequest);

  const wsRef = useRef<WebSocket | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const currentAudioRef = useRef<HTMLAudioElement | null>(null);
  const currentAudioUrlRef = useRef<string | null>(null);
  const ttsAbortControllerRef = useRef<AbortController | null>(null);
  const silenceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const partialTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const silenceHintTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const processingGuardTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const playbackWatchdogRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const echoCooldownTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const speechDetectedRef = useRef<boolean>(false);
  const speechFrameCountRef = useRef<number>(0);
  const bargeInFramesRef = useRef<number>(0);
  const speakingStartedAtRef = useRef<number>(0);
  const preRollBufferRef = useRef<Int16Array[]>([]);
  const isSpeakingRef = useRef<boolean>(false);
  const greetingPlayedRef = useRef<boolean>(false);
  const tickerRecognitionRef = useRef<any>(null);
  const ambientNoiseFloorRef = useRef<number>(3);

  useEffect(() => {
    languageRef.current = language;
    if (language !== 'auto') {
      setDetectedLanguage(language);
    }
  }, [language]);

  useEffect(() => {
    autoRestartRef.current = autoRestartListeningAfterSpeaking;
  }, [autoRestartListeningAfterSpeaking]);

  useEffect(() => {
    onTranscriptCompleteRef.current = onTranscriptComplete;
    onAIResponseRequestRef.current = onAIResponseRequest;
  }, [onTranscriptComplete, onAIResponseRequest]);

  // Preload browser speech voices asynchronously
  useEffect(() => {
    if (typeof window !== 'undefined' && window.speechSynthesis) {
      window.speechSynthesis.getVoices();
      const onVoices = () => window.speechSynthesis.getVoices();
      window.speechSynthesis.onvoiceschanged = onVoices;
      return () => {
        if (window.speechSynthesis) {
          window.speechSynthesis.onvoiceschanged = null;
        }
      };
    }
  }, []);

  const updateStatus = useCallback((next: ConversationalStatus) => {
    statusRef.current = next;
    setStatus(next);
  }, []);

  const updateTranscript = useCallback((val: string) => {
    transcriptRef.current = val;
    setTranscript(val);
  }, []);

  const showSubtleSilenceHint = useCallback(() => {
    setSilenceHint("Didn't catch that, please speak clearly");
    if (silenceHintTimerRef.current) clearTimeout(silenceHintTimerRef.current);
    silenceHintTimerRef.current = setTimeout(() => {
      setSilenceHint(null);
    }, 3500);
  }, []);

  const appendTurn = useCallback(
    (
      role: 'user' | 'assistant',
      text: string,
      turnLang?: string,
      latencyMs?: number,
      emergencyFlag?: boolean
    ) => {
      if (!text.trim()) return;
      setTurns((prev) => [
        ...prev,
        {
          id: `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
          role,
          text: text.trim(),
          language: turnLang,
          latencyMs,
          isEmergency: emergencyFlag,
          timestamp: new Date(),
        },
      ]);
    },
    []
  );

  // Start / restart browser SpeechRecognition ticker strictly for explicit regional visual preview
  const startInterimTicker = useCallback(
    (langCode: string) => {
      if (tickerRecognitionRef.current) {
        try {
          tickerRecognitionRef.current.stop();
        } catch {}
        tickerRecognitionRef.current = null;
      }

      // Skip browser SpeechRecognition in 'auto' mode or when muted or mic blocked so non-English speech isn't coerced to English
      if (!langCode || langCode === 'auto' || isMutedRef.current || micBlockedRef.current) return;

      const SpeechRecognition =
        (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
      if (!SpeechRecognition) return;

      try {
        const rec = new SpeechRecognition();
        rec.continuous = true;
        rec.interimResults = true;
        rec.lang = INDIC_SPEECH_LOCALES[langCode] || 'en-IN';

        rec.onresult = (e: any) => {
          if (isSpeakingRef.current || isMutedRef.current || statusRef.current !== 'listening') return;
          let combined = '';
          for (let i = 0; i < e.results.length; ++i) {
            combined += e.results[i][0].transcript + ' ';
          }
          const cleaned = combined.trim();
          if (cleaned) {
            setSilenceHint(null);
            updateTranscript(cleaned);
            speechDetectedRef.current = true;
            speechFrameCountRef.current = Math.max(speechFrameCountRef.current, 2);
          }
        };

        rec.onerror = () => {};
        rec.start();
        tickerRecognitionRef.current = rec;
      } catch {}
    },
    [updateTranscript]
  );

  const stopInterimTicker = useCallback(() => {
    if (tickerRecognitionRef.current) {
      try {
        tickerRecognitionRef.current.stop();
      } catch {}
      tickerRecognitionRef.current = null;
    }
  }, []);

  const enterListeningState = useCallback((preservePreRoll: boolean = false) => {
    if (!isSessionActiveRef.current) {
      updateStatus('idle');
      return;
    }
    if (micBlockedRef.current) {
      updateStatus('idle');
      setAudioLevel(0);
      return;
    }
    if (!preservePreRoll && wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ action: 'reset' }));
    }
    if (partialTimerRef.current) {
      clearInterval(partialTimerRef.current);
      partialTimerRef.current = null;
    }
    bargeInFramesRef.current = 0;
    if (!preservePreRoll) {
      speechDetectedRef.current = false;
      speechFrameCountRef.current = 0;
      preRollBufferRef.current = [];
    }
    updateTranscript('');
    if (isMutedRef.current) {
      stopInterimTicker();
      updateStatus('idle');
      setAudioLevel(0);
      return;
    }
    updateStatus('listening');
    startInterimTicker(languageRef.current);
  }, [startInterimTicker, stopInterimTicker, updateStatus, updateTranscript]);

  // Synchronously stop all audio playback (<15ms, strictly under 150ms interrupt budget)
  const stopAudioPlayback = useCallback(() => {
    speechTokenRef.current += 1;
    if (echoCooldownTimerRef.current) {
      clearTimeout(echoCooldownTimerRef.current);
      echoCooldownTimerRef.current = null;
    }
    if (playbackWatchdogRef.current) {
      clearTimeout(playbackWatchdogRef.current);
      playbackWatchdogRef.current = null;
    }
    if (ttsAbortControllerRef.current) {
      try {
        ttsAbortControllerRef.current.abort();
      } catch {}
      ttsAbortControllerRef.current = null;
    }
    if (currentAudioRef.current) {
      currentAudioRef.current = null;
    }
    if (currentAudioUrlRef.current) {
      currentAudioUrlRef.current = null;
    }
    stopAllSpokenAudio();
    isSpeakingRef.current = false;
  }, []);

  // Fallback Web Speech Synthesis strictly prioritizing Indian voices (zero US/UK accents)
  const fallbackBrowserSpeech = useCallback(
    (textToSpeak: string, activeLang: string, token: number) => {
      if (speechTokenRef.current !== token) return;
      stopAllSpokenAudio();
      setTtsEngine('browser_indic_speech');

      let finished = false;
      const finishAfterEchoCooldown = () => {
        if (finished || speechTokenRef.current !== token) return;
        finished = true;
        if (playbackWatchdogRef.current) {
          clearTimeout(playbackWatchdogRef.current);
          playbackWatchdogRef.current = null;
        }
        echoCooldownTimerRef.current = setTimeout(() => {
          if (speechTokenRef.current !== token) return;
          isSpeakingRef.current = false;
          if (autoRestartRef.current && isSessionActiveRef.current && !micBlockedRef.current) {
            enterListeningState();
          } else {
            updateStatus('idle');
          }
        }, 220);
      };

      if (typeof window === 'undefined' || !window.speechSynthesis) {
        finishAfterEchoCooldown();
        return;
      }

      const voices = window.speechSynthesis.getVoices();
      const baseLang = activeLang.split('-')[0].toLowerCase();
      const indianVoices = voices.filter(isStrictIndianBrowserVoice);
      const voice =
        indianVoices.find((v) => v.lang.toLowerCase().startsWith(baseLang)) ||
        indianVoices.find((v) => v.lang.toLowerCase().includes('en-in')) ||
        indianVoices[0];

      // Never speak using a US/UK default accent if the browser explicitly loaded only non-Indian voices
      if (voices.length > 0 && !voice) {
        playbackWatchdogRef.current = setTimeout(finishAfterEchoCooldown, 900);
        return;
      }

      const utterance = new SpeechSynthesisUtterance(textToSpeak);
      utterance.lang = INDIC_SPEECH_LOCALES[baseLang] || 'en-IN';
      utterance.rate = 1.0;
      utterance.pitch = 1.0;
      if (voice) {
        utterance.voice = voice;
      }

      utterance.onend = finishAfterEchoCooldown;
      utterance.onerror = finishAfterEchoCooldown;

      // Safety watchdog in case headless Chromium SpeechSynthesis fails to fire onend
      const estMs = Math.min(8000, Math.max(2000, textToSpeak.length * 70));
      playbackWatchdogRef.current = setTimeout(finishAfterEchoCooldown, estMs);

      try {
        speakingStartedAtRef.current = performance.now();
        window.speechSynthesis.speak(utterance);
      } catch {
        finishAfterEchoCooldown();
      }
    },
    [enterListeningState, updateStatus]
  );

  // Speak AI response or greeting using single-channel Indian Neural TTS + 220ms echo guard
  const speakResponse = useCallback(
    async (
      rawText: string,
      langOverride?: string,
      isGreetingTurn: boolean = false,
      inlineAudio?: { b64?: string | null; contentType?: string | null; engine?: string | null }
    ) => {
      const activeLang = langOverride || languageRef.current;

      if (!rawText || !rawText.trim()) {
        if (autoRestartRef.current && isSessionActiveRef.current && !micBlockedRef.current) {
          enterListeningState();
        } else {
          updateStatus('idle');
        }
        return;
      }

      stopInterimTicker();
      stopAudioPlayback();
      const myToken = speechTokenRef.current;
      isSpeakingRef.current = true;
      updateStatus(isGreetingTurn ? 'greeting' : 'speaking');

      const cleanText = rawText
        .replace(/https?:\/\/\S+/g, '')
        .replace(/[*#`_~\[\]]/g, '')
        .replace(/\([^)]*XXXX[^)]*\)/gi, '')
        .trim();

      const pref = voicePreferenceRef.current;
      setTtsEngine(pref === 'svara' ? 'svara_tts' : 'neural_indic_tts');

      const abortCtrl = new AbortController();
      ttsAbortControllerRef.current = abortCtrl;
      const fetchTimeout = setTimeout(() => {
        try {
          abortCtrl.abort();
        } catch {}
      }, 9000);

      let startedAudio = false;
      let doneHandled = false;

      const handlePlaybackDone = (playedAudio?: HTMLAudioElement) => {
        if (doneHandled || speechTokenRef.current !== myToken) return;
        doneHandled = true;
        if (playbackWatchdogRef.current) {
          clearTimeout(playbackWatchdogRef.current);
          playbackWatchdogRef.current = null;
        }
        if (playedAudio) {
          clearActiveAudioElement(playedAudio);
          if (currentAudioRef.current === playedAudio) {
            currentAudioRef.current = null;
          }
        }
        currentAudioUrlRef.current = null;
        // Strict 220ms echo guard cooldown before turning mic emerald
        echoCooldownTimerRef.current = setTimeout(() => {
          if (speechTokenRef.current !== myToken) return;
          isSpeakingRef.current = false;
          if (autoRestartRef.current && isSessionActiveRef.current && !micBlockedRef.current) {
            enterListeningState();
          } else {
            updateStatus('idle');
          }
        }, 220);
      };

      try {
        let synthRes: { audioUrl?: string; fallback: boolean; engine: string };

        if (inlineAudio?.b64) {
          const binary = atob(inlineAudio.b64);
          const bytes = new Uint8Array(binary.length);
          for (let i = 0; i < binary.length; i++) {
            bytes[i] = binary.charCodeAt(i);
          }
          const blob = new Blob([bytes], { type: inlineAudio.contentType || 'audio/mpeg' });
          clearTimeout(fetchTimeout);
          synthRes = {
            audioUrl: URL.createObjectURL(blob),
            fallback: false,
            engine: inlineAudio.engine || 'neural_indic_tts',
          };
        } else {
          synthRes = await voiceService.synthesizeSpeech(
            cleanText,
            activeLang,
            'calm',
            pref,
            abortCtrl.signal
          );
          clearTimeout(fetchTimeout);
        }

        if (!isSessionActiveRef.current || speechTokenRef.current !== myToken) {
          if (synthRes.audioUrl) {
            try {
              URL.revokeObjectURL(synthRes.audioUrl);
            } catch {}
          }
          return;
        }

        if (!synthRes.fallback && synthRes.audioUrl) {
          setTtsEngine(synthRes.engine || 'neural_indic_tts');
          const audio = new Audio(synthRes.audioUrl);
          setActiveAudioElement(audio, synthRes.audioUrl);
          currentAudioRef.current = audio;
          currentAudioUrlRef.current = synthRes.audioUrl;

          audio.onplaying = () => {
            startedAudio = true;
            speakingStartedAtRef.current = performance.now();
            bargeInFramesRef.current = 0;
            if (playbackWatchdogRef.current) {
              clearTimeout(playbackWatchdogRef.current);
              playbackWatchdogRef.current = null;
            }
          };

          audio.onended = () => handlePlaybackDone(audio);

          audio.onerror = () => {
            if (speechTokenRef.current !== myToken) return;
            clearActiveAudioElement(audio);
            if (!startedAudio) {
              fallbackBrowserSpeech(cleanText, activeLang, myToken);
            } else {
              handlePlaybackDone(audio);
            }
          };

          // Only guard initial playback start (cancelled immediately when audio.onplaying fires)
          playbackWatchdogRef.current = setTimeout(() => {
            if (!startedAudio && speechTokenRef.current === myToken && isSpeakingRef.current) {
              clearActiveAudioElement(audio);
              fallbackBrowserSpeech(cleanText, activeLang, myToken);
            }
          }, 5000);

          await audio.play();
          return;
        }
      } catch (err: any) {
        clearTimeout(fetchTimeout);
        if (err?.name === 'AbortError' && speechTokenRef.current !== myToken) {
          return;
        }
        if (err?.name !== 'AbortError') {
          console.warn('TTS synthesis/playback issue, falling back cleanly:', err);
        }
      } finally {
        clearTimeout(fetchTimeout);
      }

      if (!startedAudio && isSessionActiveRef.current && speechTokenRef.current === myToken) {
        fallbackBrowserSpeech(cleanText, activeLang, myToken);
      }
    },
    [enterListeningState, fallbackBrowserSpeech, stopAudioPlayback, stopInterimTicker, updateStatus]
  );

  // Barge-in: Interrupt AI playback within 150ms and immediately restart listening (without repeating greeting)
  const bargeIn = useCallback(() => {
    stopAudioPlayback();
    isMutedRef.current = false;
    setIsMutedState(false);
    if (isSessionActiveRef.current) {
      enterListeningState();
    }
  }, [enterListeningState, stopAudioPlayback]);

  // Mute / Pause mic without disconnecting session
  const toggleMute = useCallback(() => {
    const nextMuted = !isMutedRef.current;
    isMutedRef.current = nextMuted;
    setIsMutedState(nextMuted);
    if (nextMuted) {
      if (silenceTimerRef.current) {
        clearTimeout(silenceTimerRef.current);
        silenceTimerRef.current = null;
      }
      if (partialTimerRef.current) {
        clearInterval(partialTimerRef.current);
        partialTimerRef.current = null;
      }
      preRollBufferRef.current = [];
      stopInterimTicker();
      setAudioLevel(0);
      if (statusRef.current === 'listening') {
        updateStatus('idle');
      }
    } else if (
      isSessionActiveRef.current &&
      !isSpeakingRef.current &&
      statusRef.current !== 'processing' &&
      !micBlockedRef.current
    ) {
      enterListeningState();
    }
  }, [enterListeningState, stopInterimTicker, updateStatus]);

  // Switch language mid-session without wiping turns or repeating greeting
  const updateLanguageMidSession = useCallback(
    (nextLang: string) => {
      languageRef.current = nextLang;
      if (nextLang !== 'auto') {
        setDetectedLanguage(nextLang);
      }
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ action: 'set_language', language: nextLang }));
      }
      if (statusRef.current === 'listening' && !isMutedRef.current && !micBlockedRef.current) {
        startInterimTicker(nextLang);
      }
    },
    [startInterimTicker]
  );

  // Clean up all hardware & network resources
  const cleanupHardware = useCallback(() => {
    if (greetingFallbackTimerRef.current) {
      clearTimeout(greetingFallbackTimerRef.current);
      greetingFallbackTimerRef.current = null;
    }
    if (silenceTimerRef.current) {
      clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
    if (partialTimerRef.current) {
      clearInterval(partialTimerRef.current);
      partialTimerRef.current = null;
    }
    preRollBufferRef.current = [];
    if (silenceHintTimerRef.current) {
      clearTimeout(silenceHintTimerRef.current);
      silenceHintTimerRef.current = null;
    }
    if (processingGuardTimerRef.current) {
      clearTimeout(processingGuardTimerRef.current);
      processingGuardTimerRef.current = null;
    }

    stopInterimTicker();

    if (processorRef.current) {
      try {
        processorRef.current.disconnect();
      } catch {}
      processorRef.current = null;
    }

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }

    if (audioContextRef.current && audioContextRef.current.state !== 'closed') {
      try {
        audioContextRef.current.close();
      } catch {}
      audioContextRef.current = null;
    }

    if (wsRef.current) {
      try {
        wsRef.current.close();
      } catch {}
      wsRef.current = null;
    }

    setAudioLevel(0);
  }, [stopInterimTicker]);

  // Built-in SevaSetu Awaaz backend call when parent doesn't supply custom handler
  const defaultVoiceAIRequest = useCallback(
    async (
      userPrompt: string,
      activeLanguage: string,
      sessionId: string,
      styleHint?: string | null
    ): Promise<VoiceAIResponseResult | null> => {
      const baseCode = activeLanguage.split('-')[0].toLowerCase();
      const langName = styleHint === 'hinglish' ? 'Hinglish' : LANG_NAME_MAP[baseCode] || 'Auto';
      const response = await chatService.sendMessage(userPrompt, userId, langName, sessionId, undefined, true, {
        sessionId,
        styleHint: styleHint || undefined,
        voicePreference: voicePreferenceRef.current,
      });
      if (!response?.response) return null;
      return {
        text: response.response,
        cleanedMessage: response.cleaned_message || userPrompt,
        detectedLanguage: response.detected_language || baseCode,
        isEmergency: !!response.is_emergency,
        emergencyFacility: response.emergency_facility || null,
        intakeSummary: response.intake_summary || null,
        clinicHandoff: response.clinic_handoff || null,
        ttsAudioB64: response.tts_audio_b64 || null,
        ttsContentType: response.tts_content_type || null,
        ttsEngine: response.tts_engine || null,
      };
    },
    [userId]
  );

  // Handle a finalized user prompt (display cleaned bubble -> send to AI -> stream Indian voice back)
  const processFinalUserPrompt = useCallback(
    async (
      finalText: string,
      detectedLang?: string,
      meta?: { reason?: string; styleHint?: string | null; unsupportedLanguage?: boolean }
    ) => {
      if (processingGuardTimerRef.current) {
        clearTimeout(processingGuardTimerRef.current);
        processingGuardTimerRef.current = null;
      }

      if (!finalText || !finalText.trim()) {
        processingLockRef.current = false;
        setIsProcessingLocked(false);
        turnStartTimeRef.current = null;
        if (meta?.reason) {
          showSubtleSilenceHint();
        }
        if (isSessionActiveRef.current) {
          enterListeningState();
        }
        return;
      }

      if (processingLockRef.current) {
        return;
      }
      processingLockRef.current = true;
      setIsProcessingLocked(true);

      try {
        const trimmed = finalText.trim();
        let replyLang =
          detectedLang && detectedLang !== 'auto'
            ? detectedLang
            : languageRef.current === 'auto'
              ? 'hi'
              : languageRef.current;

        if (meta?.unsupportedLanguage || detectedLang === 'unsupported') {
          replyLang = 'en';
        } else if (meta?.styleHint === 'hinglish' || meta?.styleHint === 'marathish') {
          replyLang = 'en';
        }

        setSilenceHint(null);
        setDetectedLanguage(replyLang);
        updateTranscript(trimmed);
        appendTurn('user', trimmed, replyLang);

        if (onTranscriptCompleteRef.current) {
          await onTranscriptCompleteRef.current(trimmed);
        }

        updateStatus('processing');

        const handler = onAIResponseRequestRef.current || defaultVoiceAIRequest;
        const result = await handler(
          trimmed,
          replyLang,
          voiceSessionIdRef.current,
          meta?.styleHint || null
        );

        if (!isSessionActiveRef.current) return;

        if (result) {
          const normalized: VoiceAIResponseResult =
            typeof result === 'string' ? { text: result } : result;

          const elapsedMs = turnStartTimeRef.current
            ? Math.round(performance.now() - turnStartTimeRef.current)
            : undefined;
          if (elapsedMs !== undefined) setLastLatencyMs(elapsedMs);
          turnStartTimeRef.current = null;

          const effectiveReplyLang = normalized.detectedLanguage || replyLang;
          if (normalized.isEmergency) {
            setIsEmergency(true);
            if (normalized.emergencyFacility) {
              setEmergencyFacility(normalized.emergencyFacility);
            }
          }
          if (normalized.intakeSummary !== undefined) {
            setIntakeSummary(normalized.intakeSummary || null);
          }
          if (normalized.clinicHandoff) {
            setClinicHandoff(normalized.clinicHandoff);
          }

          appendTurn(
            'assistant',
            normalized.text,
            effectiveReplyLang,
            elapsedMs,
            normalized.isEmergency
          );
          await speakResponse(normalized.text, effectiveReplyLang, false, {
            b64: normalized.ttsAudioB64,
            contentType: normalized.ttsContentType,
            engine: normalized.ttsEngine,
          });
        } else {
          turnStartTimeRef.current = null;
          enterListeningState();
        }
      } catch (err) {
        turnStartTimeRef.current = null;
        console.error('AI dialogue request failed:', err);
        toast.error('Could not reach Arogya Setu. Please try again.');
        enterListeningState();
      } finally {
        processingLockRef.current = false;
        setIsProcessingLocked(false);
      }
    },
    [
      appendTurn,
      defaultVoiceAIRequest,
      enterListeningState,
      showSubtleSilenceHint,
      speakResponse,
      updateStatus,
      updateTranscript,
    ]
  );

  // Allow sending quick starter prompt chips or typed fallback inside the Voice modal (even if mic blocked!)
  const submitTextPrompt = useCallback(
    async (textPrompt: string, explicitLang?: string) => {
      const cleanedRaw = textPrompt.trim();
      if (!cleanedRaw || processingLockRef.current || statusRef.current === 'processing') return;
      if (silenceTimerRef.current) {
        clearTimeout(silenceTimerRef.current);
        silenceTimerRef.current = null;
      }
      stopAudioPlayback();
      stopInterimTicker();
      turnStartTimeRef.current = performance.now();
      updateStatus('processing');

      await processFinalUserPrompt(cleanedRaw, explicitLang || languageRef.current);
    },
    [processFinalUserPrompt, stopAudioPlayback, stopInterimTicker, updateStatus]
  );

  // Trigger end of user speech and initiate fast transcription / AI turn
  const triggerFinishSpeech = useCallback(async () => {
    if (statusRef.current !== 'listening' || processingLockRef.current) return;

    if (silenceTimerRef.current) {
      clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
    if (partialTimerRef.current) {
      clearInterval(partialTimerRef.current);
      partialTimerRef.current = null;
    }

    const capturedInterim = transcriptRef.current.trim();
    const hadRealFrames = speechFrameCountRef.current >= 1 || speechDetectedRef.current;

    // Discard empty or sub-threshold fan-noise clips silently without calling backend AI
    if (!hadRealFrames && !capturedInterim) {
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ action: 'reset' }));
      }
      speechDetectedRef.current = false;
      speechFrameCountRef.current = 0;
      preRollBufferRef.current = [];
      showSubtleSilenceHint();
      return;
    }

    stopInterimTicker();
    turnStartTimeRef.current = performance.now();
    updateStatus('processing');

    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      const targetWs = wsRef.current;
      // Short 20ms flush ensures final PCM frame arrives before finish command
      setTimeout(() => {
        if (targetWs.readyState === WebSocket.OPEN) {
          targetWs.send(JSON.stringify({ action: 'finish', interim_text: capturedInterim }));
        }
      }, 20);

      processingGuardTimerRef.current = setTimeout(async () => {
        if (
          statusRef.current === 'processing' &&
          isSessionActiveRef.current &&
          !processingLockRef.current
        ) {
          console.warn('STT response timeout; recovering with interim transcript');
          if (capturedInterim) {
            const wispr = await voiceService.wisprCleanDetailed(capturedInterim, languageRef.current);
            if (statusRef.current !== 'processing' || !isSessionActiveRef.current || processingLockRef.current) {
              return;
            }
            await processFinalUserPrompt(wispr.cleaned, languageRef.current, {
              styleHint: wispr.style_hint,
            });
          } else {
            showSubtleSilenceHint();
            enterListeningState();
          }
        }
      }, 10000);
    } else if (capturedInterim) {
      const wispr = await voiceService.wisprCleanDetailed(capturedInterim, languageRef.current);
      await processFinalUserPrompt(wispr.cleaned, languageRef.current, {
        styleHint: wispr.style_hint,
      });
    } else {
      showSubtleSilenceHint();
      enterListeningState();
    }
  }, [enterListeningState, processFinalUserPrompt, showSubtleSilenceHint, stopInterimTicker, updateStatus]);

  // Confirm and dispatch active session summary to clinic receptionist
  const confirmAndSendToClinic = useCallback(
    async (clinicName?: string, phoneNumber?: string) => {
      if (!intakeSummary) return null;
      try {
        const res = await voiceService.sendClinicHandoff({
          session_id: voiceSessionIdRef.current,
          user_id: userId,
          patient_label: intakeSummary.patient_label || 'Patient',
          patient_age: intakeSummary.age || null,
          language: detectedLanguage === 'auto' ? 'hi' : detectedLanguage,
          chief_complaints: intakeSummary.chief_complaints,
          duration: intakeSummary.duration || null,
          medications_mentioned: intakeSummary.medications_mentioned || null,
          verified_allergies: intakeSummary.verified_allergies || [],
          session_history: intakeSummary.session_history || [],
          patient_summary: intakeSummary.patient_summary,
          receptionist_summary: intakeSummary.receptionist_summary,
          clinic_name: clinicName || 'Primary Health Centre (PHC)',
          phone_number: phoneNumber,
        });
        if (res?.handoff) {
          setClinicHandoff(res.handoff);
          const confLang = detectedLanguage === 'auto' ? 'hi' : detectedLanguage;
          const confText =
            confLang === 'mr'
              ? 'तुमचा सारांश क्लिनिक रिसेप्शनिस्टकडे पाठवला आहे. टोकन नंबर तयार होताच तुम्हाला कळवले जाईल.'
              : confLang === 'te'
                ? 'మీ ఆరోగ్య వివరాలు క్లినిక్ రిసెప్షనిస్ట్‌కు పంపబడ్డాయి. టోకెన్ సిద్ధమైన వెంటనే తెలియజేస్తాము.'
                : confLang === 'en'
                  ? 'Your symptom summary is sent to the clinic receptionist. You will get a spoken queue confirmation shortly.'
                  : 'आपका सारांश क्लिनिक रिसेप्शनिस्ट को भेज दिया गया है। टोकन मिलते ही आपको बोलकर बताया जाएगा।';
          appendTurn('assistant', confText, confLang);
          void speakResponse(confText, confLang, false);
          return res.handoff;
        }
      } catch (err) {
        toast.error('Could not send summary to clinic desk.');
      }
      return null;
    },
    [appendTurn, detectedLanguage, intakeSummary, speakResponse, userId]
  );

  // Poll or check if receptionist assigned slot & speak confirmation
  const refreshClinicHandoff = useCallback(async () => {
    if (!clinicHandoff?.id) return null;
    try {
      const res = await voiceService.getClinicHandoff(clinicHandoff.id);
      if (res?.handoff) {
        const prevSlot = clinicHandoff.assigned_slot;
        setClinicHandoff(res.handoff);
        if (!prevSlot && res.handoff.assigned_slot && res.handoff.spoken_confirmation) {
          appendTurn('assistant', res.handoff.spoken_confirmation, res.handoff.language);
          void speakResponse(res.handoff.spoken_confirmation, res.handoff.language, false);
        }
        return res.handoff;
      }
    } catch {}
    return null;
  }, [appendTurn, clinicHandoff, speakResponse]);

  // Connect WebSocket, Audio Hardware, and speak instant SevaSetu Awaaz greeting
  const startConversation = useCallback(
    async (langOverride?: string, greetOnStart: boolean = true) => {
      const mySessionGen = ++sessionGenerationRef.current;
      const activeLang = langOverride || languageRef.current;
      languageRef.current = activeLang;
      setDetectedLanguage(activeLang);
      isMutedRef.current = false;
      setIsMutedState(false);
      micBlockedRef.current = false;
      processingLockRef.current = false;
      setIsProcessingLocked(false);
      greetingPlayedRef.current = false;
      voiceSessionIdRef.current = `ep_voice_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;

      stopAudioPlayback();
      cleanupHardware();
      setMicError(null);
      setSilenceHint(null);
      setTurns([]);
      setLastLatencyMs(null);
      setIsEmergency(false);
      setEmergencyFacility(null);
      setIntakeSummary(null);
      setClinicHandoff(null);

      try {
        updateStatus('connecting');
        isSessionActiveRef.current = true;
        setIsSessionActive(true);
        updateTranscript('');
        speechDetectedRef.current = false;
        speechFrameCountRef.current = 0;

        voiceService.getStatus().then((st) => {
          setEngine(st.active_stt_engine || 'groq_whisper');
          setGroqConfigured(st.groq_safety_net_active !== false);
          if (voicePreferenceRef.current === 'auto') {
            setTtsEngine(st.active_tts_engine || 'neural_indic_tts');
          }
        });

        const stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            channelCount: 1,
            sampleRate: { ideal: 16000 },
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        });
        if (mySessionGen !== sessionGenerationRef.current || !isSessionActiveRef.current) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        streamRef.current = stream;

        const AudioCtxClass = window.AudioContext || (window as any).webkitAudioContext;
        const audioCtx = new AudioCtxClass();
        if (audioCtx.state === 'suspended') {
          await audioCtx.resume();
        }
        if (mySessionGen !== sessionGenerationRef.current || !isSessionActiveRef.current) {
          try {
            await audioCtx.close();
          } catch {}
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        audioContextRef.current = audioCtx;
        const hardwareSampleRate = audioCtx.sampleRate || 48000;

        const source = audioCtx.createMediaStreamSource(stream);
        const processor = audioCtx.createScriptProcessor(2048, 1, 1);
        processorRef.current = processor;

        const wsUrl = voiceService.getStreamWebSocketUrl(activeLang);
        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        const triggerGreetingOnce = () => {
          if (mySessionGen !== sessionGenerationRef.current || !isSessionActiveRef.current || greetingPlayedRef.current) {
            return;
          }
          greetingPlayedRef.current = true;
          if (greetingFallbackTimerRef.current) {
            clearTimeout(greetingFallbackTimerRef.current);
            greetingFallbackTimerRef.current = null;
          }
          if (greetOnStart) {
            const greeting = WELCOME_GREETINGS[activeLang] || WELCOME_GREETINGS.auto;
            const greetLang = activeLang === 'auto' ? 'en' : activeLang;
            appendTurn('assistant', greeting, greetLang);
            void speakResponse(greeting, greetLang, true);
          } else {
            enterListeningState();
          }
        };

        // Ensure Greeting still starts quickly even if WS handshake takes >750ms
        greetingFallbackTimerRef.current = setTimeout(triggerGreetingOnce, 750);

        ws.onopen = () => {
          triggerGreetingOnce();
        };

        ws.onmessage = async (event) => {
          try {
            const msg = JSON.parse(event.data);
            if (msg.type === 'ready') {
              if (msg.engine) setEngine(msg.engine);
            } else if (msg.type === 'partial') {
              if (msg.text && statusRef.current === 'listening') {
                setSilenceHint(null);
                updateTranscript(msg.text);
                speechDetectedRef.current = true;
                speechFrameCountRef.current = Math.max(speechFrameCountRef.current, 2);
              }
            } else if (msg.type === 'final') {
              const finalText = (msg.text || '').trim();
              const msgLang = msg.detected_language || languageRef.current;
              await processFinalUserPrompt(finalText, msgLang, {
                reason: msg.reason,
                styleHint: msg.style_hint,
                unsupportedLanguage: !!msg.unsupported_language,
              });
            }
          } catch (e) {
            console.error('Error handling voice WebSocket message:', e);
          }
        };

        ws.onerror = () => {
          console.warn('Voice WebSocket connection failed; using hybrid interim fallback');
          if (isSessionActiveRef.current && !greetingPlayedRef.current) {
            triggerGreetingOnce();
          } else if (isSessionActiveRef.current && statusRef.current === 'connecting') {
            enterListeningState();
          }
        };

        // Adaptive 16kHz Int16 mono PCM streaming with ~600ms pre-roll, voice barge-in while speaking, and hysteresis VAD
        processor.onaudioprocess = (e) => {
          if (isMutedRef.current) return;

          const inputData = e.inputBuffer.getChannelData(0);
          let sum = 0;
          for (let i = 0; i < inputData.length; i++) {
            sum += inputData[i] * inputData[i];
          }
          const rms = Math.sqrt(sum / inputData.length);
          const normalizedLevel = Math.min(100, Math.round(rms * 580));
          const pcm16 = downsampleTo16k(inputData, hardwareSampleRate);

          // Automatic voice barge-in while AI is greeting or speaking
          if (
            isSpeakingRef.current ||
            statusRef.current === 'speaking' ||
            statusRef.current === 'greeting'
          ) {
            const roll = preRollBufferRef.current;
            roll.push(pcm16);
            if (roll.length > 14) roll.shift();

            const elapsedPlayMs = performance.now() - speakingStartedAtRef.current;
            const bargeThreshold = Math.max(15, ambientNoiseFloorRef.current + 11);
            if (elapsedPlayMs > 450 && normalizedLevel > bargeThreshold) {
              bargeInFramesRef.current += 1;
              if (bargeInFramesRef.current >= 3) {
                bargeInFramesRef.current = 0;
                stopAudioPlayback();
                isMutedRef.current = false;
                setIsMutedState(false);
                speechDetectedRef.current = true;
                speechFrameCountRef.current = 3;
                enterListeningState(true);
                setAudioLevel(normalizedLevel);
                if (ws.readyState === WebSocket.OPEN) {
                  ws.send(JSON.stringify({ action: 'reset' }));
                  for (const preChunk of preRollBufferRef.current) {
                    ws.send(preChunk.buffer);
                  }
                  preRollBufferRef.current = [];
                }
                if (!partialTimerRef.current) {
                  partialTimerRef.current = setInterval(() => {
                    if (
                      speechDetectedRef.current &&
                      statusRef.current === 'listening' &&
                      !isSpeakingRef.current &&
                      ws.readyState === WebSocket.OPEN
                    ) {
                      ws.send(JSON.stringify({ action: 'partial', interim_text: transcriptRef.current }));
                    }
                  }, 1350);
                }
              }
            } else {
              bargeInFramesRef.current = Math.max(0, bargeInFramesRef.current - 1);
            }
            return;
          }

          if (statusRef.current !== 'listening') {
            return;
          }

          setAudioLevel(normalizedLevel);

          const speechThreshold = Math.max(3.5, ambientNoiseFloorRef.current + 3.0);
          const holdThreshold = Math.max(2.5, ambientNoiseFloorRef.current + 2.0);

          if (!speechDetectedRef.current) {
            ambientNoiseFloorRef.current = Math.min(
              ambientNoiseFloorRef.current * 0.94 + normalizedLevel * 0.06,
              10
            );
            const roll = preRollBufferRef.current;
            roll.push(pcm16);
            if (roll.length > 14) roll.shift();
          }

          const activeThreshold = speechDetectedRef.current ? holdThreshold : speechThreshold;

          if (normalizedLevel > activeThreshold) {
            speechFrameCountRef.current += 1;
            const shouldActivate =
              !speechDetectedRef.current &&
              (speechFrameCountRef.current >= 2 || normalizedLevel > speechThreshold + 3.5);

            if (shouldActivate) {
              speechDetectedRef.current = true;
              setSilenceHint(null);
              if (ws.readyState === WebSocket.OPEN) {
                for (const preChunk of preRollBufferRef.current) {
                  ws.send(preChunk.buffer);
                }
                preRollBufferRef.current = [];
                ws.send(pcm16.buffer);
              }
              if (!partialTimerRef.current) {
                partialTimerRef.current = setInterval(() => {
                  if (
                    speechDetectedRef.current &&
                    statusRef.current === 'listening' &&
                    !isSpeakingRef.current &&
                    ws.readyState === WebSocket.OPEN
                  ) {
                    ws.send(JSON.stringify({ action: 'partial', interim_text: transcriptRef.current }));
                  }
                }, 1350);
              }
            } else if (speechDetectedRef.current && ws.readyState === WebSocket.OPEN) {
              ws.send(pcm16.buffer);
            }

            if (silenceTimerRef.current) {
              clearTimeout(silenceTimerRef.current);
              silenceTimerRef.current = null;
            }
          } else if (speechDetectedRef.current) {
            if (ws.readyState === WebSocket.OPEN) {
              ws.send(pcm16.buffer);
            }
            if (!silenceTimerRef.current) {
              silenceTimerRef.current = setTimeout(() => {
                void triggerFinishSpeech();
              }, 720);
            }
          }
        };

        source.connect(processor);
        processor.connect(audioCtx.destination);
      } catch (err: any) {
        console.error('Failed to start conversational voice session:', err);
        const msg =
          err?.name === 'NotAllowedError' || err?.name === 'PermissionDeniedError'
            ? 'Microphone access is blocked. Allow mic permission & tap Retry Mic, or use the starter chips / text box below.'
            : 'Microphone unavailable. Tap Retry Mic, or use the Indian starter chips / text box below.';
        micBlockedRef.current = true;
        setMicError(msg);
        cleanupHardware();
        // Keep session active so Retry Mic + 4 starter chips + text input remain fully interactive!
        isSessionActiveRef.current = true;
        setIsSessionActive(true);
        updateStatus('idle');
      }
    },
    [
      appendTurn,
      cleanupHardware,
      enterListeningState,
      processFinalUserPrompt,
      speakResponse,
      stopAudioPlayback,
      triggerFinishSpeech,
      updateStatus,
      updateTranscript,
    ]
  );

  // Stop entire conversational session
  const stopConversation = useCallback(() => {
    sessionGenerationRef.current += 1;
    isSessionActiveRef.current = false;
    isMutedRef.current = false;
    micBlockedRef.current = false;
    processingLockRef.current = false;
    setIsMutedState(false);
    setIsProcessingLocked(false);
    stopAudioPlayback();
    cleanupHardware();
    setIsSessionActive(false);
    updateStatus('idle');
    updateTranscript('');
    setAudioLevel(0);
  }, [cleanupHardware, stopAudioPlayback, updateStatus, updateTranscript]);

  useEffect(() => {
    return () => {
      isSessionActiveRef.current = false;
      stopAudioPlayback();
      cleanupHardware();
    };
  }, [cleanupHardware, stopAudioPlayback]);

  return {
    isSessionActive,
    status,
    transcript,
    audioLevel,
    engine,
    ttsEngine,
    voicePreference,
    setVoicePreference,
    detectedLanguage,
    lastLatencyMs,
    isMuted,
    toggleMute,
    turns,
    micError,
    silenceHint,
    isEmergency,
    emergencyFacility,
    intakeSummary,
    clinicHandoff,
    isProcessingLocked,
    groqConfigured,
    voiceSessionId: voiceSessionIdRef.current,
    startConversation,
    stopConversation,
    bargeIn,
    speakResponse,
    submitTextPrompt,
    triggerFinishSpeech,
    updateLanguageMidSession,
    confirmAndSendToClinic,
    refreshClinicHandoff,
    setTranscript: updateTranscript,
  };
};
