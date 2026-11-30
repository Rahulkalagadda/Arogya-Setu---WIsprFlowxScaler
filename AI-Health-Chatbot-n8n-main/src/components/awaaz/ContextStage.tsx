import React from 'react';
import { ArrowLeft, ArrowRight, HeartHandshake, User, Users } from 'lucide-react';
import { CONTEXT_LABELS, getEffectiveLang } from '../../data/awaazCopy';
import { AwaazLanguage, SpeakerContext } from '../../types/awaaz';

interface ContextStageProps {
  language: AwaazLanguage;
  speakerContext: SpeakerContext;
  subjectLabel: string;
  onChangeContext: (ctx: SpeakerContext) => void;
  onChangeSubjectLabel: (label: string) => void;
  onContinue: () => void;
  onBack: () => void;
}

export const ContextStage: React.FC<ContextStageProps> = ({
  language,
  speakerContext,
  subjectLabel,
  onChangeContext,
  onChangeSubjectLabel,
  onContinue,
  onBack,
}) => {
  const copy = CONTEXT_LABELS[getEffectiveLang(language)];
  const showRelationInput = speakerContext !== 'myself';

  const getIcon = (id: SpeakerContext) => {
    if (id === 'myself') return <User className="h-5 w-5 text-teal-700" aria-hidden="true" />;
    if (id === 'family_member') return <Users className="h-5 w-5 text-teal-700" aria-hidden="true" />;
    return <HeartHandshake className="h-5 w-5 text-teal-700" aria-hidden="true" />;
  };

  return (
    <section aria-labelledby="context-heading" className="mx-auto w-full max-w-xl py-4 sm:py-8">
      <button
        type="button"
        onClick={onBack}
        className="mb-4 inline-flex min-h-[44px] items-center gap-1.5 rounded-xl px-2 text-sm font-semibold text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        <span>Back</span>
      </button>

      <h1 id="context-heading" className="text-2xl font-extrabold text-slate-900 sm:text-3xl">
        {copy.title}
      </h1>
      <p className="mt-2 text-sm text-slate-600 sm:text-base">{copy.subtitle}</p>

      <div className="mt-6 grid grid-cols-1 gap-3">
        {copy.options.map((opt) => {
          const active = speakerContext === opt.id;
          return (
            <button
              key={opt.id}
              type="button"
              onClick={() => {
                onChangeContext(opt.id);
                if (opt.id === 'myself') {
                  onChangeSubjectLabel('');
                }
              }}
              className={`flex min-h-[72px] w-full items-center gap-4 rounded-2xl border-2 p-4 text-left transition focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-600/25 ${
                active
                  ? 'border-teal-700 bg-teal-50/80 shadow-sm'
                  : 'border-slate-200 bg-white hover:border-teal-400'
              }`}
            >
              <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-teal-100/70">
                {getIcon(opt.id)}
              </div>
              <div>
                <div className="text-base font-bold text-slate-900">{opt.title}</div>
                <div className="mt-0.5 text-xs text-slate-600 sm:text-sm">{opt.desc}</div>
              </div>
            </button>
          );
        })}
      </div>

      {showRelationInput && (
        <div className="mt-5 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <label htmlFor="subject-label-input" className="block text-sm font-bold text-slate-800">
            {copy.relationPrompt}
          </label>
          <input
            id="subject-label-input"
            type="text"
            value={subjectLabel}
            onChange={(e) => onChangeSubjectLabel(e.target.value)}
            placeholder={copy.relationPlaceholder}
            className="mt-2 min-h-[46px] w-full rounded-xl border border-slate-300 px-3.5 text-sm text-slate-900 focus:border-teal-700 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
          />
          <div className="mt-2.5 flex flex-wrap gap-2">
            {copy.relationSuggestions.map((chip) => (
              <button
                key={chip}
                type="button"
                onClick={() => onChangeSubjectLabel(chip)}
                className={`min-h-[36px] rounded-full border px-3 text-xs font-semibold transition ${
                  subjectLabel === chip
                    ? 'border-teal-700 bg-teal-700 text-white'
                    : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
                }`}
              >
                {chip}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="mt-6 flex flex-col gap-2.5 sm:flex-row">
        <button
          type="button"
          onClick={onContinue}
          className="inline-flex min-h-[52px] flex-1 items-center justify-center gap-2 rounded-2xl bg-teal-700 px-6 text-base font-bold text-white shadow-sm transition hover:bg-teal-800 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-600/30"
        >
          <span>{copy.continueBtn}</span>
          <ArrowRight className="h-5 w-5" aria-hidden="true" />
        </button>
        {showRelationInput && !subjectLabel.trim() && (
          <button
            type="button"
            onClick={onContinue}
            className="inline-flex min-h-[52px] items-center justify-center rounded-2xl border border-slate-300 bg-white px-5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            {copy.skipBtn}
          </button>
        )}
      </div>
    </section>
  );
};
