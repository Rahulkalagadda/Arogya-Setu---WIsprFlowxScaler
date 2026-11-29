import React from 'react';
import { ArrowLeft, ArrowRight, Check, FileAudio, Mic } from 'lucide-react';
import { METHOD_COPY, getEffectiveLang } from '../../data/awaazCopy';
import { AwaazLanguage, StartMethod } from '../../types/awaaz';

interface StartMethodStageProps {
  language: AwaazLanguage;
  onSelectMethod: (method: StartMethod) => void;
  onBack: () => void;
}

export const StartMethodStage: React.FC<StartMethodStageProps> = ({
  language,
  onSelectMethod,
  onBack,
}) => {
  const copy = METHOD_COPY[getEffectiveLang(language)];

  return (
    <section aria-labelledby="method-heading" className="mx-auto w-full max-w-2xl py-4 sm:py-8">
      <button
        type="button"
        onClick={onBack}
        className="mb-4 inline-flex min-h-[44px] items-center gap-1.5 rounded-xl px-2 text-sm font-semibold text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        <span>Back</span>
      </button>

      <h1 id="method-heading" className="text-2xl font-extrabold text-slate-900 sm:text-3xl">
        {copy.title}
      </h1>
      <p className="mt-2 text-sm text-slate-600 sm:text-base">{copy.subtitle}</p>

      <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
        {/* Primary: Talk to SevaSetu */}
        <button
          type="button"
          onClick={() => onSelectMethod('live_voice')}
          className="group flex flex-col justify-between rounded-3xl border-2 border-teal-700 bg-white p-6 text-left shadow-sm transition hover:bg-teal-50/40 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-600/30"
        >
          <div>
            <div className="flex items-center justify-between gap-2">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-700 text-white">
                <Mic className="h-6 w-6" aria-hidden="true" />
              </div>
              <span className="rounded-full bg-teal-100 px-3 py-1 text-xs font-bold text-teal-800">
                {copy.liveBadge}
              </span>
            </div>

            <h2 className="mt-4 text-xl font-extrabold text-slate-900">{copy.liveTitle}</h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">{copy.liveDesc}</p>

            <ul className="mt-4 space-y-2">
              {copy.liveBullets.map((b) => (
                <li key={b} className="flex items-start gap-2 text-xs text-slate-700">
                  <Check className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
                  <span>{b}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="mt-6 inline-flex items-center gap-2 text-sm font-bold text-teal-800">
            <span>{copy.liveTitle}</span>
            <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" aria-hidden="true" />
          </div>
        </button>

        {/* Alternative: Record a voice message */}
        <button
          type="button"
          onClick={() => onSelectMethod('record_message')}
          className="group flex flex-col justify-between rounded-3xl border-2 border-slate-200 bg-white p-6 text-left shadow-sm transition hover:border-teal-500 hover:bg-slate-50/60 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-600/20"
        >
          <div>
            <div className="flex items-center justify-between gap-2">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-800">
                <FileAudio className="h-6 w-6" aria-hidden="true" />
              </div>
              <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">
                {copy.recordBadge}
              </span>
            </div>

            <h2 className="mt-4 text-xl font-extrabold text-slate-900">{copy.recordTitle}</h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">{copy.recordDesc}</p>

            <ul className="mt-4 space-y-2">
              {copy.recordBullets.map((b) => (
                <li key={b} className="flex items-start gap-2 text-xs text-slate-700">
                  <Check className="mt-0.5 h-4 w-4 shrink-0 text-slate-600" aria-hidden="true" />
                  <span>{b}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="mt-6 inline-flex items-center gap-2 text-sm font-bold text-slate-800">
            <span>{copy.recordTitle}</span>
            <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" aria-hidden="true" />
          </div>
        </button>
      </div>
    </section>
  );
};
