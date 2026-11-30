import React from 'react';
import { BookOpen, BookmarkCheck, Globe, RotateCcw } from 'lucide-react';
import { AwaazLanguage, JourneyStage } from '../../types/awaaz';
import { AWAAZ_LANGUAGES } from '../../data/awaazCopy';

interface AwaazHeaderProps {
  stage: JourneyStage;
  language: AwaazLanguage;
  savedCount: number;
  onLanguageChange: (lang: AwaazLanguage) => void;
  onOpenHowItWorks: () => void;
  onOpenSaved: () => void;
  onResetJourney: () => void;
}

const STEP_LABELS: Partial<Record<JourneyStage, number>> = {
  welcome: 0,
  language: 1,
  context: 2,
  method: 3,
  consent: 4,
  conversation: 5,
  record: 5,
  summary: 6,
  confirmed: 7,
};

export const AwaazHeader: React.FC<AwaazHeaderProps> = ({
  stage,
  language,
  savedCount,
  onLanguageChange,
  onOpenHowItWorks,
  onOpenSaved,
  onResetJourney,
}) => {
  const stepNum = STEP_LABELS[stage] ?? 0;

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white/90 backdrop-blur-md">
      <div className="mx-auto flex max-w-4xl items-center justify-between gap-2 px-4 py-3 sm:px-6">
        <button
          type="button"
          onClick={onResetJourney}
          className="flex items-center gap-2.5 rounded-xl px-1.5 py-1 text-left transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
          aria-label="SevaSetu Awaaz Home"
        >
          <img
            src="/sevasetu-logo.png"
            alt="SevaSetu Awaaz"
            className="h-9 w-9 rounded-xl border border-teal-100 bg-teal-50 object-contain p-1"
          />
          <div>
            <span className="block text-sm font-bold tracking-tight text-slate-900 sm:text-base">
              SevaSetu Awaaz
            </span>
            <span className="block text-[11px] font-medium text-teal-700">
              Voice Health Companion
            </span>
          </div>
        </button>

        <div className="flex items-center gap-1.5 sm:gap-2">
          {/* Quick Language Switcher available throughout the experience */}
          <label className="sr-only" htmlFor="awaaz-header-lang">
            Select language
          </label>
          <div className="relative flex items-center">
            <Globe className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
            <select
              id="awaaz-header-lang"
              value={language}
              onChange={(e) => onLanguageChange(e.target.value as AwaazLanguage)}
              className="min-h-[40px] cursor-pointer rounded-xl border border-slate-200 bg-slate-50 pl-8 pr-3 text-xs font-semibold text-slate-800 transition hover:border-teal-400 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20 sm:text-sm"
            >
              {AWAAZ_LANGUAGES.map((opt) => (
                <option key={opt.code} value={opt.code}>
                  {opt.nativeLabel}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            onClick={onOpenHowItWorks}
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 sm:px-3 sm:text-sm"
          >
            <BookOpen className="h-4 w-4 text-teal-700" aria-hidden="true" />
            <span className="hidden sm:inline">How it works</span>
          </button>

          <button
            type="button"
            onClick={onOpenSaved}
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600 sm:px-3 sm:text-sm"
            aria-label={`Saved summaries (${savedCount})`}
          >
            <BookmarkCheck className="h-4 w-4 text-teal-700" aria-hidden="true" />
            <span className="hidden sm:inline">Saved</span>
            {savedCount > 0 && (
              <span className="rounded-full bg-teal-700 px-1.5 py-0.5 text-[10px] font-bold text-white">
                {savedCount}
              </span>
            )}
          </button>

          {stage !== 'welcome' && (
            <button
              type="button"
              onClick={onResetJourney}
              className="inline-flex min-h-[40px] items-center justify-center rounded-xl border border-slate-200 bg-white p-2 text-slate-600 transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
              title="Start over"
              aria-label="Start over"
            >
              <RotateCcw className="h-4 w-4" aria-hidden="true" />
            </button>
          )}
        </div>
      </div>

      {stepNum > 0 && stage !== 'emergency' && (
        <div className="h-1 w-full bg-slate-100" aria-hidden="true">
          <div
            className="h-full bg-teal-700 transition-all duration-300"
            style={{ width: `${Math.min(100, Math.round((stepNum / 7) * 100))}%` }}
          />
        </div>
      )}
    </header>
  );
};
