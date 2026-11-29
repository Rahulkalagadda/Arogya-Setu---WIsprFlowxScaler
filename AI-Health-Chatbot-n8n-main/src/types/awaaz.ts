export type AwaazLanguage = 'auto' | 'mr' | 'hi' | 'hinglish' | 'en';
export type ResolvedLanguage = 'mr' | 'hi' | 'en';
export type TranscriptDisplayPref = 'auto' | 'hi' | 'hinglish' | 'mr' | 'en';
export type TranscriptScript = 'deva' | 'latn';

export interface SessionLanguageState {
  detected_language: ResolvedLanguage | 'undetermined';
  response_language: ResolvedLanguage | 'undetermined';
  transcript_script: TranscriptScript;
  language_mode: AwaazLanguage;
}

export type SpeakerContext = 'myself' | 'family_member' | 'helping_someone';

export type StartMethod = 'live_voice' | 'record_message';

export type JourneyStage =
  | 'welcome'
  | 'language'
  | 'context'
  | 'method'
  | 'consent'
  | 'conversation'
  | 'record'
  | 'emergency'
  | 'summary'
  | 'confirmed';

export type VoiceConversationState =
  | 'connecting'
  | 'greeting'
  | 'listening'
  | 'processing'
  | 'speaking'
  | 'paused'
  | 'error';

export type FactStatus = 'user_reported' | 'user_confirmed' | 'uncertain';

export interface ExtractedFact {
  value: string;
  canonical_value?: string;
  display_label?: string;
  status: FactStatus;
}

export interface LocalizedFieldLabels {
  section_title: string;
  section_hint: string;
  duration: string;
  details: string;
  medicines: string;
  age?: string;
}

export interface UncertainTerm {
  heard: string;
  possible_match: string;
  confidence: string;
  reason: string;
}

export interface AppliedCorrection {
  original: string;
  normalized: string;
  confidence: string;
}

export interface LowConfidenceSegment {
  text: string;
  avg_logprob?: number | null;
  no_speech_prob?: number | null;
}

export interface StructuredExtraction {
  speaker_context: SpeakerContext;
  subject_label?: string | null;
  display_language?: string;
  field_labels?: LocalizedFieldLabels;
  reported_symptoms: ExtractedFact[];
  duration: ExtractedFact | null;
  severity_or_context: ExtractedFact | null;
  age?: ExtractedFact | null;
  medications_mentioned: ExtractedFact[];
  uncertain_fields: string[];
  missing_fields: string[];
  user_confirmed: boolean;
}

export interface EmergencyNumber {
  number: string;
  label: string;
}

export interface EmergencyInfo {
  is_emergency: boolean;
  severity: string;
  matched_signs: string[];
  matched_labels: string[];
  emergency_numbers: EmergencyNumber[];
  override_response: string | null;
  voice_override_response: string | null;
  actions: string[];
}

export interface ConversationTurn {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  originalText?: string;
  rawText?: string;
  language: ResolvedLanguage;
  ttsLanguage?: ResolvedLanguage;
  script?: TranscriptScript;
  timestamp: string;
  editedByUser?: boolean;
  isLowConfidence?: boolean;
  lowConfidenceSegments?: LowConfidenceSegment[];
  appliedCorrections?: AppliedCorrection[];
  uncertainTerms?: UncertainTerm[];
}

export interface ProviderStatus {
  mvp_languages: string[];
  supports_code_switching: boolean;
  stt: {
    primary: string;
    providers: Array<{
      id: string;
      label: string;
      available: boolean;
      type: string;
      is_wispr_flow?: boolean;
    }>;
  };
  tts: {
    primary: string;
    providers: Array<{
      id: string;
      label: string;
      available: boolean;
      type: string;
    }>;
  };
  wispr_flow: {
    official_api_configured: boolean;
    mode: string;
    note: string;
  };
}

export interface SavedSummaryRecord {
  id: string;
  session_id: string;
  language: ResolvedLanguage;
  speaker_context: SpeakerContext;
  subject_label?: string | null;
  confirmed_summary: string;
  structured_extraction: StructuredExtraction;
  transcript: Array<{ role: string; text: string }>;
  user_confirmed: boolean;
  consent_saved_at?: string | null;
  created_at?: string | null;
}
