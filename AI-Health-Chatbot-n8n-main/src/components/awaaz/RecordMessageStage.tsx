import React, { useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Loader2,
  Mic,
  Square,
} from 'lucide-react';
import { useVoiceRecorder } from '../../hooks/useVoiceRecorder';
import {
  AwaazLanguage,
  EmergencyInfo,
  SpeakerContext,
  StructuredExtraction,
  TranscriptDisplayPref,
} from '../../types/awaaz';
import { awaazApi, ProcessTurnResponse } from '../../services/awaazApi';
import { TRANSCRIPT_DISPLAY_OPTIONS } from '../../data/awaazCopy';

interface RecordMessageStageProps {
  language: AwaazLanguage;
  transcriptDisplayPref: TranscriptDisplayPref;
  speakerContext: SpeakerContext;
  subjectLabel: string;
  consentGranted: boolean;
  onTranscriptDisplayPrefChange: (pref: TranscriptDisplayPref) => void;
  onBack: () => void;
  onEmergencyDetected: (emergency: EmergencyInfo) => void;
  onProceedToConversation: (initialText: string, res: ProcessTurnResponse) => void;
  onProceedToSummary: (summaryText: string, structured: StructuredExtraction, userText: string) => void;
}

export const RecordMessageStage: React.FC<RecordMessageStageProps> = ({
  language,
  transcriptDisplayPref,
  speakerContext,
  subjectLabel,
  consentGranted,
  onTranscriptDisplayPrefChange,
  onBack,
  onEmergencyDetected,
  onProceedToConversation,
  onProceedToSummary,
}) => {
  const recorder = useVoiceRecorder(language, transcriptDisplayPref, consentGranted);
  const [isProcessing, setIsProcessing] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [uncertainTerms, setUncertainTerms] = useState<
    Array<{ heard: string; possible_match: string }>
  >([]);

  const formatDuration = (sec: number) => {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${m}:${s.toString().padStart(2, '0')}`;
  };

  const handlePrefChange = async (nextPref: TranscriptDisplayPref) => {
    onTranscriptDisplayPrefChange(nextPref);
    const base = recorder.originalTranscript || recorder.transcript;
    if (base.trim()) {
      const formatted = await awaazApi.formatTranscript(
        base,
        nextPref,
        recorder.detectedLang
      );
      recorder.setTranscript(formatted.display_transcript);
    }
  };

  const handleVerifyAndContinue = async () => {
    const text = recorder.transcript.trim();
    if (!text) return;

    setSubmitError(null);
    setIsProcessing(true);
    try {
      const check = await awaazApi.verifyTranscript(
        text,
        language,
        consentGranted,
        transcriptDisplayPref,
        recorder.sessionLanguageState || undefined
      );
      if (check.emergency?.is_emergency) {
        onEmergencyDetected(check.emergency);
        return;
      }
      if (
        Array.isArray(check.uncertain_terms) &&
        check.uncertain_terms.length > 0 &&
        uncertainTerms.length === 0
      ) {
        setUncertainTerms(check.uncertain_terms);
      }

      const res = await awaazApi.processTurn({
        text: check.normalized_text || text,
        language,
        transcript_display_pref: transcriptDisplayPref,
        session_language_state:
          check.session_language_state || recorder.sessionLanguageState || null,
        speaker_context: speakerContext,
        subject_label: subjectLabel || null,
        history: [],
        consent_granted: consentGranted,
      });

      if (res.is_emergency) {
        onEmergencyDetected(res.emergency);
        return;
      }

      if (res.ready_for_summary) {
        onProceedToSummary(
          res.summary_text,
          res.structured_extraction,
          res.normalized_text || text
        );
      } else {
        onProceedToConversation(res.normalized_text || text, res);
      }
    } catch (err: unknown) {
      setSubmitError(
        err instanceof Error ? err.message : 'Could not process your recorded message.'
      );
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <section
      aria-labelledby="record-heading"
      dir="ltr"
      className="mx-auto w-full max-w-xl py-4 sm:py-8"
    >
      <button
        type="button"
        onClick={onBack}
        className="mb-4 inline-flex min-h-[44px] items-center gap-1.5 rounded-xl px-2 text-sm font-semibold text-slate-600 hover:bg-slate-100"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        <span>Back</span>
      </button>

      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <h1 id="record-heading" className="text-2xl font-extrabold text-slate-900">
          Record a voice message
        </h1>
        <p className="mt-1.5 text-sm text-slate-600">
          Record your concern in one go, inspect the transcript, and edit anything before
          continuing.
        </p>

        {/* Recorder Control */}
        <div className="mt-6 flex flex-col items-center rounded-2xl border border-slate-200 bg-slate-50 p-6">
          <button
            type="button"
            onClick={recorder.isRecording ? recorder.stopRecording : recorder.startRecording}
            disabled={recorder.isTranscribing}
            aria-label={recorder.isRecording ? 'Stop recording' : 'Start recording'}
            className={`flex h-24 w-24 flex-col items-center justify-center rounded-full text-white shadow-md transition focus-visible:outline-none focus-visible:ring-4 ${
              recorder.isRecording
                ? 'bg-red-600 hover:bg-red-700 focus-visible:ring-red-300'
                : 'bg-teal-700 hover:bg-teal-800 focus-visible:ring-teal-300'
            }`}
          >
            {recorder.isTranscribing ? (
              <Loader2 className="h-8 w-8 animate-spin" aria-hidden="true" />
            ) : recorder.isRecording ? (
              <Square className="h-7 w-7" aria-hidden="true" />
            ) : (
              <Mic className="h-8 w-8" aria-hidden="true" />
            )}
          </button>

          <div className="mt-3 text-sm font-bold text-slate-800" aria-live="polite">
            {recorder.isTranscribing
              ? 'Transcribing your voice message...'
              : recorder.isRecording
                ? `Recording (${formatDuration(recorder.durationSec)}) — Tap to stop`
                : 'Tap to record your voice message'}
          </div>

          {recorder.isRecording && (
            <div
              className="mt-3 h-2 w-48 overflow-hidden rounded-full bg-slate-200"
              aria-hidden="true"
            >
              <div
                className="h-full bg-teal-700 transition-all duration-100"
                style={{ width: `${Math.max(8, recorder.audioLevel)}%` }}
              />
            </div>
          )}
        </div>

        {recorder.error && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2 rounded-2xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-900"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-700" aria-hidden="true" />
            <span>{recorder.error}</span>
          </div>
        )}

        {/* Transcript Display Preference & Edit */}
        <div className="mt-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <label htmlFor="recorded-transcript-edit" className="text-sm font-bold text-slate-900">
              Review &amp; edit transcript
            </label>
            <div className="flex items-center gap-2">
              <select
                aria-label="Transcript display preference"
                value={transcriptDisplayPref}
                onChange={(e) => void handlePrefChange(e.target.value as TranscriptDisplayPref)}
                className="min-h-[34px] rounded-lg border border-slate-200 bg-slate-50 px-2.5 text-xs font-semibold text-slate-800"
              >
                {TRANSCRIPT_DISPLAY_OPTIONS.map((opt) => (
                  <option key={opt.code} value={opt.code}>
                    {opt.label}
                  </option>
                ))}
              </select>
              {recorder.providerUsed && (
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-600">
                  Via {recorder.providerUsed}
                </span>
              )}
            </div>
          </div>
          <textarea
            id="recorded-transcript-edit"
            dir="ltr"
            rows={4}
            value={recorder.transcript}
            onChange={(e) => recorder.setTranscript(e.target.value)}
            placeholder="Your transcribed message will appear here (or you can type directly)..."
            className="mt-2 w-full rounded-2xl border border-slate-300 bg-white p-3.5 text-sm leading-relaxed text-slate-900 focus:border-teal-700 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
          />
          {recorder.originalTranscript &&
            recorder.originalTranscript.trim() !== recorder.transcript.trim() && (
              <p className="mt-1.5 text-xs text-slate-500">
                Original recognized: {recorder.originalTranscript}
              </p>
            )}
        </div>

        {recorder.isLowConfidence && recorder.lowConfidenceSegments.length > 0 && (
          <div className="mt-3 rounded-2xl border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-950">
            <strong>Low-confidence speech segment:</strong>{' '}
            {recorder.lowConfidenceSegments.map((s) => s.text).join(' / ')}. Please verify the
            text above.
          </div>
        )}

        {uncertainTerms.length > 0 && (
          <div className="mt-3 rounded-2xl border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-950">
            <strong>Please check medicine name:</strong> We heard{' '}
            <code>{uncertainTerms[0].heard}</code> (could be {uncertainTerms[0].possible_match}).
            Edit the text above if needed before continuing.
          </div>
        )}

        {submitError && (
          <div
            role="alert"
            className="mt-3 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800"
          >
            {submitError}
          </div>
        )}

        <button
          type="button"
          onClick={handleVerifyAndContinue}
          disabled={!recorder.transcript.trim() || isProcessing || recorder.isRecording}
          className="mt-5 inline-flex min-h-[52px] w-full items-center justify-center gap-2 rounded-2xl bg-teal-700 px-6 text-base font-bold text-white shadow-sm transition hover:bg-teal-800 disabled:opacity-40"
        >
          {isProcessing ? (
            <>
              <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" />
              <span>Checking &amp; organizing...</span>
            </>
          ) : (
            <>
              <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
              <span>Verify &amp; Continue</span>
              <ArrowRight className="h-5 w-5" aria-hidden="true" />
            </>
          )}
        </button>
      </div>
    </section>
  );
};

export default RecordMessageStage;
