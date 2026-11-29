import { useState, useRef, useCallback, useEffect } from 'react';
import { chatService, voiceService } from '../services/api';
import { toast } from 'sonner';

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
  'Namaste! Main SevaSetu AI hoon. Aap Hindi, Marathi, Telugu ya Indian English mein baat kar sakte hain. Aaj aapko kya health help chahiye?';

const WELCOME_GREETINGS: Record<string, string> = {
  auto: AWAAZ_GREETING_EN_HI,
  hi: 'नमस्ते! मैं सेवासेतु एआई हूँ। आप अपनी या परिवार की सेहत के बारे में बताइए, मैं क्लिनिक के लिए साफ जानकारी तैयार करूँगी।',
  mr: 'नमस्कार! मी सेवासेतू एआय आहे. तुमची किंवा कुटुंबाची लक्षणे सांगा, मी क्लिनिकसाठी स्पष्ट माहिती तयार करते.',
  te: 'నమస్కారం! నేను సేవాసేతు ఏఐ. మీ ఆరోగ్య సమస్య లేదా లక్షణాలు చెప్పండి, క్లినిక్ కోసం స్పష్టమైన వివరాలు సిద్ధం చేస్తాను.',
  ta: 'வணக்கம்! நான் சேவாசேது ஏஐ. உங்கள் அறிகுறிகளைச் சொல்லுங்கள், மருத்துவமனைக்குத் தேவையான சுருக்கத்தைத் தயார் செய்கிறேன்.',
  bn: 'নমস্কার! আমি সেবাসেতু এআই। আপনার বা পরিবারের উপসর্গগুলো বলুন, আমি ক্লিনিকের জন্য স্পষ্ট সারাংশ তৈরি করে দেব।',
  gu: 'નમસ્તે! હું સેવાસેતુ એઆઈ છું. તમારા લક્ષણો જણાવો, હું ક્લિનિક માટે સ્પષ્ટ સારાંશ તૈયાર કરીશ.',
  kn: 'ನಮಸ್ಕಾರ! ನಾನು ಸೇವಾಸೇತು ಎಐ. ನಿಮ್ಮ ರೋಗಲಕ್ಷಣಗಳನ್ನು ತಿಳಿಸಿ, ಕ್ಲಿನಿಕ್‌ಗಾಗಿ ಸ್ಪಷ್ಟ ವಿವರಗಳನ್ನು ಸಿದ್ಧಪಡಿಸುತ್ತೇನೆ.',
  ml: 'നമസ്കാരം! ഞാൻ സേവാസേതു എഐ ആണ്. നിങ്ങളുടെ ലക്ഷണങ്ങൾ പറയൂ, ക്ലിനിക്കിലേക്ക് വ്യക്തമായ വിവരങ്ങൾ തയ്യാറാക്കാം.',
  pa: 'ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਮੈਂ ਸੇਵਾਸੇਤੁ ਏਆਈ ਹਾਂ। ਆਪਣੇ ਲੱਛਣ ਦੱਸੋ, ਮੈਂ ਕਲੀਨਿਕ ਲਈ ਸਾਫ਼ ਜਾਣਕਾਰੀ ਤਿਆਰ ਕਰਾਂਗੀ।',
  or: 'ନମସ୍କାର! ମୁଁ ସେବାସେତୁ ଏଆଇ। ଆପଣଙ୍କ ଲକ୍ଷଣ କୁହନ୍ତୁ, ମୁଁ କ୍ଲିନିକ୍ ପାଇଁ ସ୍ପଷ୍ଟ ସାରାଂଶ ପ୍ରସ୍ତুত କରିବି।',
  ur: 'آداب! میں سیوا سیتو اے آئی ہوں۔ اپنی علامات بتائیے، میں کلینک کے لیے واضح خلاصہ تیار کر دوں گی۔',
  as: 'নমস্কাৰ! মই সেৱাসেতু এআই। আপোনাৰ লক্ষণবোৰ কওক, মই ক্লিনিকৰ বাবে স্পষ্ট সাৰাংশ প্ৰস্তুত কৰিম।',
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
  const silenceHintTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const processingGuardTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const playbackWatchdogRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const echoCooldownTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const speechDetectedRef = useRef<boolean>(false);
  const speechFrameCountRef = useRef<number>(0);
  const isSpeakingRef = useRef<boolean>(false);
  const greetingPlayedRef = useRef<boolean>(false);
  const tickerRecognitionRef = useRef<any>(null);
  const ambientNoiseFloorRef = useRef<number>(6);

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

  const enterListeningState = useCallback(() => {
    if (!isSessionActiveRef.current) {
      updateStatus('idle');
      return;
    }
    if (micBlockedRef.current) {
      updateStatus('idle');
      setAudioLevel(0);
      return;
    }
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ action: 'reset' }));
    }
    speechDetectedRef.current = false;
    speechFrameCountRef.current = 0;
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
      try {
        currentAudioRef.current.onended = null;
        currentAudioRef.current.onerror = null;
        currentAudioRef.current.pause();
        currentAudioRef.current.currentTime = 0;
      } catch {}
      currentAudioRef.current = null;
    }
    if (currentAudioUrlRef.current) {
      URL.revokeObjectURL(currentAudioUrlRef.current);
      currentAudioUrlRef.current = null;
    }
    if (typeof window !== 'undefined' && window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
    isSpeakingRef.current = false;
  }, []);

  // Fallback Web Speech Synthesis strictly prioritizing Indian voices (zero US/UK accents)
  const fallbackBrowserSpeech = useCallback(
    (textToSpeak: string, activeLang: string, token: number) => {
      setTtsEngine('browser_indic_speech');

      const finishAfterEchoCooldown = () => {
        if (speechTokenRef.current !== token) return;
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
        playbackWatchdogRef.current = setTimeout(finishAfterEchoCooldown, 1100);
        return;
      }

      window.speechSynthesis.cancel();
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
        window.speechSynthesis.speak(utterance);
      } catch {
        finishAfterEchoCooldown();
      }
    },
    [enterListeningState, updateStatus]
  );

  // Speak AI response or greeting using progressive Indian Neural TTS + 220ms echo guard
  const speakResponse = useCallback(
    async (rawText: string, langOverride?: string, isGreetingTurn: boolean = false) => {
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
      const streamUrl = voiceService.getStreamTtsUrl(cleanText, activeLang, pref);
      const audio = new Audio(streamUrl);
      currentAudioRef.current = audio;
      setTtsEngine(pref === 'svara' ? 'svara_tts' : 'neural_indic_tts');

      let settledFallback = false;

      const handlePlaybackDone = () => {
        if (speechTokenRef.current !== myToken) return;
        if (playbackWatchdogRef.current) {
          clearTimeout(playbackWatchdogRef.current);
          playbackWatchdogRef.current = null;
        }
        if (currentAudioRef.current === audio) {
          currentAudioRef.current = null;
        }
        // Strict 220ms echo guard cooldown before turning mic orb emerald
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

      const runBlobOrBrowserFallback = async () => {
        if (settledFallback || !isSessionActiveRef.current || speechTokenRef.current !== myToken) return;
        settledFallback = true;
        if (playbackWatchdogRef.current) {
          clearTimeout(playbackWatchdogRef.current);
          playbackWatchdogRef.current = null;
        }
        const abortCtrl = new AbortController();
        ttsAbortControllerRef.current = abortCtrl;
        try {
          const synthRes = await voiceService.synthesizeSpeech(
            cleanText,
            activeLang,
            'calm',
            pref,
            abortCtrl.signal
          );
          if (!isSessionActiveRef.current || speechTokenRef.current !== myToken) {
            isSpeakingRef.current = false;
            return;
          }
          if (!synthRes.fallback && synthRes.audioUrl) {
            setTtsEngine(synthRes.engine || 'neural_indic_tts');
            currentAudioUrlRef.current = synthRes.audioUrl;
            const blobAudio = new Audio(synthRes.audioUrl);
            currentAudioRef.current = blobAudio;
            blobAudio.onended = () => {
              if (currentAudioUrlRef.current) {
                URL.revokeObjectURL(currentAudioUrlRef.current);
                currentAudioUrlRef.current = null;
              }
              currentAudioRef.current = null;
              handlePlaybackDone();
            };
            blobAudio.onerror = () => {
              if (speechTokenRef.current === myToken) {
                fallbackBrowserSpeech(cleanText, activeLang, myToken);
              }
            };
            await blobAudio.play();
            return;
          }
        } catch (err: any) {
          if (err?.name !== 'AbortError') {
            console.warn('Backend TTS blob fallback failed:', err);
          }
        }
        if (speechTokenRef.current === myToken) {
          fallbackBrowserSpeech(cleanText, activeLang, myToken);
        }
      };

      audio.onended = handlePlaybackDone;
      audio.onerror = () => {
        void runBlobOrBrowserFallback();
      };

      // Watchdog if streaming URL hangs > 12s without starting or ending
      playbackWatchdogRef.current = setTimeout(() => {
        if (speechTokenRef.current === myToken && isSpeakingRef.current) {
          void runBlobOrBrowserFallback();
        }
      }, 12000);

      try {
        await audio.play();
      } catch (err) {
        console.warn('Progressive TTS stream autoplay/network issue, falling back:', err);
        await runBlobOrBrowserFallback();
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
    if (silenceTimerRef.current) {
      clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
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
          if (normalized.intakeSummary) {
            setIntakeSummary(normalized.intakeSummary);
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
          await speakResponse(normalized.text, effectiveReplyLang, false);
        } else {
          turnStartTimeRef.current = null;
          enterListeningState();
        }
      } catch (err) {
        turnStartTimeRef.current = null;
        console.error('AI dialogue request failed:', err);
        toast.error('Could not reach SevaSetu AI. Please try again.');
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

      const wispr = await voiceService.wisprCleanDetailed(cleanedRaw, explicitLang || languageRef.current);
      await processFinalUserPrompt(wispr.cleaned, explicitLang || languageRef.current, {
        styleHint: wispr.style_hint,
      });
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

    const capturedInterim = transcriptRef.current.trim();
    const hadRealFrames = speechFrameCountRef.current >= 2;

    // Discard empty or sub-threshold fan-noise clips silently without calling backend AI
    if (!hadRealFrames && !capturedInterim) {
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ action: 'reset' }));
      }
      speechDetectedRef.current = false;
      speechFrameCountRef.current = 0;
      showSubtleSilenceHint();
      return;
    }

    stopInterimTicker();
    turnStartTimeRef.current = performance.now();
    updateStatus('processing');

    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ action: 'finish', interim_text: capturedInterim }));

      processingGuardTimerRef.current = setTimeout(async () => {
        if (
          statusRef.current === 'processing' &&
          isSessionActiveRef.current &&
          !processingLockRef.current
        ) {
          console.warn('STT response timeout; recovering with interim transcript');
          if (capturedInterim) {
            const wispr = await voiceService.wisprCleanDetailed(capturedInterim, languageRef.current);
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
        streamRef.current = stream;

        const AudioCtxClass = window.AudioContext || (window as any).webkitAudioContext;
        const audioCtx = new AudioCtxClass();
        if (audioCtx.state === 'suspended') {
          await audioCtx.resume();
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
          if (!isSessionActiveRef.current || greetingPlayedRef.current) return;
          greetingPlayedRef.current = true;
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
        const greetingFallbackTimer = setTimeout(triggerGreetingOnce, 750);

        ws.onopen = () => {
          clearTimeout(greetingFallbackTimer);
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
          clearTimeout(greetingFallbackTimer);
          console.warn('Voice WebSocket connection failed; using hybrid interim fallback');
          if (isSessionActiveRef.current && !greetingPlayedRef.current) {
            triggerGreetingOnce();
          } else if (isSessionActiveRef.current && statusRef.current === 'connecting') {
            enterListeningState();
          }
        };

        // Adaptive low-latency 16kHz Int16 mono PCM streaming + 850ms end-of-speech VAD
        processor.onaudioprocess = (e) => {
          if (
            isSpeakingRef.current ||
            isMutedRef.current ||
            statusRef.current === 'greeting' ||
            statusRef.current !== 'listening'
          ) {
            return;
          }

          const inputData = e.inputBuffer.getChannelData(0);

          let sum = 0;
          for (let i = 0; i < inputData.length; i++) {
            sum += inputData[i] * inputData[i];
          }
          const rms = Math.sqrt(sum / inputData.length);
          const normalizedLevel = Math.min(100, Math.round(rms * 500));
          setAudioLevel(normalizedLevel);

          if (!speechDetectedRef.current) {
            ambientNoiseFloorRef.current = Math.min(
              ambientNoiseFloorRef.current * 0.92 + normalizedLevel * 0.08,
              18
            );
          }

          const pcm16 = downsampleTo16k(inputData, hardwareSampleRate);
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(pcm16.buffer);
          }

          const speechThreshold = Math.max(9, ambientNoiseFloorRef.current + 6);

          if (normalizedLevel > speechThreshold) {
            speechFrameCountRef.current += 1;
            if (speechFrameCountRef.current >= 2) {
              speechDetectedRef.current = true;
              setSilenceHint(null);
            }
            if (silenceTimerRef.current) {
              clearTimeout(silenceTimerRef.current);
              silenceTimerRef.current = null;
            }
          } else if (speechDetectedRef.current) {
            if (!silenceTimerRef.current) {
              silenceTimerRef.current = setTimeout(() => {
                void triggerFinishSpeech();
              }, 850);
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
