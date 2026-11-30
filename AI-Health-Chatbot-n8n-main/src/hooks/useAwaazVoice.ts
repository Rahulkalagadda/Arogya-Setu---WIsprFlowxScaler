import { useCallback, useEffect, useRef, useState } from 'react';
import { awaazApi, MedoraBookingTurnResponse, ProcessTurnResponse } from '../services/awaazApi';
import {
  AUTO_DETECT_GREETING,
  GREETINGS_BY_LANG,
  HINGLISH_GREETING,
  getEffectiveLang,
} from '../data/awaazCopy';
import {
  AwaazLanguage,
  ConversationTurn,
  EmergencyInfo,
  LowConfidenceSegment,
  MedoraBookingState,
  ResolvedLanguage,
  SessionLanguageState,
  SpeakerContext,
  StructuredExtraction,
  TranscriptDisplayPref,
  VoiceConversationState,
} from '../types/awaaz';

function isSpokenBookingIntent(text: string): boolean {
  const low = (text || '').trim().toLowerCase();
  if (!low) return false;
  return (
    /\b(book|schedule)\b.*\b(appointment|doctor|hospital|slot)\b/i.test(low) ||
    /\bappointment\b/i.test(low) ||
    /अपॉइंटमेंट|बुक|डॉक्टर.*(मिलना|दाखवायच|भेटायच|बुक)/i.test(low)
  );
}

const BOOKING_GREETINGS: Record<ResolvedLanguage, string> = {
  en: 'Sure, I can help you find a Medora hospital and book an appointment. Which Indian state or city are you in?',
  hi: 'जी बिल्कुल, मैं आपको Medora अस्पताल में अपॉइंटमेंट बुक करने में मदद करूँगा। कृपया अपना राज्य या शहर बताएं।',
  mr: 'हो नक्की, मी तुम्हाला Medora रुग्णालयात अपॉइंटमेंट बुक करण्यात मदत करतो. कृपया तुमचे राज्य किंवा शहर सांगा.',
};

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  0: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<SpeechRecognitionResultLike>;
}

interface SpeechRecognitionInstanceLike {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((e: SpeechRecognitionEventLike) => void) | null;
  onerror: (() => void) | null;
  start: () => void;
  stop: () => void;
}

type SpeechRecognitionConstructor = new () => SpeechRecognitionInstanceLike;

interface WindowWithSpeech extends Window {
  SpeechRecognition?: SpeechRecognitionConstructor;
  webkitSpeechRecognition?: SpeechRecognitionConstructor;
  webkitAudioContext?: typeof AudioContext;
}

interface UseAwaazVoiceProps {
  language: AwaazLanguage;
  transcriptDisplayPref: TranscriptDisplayPref;
  speakerContext: SpeakerContext;
  subjectLabel?: string | null;
  consentGranted: boolean;
  onEmergencyDetected?: (emergency: EmergencyInfo) => void;
  onSummaryReady?: (summaryText: string, structured: StructuredExtraction) => void;
}

const LOCALE_MAP: Record<ResolvedLanguage, string> = {
  mr: 'mr-IN',
  hi: 'hi-IN',
  en: 'en-IN',
};

/**
 * Downsample hardware Float32 PCM (48kHz, 44.1kHz, etc.) cleanly to 16kHz Int16 PCM.
 * Uses exact block averaging for integer ratios (e.g. 48kHz -> 16kHz) and linear
 * interpolation for non-integer ratios (e.g. 44.1kHz -> 16kHz) to avoid aliasing.
 */
function downsampleTo16k(buffer: Float32Array, inputSampleRate: number): Int16Array {
  if (inputSampleRate === 16000) {
    const out = new Int16Array(buffer.length);
    for (let i = 0; i < buffer.length; i++) {
      const s = Math.max(-1, Math.min(1, buffer[i]));
      out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    return out;
  }

  const ratio = inputSampleRate / 16000;
  const newLength = Math.max(1, Math.round(buffer.length / ratio));
  const result = new Int16Array(newLength);

  if (Number.isInteger(ratio)) {
    const step = ratio;
    for (let i = 0; i < newLength; i++) {
      const start = i * step;
      const end = Math.min(buffer.length, start + step);
      let accum = 0;
      let count = 0;
      for (let j = start; j < end; j++) {
        accum += buffer[j];
        count++;
      }
      const sample = count > 0 ? accum / count : 0;
      const s = Math.max(-1, Math.min(1, sample));
      result[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    return result;
  }

  for (let i = 0; i < newLength; i++) {
    const pos = i * ratio;
    const idx0 = Math.floor(pos);
    const idx1 = Math.min(buffer.length - 1, idx0 + 1);
    const frac = pos - idx0;
    const sample = buffer[idx0] * (1 - frac) + buffer[idx1] * frac;
    const s = Math.max(-1, Math.min(1, sample));
    result[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  return result;
}

function initialLangState(lang: AwaazLanguage): SessionLanguageState {
  if (lang === 'hinglish') {
    return {
      detected_language: 'hi',
      response_language: 'hi',
      transcript_script: 'latn',
      language_mode: 'hinglish',
    };
  }
  if (lang === 'mr') {
    return {
      detected_language: 'mr',
      response_language: 'mr',
      transcript_script: 'deva',
      language_mode: 'mr',
    };
  }
  if (lang === 'hi') {
    return {
      detected_language: 'hi',
      response_language: 'hi',
      transcript_script: 'deva',
      language_mode: 'hi',
    };
  }
  if (lang === 'en') {
    return {
      detected_language: 'en',
      response_language: 'en',
      transcript_script: 'latn',
      language_mode: 'en',
    };
  }
  // Auto-detect must NOT assume English before the user speaks!
  return {
    detected_language: 'undetermined',
    response_language: 'undetermined',
    transcript_script: 'latn',
    language_mode: 'auto',
  };
}

export function useAwaazVoice({
  language,
  transcriptDisplayPref,
  speakerContext,
  subjectLabel,
  consentGranted,
  onEmergencyDetected,
  onSummaryReady,
}: UseAwaazVoiceProps) {
  const [voiceState, setVoiceState] = useState<VoiceConversationState>('connecting');
  const [liveTranscript, setLiveTranscript] = useState('');
  const [turns, setTurns] = useState<ConversationTurn[]>([]);
  const [sessionLanguageState, setSessionLanguageState] = useState<SessionLanguageState>(() =>
    initialLangState(language)
  );
  const [detectedLanguage, setDetectedLanguage] = useState<ResolvedLanguage>(
    getEffectiveLang(language)
  );
  const [audioLevel, setAudioLevel] = useState(0);
  const [sttProvider, setSttProvider] = useState<string>('groq_whisper');
  const [ttsProvider, setTtsProvider] = useState<string>('neural_indic_tts');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [silenceHint, setSilenceHint] = useState<string | null>(null);
  const [structuredExtraction, setStructuredExtraction] = useState<StructuredExtraction>({
    speaker_context: speakerContext,
    subject_label: subjectLabel || null,
    reported_symptoms: [],
    duration: null,
    severity_or_context: null,
    medications_mentioned: [],
    uncertain_fields: [],
    missing_fields: ['main_concern'],
    user_confirmed: false,
  });
  const [draftSummary, setDraftSummary] = useState('');
  const [readyForSummary, setReadyForSummary] = useState(false);
  const [bookingMode, setBookingModeState] = useState(false);
  const [bookingState, setBookingState] = useState<MedoraBookingState | null>(null);
  const [medoraError, setMedoraError] = useState<string | null>(null);
  const bookingModeRef = useRef(false);
  const bookingSessionIdRef = useRef<string | null>(null);

  const isSessionActiveRef = useRef(false);
  const voiceStateRef = useRef<VoiceConversationState>('connecting');
  const languageRef = useRef<AwaazLanguage>(language);
  const displayPrefRef = useRef<TranscriptDisplayPref>(transcriptDisplayPref);
  const sessionLangStateRef = useRef<SessionLanguageState>(initialLangState(language));
  const detectedLangRef = useRef<ResolvedLanguage>(getEffectiveLang(language));
  const speakerContextRef = useRef<SpeakerContext>(speakerContext);
  const subjectLabelRef = useRef<string | null | undefined>(subjectLabel);
  const consentRef = useRef<boolean>(consentGranted);
  const turnsRef = useRef<ConversationTurn[]>([]);
  const transcriptRef = useRef<string>('');
  const pendingSttMetaRef = useRef<{
    originalText?: string;
    isLowConfidence?: boolean;
    lowConfidenceSegments?: LowConfidenceSegment[];
  }>({});
  const preSpeechBufferRef = useRef<ArrayBuffer[]>([]);
  const echoCooldownUntilRef = useRef<number>(0);
  const processingLockRef = useRef(false);
  const isSpeakingRef = useRef(false);
  const isPausedRef = useRef(false);
  const speechDetectedRef = useRef(false);
  const speechFrameCountRef = useRef(0);
  const ambientNoiseFloorRef = useRef(6);
  const greetingPlayedRef = useRef(false);
  const speechTokenRef = useRef(0);

  const wsRef = useRef<WebSocket | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const currentAudioRef = useRef<HTMLAudioElement | null>(null);
  const currentAudioUrlRef = useRef<string | null>(null);
  const tickerRecRef = useRef<SpeechRecognitionInstanceLike | null>(null);
  const silenceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const silenceHintTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const processingGuardTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const playbackWatchdogRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const onEmergencyRef = useRef(onEmergencyDetected);
  const onSummaryReadyRef = useRef(onSummaryReady);

  useEffect(() => {
    onEmergencyRef.current = onEmergencyDetected;
    onSummaryReadyRef.current = onSummaryReady;
  }, [onEmergencyDetected, onSummaryReady]);

  useEffect(() => {
    languageRef.current = language;
    if (language !== 'auto') {
      const next = initialLangState(language);
      sessionLangStateRef.current = next;
      setSessionLanguageState(next);
      if (next.response_language !== 'undetermined') {
        detectedLangRef.current = next.response_language;
        setDetectedLanguage(next.response_language);
      }
    }
  }, [language]);

  useEffect(() => {
    displayPrefRef.current = transcriptDisplayPref;
  }, [transcriptDisplayPref]);

  useEffect(() => {
    speakerContextRef.current = speakerContext;
    subjectLabelRef.current = subjectLabel;
    consentRef.current = consentGranted;
  }, [speakerContext, subjectLabel, consentGranted]);

  const setStateSafe = useCallback((next: VoiceConversationState) => {
    voiceStateRef.current = next;
    setVoiceState(next);
  }, []);

  const setTranscriptSafe = useCallback((val: string) => {
    transcriptRef.current = val;
    setLiveTranscript(val);
  }, []);

  const showSilenceHint = useCallback((lang: ResolvedLanguage | 'undetermined') => {
    const msg =
      lang === 'mr'
        ? 'स्पष्ट ऐकू आले नाही, कृपया पुन्हा हळू बोला.'
        : lang === 'hi'
          ? 'स्पष्ट सुनाई नहीं दिया, कृपया धीरे और साफ बोलें।'
          : lang === 'undetermined'
            ? 'स्पष्ट सुनाई नहीं दिया — कृपया हिन्दी, मराठी, Hinglish या English में धीरे बोलें।'
            : "Didn't catch that clearly — please speak slowly or type below.";
    setSilenceHint(msg);
    if (silenceHintTimerRef.current) clearTimeout(silenceHintTimerRef.current);
    silenceHintTimerRef.current = setTimeout(() => setSilenceHint(null), 4000);
  }, []);

  const stopAudioPlayback = useCallback(() => {
    speechTokenRef.current += 1;
    isSpeakingRef.current = false;
    if (playbackWatchdogRef.current) {
      clearTimeout(playbackWatchdogRef.current);
      playbackWatchdogRef.current = null;
    }
    if (currentAudioRef.current) {
      try {
        currentAudioRef.current.pause();
        currentAudioRef.current.src = '';
      } catch {
        // Ignore media element cleanup errors
      }
      currentAudioRef.current = null;
    }
    if (currentAudioUrlRef.current) {
      try {
        URL.revokeObjectURL(currentAudioUrlRef.current);
      } catch {
        // Ignore blob URL cleanup errors
      }
      currentAudioUrlRef.current = null;
    }
    if (typeof window !== 'undefined' && window.speechSynthesis) {
      try {
        window.speechSynthesis.cancel();
      } catch {
        // Ignore SpeechSynthesis cleanup errors
      }
    }
  }, []);

  const stopBrowserTicker = useCallback(() => {
    if (tickerRecRef.current) {
      try {
        tickerRecRef.current.stop();
      } catch {
        // Ignore SpeechRecognition stop errors
      }
      tickerRecRef.current = null;
    }
  }, []);

  const startBrowserTicker = useCallback(
    (langCode: AwaazLanguage, forceFallback = false) => {
      stopBrowserTicker();
      if (isPausedRef.current || !isSessionActiveRef.current) return;
      // Only run browser SpeechRecognition when an explicit language is selected (not 'auto' or 'hinglish' unless WS is down)
      if ((langCode === 'auto' || langCode === 'hinglish') && !forceFallback) return;

      const win = window as WindowWithSpeech;
      const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
      if (!SpeechRec) return;

      try {
        const rec = new SpeechRec();
        rec.continuous = true;
        rec.interimResults = true;
        const effectiveLang = getEffectiveLang(langCode, detectedLangRef.current);
        rec.lang = LOCALE_MAP[effectiveLang] || 'hi-IN';
        rec.onresult = (e: SpeechRecognitionEventLike) => {
          if (isSpeakingRef.current || isPausedRef.current || voiceStateRef.current !== 'listening') {
            return;
          }
          let combined = '';
          for (let i = 0; i < e.results.length; i++) {
            combined += e.results[i][0].transcript + ' ';
          }
          const cleaned = combined.trim();
          if (cleaned) {
            setSilenceHint(null);
            setTranscriptSafe(cleaned);
            speechDetectedRef.current = true;
            speechFrameCountRef.current = Math.max(speechFrameCountRef.current, 3);
          }
        };
        rec.onerror = () => {};
        rec.start();
        tickerRecRef.current = rec;
      } catch {
        // Browser SpeechRecognition unavailable or blocked
      }
    },
    [setTranscriptSafe, stopBrowserTicker]
  );

  const enterListening = useCallback(
    (withEchoCooldown = false) => {
      if (!isSessionActiveRef.current || isPausedRef.current) return;
      speechDetectedRef.current = false;
      speechFrameCountRef.current = 0;
      preSpeechBufferRef.current = [];
      pendingSttMetaRef.current = {};
      if (withEchoCooldown) {
        echoCooldownUntilRef.current = Date.now() + 350;
      }
      setTranscriptSafe('');
      setErrorMessage(null);
      setStateSafe('listening');
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        try {
          wsRef.current.send(JSON.stringify({ action: 'reset' }));
        } catch {
          // Ignore socket send errors during reset
        }
      }
      const wsBroken = !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN;
      startBrowserTicker(languageRef.current, wsBroken);
    },
    [setStateSafe, setTranscriptSafe, startBrowserTicker]
  );

  const speakText = useCallback(
    async (text: string, lang: ResolvedLanguage, isGreeting = false) => {
      if (!text.trim()) return;
      stopAudioPlayback();
      stopBrowserTicker();

      const token = ++speechTokenRef.current;
      isSpeakingRef.current = true;
      setStateSafe(isGreeting ? 'greeting' : 'speaking');

      const finishSpeech = () => {
        if (token !== speechTokenRef.current) return;
        isSpeakingRef.current = false;
        if (playbackWatchdogRef.current) {
          clearTimeout(playbackWatchdogRef.current);
          playbackWatchdogRef.current = null;
        }
        if (isSessionActiveRef.current && !isPausedRef.current && voiceStateRef.current !== 'error') {
          enterListening(true);
        }
      };

      playbackWatchdogRef.current = setTimeout(finishSpeech, 28000);

      const fallbackBrowserTTS = () => {
        if (token !== speechTokenRef.current) return;
        if (typeof window === 'undefined' || !window.speechSynthesis) {
          finishSpeech();
          return;
        }
        try {
          setTtsProvider('browser_speech_synthesis');
          window.speechSynthesis.cancel();
          const utter = new SpeechSynthesisUtterance(text);
          utter.lang = LOCALE_MAP[lang] || 'hi-IN';
          utter.rate = 0.96;
          utter.onend = finishSpeech;
          utter.onerror = finishSpeech;
          window.speechSynthesis.speak(utter);
        } catch {
          finishSpeech();
        }
      };

      try {
        const streamUrl = awaazApi.getStreamTtsUrl(text, lang, 'female');
        const audio = new Audio(streamUrl);
        currentAudioRef.current = audio;
        setTtsProvider('neural_indic_tts');
        audio.onended = finishSpeech;
        audio.onerror = fallbackBrowserTTS;
        await audio.play();
      } catch {
        fallbackBrowserTTS();
      }
    },
    [enterListening, setStateSafe, stopAudioPlayback, stopBrowserTicker]
  );

  const applyTurnResponse = useCallback(
    async (userText: string, res: ProcessTurnResponse, editedTurnId?: string) => {
      if (res.session_language_state) {
        sessionLangStateRef.current = res.session_language_state;
        setSessionLanguageState(res.session_language_state);
      }
      const respLang: ResolvedLanguage =
        res.response_language === 'hi' || res.response_language === 'mr' || res.response_language === 'en'
          ? res.response_language
          : res.detected_language === 'hi' || res.detected_language === 'mr' || res.detected_language === 'en'
            ? res.detected_language
            : detectedLangRef.current;

      detectedLangRef.current = respLang;
      setDetectedLanguage(respLang);
      setStructuredExtraction(res.structured_extraction);
      if (res.summary_text) {
        setDraftSummary(res.summary_text);
      }
      setReadyForSummary(res.ready_for_summary);

      const sttMeta = pendingSttMetaRef.current;
      pendingSttMetaRef.current = {};

      setTurns((prev) => {
        let next = [...prev];
        if (!res.urdu_rejected && res.normalized_text) {
          if (editedTurnId) {
            next = next.map((t) =>
              t.id === editedTurnId
                ? {
                    ...t,
                    text: res.normalized_text || userText,
                    originalText: res.original_text || userText,
                    editedByUser: true,
                    isLowConfidence: false,
                    lowConfidenceSegments: [],
                    appliedCorrections: res.applied_corrections,
                    uncertainTerms: res.uncertain_terms,
                  }
                : t
            );
          } else {
            next.push({
              id: `u_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
              role: 'user',
              text: res.normalized_text || userText,
              originalText: sttMeta.originalText || res.original_text || res.raw_text,
              rawText: res.raw_text,
              language: respLang,
              script: res.transcript_script,
              timestamp: new Date().toISOString(),
              isLowConfidence: sttMeta.isLowConfidence,
              lowConfidenceSegments: sttMeta.lowConfidenceSegments,
              appliedCorrections: res.applied_corrections,
              uncertainTerms: res.uncertain_terms,
            });
          }
        }

        if (res.assistant_reply) {
          next.push({
            id: `a_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
            role: 'assistant',
            text: res.assistant_reply,
            language: respLang,
            ttsLanguage: res.tts_language || respLang,
            script: res.transcript_script,
            timestamp: new Date().toISOString(),
          });
        }
        turnsRef.current = next;
        return next;
      });

      const ttsLang = res.tts_language || respLang;
      if (res.is_emergency) {
        stopAudioPlayback();
        stopBrowserTicker();
        onEmergencyRef.current?.(res.emergency);
        void speakText(res.assistant_reply, ttsLang, false);
        return;
      }

      if (res.ready_for_summary) {
        onSummaryReadyRef.current?.(res.summary_text, res.structured_extraction);
      }

      await speakText(res.assistant_reply, ttsLang, false);
    },
    [speakText, stopAudioPlayback, stopBrowserTicker]
  );

  const setBookingMode = useCallback((enabled: boolean) => {
    bookingModeRef.current = enabled;
    setBookingModeState(enabled);
    if (!enabled) {
      bookingSessionIdRef.current = null;
      setBookingState(null);
      setMedoraError(null);
    }
  }, []);

  const applyBookingResponse = useCallback(
    async (userText: string, res: MedoraBookingTurnResponse, appendUser = true) => {
      if (res.session_language_state) {
        sessionLangStateRef.current = res.session_language_state;
        setSessionLanguageState(res.session_language_state);
      }
      const respLang: ResolvedLanguage =
        res.response_language === 'hi' || res.response_language === 'mr' || res.response_language === 'en'
          ? res.response_language
          : res.detected_language === 'hi' || res.detected_language === 'mr' || res.detected_language === 'en'
            ? res.detected_language
            : detectedLangRef.current;

      detectedLangRef.current = respLang;
      setDetectedLanguage(respLang);
      setMedoraError(res.medora_error || null);

      if (res.booking) {
        bookingSessionIdRef.current = res.booking.booking_session_id;
        setBookingState(res.booking);
      }

      const sttMeta = pendingSttMetaRef.current;
      pendingSttMetaRef.current = {};

      setTurns((prev) => {
        const next = [...prev];
        if (appendUser && userText && !res.needs_repeat) {
          next.push({
            id: `u_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
            role: 'user',
            text: res.display_text || userText,
            originalText: sttMeta.originalText || res.original_text || userText,
            language: respLang,
            script: res.transcript_script,
            timestamp: new Date().toISOString(),
          });
        }
        if (res.assistant_reply) {
          next.push({
            id: `a_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
            role: 'assistant',
            text: res.assistant_reply,
            language: respLang,
            ttsLanguage: res.tts_language || respLang,
            script: res.transcript_script,
            timestamp: new Date().toISOString(),
          });
        }
        turnsRef.current = next;
        return next;
      });

      const ttsLang = res.tts_language || respLang;
      if (res.is_emergency && res.emergency) {
        stopAudioPlayback();
        stopBrowserTicker();
        onEmergencyRef.current?.(res.emergency);
        void speakText(res.assistant_reply, ttsLang, false);
        return;
      }

      await speakText(res.assistant_reply, ttsLang, false);
    },
    [speakText, stopAudioPlayback, stopBrowserTicker]
  );

  const performBookingAction = useCallback(
    async (action: string, value?: unknown) => {
      if (!consentRef.current) return;
      stopAudioPlayback();
      stopBrowserTicker();
      setStateSafe('processing');
      try {
        const res = await awaazApi.bookingAction({
          action,
          value,
          language: languageRef.current,
          booking_session_id: bookingSessionIdRef.current,
          session_language_state: sessionLangStateRef.current,
          consent_granted: consentRef.current,
        });
        await applyBookingResponse('', res, false);
      } catch (err: unknown) {
        setErrorMessage(err instanceof Error ? err.message : 'Could not update Medora booking.');
        setStateSafe('error');
      }
    },
    [applyBookingResponse, setStateSafe, stopAudioPlayback, stopBrowserTicker]
  );

  const handleFinalUserText = useCallback(
    async (text: string, reason?: string) => {
      if (processingGuardTimerRef.current) {
        clearTimeout(processingGuardTimerRef.current);
        processingGuardTimerRef.current = null;
      }

      const trimmed = (text || '').trim();
      if (!trimmed) {
        processingLockRef.current = false;
        if (reason === 'urdu_script_rejected') {
          showSilenceHint('undetermined');
        } else if (reason) {
          showSilenceHint(sessionLangStateRef.current.response_language);
        }
        if (isSessionActiveRef.current && !isPausedRef.current) {
          enterListening(false);
        }
        return;
      }

      if (processingLockRef.current) return;
      processingLockRef.current = true;
      setStateSafe('processing');
      setSilenceHint(null);
      setTranscriptSafe(trimmed);

      const trueTextForUnderstanding = pendingSttMetaRef.current.originalText || trimmed;
      const isLowConf = Boolean(pendingSttMetaRef.current.isLowConfidence);

      try {
        if (bookingModeRef.current || isSpokenBookingIntent(trueTextForUnderstanding)) {
          if (!bookingModeRef.current) {
            bookingModeRef.current = true;
            setBookingModeState(true);
          }
          const bRes = await awaazApi.processBookingTurn({
            text: trueTextForUnderstanding,
            language: languageRef.current,
            transcript_display_pref: displayPrefRef.current,
            booking_session_id: bookingSessionIdRef.current,
            session_language_state: sessionLangStateRef.current,
            consent_granted: consentRef.current,
            is_low_confidence_audio: isLowConf,
            reason: draftSummary || undefined,
          });
          await applyBookingResponse(trimmed, bRes, true);
        } else {
          const res = await awaazApi.processTurn({
            text: trueTextForUnderstanding,
            language: languageRef.current,
            transcript_display_pref: displayPrefRef.current,
            session_language_state: sessionLangStateRef.current,
            speaker_context: speakerContextRef.current,
            subject_label: subjectLabelRef.current,
            history: turnsRef.current.map((t) => ({
              role: t.role,
              text: t.originalText || t.text,
            })),
            consent_granted: consentRef.current,
          });
          await applyTurnResponse(trimmed, res);
        }
      } catch (err: unknown) {
        setErrorMessage(
          err instanceof Error ? err.message : 'Unable to connect to SevaSetu Awaaz server.'
        );
        setStateSafe('error');
      } finally {
        processingLockRef.current = false;
      }
    },
    [
      applyBookingResponse,
      applyTurnResponse,
      draftSummary,
      enterListening,
      setStateSafe,
      setTranscriptSafe,
      showSilenceHint,
    ]
  );

  const triggerFinishSpeech = useCallback(() => {
    if (voiceStateRef.current !== 'listening' || processingLockRef.current) return;
    if (silenceTimerRef.current) {
      clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }

    const interim = transcriptRef.current.trim();
    const hadRealFrames = speechFrameCountRef.current >= 3;

    if (!hadRealFrames && !interim) {
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        try {
          wsRef.current.send(JSON.stringify({ action: 'reset' }));
        } catch {
          // Ignore socket send errors
        }
      }
      preSpeechBufferRef.current = [];
      speechDetectedRef.current = false;
      speechFrameCountRef.current = 0;
      showSilenceHint(sessionLangStateRef.current.response_language);
      return;
    }

    stopBrowserTicker();
    setStateSafe('processing');

    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ action: 'finish', interim_text: interim }));
      processingGuardTimerRef.current = setTimeout(() => {
        if (voiceStateRef.current === 'processing' && isSessionActiveRef.current && !processingLockRef.current) {
          if (interim) {
            void handleFinalUserText(interim);
          } else {
            showSilenceHint(sessionLangStateRef.current.response_language);
            enterListening(false);
          }
        }
      }, 10000);
    } else if (interim) {
      void handleFinalUserText(interim);
    } else {
      showSilenceHint(sessionLangStateRef.current.response_language);
      enterListening(false);
    }
  }, [enterListening, handleFinalUserText, setStateSafe, showSilenceHint, stopBrowserTicker]);

  const cleanupHardware = useCallback(() => {
    stopBrowserTicker();
    if (silenceTimerRef.current) {
      clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
    if (processingGuardTimerRef.current) {
      clearTimeout(processingGuardTimerRef.current);
      processingGuardTimerRef.current = null;
    }
    if (processorRef.current) {
      try {
        processorRef.current.disconnect();
      } catch {
        // Ignore node disconnect errors
      }
      processorRef.current = null;
    }
    if (audioCtxRef.current) {
      try {
        void audioCtxRef.current.close();
      } catch {
        // Ignore AudioContext close errors
      }
      audioCtxRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (wsRef.current) {
      try {
        wsRef.current.close();
      } catch {
        // Ignore WebSocket close errors
      }
      wsRef.current = null;
    }
  }, [stopBrowserTicker]);

  const startConversation = useCallback(
    async (greetOnStart = true) => {
      if (!consentRef.current) {
        setErrorMessage('Consent is required before starting voice listening.');
        setStateSafe('error');
        return;
      }

      cleanupHardware();
      stopAudioPlayback();
      isSessionActiveRef.current = true;
      isPausedRef.current = false;
      processingLockRef.current = false;
      greetingPlayedRef.current = false;
      setErrorMessage(null);
      setSilenceHint(null);
      setStateSafe('connecting');

      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        setSttProvider('browser_speech_recognition');
        setErrorMessage(
          'Microphone capture is not available in this browser. You can use the text input below.'
        );
        setStateSafe('error');
        return;
      }

      try {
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

        const win = window as WindowWithSpeech;
        const AudioCtx = window.AudioContext || win.webkitAudioContext;
        if (!AudioCtx) {
          throw new Error('Web Audio API unavailable');
        }
        const audioCtx = new AudioCtx();
        if (audioCtx.state === 'suspended') await audioCtx.resume();
        audioCtxRef.current = audioCtx;
        const sampleRate = audioCtx.sampleRate || 48000;

        const source = audioCtx.createMediaStreamSource(stream);
        const processor = audioCtx.createScriptProcessor(2048, 1, 1);
        processorRef.current = processor;

        const ws = new WebSocket(
          awaazApi.getStreamWebSocketUrl(languageRef.current, displayPrefRef.current)
        );
        wsRef.current = ws;

        const runGreetingOnce = () => {
          if (!isSessionActiveRef.current || greetingPlayedRef.current) return;
          greetingPlayedRef.current = true;
          if (greetOnStart && turnsRef.current.length === 0) {
            let greeting = AUTO_DETECT_GREETING;
            let ttsLang: ResolvedLanguage = 'hi';
            let turnLang: ResolvedLanguage = 'hi';

            if (bookingModeRef.current) {
              const eff = getEffectiveLang(languageRef.current);
              greeting = BOOKING_GREETINGS[eff] || BOOKING_GREETINGS.en;
              ttsLang = eff;
              turnLang = eff;
            } else if (languageRef.current === 'hinglish' || displayPrefRef.current === 'hinglish') {
              greeting = HINGLISH_GREETING;
              ttsLang = 'hi';
              turnLang = 'hi';
            } else if (languageRef.current !== 'auto') {
              const eff = getEffectiveLang(languageRef.current);
              greeting = GREETINGS_BY_LANG[eff];
              ttsLang = eff;
              turnLang = eff;
            }

            const turn: ConversationTurn = {
              id: `g_${Date.now()}`,
              role: 'assistant',
              text: greeting,
              language: turnLang,
              ttsLanguage: ttsLang,
              timestamp: new Date().toISOString(),
            };
            turnsRef.current = [turn];
            setTurns([turn]);
            void speakText(greeting, ttsLang, true);
          } else {
            enterListening(false);
          }
        };

        const greetFallback = setTimeout(runGreetingOnce, 800);

        ws.onopen = () => {
          clearTimeout(greetFallback);
          runGreetingOnce();
        };

        ws.onmessage = async (event) => {
          try {
            const msg = JSON.parse(event.data);
            if (msg.type === 'ready' && msg.engine) {
              setSttProvider(msg.engine);
            } else if (msg.type === 'partial' && msg.text && voiceStateRef.current === 'listening') {
              setSilenceHint(null);
              setTranscriptSafe(msg.text);
              speechDetectedRef.current = true;
              speechFrameCountRef.current = Math.max(speechFrameCountRef.current, 3);
            } else if (msg.type === 'final') {
              if (
                msg.session_language_state &&
                msg.session_language_state.response_language !== 'undetermined'
              ) {
                sessionLangStateRef.current = msg.session_language_state;
                setSessionLanguageState(msg.session_language_state);
                detectedLangRef.current = msg.session_language_state.response_language;
                setDetectedLanguage(msg.session_language_state.response_language);
              }
              pendingSttMetaRef.current = {
                originalText: msg.original_text || msg.raw || msg.text,
                isLowConfidence: !!msg.is_low_confidence,
                lowConfidenceSegments: msg.low_confidence_segments || [],
              };
              await handleFinalUserText(msg.text || '', msg.reason);
            }
          } catch {
            // Ignore malformed socket frames
          }
        };

        ws.onerror = () => {
          clearTimeout(greetFallback);
          setSttProvider('browser_speech_recognition');
          if (isSessionActiveRef.current && !greetingPlayedRef.current) {
            runGreetingOnce();
          }
        };

        processor.onaudioprocess = (e) => {
          if (
            isSpeakingRef.current ||
            isPausedRef.current ||
            voiceStateRef.current !== 'listening' ||
            Date.now() < echoCooldownUntilRef.current
          ) {
            return;
          }

          const input = e.inputBuffer.getChannelData(0);
          let sum = 0;
          for (let i = 0; i < input.length; i++) sum += input[i] * input[i];
          const rms = Math.sqrt(sum / input.length);
          const level = Math.min(100, Math.round(rms * 500));
          setAudioLevel(level);

          if (!speechDetectedRef.current) {
            ambientNoiseFloorRef.current = Math.min(
              ambientNoiseFloorRef.current * 0.92 + level * 0.08,
              18
            );
          }

          const pcm16 = downsampleTo16k(input, sampleRate);
          const threshold = Math.max(9, ambientNoiseFloorRef.current + 6);

          if (level > threshold) {
            speechFrameCountRef.current += 1;
            if (!speechDetectedRef.current && speechFrameCountRef.current >= 2) {
              speechDetectedRef.current = true;
              setSilenceHint(null);
              // Flush pre-speech ring buffer (~340ms) so initial syllables are never clipped
              if (ws.readyState === WebSocket.OPEN) {
                for (const buf of preSpeechBufferRef.current) {
                  ws.send(buf);
                }
              }
              preSpeechBufferRef.current = [];
            }
            if (silenceTimerRef.current) {
              clearTimeout(silenceTimerRef.current);
              silenceTimerRef.current = null;
            }
          } else if (speechDetectedRef.current && !silenceTimerRef.current) {
            // 1250ms pause prevents mid-sentence chopping of Hindi/Marathi phrases
            silenceTimerRef.current = setTimeout(() => {
              triggerFinishSpeech();
            }, 1250);
          }

          if (speechDetectedRef.current) {
            if (ws.readyState === WebSocket.OPEN) {
              ws.send(pcm16.buffer);
            }
          } else {
            // Keep rolling 8-frame (~340ms) pre-speech ring buffer instead of flooding WS with silence
            preSpeechBufferRef.current.push(pcm16.buffer);
            if (preSpeechBufferRef.current.length > 8) {
              preSpeechBufferRef.current.shift();
            }
          }
        };

        source.connect(processor);
        processor.connect(audioCtx.destination);
      } catch (err: unknown) {
        const errName = err instanceof Error ? err.name : '';
        const denied = errName === 'NotAllowedError' || errName === 'PermissionDeniedError';
        setErrorMessage(
          denied
            ? 'Microphone permission was blocked. Allow microphone access and tap Retry Mic, or type your concern below.'
            : 'Could not access your microphone. Please check your device mic or type your concern below.'
        );
        cleanupHardware();
        setStateSafe('error');
      }
    },
    [
      cleanupHardware,
      enterListening,
      handleFinalUserText,
      setStateSafe,
      setTranscriptSafe,
      speakText,
      stopAudioPlayback,
      triggerFinishSpeech,
    ]
  );

  const pauseConversation = useCallback(() => {
    isPausedRef.current = true;
    stopAudioPlayback();
    stopBrowserTicker();
    setAudioLevel(0);
    setStateSafe('paused');
  }, [setStateSafe, stopAudioPlayback, stopBrowserTicker]);

  const resumeConversation = useCallback(() => {
    isPausedRef.current = false;
    if (!streamRef.current) {
      void startConversation(false);
      return;
    }
    enterListening(false);
  }, [enterListening, startConversation]);

  const stopConversation = useCallback(() => {
    isSessionActiveRef.current = false;
    isPausedRef.current = false;
    processingLockRef.current = false;
    stopAudioPlayback();
    cleanupHardware();
    setAudioLevel(0);
  }, [cleanupHardware, stopAudioPlayback]);

  const interruptAssistant = useCallback(() => {
    if (voiceStateRef.current === 'speaking' || voiceStateRef.current === 'greeting') {
      stopAudioPlayback();
      isPausedRef.current = false;
      enterListening(true);
    }
  }, [enterListening, stopAudioPlayback]);

  const replayTurnOrLast = useCallback(
    (text?: string, lang?: ResolvedLanguage) => {
      if (text) {
        void speakText(text, lang || detectedLangRef.current, false);
        return;
      }
      const lastAssistant = [...turnsRef.current].reverse().find((t) => t.role === 'assistant');
      if (lastAssistant) {
        void speakText(
          lastAssistant.text,
          lastAssistant.ttsLanguage || lastAssistant.language,
          false
        );
      }
    },
    [speakText]
  );

  const switchLanguageMidSession = useCallback(
    (nextLang: AwaazLanguage) => {
      languageRef.current = nextLang;
      if (nextLang !== 'auto') {
        const next = initialLangState(nextLang);
        sessionLangStateRef.current = next;
        setSessionLanguageState(next);
        if (next.response_language !== 'undetermined') {
          detectedLangRef.current = next.response_language;
          setDetectedLanguage(next.response_language);
        }
      } else {
        sessionLangStateRef.current = {
          ...sessionLangStateRef.current,
          language_mode: 'auto',
        };
        setSessionLanguageState(sessionLangStateRef.current);
      }
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        try {
          wsRef.current.send(
            JSON.stringify({
              action: 'set_language',
              language: nextLang,
              transcript_display_pref: displayPrefRef.current,
            })
          );
        } catch {
          // Ignore socket send errors
        }
      }
      if (voiceStateRef.current === 'listening') {
        const wsBroken = !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN;
        startBrowserTicker(nextLang, wsBroken);
      }
    },
    [startBrowserTicker]
  );

  const applyTranscriptDisplayPref = useCallback(async (pref: TranscriptDisplayPref) => {
    displayPrefRef.current = pref;
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      try {
        wsRef.current.send(
          JSON.stringify({ action: 'set_display_pref', transcript_display_pref: pref })
        );
      } catch {
        // Ignore socket send errors
      }
    }

    const updatedTurns = await Promise.all(
      turnsRef.current.map(async (t) => {
        if (t.role !== 'user') return t;
        const orig = t.originalText || t.text;
        const res = await awaazApi.formatTranscript(orig, pref, t.language);
        return {
          ...t,
          originalText: res.original_transcript,
          text: res.display_transcript,
          script: res.script,
        };
      })
    );
    turnsRef.current = updatedTurns;
    setTurns(updatedTurns);
  }, []);

  const submitTextTurn = useCallback(
    async (text: string) => {
      stopAudioPlayback();
      stopBrowserTicker();
      pendingSttMetaRef.current = { originalText: text };
      await handleFinalUserText(text);
    },
    [handleFinalUserText, stopAudioPlayback, stopBrowserTicker]
  );

  const editTurnAndReprocess = useCallback(
    async (turnId: string, updatedText: string) => {
      const clean = updatedText.trim();
      if (!clean || !consentRef.current) return;
      stopAudioPlayback();
      stopBrowserTicker();
      setStateSafe('processing');
      try {
        const idx = turnsRef.current.findIndex((t) => t.id === turnId);
        const priorHistory = (idx >= 0 ? turnsRef.current.slice(0, idx) : turnsRef.current).map(
          (t) => ({
            role: t.role,
            text: t.originalText || t.text,
          })
        );
        const res = await awaazApi.processTurn({
          text: clean,
          language: languageRef.current,
          transcript_display_pref: displayPrefRef.current,
          session_language_state: sessionLangStateRef.current,
          speaker_context: speakerContextRef.current,
          subject_label: subjectLabelRef.current,
          history: priorHistory,
          consent_granted: consentRef.current,
        });
        await applyTurnResponse(clean, res, turnId);
      } catch (err: unknown) {
        setErrorMessage(err instanceof Error ? err.message : 'Could not update transcript.');
        setStateSafe('error');
      }
    },
    [applyTurnResponse, setStateSafe, stopAudioPlayback, stopBrowserTicker]
  );

  useEffect(() => {
    return () => {
      isSessionActiveRef.current = false;
      stopAudioPlayback();
      cleanupHardware();
    };
  }, [cleanupHardware, stopAudioPlayback]);

  return {
    voiceState,
    liveTranscript,
    turns,
    setTurns,
    sessionLanguageState,
    setSessionLanguageState,
    detectedLanguage,
    audioLevel,
    sttProvider,
    ttsProvider,
    errorMessage,
    silenceHint,
    structuredExtraction,
    setStructuredExtraction,
    draftSummary,
    setDraftSummary,
    readyForSummary,
    bookingMode,
    setBookingMode,
    bookingState,
    medoraError,
    performBookingAction,
    startConversation,
    pauseConversation,
    resumeConversation,
    stopConversation,
    interruptAssistant,
    replayLastResponse: replayTurnOrLast,
    triggerFinishSpeech,
    switchLanguageMidSession,
    applyTranscriptDisplayPref,
    submitTextTurn,
    editTurnAndReprocess,
    speakText,
    stopAudioPlayback,
  };
}
