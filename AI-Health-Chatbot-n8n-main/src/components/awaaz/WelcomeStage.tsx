import React from 'react';
import { ArrowRight, CheckCircle2, Lock, Mic, ShieldCheck } from 'lucide-react';

interface WelcomeStageProps {
  onStartSpeaking: () => void;
  onStartBooking: () => void;
  onLearnHowItWorks: () => void;
}

export const WelcomeStage: React.FC<WelcomeStageProps> = ({
  onStartSpeaking,
  onStartBooking,
  onLearnHowItWorks,
}) => {
  return (
    <section
      aria-labelledby="welcome-heading"
      className="mx-auto flex w-full max-w-2xl flex-col items-center py-6 text-center sm:py-12"
    >
      <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-teal-200 bg-teal-50 px-4 py-1.5 text-xs font-semibold text-teal-800 sm:text-sm">
        <Mic className="h-4 w-4 text-teal-700" aria-hidden="true" />
        <span>मराठी · हिन्दी · Indian English</span>
      </div>

      <img
        src="/sevasetu-logo.png"
        alt="SevaSetu Awaaz"
        className="mb-5 h-20 w-20 rounded-3xl border border-slate-200 bg-white object-contain p-2 shadow-sm"
      />

      <h1
        id="welcome-heading"
        className="text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl sm:leading-tight"
      >
        Your voice. Your language. Your health story.
      </h1>

      <p className="mt-4 max-w-xl text-base leading-relaxed text-slate-600 sm:text-lg">
        Speak naturally about how you or a loved one are feeling. SevaSetu Awaaz listens, asks
        simple follow-up questions, and prepares a clear summary you control.
      </p>

      <div className="mt-8 grid w-full grid-cols-1 gap-3 text-left sm:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-teal-700 text-xs font-bold text-white">
            1
          </span>
          <h2 className="mt-2.5 text-sm font-bold text-slate-900">Speak naturally</h2>
          <p className="mt-1 text-xs leading-relaxed text-slate-600">
            No typing or medical terms needed. Speak in Marathi, Hindi, or English.
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-teal-700 text-xs font-bold text-white">
            2
          </span>
          <h2 className="mt-2.5 text-sm font-bold text-slate-900">Verify &amp; clarify</h2>
          <p className="mt-1 text-xs leading-relaxed text-slate-600">
            Check what was heard, fix any words, and answer gentle follow-ups.
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-teal-700 text-xs font-bold text-white">
            3
          </span>
          <h2 className="mt-2.5 text-sm font-bold text-slate-900">Confirm &amp; share</h2>
          <p className="mt-1 text-xs leading-relaxed text-slate-600">
            Replay, optionally save, or share your confirmed summary yourself.
          </p>
        </div>
      </div>

      <div className="mt-8 flex w-full flex-col gap-3 sm:w-auto sm:flex-row sm:items-center">
        <button
          type="button"
          onClick={onStartSpeaking}
          className="inline-flex min-h-[54px] items-center justify-center gap-2.5 rounded-2xl bg-teal-700 px-8 text-base font-bold text-white shadow-md transition hover:bg-teal-800 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-600/30"
        >
          <Mic className="h-5 w-5" aria-hidden="true" />
          <span>Start speaking</span>
          <ArrowRight className="h-5 w-5" aria-hidden="true" />
        </button>

        <button
          type="button"
          onClick={onStartBooking}
          className="inline-flex min-h-[54px] items-center justify-center gap-2 rounded-2xl border-2 border-teal-700 bg-teal-50/70 px-6 text-base font-bold text-teal-900 transition hover:bg-teal-100 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-600/20"
        >
          <span>Book hospital appointment</span>
        </button>

        <button
          type="button"
          onClick={onLearnHowItWorks}
          className="inline-flex min-h-[54px] items-center justify-center gap-2 rounded-2xl border border-slate-300 bg-white px-6 text-base font-semibold text-slate-800 transition hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-slate-300"
        >
          <span>Learn how it works</span>
        </button>
      </div>

      <div className="mt-6 flex flex-wrap items-center justify-center gap-4 text-xs text-slate-600">
        <span className="inline-flex items-center gap-1.5">
          <Lock className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
          Audio is not permanently saved by default
        </span>
        <span className="inline-flex items-center gap-1.5">
          <ShieldCheck className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
          No login or profile required
        </span>
        <span className="inline-flex items-center gap-1.5">
          <CheckCircle2 className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
          Communication aid — not medical diagnosis
        </span>
      </div>
    </section>
  );
};
