import {
  AppliedCorrection,
  AwaazLanguage,
  EmergencyInfo,
  LowConfidenceSegment,
  MedoraBookingState,
  MedoraStatusInfo,
  ProviderStatus,
  ResolvedLanguage,
  SavedSummaryRecord,
  SessionLanguageState,
  SpeakerContext,
  StructuredExtraction,
  TranscriptDisplayPref,
  TranscriptScript,
  UncertainTerm,
} from '../types/awaaz';

export interface ApiResolution {
  baseUrl: string;
  configError: string | null;
}

const LEGACY_LOCAL_DEV_HOSTS = new Set([
  'http://127.0.0.1:8000',
  'http://127.0.0.1:8000/api',
  'http://localhost:8000',
  'http://localhost:8000/api',
]);

export const resolveApiConfiguration = (): ApiResolution => {
  const envUrl = import.meta.env.VITE_API_BASE_URL;
  if (envUrl && envUrl.trim()) {
    const clean = envUrl.trim().replace(/\/+$/, '');
    // In local Vite dev, route default localhost/127.0.0.1 API calls through Vite's `/api`
    // same-origin proxy so HttpOnly SameSite=Lax cookies and WebSockets work seamlessly across localhost/127.0.0.1.
    if (import.meta.env.DEV && LEGACY_LOCAL_DEV_HOSTS.has(clean)) {
      return { baseUrl: '/api', configError: null };
    }
    const normalized = !clean.endsWith('/api') && !clean.includes('/api/') ? `${clean}/api` : clean;
    return { baseUrl: normalized, configError: null };
  }

  if (import.meta.env.DEV) {
    return { baseUrl: '/api', configError: null };
  }

  const msg =
    'Production API configuration error: VITE_API_BASE_URL is not configured for this production build.';
  console.error(msg);
  return { baseUrl: '', configError: msg };
};

const apiConfig = resolveApiConfiguration();
export const API_CONFIG_ERROR: string | null = apiConfig.configError;
export const API_BASE_URL: string = apiConfig.baseUrl;

export const getApiBaseUrl = (): string => API_BASE_URL;

function assertApiConfigured(): string {
  if (API_CONFIG_ERROR || !API_BASE_URL) {
    throw new Error(
      API_CONFIG_ERROR || 'Backend API URL is not configured (VITE_API_BASE_URL missing).'
    );
  }
  return API_BASE_URL;
}

export interface ProcessTurnResponse {
  stage: 'emergency' | 'needs_repeat' | 'clarification' | 'summary_ready';
  detected_language: ResolvedLanguage;
  response_language: ResolvedLanguage;
  transcript_script: TranscriptScript;
  session_language_state: SessionLanguageState;
  tts_language: ResolvedLanguage;
  tts_voice: string;
  style_hint?: string | null;
  raw_text: string;
  original_text: string;
  normalized_text: string;
  applied_corrections: AppliedCorrection[];
  uncertain_terms: UncertainTerm[];
  needs_repeat: boolean;
  is_emergency: boolean;
  emergency: EmergencyInfo;
  assistant_reply: string;
  structured_extraction: StructuredExtraction;
  ready_for_summary: boolean;
  summary_text: string;
}

export interface MedoraBookingTurnResponse {
  stage: 'emergency' | 'needs_repeat' | 'booking';
  is_emergency: boolean;
  needs_repeat?: boolean;
  emergency?: EmergencyInfo;
  medora_error?: string | null;
  detected_language: ResolvedLanguage;
  response_language: ResolvedLanguage;
  transcript_script: TranscriptScript;
  session_language_state: SessionLanguageState;
  tts_language: ResolvedLanguage;
  tts_voice: string;
  original_text?: string;
  display_text?: string;
  assistant_reply: string;
  booking: MedoraBookingState | null;
}

const LEGACY_TOKEN_STORAGE_KEY = 'awaaz_saved_owner_tokens';
// In-memory CSRF token paired with server HttpOnly `awaaz_csrf` cookie (never written to localStorage)
let inMemoryCsrfToken: string | null = null;

async function ensureCsrfToken(forceRefresh = false): Promise<string> {
  const baseUrl = assertApiConfigured();
  if (inMemoryCsrfToken && !forceRefresh) {
    return inMemoryCsrfToken;
  }
  const res = await fetch(`${baseUrl}/awaaz/csrf`, {
    method: 'GET',
    credentials: 'include',
  });
  if (!res.ok) {
    throw new Error('Could not establish secure session token.');
  }
  const data = await res.json();
  if (!data?.csrf_token || typeof data.csrf_token !== 'string') {
    throw new Error('Invalid security token response from server.');
  }
  inMemoryCsrfToken = data.csrf_token;
  return inMemoryCsrfToken;
}

export const awaazApi = {
  async migrateLegacySavedTokens(): Promise<void> {
    if (API_CONFIG_ERROR || !API_BASE_URL) return;
    try {
      const raw = localStorage.getItem(LEGACY_TOKEN_STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw);
      const legacyTokens = Array.isArray(parsed)
        ? parsed.filter((t): t is string => typeof t === 'string' && t.trim().length > 0)
        : [];
      if (legacyTokens.length === 0) {
        localStorage.removeItem(LEGACY_TOKEN_STORAGE_KEY);
        return;
      }
      const csrf = await ensureCsrfToken();
      const res = await fetch(`${API_BASE_URL}/awaaz/migrate-legacy-tokens`, {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          'X-Awaaz-CSRF': csrf,
        },
        body: JSON.stringify({ legacy_tokens: legacyTokens.slice(0, 50) }),
      });
      if (res.ok) {
        localStorage.removeItem(LEGACY_TOKEN_STORAGE_KEY);
      }
    } catch {
      // Keep localStorage untouched on transient network failure so migration can retry cleanly
    }
  },

  async getProviders(): Promise<ProviderStatus | null> {
    if (API_CONFIG_ERROR || !API_BASE_URL) return null;
    try {
      const res = await fetch(`${API_BASE_URL}/awaaz/providers`, { credentials: 'include' });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },

  async verifyTranscript(
    text: string,
    language: AwaazLanguage,
    consentGranted: boolean,
    transcriptDisplayPref: TranscriptDisplayPref = 'auto',
    sessionLanguageState?: SessionLanguageState
  ) {
    const baseUrl = assertApiConfigured();
    const res = await fetch(`${baseUrl}/awaaz/verify-transcript`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        text,
        language,
        transcript_display_pref: transcriptDisplayPref,
        session_language_state: sessionLanguageState || null,
        consent_granted: consentGranted,
      }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Verification failed' }));
      throw new Error(err.detail || 'Transcript verification failed');
    }
    return await res.json();
  },

  async formatTranscript(
    originalText: string,
    displayPref: TranscriptDisplayPref,
    detectedLanguage: ResolvedLanguage
  ): Promise<{ original_transcript: string; display_transcript: string; script: TranscriptScript }> {
    const baseUrl = assertApiConfigured();
    const res = await fetch(`${baseUrl}/awaaz/format-transcript`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        original_text: originalText,
        display_pref: displayPref,
        detected_language: detectedLanguage,
      }),
    });
    if (!res.ok) {
      return {
        original_transcript: originalText,
        display_transcript: originalText,
        script: 'latn',
      };
    }
    return await res.json();
  },

  async processTurn(payload: {
    text: string;
    language: AwaazLanguage;
    transcript_display_pref?: TranscriptDisplayPref;
    session_language_state?: SessionLanguageState | null;
    speaker_context: SpeakerContext;
    subject_label?: string | null;
    history: Array<{ role: string; text: string }>;
    consent_granted: boolean;
  }): Promise<ProcessTurnResponse> {
    const baseUrl = assertApiConfigured();
    const res = await fetch(`${baseUrl}/awaaz/process-turn`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Could not process your concern' }));
      throw new Error(err.detail || 'Could not process turn');
    }
    return await res.json();
  },

  async summarize(payload: {
    turns: Array<{ role: string; text: string }>;
    language: AwaazLanguage;
    transcript_display_pref?: TranscriptDisplayPref;
    session_language_state?: SessionLanguageState | null;
    speaker_context: SpeakerContext;
    subject_label?: string | null;
    consent_granted: boolean;
  }) {
    const baseUrl = assertApiConfigured();
    const res = await fetch(`${baseUrl}/awaaz/summarize`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Could not generate summary' }));
      throw new Error(err.detail || 'Summary generation failed');
    }
    return await res.json();
  },

  async saveSummary(payload: {
    session_id: string;
    language: ResolvedLanguage;
    speaker_context: SpeakerContext;
    subject_label?: string | null;
    confirmed_summary: string;
    structured_extraction: StructuredExtraction;
    transcript: Array<{ role: string; text: string }>;
    user_confirmed: boolean;
    save_consent: boolean;
  }): Promise<{ status: string; summary: SavedSummaryRecord }> {
    const baseUrl = assertApiConfigured();
    let csrf = await ensureCsrfToken();
    let res = await fetch(`${baseUrl}/awaaz/save-summary`, {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        'X-Awaaz-CSRF': csrf,
      },
      body: JSON.stringify(payload),
    });
    if (res.status === 403) {
      csrf = await ensureCsrfToken(true);
      res = await fetch(`${baseUrl}/awaaz/save-summary`, {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          'X-Awaaz-CSRF': csrf,
        },
        body: JSON.stringify(payload),
      });
    }
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Could not save summary' }));
      throw new Error(err.detail || 'Failed to save summary');
    }
    return await res.json();
  },

  async getSavedSummaries(): Promise<SavedSummaryRecord[]> {
    if (API_CONFIG_ERROR || !API_BASE_URL) return [];
    try {
      await this.migrateLegacySavedTokens();
      const res = await fetch(`${API_BASE_URL}/awaaz/saved-summaries`, {
        credentials: 'include',
      });
      if (!res.ok) return [];
      const data = await res.json();
      return Array.isArray(data.summaries) ? data.summaries : [];
    } catch {
      return [];
    }
  },

  async deleteSavedSummary(id: string): Promise<boolean> {
    const baseUrl = assertApiConfigured();
    let csrf = await ensureCsrfToken();
    let res = await fetch(`${baseUrl}/awaaz/saved-summaries/${encodeURIComponent(id)}`, {
      method: 'DELETE',
      credentials: 'include',
      headers: {
        'X-Awaaz-CSRF': csrf,
      },
    });
    if (res.status === 403) {
      csrf = await ensureCsrfToken(true);
      res = await fetch(`${baseUrl}/awaaz/saved-summaries/${encodeURIComponent(id)}`, {
        method: 'DELETE',
        credentials: 'include',
        headers: {
          'X-Awaaz-CSRF': csrf,
        },
      });
    }
    return res.ok;
  },

  async transcribeAudio(
    audioBlob: Blob,
    language: AwaazLanguage = 'auto',
    recentLanguage?: ResolvedLanguage,
    transcriptDisplayPref: TranscriptDisplayPref = 'auto'
  ): Promise<{
    raw_text: string;
    original_text: string;
    text: string;
    detected_language: ResolvedLanguage;
    response_language: ResolvedLanguage;
    transcript_script: TranscriptScript;
    session_language_state: SessionLanguageState;
    engine: string;
    is_low_confidence: boolean;
    low_confidence_segments: LowConfidenceSegment[];
    uncertain_terms: UncertainTerm[];
  }> {
    const baseUrl = assertApiConfigured();
    const formData = new FormData();
    formData.append('file', audioBlob, 'awaaz-recording.webm');
    formData.append('language', language);
    if (recentLanguage) {
      formData.append('recent_language', recentLanguage);
    }
    formData.append('transcript_display_pref', transcriptDisplayPref);

    const res = await fetch(`${baseUrl}/voice/transcribe`, {
      method: 'POST',
      credentials: 'include',
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Transcription failed' }));
      throw new Error(err.detail || 'Transcription failed');
    }
    return await res.json();
  },

  async synthesizeSpeech(
    text: string,
    language: string = 'hi',
    emotion: string = 'calm',
    voicePreference: string = 'auto',
    signal?: AbortSignal
  ): Promise<{ audioUrl?: string; fallback: boolean; engine: string }> {
    try {
      const baseUrl = assertApiConfigured();
      const response = await fetch(`${baseUrl}/voice/synthesize`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, language, emotion, voice_preference: voicePreference }),
        signal,
      });

      const contentType = response.headers.get('content-type') || '';
      if (response.ok && (contentType.includes('audio') || contentType.includes('octet-stream'))) {
        const blob = await response.blob();
        const audioUrl = URL.createObjectURL(blob);
        return {
          audioUrl,
          fallback: false,
          engine: response.headers.get('X-TTS-Engine') || 'neural_indic_tts',
        };
      }
    } catch (e: unknown) {
      if (!(e instanceof Error && e.name === 'AbortError')) {
        console.warn('Synthesize speech fallback:', e);
      }
    }
    return { fallback: true, engine: 'browser_speech_synthesis' };
  },

  getStreamTtsUrl(text: string, language: string = 'auto', voicePreference: string = 'auto'): string {
    const baseUrl = assertApiConfigured();
    const params = new URLSearchParams({
      text,
      language: language || 'auto',
      voice_preference: voicePreference || 'auto',
    });
    return `${baseUrl}/voice/stream-tts?${params.toString()}`;
  },

  getStreamWebSocketUrl(
    language: string = 'auto',
    transcriptDisplayPref: TranscriptDisplayPref = 'auto'
  ): string {
    const baseUrl = assertApiConfigured();
    const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    let base = baseUrl;
    if (base.startsWith('http://') || base.startsWith('https://')) {
      base = base.replace(/^https?:/, wsProto);
    } else {
      base = `${wsProto}//${window.location.host}${base}`;
    }
    return `${base}/voice/stream-stt?language=${encodeURIComponent(language)}&transcript_display_pref=${encodeURIComponent(transcriptDisplayPref)}`;
  },

  async getMedoraStatus(): Promise<MedoraStatusInfo | null> {
    if (API_CONFIG_ERROR || !API_BASE_URL) return null;
    try {
      const res = await fetch(`${API_BASE_URL}/medora/status`, { credentials: 'include' });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },

  async processBookingTurn(payload: {
    text: string;
    language: AwaazLanguage;
    transcript_display_pref?: TranscriptDisplayPref;
    booking_session_id?: string | null;
    session_language_state?: SessionLanguageState | null;
    consent_granted: boolean;
    is_low_confidence_audio?: boolean;
    reason?: string | null;
  }): Promise<MedoraBookingTurnResponse> {
    const baseUrl = assertApiConfigured();
    const res = await fetch(`${baseUrl}/medora/conversation/turn`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Could not process booking step' }));
      throw new Error(typeof err.detail === 'string' ? err.detail : 'Booking step failed');
    }
    return await res.json();
  },

  async bookingAction(payload: {
    action: string;
    value?: unknown;
    language: AwaazLanguage;
    booking_session_id?: string | null;
    session_language_state?: SessionLanguageState | null;
    consent_granted: boolean;
  }): Promise<MedoraBookingTurnResponse> {
    const baseUrl = assertApiConfigured();
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (payload.action === 'confirm_booking') {
      headers['X-Awaaz-CSRF'] = await ensureCsrfToken();
    }
    let res = await fetch(`${baseUrl}/medora/conversation/action`, {
      method: 'POST',
      credentials: 'include',
      headers,
      body: JSON.stringify(payload),
    });
    if (res.status === 403 && payload.action === 'confirm_booking') {
      headers['X-Awaaz-CSRF'] = await ensureCsrfToken(true);
      res = await fetch(`${baseUrl}/medora/conversation/action`, {
        method: 'POST',
        credentials: 'include',
        headers,
        body: JSON.stringify(payload),
      });
    }
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Booking action failed' }));
      throw new Error(typeof err.detail === 'string' ? err.detail : 'Booking action failed');
    }
    return await res.json();
  },
};
