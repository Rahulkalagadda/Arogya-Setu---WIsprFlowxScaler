import React from 'react';
import { ArrowLeft, CheckCircle2, Lock, ShieldCheck } from 'lucide-react';
import { CONSENT_COPY, getEffectiveLang } from '../../data/awaazCopy';
import { AwaazLanguage } from '../../types/awaaz';

interface ConsentStageProps {
  language: AwaazLanguage;
  onAgree: () => void;
  onCancel: () => void;
}

export const ConsentStage: React.FC<ConsentStageProps> = ({
  language,
  onAgree,
  onCancel,
}) => {
  const copy = CONSENT_COPY[getEffectiveLang(language)];

  return (
    <section aria-labelledby="consent-heading" className="mx-auto w-full max-w-xl py-4 sm:py-8">
      <button
        type="button"
        onClick={onCancel}
        className="mb-4 inline-flex min-h-[44px] items-center gap-1.5 rounded-xl px-2 text-sm font-semibold text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        <span>Back</span>
      </button>

      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-50 text-teal-700">
          <ShieldCheck className="h-6 w-6" aria-hidden="true" />
        </div>

        <h1 id="consent-heading" className="mt-4 text-2xl font-extrabold text-slate-900">
          {copy.title}
        </h1>
        <p className="mt-1.5 text-sm text-slate-600">{copy.subtitle}</p>

        <ul className="mt-6 space-y-3.5">
          {copy.points.map((point) => (
            <li key={point} className="flex items-start gap-3 text-sm leading-relaxed text-slate-800">
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-teal-700" aria-hidden="true" />
              <span>{point}</span>
            </li>
          ))}
        </ul>

        <div className="mt-6 flex items-center gap-2 rounded-2xl bg-slate-50 px-3.5 py-2.5 text-xs text-slate-600">
          <Lock className="h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
          <span>No microphone recording or AI processing begins until you tap Agree.</span>
        </div>

        <div className="mt-6 flex flex-col gap-3 sm:flex-row">
          <button
            type="button"
            onClick={onAgree}
            className="inline-flex min-h-[52px] flex-1 items-center justify-center rounded-2xl bg-teal-700 px-6 text-base font-bold text-white shadow-sm transition hover:bg-teal-800 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-600/30"
          >
            {copy.agree}
          </button>
          <button
            type="button"
            onClick={onCancel}
            className="inline-flex min-h-[52px] items-center justify-center rounded-2xl border border-slate-300 bg-white px-6 text-sm font-semibold text-slate-700 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-400"
          >
            {copy.cancel}
          </button>
        </div>
      </div>
    </section>
  );
};
