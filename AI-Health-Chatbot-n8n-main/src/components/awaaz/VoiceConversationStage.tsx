import React, { useState } from 'react';
import {
  AlertTriangle,
  Check,
  Edit3,
  FileCheck2,
  Hand,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Send,
  Square,
  Volume2,
  X,
} from 'lucide-react';
import {
  AwaazLanguage,
  ConversationTurn,
  MedoraBookingState,
  ResolvedLanguage,
  SessionLanguageState,
  StructuredExtraction,
  TranscriptDisplayPref,
  VoiceConversationState,
} from '../../types/awaaz';
import { AWAAZ_LANGUAGES, TRANSCRIPT_DISPLAY_OPTIONS } from '../../data/awaazCopy';
import { MedoraBookingPanel } from './MedoraBookingPanel';
import { VoiceOrb } from './VoiceOrb';

interface VoiceConversationStageProps {
  voiceState: VoiceConversationState;
  liveTranscript: string;
  turns: ConversationTurn[];
  language: AwaazLanguage;
  transcriptDisplayPref: TranscriptDisplayPref;
  sessionLanguageState: SessionLanguageState;
  detectedLanguage: ResolvedLanguage;
  audioLevel: number;
  sttProvider: string;
  ttsProvider: string;
  errorMessage: string | null;
  silenceHint: string | null;
  structuredExtraction: StructuredExtraction;
  readyForSummary: boolean;
  bookingMode?: boolean;
  bookingState?: MedoraBookingState | null;
  medoraError?: string | null;
  onBookingAction?: (action: string, value?: unknown) => void;
  onToggleBookingMode?: () => void;
  onLanguageChange: (lang: AwaazLanguage) => void;
  onTranscriptDisplayPrefChange: (pref: TranscriptDisplayPref) => void;
  onPause: () => void;
  onResume: () => void;
  onStopConversation: () => void;
  onInterrupt: () => void;
  onReplayLast: (text?: string, lang?: ResolvedLanguage) => void;
  onSendSpeechNow: () => void;
  onRetryMic: () => void;
  onSubmitText: (text: string) => void;
  onEditTurn: (turnId: string, updatedText: string) => void;
  onGoToSummary: () => void;
}

const STATE_BADGE_STYLE: Record<VoiceConversationState, string> = {
  connecting: 'bg-slate-100 text-slate-800 border-slate-300',
  greeting: 'bg-sky-50 text-sky-800 border-sky-200',
  listening: 'bg-teal-50 text-teal-800 border-teal-300',
  processing: 'bg-amber-50 text-amber-800 border-amber-300',
  speaking: 'bg-sky-50 text-sky-800 border-sky-300',
  paused: 'bg-slate-100 text-slate-700 border-slate-300',
  error: 'bg-red-50 text-red-800 border-red-300',
};

const STATE_HELP_TEXT: Record<VoiceConversationState, string> = {
  connecting: 'Preparing microphone and voice channel...',
  greeting: 'SevaSetu Awaaz is welcoming you...',
  listening: 'Listening now — speak naturally at your own pace.',
  processing: 'Understanding what you shared...',
  speaking: 'Speaking — tap Interrupt anytime if you want to jump in.',
  paused: 'Conversation paused. Tap Resume whenever you are ready.',
  error: 'Voice input hit an issue. You can retry the mic or type below.',
};

const PROVIDER_LABELS: Record<string, string> = {
  vexyl_indic_conformer: 'VEXYL IndicConformer STT',
  groq_whisper: 'Groq Whisper STT',
  browser_speech_recognition: 'Browser Web Speech Fallback',
};

export const VoiceConversationStage: React.FC<VoiceConversationStageProps> = ({
  voiceState,
  liveTranscript,
  turns,
  language,
  transcriptDisplayPref,
  sessionLanguageState,
  detectedLanguage,
  audioLevel,
  sttProvider,
  errorMessage,
  silenceHint,
  structuredExtraction,
  readyForSummary,
  bookingMode = false,
  bookingState = null,
  medoraError = null,
  onBookingAction,
  onToggleBookingMode,
  onLanguageChange,
  onTranscriptDisplayPrefChange,
  onPause,
  onResume,
  onStopConversation,
  onInterrupt,
  onReplayLast,
  onSendSpeechNow,
  onRetryMic,
  onSubmitText,
  onEditTurn,
  onGoToSummary,
}) => {
  const [textInput, setTextInput] = useState('');
  const [editingTurnId, setEditingTurnId] = useState<string | null>(null);
  const [editingText, setEditingText] = useState('');

  const handleOrbTap = () => {
    if (voiceState === 'speaking' || voiceState === 'greeting') {
      onInterrupt();
    } else if (voiceState === 'paused') {
      onResume();
    } else if (voiceState === 'listening') {
      onSendSpeechNow();
    } else if (voiceState === 'error') {
      onRetryMic();
    }
  };

  const handleSendText = (e: React.FormEvent) => {
    e.preventDefault();
    const clean = textInput.trim();
    if (!clean) return;
    setTextInput('');
    onSubmitText(clean);
  };

  const hasUserTurns = turns.some((t) => t.role === 'user');
  const hasAssistantTurns = turns.some((t) => t.role === 'assistant');

  const activeBadgeLabel =
    sessionLanguageState.response_language === 'undetermined'
      ? 'Auto-detect (Listening…)'
      : sessionLanguageState.response_language === 'hi' &&
          sessionLanguageState.transcript_script === 'latn'
        ? 'Hinglish'
        : (AWAAZ_LANGUAGES.find((l) => l.code === detectedLanguage) || AWAAZ_LANGUAGES[3])
            .nativeLabel;

  const fieldLabels = structuredExtraction.field_labels || {
    section_title: 'Captured from your words',
    section_hint: 'Only facts you shared are shown here',
    duration: 'Duration',
    details: 'Details',
    medicines: 'Medicines mentioned',
  };

  return (
    <section
      aria-labelledby="conversation-heading"
      dir="ltr"
      className="mx-auto w-full max-w-3xl pb-8 pt-2"
    >
      <h1 id="conversation-heading" className="sr-only">
        SevaSetu Awaaz Live Voice Conversation
      </h1>

      {/* Status, Language Mode & Transcript Display Preference Bar */}
      <div className="mb-4 flex flex-col gap-2.5 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center rounded-full border px-3 py-1 text-xs font-bold capitalize ${STATE_BADGE_STYLE[voiceState]}`}
              aria-live="polite"
            >
              {voiceState}
            </span>
            <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">
              Active: {activeBadgeLabel}
              {language === 'auto' && sessionLanguageState.response_language !== 'undetermined'
                ? ' (Auto)'
                : ''}
            </span>
            <span className="hidden rounded-full bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-600 sm:inline-block">
              STT: {PROVIDER_LABELS[sttProvider] || sttProvider}
            </span>
          </div>

          {/* Mid-session spoken language switch */}
          <div className="flex flex-wrap items-center gap-1">
            {(['mr', 'hi', 'hinglish', 'en', 'auto'] as AwaazLanguage[]).map((code) => {
              const label =
                code === 'mr'
                  ? 'मराठी'
                  : code === 'hi'
                    ? 'हिन्दी'
                    : code === 'hinglish'
                      ? 'Hinglish'
                      : code === 'en'
                        ? 'EN'
                        : 'Auto';
              return (
                <button
                  key={code}
                  type="button"
                  onClick={() => onLanguageChange(code)}
                  className={`min-h-[34px] rounded-lg px-2.5 text-xs font-semibold transition ${
                    language === code
                      ? 'bg-teal-700 text-white'
                      : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                  }`}
                >
                  {label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Transcript Display Preference */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2">
          <label
            htmlFor="transcript-display-pref"
            className="text-xs font-semibold text-slate-600"
          >
            Transcript display preference (keeps spoken language intact):
          </label>
          <select
            id="transcript-display-pref"
            value={transcriptDisplayPref}
            onChange={(e) => onTranscriptDisplayPrefChange(e.target.value as TranscriptDisplayPref)}
            className="min-h-[36px] rounded-xl border border-slate-200 bg-slate-50 px-3 text-xs font-semibold text-slate-800 focus:border-teal-600 focus:outline-none"
          >
            {TRANSCRIPT_DISPLAY_OPTIONS.map((opt) => (
              <option key={opt.code} value={opt.code}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {bookingState && onBookingAction && (
        <MedoraBookingPanel
          language={detectedLanguage}
          booking={bookingState}
          medoraError={medoraError}
          onAction={onBookingAction}
          onReviewSummary={onGoToSummary}
        />
      )}

      {!bookingMode && onToggleBookingMode && (
        <div className="mb-3 flex justify-end">
          <button
            type="button"
            onClick={onToggleBookingMode}
            className="rounded-xl border border-teal-300 bg-teal-50/70 px-3 py-1.5 text-xs font-bold text-teal-900 hover:bg-teal-100"
          >
            Need a hospital appointment? Switch to Medora Voice Booking
          </button>
        </div>
      )}

      {/* Main Voice Orb Card */}
      <div className="rounded-3xl border border-slate-200 bg-white p-5 text-center shadow-sm sm:p-7">
        <VoiceOrb state={voiceState} audioLevel={audioLevel} onPrimaryTap={handleOrbTap} />

        <p className="mt-3 text-sm font-medium text-slate-700" aria-live="polite">
          {STATE_HELP_TEXT[voiceState]}
        </p>

        {/* Live Transcript / Captions */}
        <div
          dir="ltr"
          className="mx-auto mt-4 min-h-[56px] max-w-xl rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-left"
          aria-live="polite"
        >
          <span className="block text-[11px] font-bold uppercase tracking-wider text-slate-500">
            Live captions
          </span>
          {liveTranscript ? (
            <p className="mt-1 text-sm font-medium text-slate-900 sm:text-base">{liveTranscript}</p>
          ) : (
            <p className="mt-1 text-xs text-slate-500">
              {voiceState === 'listening'
                ? 'Your spoken words will appear here so you can verify them...'
                : 'Captions appear here during listening and processing.'}
            </p>
          )}
        </div>

        {silenceHint && (
          <div
            role="status"
            className="mx-auto mt-3 max-w-xl rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs font-medium text-amber-900"
          >
            {silenceHint}
          </div>
        )}

        {errorMessage && (
          <div
            role="alert"
            className="mx-auto mt-3 flex max-w-xl flex-col items-start justify-between gap-2 rounded-2xl border border-red-200 bg-red-50 p-3.5 text-left text-xs text-red-900 sm:flex-row sm:items-center"
          >
            <div className="flex items-start gap-2">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-700" aria-hidden="true" />
              <span>{errorMessage}</span>
            </div>
            <button
              type="button"
              onClick={onRetryMic}
              className="inline-flex min-h-[38px] shrink-0 items-center gap-1.5 rounded-xl bg-red-700 px-3 text-xs font-bold text-white hover:bg-red-800"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Retry Mic</span>
            </button>
          </div>
        )}

        {/* Primary Voice Controls */}
        <div className="mt-5 flex flex-wrap items-center justify-center gap-2.5">
          {voiceState === 'listening' && (
            <button
              type="button"
              onClick={onSendSpeechNow}
              className="inline-flex min-h-[46px] items-center gap-2 rounded-xl bg-teal-700 px-4 text-sm font-bold text-white hover:bg-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
            >
              <Send className="h-4 w-4" aria-hidden="true" />
              <span>Finish Turn</span>
            </button>
          )}

          {(voiceState === 'speaking' || voiceState === 'greeting') && (
            <button
              type="button"
              onClick={onInterrupt}
              className="inline-flex min-h-[46px] items-center gap-2 rounded-xl bg-sky-700 px-4 text-sm font-bold text-white hover:bg-sky-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-600"
            >
              <Hand className="h-4 w-4" aria-hidden="true" />
              <span>Interrupt &amp; Speak</span>
            </button>
          )}

          {voiceState === 'paused' ? (
            <button
              type="button"
              onClick={onResume}
              className="inline-flex min-h-[46px] items-center gap-2 rounded-xl bg-teal-700 px-4 text-sm font-bold text-white hover:bg-teal-800"
            >
              <Play className="h-4 w-4" aria-hidden="true" />
              <span>Resume</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={onPause}
              className="inline-flex min-h-[46px] items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-800 hover:bg-slate-50"
            >
              <Pause className="h-4 w-4" aria-hidden="true" />
              <span>Pause</span>
            </button>
          )}

          {hasAssistantTurns && (
            <button
              type="button"
              onClick={() => onReplayLast()}
              className="inline-flex min-h-[46px] items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-800 hover:bg-slate-50"
            >
              <RotateCcw className="h-4 w-4" aria-hidden="true" />
              <span>Replay last response</span>
            </button>
          )}

          {hasUserTurns && (
            <button
              type="button"
              onClick={onGoToSummary}
              className={`inline-flex min-h-[46px] items-center gap-2 rounded-xl px-4 text-sm font-bold transition ${
                readyForSummary
                  ? 'bg-emerald-700 text-white shadow-sm hover:bg-emerald-800'
                  : 'border border-teal-700 bg-teal-50 text-teal-800 hover:bg-teal-100'
              }`}
            >
              <FileCheck2 className="h-4 w-4" aria-hidden="true" />
              <span>{readyForSummary ? 'Review Summary Ready' : 'Review Summary'}</span>
            </button>
          )}

          <button
            type="button"
            onClick={onStopConversation}
            className="inline-flex min-h-[46px] items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 text-sm font-semibold text-red-800 hover:bg-red-100"
          >
            <Square className="h-4 w-4" aria-hidden="true" />
            <span>Stop</span>
          </button>
        </div>

        {/* Text Input Fallback */}
        <form onSubmit={handleSendText} className="mx-auto mt-5 flex max-w-xl gap-2">
          <label htmlFor="awaaz-text-fallback" className="sr-only">
            Type your health concern instead
          </label>
          <input
            id="awaaz-text-fallback"
            dir="ltr"
            type="text"
            value={textInput}
            onChange={(e) => setTextInput(e.target.value)}
            placeholder="Prefer typing? Write in Marathi, Hindi, Hinglish, or English..."
            className="min-h-[46px] flex-1 rounded-xl border border-slate-300 bg-white px-3.5 text-sm text-slate-900 focus:border-teal-700 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
          />
          <button
            type="submit"
            disabled={!textInput.trim() || voiceState === 'processing'}
            className="inline-flex min-h-[46px] items-center gap-1.5 rounded-xl bg-slate-900 px-4 text-sm font-bold text-white transition hover:bg-slate-800 disabled:opacity-40"
          >
            <Send className="h-4 w-4" aria-hidden="true" />
            <span>Send</span>
          </button>
        </form>
      </div>

      {/* Structured Understanding Snapshot */}
      {(structuredExtraction.reported_symptoms.length > 0 ||
        structuredExtraction.duration ||
        structuredExtraction.medications_mentioned.length > 0) && (
        <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-600">
              {fieldLabels.section_title}
            </h2>
            <span className="text-[11px] text-slate-500">{fieldLabels.section_hint}</span>
          </div>
          <div className="mt-2.5 flex flex-wrap gap-2">
            {structuredExtraction.reported_symptoms.map((s) => (
              <span
                key={s.value}
                className="inline-flex items-center gap-1 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-900"
              >
                {s.display_label || s.value}
              </span>
            ))}
            {structuredExtraction.duration && (
              <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-800">
                {fieldLabels.duration}: {structuredExtraction.duration.value}
              </span>
            )}
            {structuredExtraction.severity_or_context && (
              <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-800">
                {fieldLabels.details}: {structuredExtraction.severity_or_context.value}
              </span>
            )}
            {structuredExtraction.medications_mentioned.map((m) => (
              <span
                key={m.value}
                className={`inline-flex items-center gap-1 rounded-full border px-3 py-1 text-xs font-semibold ${
                  m.status === 'uncertain'
                    ? 'border-amber-300 bg-amber-50 text-amber-900'
                    : 'border-sky-200 bg-sky-50 text-sky-900'
                }`}
              >
                {fieldLabels.medicines}: {m.value}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Conversation Transcript & Inline Verification/Correction */}
      {turns.length > 0 && (
        <div
          dir="ltr"
          className="mt-4 space-y-3 rounded-3xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5"
        >
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
            Conversation transcript (tap Edit on your words to correct)
          </h2>
          <div className="space-y-3">
            {turns.map((turn) => {
              const isUser = turn.role === 'user';
              const isEditing = editingTurnId === turn.id;
              const showOriginalDiff =
                isUser && turn.originalText && turn.originalText.trim() !== turn.text.trim();

              return (
                <div
                  key={turn.id}
                  dir="ltr"
                  className={`rounded-2xl p-3.5 ${
                    isUser
                      ? 'ml-4 border border-teal-200 bg-teal-50/70 sm:ml-10'
                      : 'mr-4 border border-slate-200 bg-slate-50 sm:mr-10'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-[11px] font-bold uppercase tracking-wider text-slate-600">
                        {isUser ? 'You' : 'SevaSetu Awaaz'}
                        {turn.editedByUser ? ' (Edited)' : ''}
                      </span>
                      {turn.isLowConfidence && (
                        <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-900">
                          Low confidence — please check
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-1.5">
                      {!isUser && (
                        <button
                          type="button"
                          onClick={() =>
                            onReplayLast(turn.text, turn.ttsLanguage || turn.language)
                          }
                          className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold text-slate-600 hover:bg-slate-200/70"
                        >
                          <Volume2 className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Replay</span>
                        </button>
                      )}
                      {isUser && !isEditing && (
                        <button
                          type="button"
                          onClick={() => {
                            setEditingTurnId(turn.id);
                            setEditingText(turn.text);
                          }}
                          className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold text-teal-800 hover:bg-teal-100"
                        >
                          <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Edit</span>
                        </button>
                      )}
                    </div>
                  </div>

                  {isEditing ? (
                    <div className="mt-2 flex flex-col gap-2 sm:flex-row">
                      <input
                        dir="ltr"
                        type="text"
                        value={editingText}
                        onChange={(e) => setEditingText(e.target.value)}
                        className="min-h-[40px] flex-1 rounded-xl border border-teal-400 bg-white px-3 text-sm text-slate-900"
                      />
                      <div className="flex gap-1.5">
                        <button
                          type="button"
                          onClick={() => {
                            const updated = editingText.trim();
                            setEditingTurnId(null);
                            if (updated) onEditTurn(turn.id, updated);
                          }}
                          className="inline-flex min-h-[40px] items-center gap-1 rounded-xl bg-teal-700 px-3 text-xs font-bold text-white"
                        >
                          <Check className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Save</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingTurnId(null)}
                          className="inline-flex min-h-[40px] items-center rounded-xl border border-slate-300 bg-white px-2.5 text-xs font-semibold text-slate-700"
                        >
                          <X className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      </div>
                    </div>
                  ) : (
                    <>
                      <p className="mt-1 text-sm leading-relaxed text-slate-900">{turn.text}</p>
                      {showOriginalDiff && (
                        <p className="mt-1 text-[11px] text-slate-500">
                          Original recognized: {turn.originalText}
                        </p>
                      )}
                    </>
                  )}

                  {turn.lowConfidenceSegments && turn.lowConfidenceSegments.length > 0 && (
                    <div className="mt-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-900">
                      Low-confidence speech segment:{' '}
                      <strong>{turn.lowConfidenceSegments.map((s) => s.text).join(' / ')}</strong>{' '}
                      — tap Edit if any word needs correction.
                    </div>
                  )}

                  {turn.uncertainTerms && turn.uncertainTerms.length > 0 && (
                    <div className="mt-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-900">
                      Uncertain term heard: <strong>{turn.uncertainTerms[0].heard}</strong> (not
                      auto-replaced; please verify or edit above).
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
};
