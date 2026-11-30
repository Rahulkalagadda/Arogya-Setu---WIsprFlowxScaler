import React from 'react';
import { CheckCircle2, Cpu, ShieldAlert, ShieldCheck, X } from 'lucide-react';
import { ProviderStatus } from '../../types/awaaz';

interface HowItWorksDialogProps {
  isOpen: boolean;
  providers: ProviderStatus | null;
  onClose: () => void;
}

export const HowItWorksDialog: React.FC<HowItWorksDialogProps> = ({
  isOpen,
  providers,
  onClose,
}) => {
  if (!isOpen) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="how-it-works-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm"
    >
      <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-3xl border border-slate-200 bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 id="how-it-works-title" className="text-xl font-extrabold text-slate-900">
              How SevaSetu Awaaz works
            </h2>
            <p className="mt-1 text-xs text-slate-600">
              Built for clear communication—not medical diagnosis.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded-xl p-2 text-slate-500 hover:bg-slate-100"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <div className="mt-5 space-y-3 text-sm text-slate-700">
          <div className="flex items-start gap-2.5">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
            <p>
              <strong>1. Speak or record in your language:</strong> Supports Marathi, Hindi, Indian
              English, and natural code-switching.
            </p>
          </div>
          <div className="flex items-start gap-2.5">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
            <p>
              <strong>2. Verify &amp; clarify:</strong> Check your transcript, fix any words, and
              answer gentle follow-ups when details are missing.
            </p>
          </div>
          <div className="flex items-start gap-2.5">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-red-600" aria-hidden="true" />
            <p>
              <strong>3. Emergency screening:</strong> If danger signs (like chest pain or
              difficulty breathing) appear, normal questions stop immediately and 112 / 108 guidance
              is shown.
            </p>
          </div>
          <div className="flex items-start gap-2.5">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
            <p>
              <strong>4. You own your summary:</strong> Confirm your summary, replay it aloud,
              optionally save with separate consent, or share it yourself.
            </p>
          </div>
        </div>

        {/* Speech Providers & Wispr Flow Honest Status */}
        <div className="mt-5 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-700">
          <div className="flex items-center gap-1.5 font-bold text-slate-900">
            <Cpu className="h-4 w-4 text-teal-700" aria-hidden="true" />
            <span>Speech, Browser Fallback &amp; Wispr Flow Status</span>
          </div>
          <p className="mt-1.5 leading-relaxed">
            <strong>Primary Speech Pipeline:</strong> Real-time audio is sent to our backend STT
            provider (VEXYL IndicConformer or Groq Whisper `whisper-large-v3`), normalized with
            confidence-gating, and spoken back via Neural Indic TTS.
          </p>
          <p className="mt-1.5 leading-relaxed">
            <strong>Browser Fallback:</strong> When backend streaming is unavailable, your browser&apos;s
            built-in Web Speech API can act as a local fallback (labeled clearly on screen).
          </p>
          <p className="mt-1.5 leading-relaxed text-slate-600">
            {providers?.wispr_flow?.note ||
              'Wispr Flow does not expose an unauthenticated browser SDK; SevaSetu Awaaz shows a separate Wispr-style clean transcript demo toggle alongside honest provider indicators.'}
          </p>
          {providers?.stt?.providers && (
            <ul className="mt-2 space-y-1">
              {providers.stt.providers.map((p) => (
                <li key={p.id} className="flex items-center justify-between">
                  <span>{p.label}</span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                      p.available ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-200 text-slate-600'
                    }`}
                  >
                    {p.available ? 'Ready' : 'Offline'}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <button
          type="button"
          onClick={onClose}
          className="mt-5 min-h-[46px] w-full rounded-2xl bg-teal-700 text-sm font-bold text-white hover:bg-teal-800"
        >
          Got it
        </button>
      </div>
    </div>
  );
};
