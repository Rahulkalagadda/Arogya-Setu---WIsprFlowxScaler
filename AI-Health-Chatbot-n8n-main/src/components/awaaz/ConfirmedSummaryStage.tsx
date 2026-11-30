import React, { useState } from 'react';
import {
  BookmarkPlus,
  Check,
  CheckCircle2,
  Copy,
  Download,
  Loader2,
  Printer,
  RotateCcw,
  Share2,
  Volume2,
} from 'lucide-react';
import { awaazApi } from '../../services/awaazApi';
import {
  ConversationTurn,
  MedoraBookingState,
  ResolvedLanguage,
  SavedSummaryRecord,
  SpeakerContext,
  StructuredExtraction,
} from '../../types/awaaz';

interface ConfirmedSummaryStageProps {
  sessionId: string;
  language: ResolvedLanguage;
  speakerContext: SpeakerContext;
  subjectLabel: string;
  confirmedSummary: string;
  structured: StructuredExtraction;
  bookingState?: MedoraBookingState | null;
  turns: ConversationTurn[];
  onReplaySummary: () => void;
  onSaved: (record: SavedSummaryRecord) => void;
  onStartNew: () => void;
}

export const ConfirmedSummaryStage: React.FC<ConfirmedSummaryStageProps> = ({
  sessionId,
  language,
  speakerContext,
  subjectLabel,
  confirmedSummary,
  structured,
  bookingState = null,
  turns,
  onReplaySummary,
  onSaved,
  onStartNew,
}) => {
  const [saveConsent, setSaveConsent] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [savedRecord, setSavedRecord] = useState<SavedSummaryRecord | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const buildShareText = () => {
    const symptoms = structured.reported_symptoms
      .map((s) => s.display_label || s.value)
      .join(', ');
    const durLabel = structured.field_labels?.duration || 'Duration';
    const detLabel = structured.field_labels?.details || 'Details';
    const lines = [
      'SevaSetu Awaaz — Confirmed Health Summary',
      `Summary: ${confirmedSummary}`,
    ];
    if (symptoms) lines.push(`${structured.field_labels?.section_title || 'Reported symptoms'}: ${symptoms}`);
    if (structured.duration?.value) lines.push(`${durLabel}: ${structured.duration.value}`);
    if (structured.severity_or_context?.value) {
      lines.push(`${detLabel}: ${structured.severity_or_context.value}`);
    }
    if (structured.medications_mentioned.length > 0) {
      lines.push(
        `Medicines mentioned: ${structured.medications_mentioned.map((m) => m.value).join(', ')}`
      );
    }
    if (bookingState?.step === 'booked' && bookingState.booking_result) {
      const br = bookingState.booking_result;
      lines.push(
        `Booked Appointment${br.is_demo_simulated ? ' (DEMO ONLY)' : ''}: Ref ${br.reference}, ${bookingState.selected_hospital?.name || 'Hospital'}, ${br.doctor_name || ''}, ${br.date} at ${br.start}`
      );
    }
    lines.push('Note: Prepared from user-reported words; not a medical diagnosis.');
    return lines.join('\n');
  };

  const handleSave = async () => {
    if (!saveConsent || isSaving) return;
    setIsSaving(true);
    setSaveError(null);
    try {
      const res = await awaazApi.saveSummary({
        session_id: sessionId,
        language,
        speaker_context: speakerContext,
        subject_label: subjectLabel || null,
        confirmed_summary: confirmedSummary,
        structured_extraction: structured,
        transcript: turns.map((t) => ({ role: t.role, text: t.text })),
        user_confirmed: true,
        save_consent: true,
      });
      setSavedRecord(res.summary);
      onSaved(res.summary);
    } catch (err: unknown) {
      setSaveError(err instanceof Error ? err.message : 'Could not save summary.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(buildShareText());
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      // Clipboard may be unavailable in restricted contexts
    }
  };

  const handleNativeShare = async () => {
    const text = buildShareText();
    if (navigator.share) {
      try {
        await navigator.share({
          title: 'SevaSetu Awaaz — Health Summary',
          text,
        });
        return;
      } catch {
        // User cancelled native share; fall back to copy
      }
    }
    await handleCopy();
  };

  const handleDownloadTxt = () => {
    const blob = new Blob([buildShareText()], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `sevasetu-awaaz-summary-${new Date().toISOString().slice(0, 10)}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <section aria-labelledby="confirmed-heading" className="mx-auto w-full max-w-2xl py-4 sm:py-8">
      <div className="rounded-3xl border border-emerald-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-800">
            <CheckCircle2 className="h-7 w-7" aria-hidden="true" />
          </div>
          <div>
            <span className="text-xs font-bold uppercase tracking-wider text-emerald-700">
              Confirmed by you
            </span>
            <h1 id="confirmed-heading" className="text-2xl font-extrabold text-slate-900">
              Your summary is ready
            </h1>
          </div>
        </div>

        {/* Confirmed Summary Card */}
        <div className="mt-6 rounded-2xl border border-slate-200 bg-slate-50 p-5">
          <p className="text-base font-medium leading-relaxed text-slate-900">
            {confirmedSummary}
          </p>

          <div className="mt-4 flex flex-wrap gap-2">
            {structured.reported_symptoms.map((s, idx) => (
              <span
                key={`${s.value}-${idx}`}
                className="rounded-full border border-teal-200 bg-white px-3 py-1 text-xs font-semibold text-teal-900"
              >
                {s.display_label || s.value}
              </span>
            ))}
            {structured.duration && (
              <span className="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-semibold text-slate-800">
                {structured.field_labels?.duration || 'Duration'}: {structured.duration.value}
              </span>
            )}
          </div>
        </div>

        {/* 1. Replay Audio */}
        <div className="mt-5">
          <button
            type="button"
            onClick={onReplaySummary}
            className="inline-flex min-h-[48px] w-full items-center justify-center gap-2 rounded-2xl bg-teal-700 px-5 text-sm font-bold text-white shadow-sm transition hover:bg-teal-800"
          >
            <Volume2 className="h-5 w-5" aria-hidden="true" />
            <span>Replay spoken summary</span>
          </button>
        </div>

        {/* 2. Optional Consent-Gated Save */}
        <div className="mt-6 rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
          <h2 className="text-sm font-bold text-slate-900">Optional: Save this summary</h2>
          <p className="mt-1 text-xs text-slate-600">
            Nothing is saved automatically. Check below only if you want to keep a copy.
          </p>

          {savedRecord ? (
            <div className="mt-3 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-bold text-emerald-900">
              <Check className="h-4 w-4" aria-hidden="true" />
              <span>Saved with your consent. View or delete anytime from the Saved button above.</span>
            </div>
          ) : (
            <>
              <label className="mt-3 flex cursor-pointer items-start gap-2.5 text-xs text-slate-800">
                <input
                  type="checkbox"
                  checked={saveConsent}
                  onChange={(e) => setSaveConsent(e.target.checked)}
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-teal-700 focus:ring-teal-600"
                />
                <span>I explicitly consent to saving this confirmed health summary for my own reference.</span>
              </label>

              {saveError && (
                <p className="mt-2 text-xs font-medium text-red-700">{saveError}</p>
              )}

              <button
                type="button"
                onClick={handleSave}
                disabled={!saveConsent || isSaving}
                className="mt-3 inline-flex min-h-[44px] items-center gap-2 rounded-xl border border-teal-700 bg-white px-4 text-xs font-bold text-teal-800 transition hover:bg-teal-50 disabled:opacity-40"
              >
                {isSaving ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : (
                  <BookmarkPlus className="h-4 w-4" aria-hidden="true" />
                )}
                <span>Save summary</span>
              </button>
            </>
          )}
        </div>

        {/* 3. Explicit User-Initiated Share */}
        <div className="mt-6">
          <h2 className="text-sm font-bold text-slate-900">Share (only when you choose)</h2>
          <div className="mt-2.5 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex min-h-[46px] items-center justify-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 text-xs font-bold text-slate-800 hover:bg-slate-50"
            >
              {copied ? <Check className="h-4 w-4 text-emerald-700" /> : <Copy className="h-4 w-4" />}
              <span>{copied ? 'Copied' : 'Copy text'}</span>
            </button>

            <button
              type="button"
              onClick={handleNativeShare}
              className="inline-flex min-h-[46px] items-center justify-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 text-xs font-bold text-slate-800 hover:bg-slate-50"
            >
              <Share2 className="h-4 w-4" aria-hidden="true" />
              <span>Share</span>
            </button>

            <button
              type="button"
              onClick={handleDownloadTxt}
              className="inline-flex min-h-[46px] items-center justify-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 text-xs font-bold text-slate-800 hover:bg-slate-50"
            >
              <Download className="h-4 w-4" aria-hidden="true" />
              <span>Download</span>
            </button>

            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex min-h-[46px] items-center justify-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 text-xs font-bold text-slate-800 hover:bg-slate-50"
            >
              <Printer className="h-4 w-4" aria-hidden="true" />
              <span>Print</span>
            </button>
          </div>
        </div>

        <div className="mt-7 border-t border-slate-200 pt-5">
          <button
            type="button"
            onClick={onStartNew}
            className="inline-flex min-h-[46px] items-center gap-2 rounded-xl text-sm font-bold text-teal-800 hover:underline"
          >
            <RotateCcw className="h-4 w-4" aria-hidden="true" />
            <span>Start a new concern</span>
          </button>
        </div>
      </div>
    </section>
  );
};
