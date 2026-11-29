import React from 'react';
import { ArrowLeft, Check, Sparkles } from 'lucide-react';
import { AWAAZ_LANGUAGES } from '../../data/awaazCopy';
import { AwaazLanguage } from '../../types/awaaz';

interface LanguageStageProps {
  selectedLanguage: AwaazLanguage;
  onSelect: (lang: AwaazLanguage) => void;
  onBack: () => void;
}

export const LanguageStage: React.FC<LanguageStageProps> = ({
  selectedLanguage,
  onSelect,
  onBack,
}) => {
  return (
    <section aria-labelledby="language-heading" className="mx-auto w-full max-w-xl py-4 sm:py-8">
      <button
        type="button"
        onClick={onBack}
        className="mb-4 inline-flex min-h-[44px] items-center gap-1.5 rounded-xl px-2 text-sm font-semibold text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        <span>Back</span>
      </button>

      <h1 id="language-heading" className="text-2xl font-extrabold text-slate-900 sm:text-3xl">
        Choose your language
      </h1>
      <p className="mt-2 text-sm text-slate-600 sm:text-base">
        You can mix languages naturally or switch anytime during your conversation.
      </p>

      <div className="mt-6 grid grid-cols-1 gap-3">
        {AWAAZ_LANGUAGES.map((opt) => {
          const active = selectedLanguage === opt.code;
          return (
            <button
              key={opt.code}
              type="button"
              onClick={() => onSelect(opt.code)}
              className={`flex min-h-[76px] w-full items-center justify-between rounded-2xl border-2 p-4 text-left transition focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-600/25 ${
                active
                  ? 'border-teal-700 bg-teal-50/80 shadow-sm'
                  : 'border-slate-200 bg-white hover:border-teal-400 hover:bg-slate-50'
              }`}
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-xl font-bold text-slate-900">{opt.nativeLabel}</span>
                  <span className="rounded-lg bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                    {opt.englishLabel}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-600 sm:text-sm">{opt.subtitle}</p>
              </div>
              <span
                className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${
                  active ? 'bg-teal-700 text-white' : 'border border-slate-300 bg-white text-transparent'
                }`}
              >
                <Check className="h-4 w-4" aria-hidden="true" />
              </span>
            </button>
          );
        })}
      </div>

      <div className="mt-5 flex items-start gap-2.5 rounded-2xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-700">
        <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
        <span>
          <strong>Code-switching supported:</strong> Feel free to mix Marathi, Hindi, and English
          words naturally (for example Hinglish or Marathi-English).
        </span>
      </div>
    </section>
  );
};
