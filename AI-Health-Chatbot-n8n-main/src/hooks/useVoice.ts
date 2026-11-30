import { useState, useCallback, useEffect, useRef } from 'react';
import { toast } from 'sonner';
import { voiceService } from '../services/api';
import {
  clearActiveAudioElement,
  setActiveAudioElement,
  stopAllSpokenAudio,
} from '../utils/audioPlaybackManager';

export const useVoice = (language: string = 'en-IN') => {
  const [isListening, setIsListening] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [transcript, setTranscript] = useState('');
  
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const streamRef = useRef<MediaStream | null>(null);
  const currentAudioRef = useRef<HTMLAudioElement | null>(null);
  const speakTokenRef = useRef<number>(0);
  const ttsAbortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    // Chrome loads Google voices asynchronously. This event ensures they are available
    const loadVoices = () => {
      if (window.speechSynthesis) {
        window.speechSynthesis.getVoices();
      }
    };
    
    if (window.speechSynthesis) {
      window.speechSynthesis.onvoiceschanged = loadVoices;
      loadVoices();
    }

    return () => {
      if (window.speechSynthesis) {
        window.speechSynthesis.onvoiceschanged = null;
      }
      if (streamRef.current) {
        streamRef.current.getTracks().forEach(t => t.stop());
      }
    };
  }, []);

  // Stop recording and send audio to Groq Whisper API
  const stopListening = useCallback(() => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'recording') {
      mediaRecorderRef.current.stop();
    }
    setIsListening(false);
  }, []);

  // Start recording using MediaRecorder (Universal browser support)
  const startListening = useCallback(async () => {
    // If already listening, stop recording to finalize and transcribe
    if (isListening) {
      stopListening();
      return;
    }

    // Cancel any ongoing TTS before listening
    if (window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }

    // Check for getUserMedia support
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      // Fallback to Web Speech API if getUserMedia is unavailable
      fallbackSpeechRecognition();
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      audioChunksRef.current = [];

      // Determine supported mimeType
      let mimeType = 'audio/webm';
      if (MediaRecorder.isTypeSupported('audio/webm;codecs=opus')) {
        mimeType = 'audio/webm;codecs=opus';
      } else if (MediaRecorder.isTypeSupported('audio/mp4')) {
        mimeType = 'audio/mp4';
      } else if (MediaRecorder.isTypeSupported('audio/ogg')) {
        mimeType = 'audio/ogg';
      }

      const mediaRecorder = new MediaRecorder(stream, { mimeType });
      mediaRecorderRef.current = mediaRecorder;

      mediaRecorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstart = () => {
        setIsListening(true);
        toast.info("Listening... Tap again when finished speaking");
      };

      mediaRecorder.onstop = async () => {
        setIsListening(false);
        // Stop microphone hardware stream
        if (streamRef.current) {
          streamRef.current.getTracks().forEach(t => t.stop());
          streamRef.current = null;
        }

        if (audioChunksRef.current.length === 0) {
          return;
        }

        const audioBlob = new Blob(audioChunksRef.current, { type: mimeType });
        if (audioBlob.size < 1000) {
          // Empty or too short audio (< 1KB)
          return;
        }

        setIsTranscribing(true);
        const transToast = toast.loading("Transcribing with Groq Whisper AI...");

        try {
          // Use 'auto' when app UI defaults to English so Indic speech is preserved verbatim
          const baseCode = language.split('-')[0] || 'auto';
          const langCode = baseCode === 'en' ? 'auto' : baseCode;
          const res = await voiceService.transcribeAudio(audioBlob, langCode);
          const text = typeof res === 'string' ? res : res?.text || "";

          toast.dismiss(transToast);
          if (text && text.trim()) {
            setTranscript(text);
            toast.success("Voice recognized!");
          } else {
            toast.info("No speech detected. Please try speaking again.");
          }
        } catch (error: any) {
          toast.dismiss(transToast);
          console.error("Groq Whisper error, falling back to Web Speech:", error);
          toast.error("Cloud STT issue. Falling back to browser speech...");
          fallbackSpeechRecognition();
        } finally {
          setIsTranscribing(false);
        }
      };

      mediaRecorder.start(250); // Slice in 250ms chunks
    } catch (err: any) {
      console.error("Microphone access error:", err);
      if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        toast.error("Microphone permission denied. Please allow microphone in browser settings.");
      } else {
        fallbackSpeechRecognition();
      }
    }
  }, [isListening, language, stopListening]);

  // Fallback to browser SpeechRecognition if MediaRecorder/Cloud is blocked
  const fallbackSpeechRecognition = useCallback(() => {
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      toast.error("Your browser doesn't support voice recognition.");
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.lang = language;
    recognition.continuous = false;
    recognition.interimResults = false;

    recognition.onstart = () => {
      setIsListening(true);
      toast.info("Listening (Browser mode)...");
    };

    recognition.onresult = (event: any) => {
      const text = event.results[0][0].transcript;
      setTranscript(text);
      setIsListening(false);
      toast.success("Voice received!");
    };

    recognition.onerror = (event: any) => {
      setIsListening(false);
      toast.error(`Voice error: ${event.error}`);
    };

    recognition.onend = () => {
      setIsListening(false);
    };

    try {
      recognition.start();
    } catch (err) {
      setIsListening(false);
    }
  }, [language]);

  const stopSpeaking = useCallback(() => {
    speakTokenRef.current += 1;
    if (ttsAbortRef.current) {
      try {
        ttsAbortRef.current.abort();
      } catch {}
      ttsAbortRef.current = null;
    }
    currentAudioRef.current = null;
    stopAllSpokenAudio();
  }, []);

  // Text-To-Speech (TTS): Single-channel Indian Neural Voices first, Indian Browser fallback
  const speak = useCallback(async (text: string) => {
    stopSpeaking();
    const myToken = speakTokenRef.current;
    const cleanText = text
      .replace(/[*#`_~\[\]]/g, '')
      .replace(/\([^)]*XXXX[^)]*\)/gi, '')
      .replace(/https?:\/\/\S+/g, '')
      .trim();
    if (!cleanText) return;

    const langCode = language.split('-')[0] || 'auto';
    const abortCtrl = new AbortController();
    ttsAbortRef.current = abortCtrl;
    let startedAudio = false;

    const runIndianBrowserFallback = () => {
      if (startedAudio || speakTokenRef.current !== myToken) return;
      stopAllSpokenAudio();
      if (!window.speechSynthesis) {
        toast.error("Your browser doesn't support speech synthesis.");
        return;
      }

      const utterance = new SpeechSynthesisUtterance(cleanText);
      utterance.lang = language.includes('-') ? language : `${langCode}-IN`;
      utterance.rate = 1.0;
      utterance.pitch = 1.0;

      const voices = window.speechSynthesis.getVoices();
      const baseLang = langCode.toLowerCase();
      const selectedVoice =
        voices.find(
          (v) =>
            v.lang.toLowerCase().includes('-in') &&
            v.lang.toLowerCase().startsWith(baseLang)
        ) ||
        voices.find((v) => v.lang.toLowerCase().includes('-in')) ||
        voices.find((v) =>
          /india|indian|neerja|swara|prabhat|aarohi|shruti|heera|ravi/i.test(v.name)
        );

      if (selectedVoice) {
        utterance.voice = selectedVoice;
      }

      window.speechSynthesis.speak(utterance);
    };

    try {
      const synthRes = await voiceService.synthesizeSpeech(
        cleanText,
        langCode,
        'calm',
        'auto',
        abortCtrl.signal
      );
      if (speakTokenRef.current !== myToken) {
        if (synthRes.audioUrl) {
          try {
            URL.revokeObjectURL(synthRes.audioUrl);
          } catch {}
        }
        return;
      }
      if (!synthRes.fallback && synthRes.audioUrl) {
        const audio = new Audio(synthRes.audioUrl);
        setActiveAudioElement(audio, synthRes.audioUrl);
        currentAudioRef.current = audio;
        audio.onplaying = () => {
          startedAudio = true;
        };
        audio.onended = () => {
          clearActiveAudioElement(audio);
          if (currentAudioRef.current === audio) currentAudioRef.current = null;
        };
        audio.onerror = () => {
          clearActiveAudioElement(audio);
          if (currentAudioRef.current === audio) currentAudioRef.current = null;
          if (!startedAudio && speakTokenRef.current === myToken) {
            runIndianBrowserFallback();
          }
        };
        await audio.play();
        return;
      }
    } catch (e: any) {
      if (e?.name === 'AbortError' && speakTokenRef.current !== myToken) return;
      console.warn('Backend TTS playback fallback to browser speech:', e);
    }

    if (!startedAudio && speakTokenRef.current === myToken) {
      runIndianBrowserFallback();
    }
  }, [language, stopSpeaking]);

  return { isListening, isTranscribing, transcript, setTranscript, startListening, stopListening, speak, stopSpeaking };
};
