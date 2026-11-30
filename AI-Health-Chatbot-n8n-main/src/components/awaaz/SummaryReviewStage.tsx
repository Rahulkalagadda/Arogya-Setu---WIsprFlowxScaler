import React, { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Building2,
  CheckCircle2,
  Edit3,
  Plus,
  RotateCcw,
  Square,
  Volume2,
  X,
} from 'lucide-react';
import { MedoraBookingState, ResolvedLanguage, StructuredExtraction } from '../../types/awaaz';

interface SummaryReviewStageProps {
  language: ResolvedLanguage;
  summaryText: string;
  structured: StructuredExtraction;
  bookingState?: MedoraBookingState | null;
  onUpdateSummaryText: (text: string) => void;
  onUpdateStructured: (next: StructuredExtraction) => void;
  onReplayDraft: () => void;
  onStopAudio: () => void;
  onBackToVoice: () => void;
  onRestart: () => void;
  onConfirm: () => void;
}

export const SummaryReviewStage: React.FC<SummaryReviewStageProps> = ({
  language,
  summaryText,
  structured,
  bookingState = null,
  onUpdateSummaryText,
  onUpdateStructured,
  onReplayDraft,
  onStopAudio,
  onBackToVoice,
  onRestart,
  onConfirm,
}) => {
  const [newSymptom, setNewSymptom] = useState('');
  const [durationDraft, setDurationDraft] = useState(structured.duration?.value || '');
  const [severityDraft, setSeverityDraft] = useState(structured.severity_or_context?.value || '');
  const [ageDraft, setAgeDraft] = useState(structured.age?.value || '');
  const hasAutoReadRef = useRef(false);

  // Read summary aloud once automatically upon entering review
  useEffect(() => {
    if (!hasAutoReadRef.current && summaryText.trim()) {
      hasAutoReadRef.current = true;
      onReplayDraft();
    }
    return () => {
      onStopAudio();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleAddSymptom = () => {
    const clean = newSymptom.trim();
    if (!clean) return;
    setNewSymptom('');
    onUpdateStructured({
      ...structured,
      reported_symptoms: [
        ...structured.reported_symptoms,
        { value: clean, status: 'user_confirmed' },
      ],
    });
  };

  const handleRemoveSymptom = (idx: number) => {
    onUpdateStructured({
      ...structured,
      reported_symptoms: structured.reported_symptoms.filter((_, i) => i !== idx),
    });
  };

  const handleConfirmClick = () => {
    const finalized: StructuredExtraction = {
      ...structured,
      reported_symptoms: structured.reported_symptoms.map((s) => ({
        ...s,
        status: 'user_confirmed',
      })),
      duration: durationDraft.trim()
        ? { value: durationDraft.trim(), status: 'user_confirmed' }
        : null,
      severity_or_context: severityDraft.trim()
        ? { value: severityDraft.trim(), status: 'user_confirmed' }
        : null,
      age: ageDraft.trim() ? { value: ageDraft.trim(), status: 'user_confirmed' } : null,
      user_confirmed: true,
    };
    onUpdateStructured(finalized);
    onConfirm();
  };

  return (
    <section aria-labelledby="summary-review-heading" className="mx-auto w-full max-w-2xl py-4 sm:py-8">
      <button
        type="button"
        onClick={onBackToVoice}
        className="mb-4 inline-flex min-h-[44px] items-center gap-1.5 rounded-xl px-2 text-sm font-semibold text-slate-600 hover:bg-slate-100"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        <span>Back to conversation</span>
      </button>

      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <span className="inline-block rounded-full bg-teal-50 px-3 py-1 text-xs font-bold text-teal-800">
              Review &amp; Correct
            </span>
            <h1 id="summary-review-heading" className="mt-2 text-2xl font-extrabold text-slate-900">
              Check your health summary
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Make sure every detail matches what you meant before confirming.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={onReplayDraft}
              className="inline-flex min-h-[42px] items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 text-xs font-bold text-slate-800 hover:bg-slate-50"
            >
              <Volume2 className="h-4 w-4 text-teal-700" aria-hidden="true" />
              <span>Repeat</span>
            </button>
            <button
              type="button"
              onClick={onStopAudio}
              className="inline-flex min-h-[42px] items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Square className="h-3.5 w-3.5 text-slate-600" aria-hidden="true" />
              <span>Stop audio</span>
            </button>
          </div>
        </div>

        {/* Editable Summary Narrative */}
        <div className="mt-6">
          <label htmlFor="summary-narrative-edit" className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
            <Edit3 className="h-4 w-4 text-teal-700" aria-hidden="true" />
            <span>Summary in your language ({language.toUpperCase()})</span>
          </label>
          <textarea
            id="summary-narrative-edit"
            rows={4}
            value={summaryText}
            onChange={(e) => onUpdateSummaryText(e.target.value)}
            className="mt-2 w-full rounded-2xl border border-slate-300 bg-slate-50/50 p-3.5 text-sm leading-relaxed text-slate-900 focus:border-teal-700 focus:bg-white focus:outline-none focus:ring-2 focus:ring-teal-600/20"
          />
        </div>

        {/* Booked Medora Appointment Details (when booked) */}
        {bookingState?.step === 'booked' && bookingState.booking_result && (
          <div className="mt-6 rounded-2xl border border-emerald-300 bg-emerald-50 p-4 text-xs text-emerald-950">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 text-sm font-extrabold text-emerald-900">
                <Building2 className="h-4 w-4 text-emerald-700" aria-hidden="true" />
                <span>Booked Medora Appointment</span>
              </div>
              {bookingState.booking_result.is_demo_simulated && (
                <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[10px] font-bold text-amber-900">
                  DEMO ONLY — NOT REAL MEDORA BOOKING
                </span>
              )}
            </div>
            <div className="mt-2.5 grid grid-cols-1 gap-1.5 sm:grid-cols-2">
              <p><strong>Reference:</strong> {bookingState.booking_result.reference}</p>
              <p><strong>Status:</strong> {bookingState.booking_result.status}</p>
              {bookingState.selected_hospital && (
                <p><strong>Hospital:</strong> {bookingState.selected_hospital.name}</p>
              )}
              {(bookingState.selected_department || bookingState.booking_result.department) && (
                <p>
                  <strong>Department:</strong>{' '}
                  {bookingState.selected_department || bookingState.booking_result.department}
                </p>
              )}
              <p>
                <strong>Doctor:</strong>{' '}
                {bookingState.booking_result.doctor_name || bookingState.selected_doctor?.name}
              </p>
              <p>
                <strong>Date &amp; Time:</strong> {bookingState.booking_result.date} ·{' '}
                {bookingState.booking_result.start}
              </p>
              {bookingState.booking_result.patient_name && (
                <p><strong>Patient:</strong> {bookingState.booking_result.patient_name}</p>
              )}
            </div>
          </div>
        )}

        {/* Structured Evidence Card */}
        <div className="mt-6 space-y-4 rounded-2xl border border-slate-200 bg-slate-50 p-4">
          <div>
            <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
              {structured.field_labels?.section_title || 'Reported symptoms (User-stated)'}
            </span>
            <div className="mt-2 flex flex-wrap gap-2">
              {structured.reported_symptoms.map((item, idx) => (
                <span
                  key={`${item.value}-${idx}`}
                  className="inline-flex items-center gap-1.5 rounded-full border border-teal-300 bg-white px-3 py-1 text-xs font-semibold text-teal-900"
                >
                  <span>{item.display_label || item.value}</span>
                  <button
                    type="button"
                    onClick={() => handleRemoveSymptom(idx)}
                    aria-label={`Remove ${item.display_label || item.value}`}
                    className="rounded-full p-0.5 text-slate-500 hover:bg-slate-100 hover:text-red-700"
                  >
                    <X className="h-3 w-3" aria-hidden="true" />
                  </button>
                </span>
              ))}
            </div>
            <div className="mt-2.5 flex gap-2">
              <input
                type="text"
                value={newSymptom}
                onChange={(e) => setNewSymptom(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), handleAddSymptom())}
                placeholder="Add or correct a symptom..."
                className="min-h-[40px] flex-1 rounded-xl border border-slate-300 bg-white px-3 text-xs text-slate-900"
              />
              <button
                type="button"
                onClick={handleAddSymptom}
                className="inline-flex min-h-[40px] items-center gap-1 rounded-xl border border-slate-300 bg-white px-3 text-xs font-bold text-slate-800 hover:bg-slate-100"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Add</span>
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label htmlFor="edit-duration" className="block text-xs font-bold text-slate-700">
                {structured.field_labels?.duration || 'Duration'}
              </label>
              <input
                id="edit-duration"
                type="text"
                value={durationDraft}
                onChange={(e) => setDurationDraft(e.target.value)}
                placeholder="e.g. 2 days / कालपासून"
                className="mt-1 min-h-[42px] w-full rounded-xl border border-slate-300 bg-white px-3 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="edit-severity" className="block text-xs font-bold text-slate-700">
                {structured.field_labels?.details || 'Severity or extra details'}
              </label>
              <input
                id="edit-severity"
                type="text"
                value={severityDraft}
                onChange={(e) => setSeverityDraft(e.target.value)}
                placeholder="e.g. Mild / worse at night"
                className="mt-1 min-h-[42px] w-full rounded-xl border border-slate-300 bg-white px-3 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="edit-age" className="block text-xs font-bold text-slate-700">
                {structured.field_labels?.age || 'Age (optional)'}
              </label>
              <input
                id="edit-age"
                type="text"
                value={ageDraft}
                onChange={(e) => setAgeDraft(e.target.value)}
                placeholder="e.g. 8 years / 65 yrs"
                className="mt-1 min-h-[42px] w-full rounded-xl border border-slate-300 bg-white px-3 text-sm text-slate-900"
              />
            </div>
          </div>

          {(structured.uncertain_fields.length > 0 || structured.missing_fields.length > 0) && (
            <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-3 text-xs text-amber-950">
              <div className="flex items-center gap-1.5 font-bold">
                <AlertTriangle className="h-3.5 w-3.5 text-amber-700" aria-hidden="true" />
                <span>Details to double-check</span>
              </div>
              {structured.uncertain_fields.length > 0 && (
                <p className="mt-1">
                  <strong>Uncertain:</strong> {structured.uncertain_fields.join(', ')}
                </p>
              )}
              {structured.missing_fields.length > 0 && (
                <p className="mt-0.5">
                  <strong>Not yet mentioned:</strong> {structured.missing_fields.join(', ')}
                </p>
              )}
            </div>
          )}

          {structured.medications_mentioned.length > 0 && (
            <div>
              <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                {structured.field_labels?.medicines || 'Medicines mentioned'}
              </span>
              <div className="mt-1.5 flex flex-wrap gap-2">
                {structured.medications_mentioned.map((m, i) => (
                  <span
                    key={`${m.value}-${i}`}
                    className={`rounded-full border px-3 py-1 text-xs font-semibold ${
                      m.status === 'uncertain'
                        ? 'border-amber-300 bg-amber-50 text-amber-900'
                        : 'border-sky-200 bg-white text-sky-900'
                    }`}
                  >
                    {m.value}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="mt-5 flex items-start gap-2.5 rounded-2xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-600">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" aria-hidden="true" />
          <span>
            This summary organizes only what you reported. SevaSetu Awaaz does not provide a
            medical diagnosis or medicine dosage advice, and cannot detect every emergency—if
            symptoms feel serious, call 112 or 108 immediately.
          </span>
        </div>

        <div className="mt-6 flex flex-col gap-3 sm:flex-row">
          <button
            type="button"
            onClick={handleConfirmClick}
            disabled={!summaryText.trim()}
            className="inline-flex min-h-[52px] flex-1 items-center justify-center gap-2 rounded-2xl bg-teal-700 px-6 text-base font-bold text-white shadow-sm transition hover:bg-teal-800 disabled:opacity-40"
          >
            <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
            <span>Confirm summary</span>
          </button>
          <button
            type="button"
            onClick={onBackToVoice}
            className="inline-flex min-h-[52px] items-center justify-center rounded-2xl border border-slate-300 bg-white px-5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            Speak more details
          </button>
          <button
            type="button"
            onClick={onRestart}
            className="inline-flex min-h-[52px] items-center justify-center gap-1.5 rounded-2xl border border-slate-200 bg-slate-50 px-4 text-xs font-semibold text-slate-600 hover:bg-slate-100"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Restart</span>
          </button>
        </div>
      </div>
    </section>
  );
};
