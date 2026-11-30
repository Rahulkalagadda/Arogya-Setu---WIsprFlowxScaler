import { useCallback, useEffect, useRef, useState } from 'react';
import { awaazApi } from '../services/awaazApi';
import { getEffectiveLang } from '../data/awaazCopy';
import {
  AwaazLanguage,
  LowConfidenceSegment,
  ResolvedLanguage,
  SessionLanguageState,
  TranscriptDisplayPref,
} from '../types/awaaz';

interface SpeechRecognitionEventLike {
  results: ArrayLike<ArrayLike<{ transcript: string }>>;
}

interface SpeechRecognitionInstanceLike {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((e: SpeechRecognitionEventLike) => void) | null;
  start: () => void;
  stop: () => void;
}

interface WindowWithSpeech extends Window {
  SpeechRecognition?: new () => SpeechRecognitionInstanceLike;
  webkitSpeechRecognition?: new () => SpeechRecognitionInstanceLike;
  webkitAudioContext?: typeof AudioContext;
}

const LOCALES: Record<ResolvedLanguage, string> = {
  mr: 'mr-IN',
  hi: 'hi-IN',
  en: 'en-IN',
};

export function useVoiceRecorder(
  language: AwaazLanguage,
  transcriptDisplayPref: TranscriptDisplayPref,
  consentGranted: boolean
) {
  const [isRecording, setIsRecording] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [durationSec, setDurationSec] = useState(0);
  const [audioLevel, setAudioLevel] = useState(0);
  const [transcript, setTranscript] = useState('');
  const [originalTranscript, setOriginalTranscript] = useState('');
  const [providerUsed, setProviderUsed] = useState<string>('');
  const [detectedLang, setDetectedLang] = useState<ResolvedLanguage>(getEffectiveLang(language));
  const [sessionLanguageState, setSessionLanguageState] = useState<SessionLanguageState | null>(null);
  const [isLowConfidence, setIsLowConfidence] = useState(false);
  const [lowConfidenceSegments, setLowConfidenceSegments] = useState<LowConfidenceSegment[]>([]);
  const [error, setError] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const streamRef = useRef<MediaStream | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const analyserRafRef = useRef<number | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const browserRecRef = useRef<SpeechRecognitionInstanceLike | null>(null);
  const browserTextRef = useRef<string>('');

  const cleanup = useCallback(() => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (analyserRafRef.current) {
      cancelAnimationFrame(analyserRafRef.current);
      analyserRafRef.current = null;
    }
    if (browserRecRef.current) {
      try {
        browserRecRef.current.stop();
      } catch {
        // Ignore SpeechRecognition stop errors
      }
      browserRecRef.current = null;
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
    setAudioLevel(0);
  }, []);

  const startRecording = useCallback(async () => {
    if (!consentGranted) {
      setError('Consent is required before recording audio.');
      return;
    }
    setError(null);
    setTranscript('');
    setOriginalTranscript('');
    setIsLowConfidence(false);
    setLowConfidenceSegments([]);
    setDurationSec(0);
    browserTextRef.current = '';

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setError('Audio recording is unavailable in this browser. Please type your concern below.');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];

      try {
        const win = window as WindowWithSpeech;
        const Ctx = window.AudioContext || win.webkitAudioContext;
        if (Ctx) {
          const ctx = new Ctx();
          audioCtxRef.current = ctx;
          const src = ctx.createMediaStreamSource(stream);
          const analyser = ctx.createAnalyser();
          analyser.fftSize = 256;
          src.connect(analyser);
          const data = new Uint8Array(analyser.frequencyBinCount);
          const tick = () => {
            analyser.getByteTimeDomainData(data);
            let sum = 0;
            for (let i = 0; i < data.length; i++) {
              const v = (data[i] - 128) / 128;
              sum += v * v;
            }
            const rms = Math.sqrt(sum / data.length);
            setAudioLevel(Math.min(100, Math.round(rms * 350)));
            analyserRafRef.current = requestAnimationFrame(tick);
          };
          tick();
        }
      } catch {
        // Visualizer is optional
      }

      const win = window as WindowWithSpeech;
      const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
      if (SpeechRec && language !== 'auto') {
        try {
          const rec = new SpeechRec();
          rec.continuous = true;
          rec.interimResults = true;
          rec.lang = LOCALES[getEffectiveLang(language)] || 'en-IN';
          rec.onresult = (e: SpeechRecognitionEventLike) => {
            let txt = '';
            for (let i = 0; i < e.results.length; i++) {
              txt += e.results[i][0].transcript + ' ';
            }
            browserTextRef.current = txt.trim();
          };
          rec.start();
          browserRecRef.current = rec;
        } catch {
          // Browser SpeechRecognition fallback optional
        }
      }

      let mimeType = 'audio/webm';
      if (MediaRecorder.isTypeSupported('audio/webm;codecs=opus')) {
        mimeType = 'audio/webm;codecs=opus';
      } else if (MediaRecorder.isTypeSupported('audio/mp4')) {
        mimeType = 'audio/mp4';
      }

      const recorder = new MediaRecorder(stream, { mimeType });
      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.onstart = () => {
        setIsRecording(true);
        timerRef.current = setInterval(() => {
          setDurationSec((s) => s + 1);
        }, 1000);
      };

      recorder.onstop = async () => {
        setIsRecording(false);
        const backupText = browserTextRef.current;
        cleanup();

        const blob = new Blob(chunksRef.current, { type: mimeType });
        if (blob.size < 800 && !backupText) {
          setError('Recording was too short or silent. Please try speaking again.');
          return;
        }

        setIsTranscribing(true);
        try {
          const res = await awaazApi.transcribeAudio(
            blob,
            language,
            detectedLang,
            transcriptDisplayPref
          );
          const finalTxt = (res.text || backupText || '').trim();
          if (!finalTxt) {
            setError("Didn't catch clear speech in the recording. Please try again or type below.");
          } else {
            setTranscript(finalTxt);
            setOriginalTranscript(res.original_text || res.raw_text || finalTxt);
            setProviderUsed(res.engine || 'groq_whisper');
            setIsLowConfidence(!!res.is_low_confidence);
            setLowConfidenceSegments(res.low_confidence_segments || []);
            if (res.session_language_state) {
              setSessionLanguageState(res.session_language_state);
              setDetectedLang(res.session_language_state.response_language);
            } else if (
              res.detected_language === 'mr' ||
              res.detected_language === 'hi' ||
              res.detected_language === 'en'
            ) {
              setDetectedLang(res.detected_language);
            }
          }
        } catch {
          if (backupText) {
            setTranscript(backupText);
            setOriginalTranscript(backupText);
            setProviderUsed('browser_speech_recognition');
          } else {
            setError('Could not transcribe the audio recording. Please check your connection or type below.');
          }
        } finally {
          setIsTranscribing(false);
        }
      };

      recorder.start(250);
    } catch (err: unknown) {
      cleanup();
      const errName = err instanceof Error ? err.name : '';
      const denied = errName === 'NotAllowedError' || errName === 'PermissionDeniedError';
      setError(
        denied
          ? 'Microphone access was denied. Enable mic permission and try again.'
          : 'Could not start recording. Please check your microphone.'
      );
    }
  }, [cleanup, consentGranted, detectedLang, language, transcriptDisplayPref]);

  const stopRecording = useCallback(() => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'recording') {
      mediaRecorderRef.current.stop();
    }
  }, []);

  useEffect(() => cleanup, [cleanup]);

  return {
    isRecording,
    isTranscribing,
    durationSec,
    audioLevel,
    transcript,
    setTranscript,
    originalTranscript,
    setOriginalTranscript,
    providerUsed,
    detectedLang,
    sessionLanguageState,
    isLowConfidence,
    lowConfidenceSegments,
    error,
    setError,
    startRecording,
    stopRecording,
  };
}
