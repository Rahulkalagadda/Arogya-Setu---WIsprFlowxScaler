import React from 'react';
import { AlertOctagon, PhoneCall, RotateCcw, Volume2 } from 'lucide-react';
import { EmergencyInfo, ResolvedLanguage } from '../../types/awaaz';

interface EmergencyScreenProps {
  emergency: EmergencyInfo;
  language: ResolvedLanguage;
  onReplayGuidance: () => void;
  onReturnSafely: () => void;
}

const HEADLINES: Record<
  ResolvedLanguage,
  { title: string; subtitle: string; stepsTitle: string; steps: string[]; safetyNote: string }
> = {
  mr: {
    title: 'तातडीची वैद्यकीय मदत घ्या',
    subtitle: 'तुम्ही सांगितलेली लक्षणे गंभीर असू शकतात. कृपया आत्ताच संभाषण थांबवा आणि तात्काळ मदत घ्या.',
    stepsTitle: 'आत्ताच काय करावे:',
    steps: [
      'तातडीच्या मदतीसाठी 112 किंवा रुग्णवाहिकेसाठी 108 वर त्वरित कॉल करा.',
      'जवळच्या कुटुंबीयाला किंवा शेजाऱ्याला लगेच मदतीसाठी बोलवा.',
      'मदत येईपर्यंत व्यक्तीला एकटे सोडू नका आणि शांत बसवून ठेवा.',
    ],
    safetyNote:
      'महत्त्वाची सूचना: SevaSetu Awaaz सर्व आपत्कालीन लक्षणे ओळखू शकत नाही. कोणतीही चेतावणी न दिसली तरीही व्यक्तीची प्रकृती गंभीर वाटल्यास लगेच 112 किंवा 108 वर कॉल करा.',
  },
  hi: {
    title: 'तुरंत आपातकालीन मदद लें',
    subtitle: 'आपने जो लक्षण बताए हैं वे गंभीर हो सकते हैं। कृपया बातचीत रोकें और अभी मदद लें।',
    stepsTitle: 'अभी तुरंत करें:',
    steps: [
      'आपातकालीन मदद के लिए 112 या एम्बुलेंस के लिए 108 पर तुरंत कॉल करें।',
      'पास मौजूद किसी व्यक्ति या परिवार के सदस्य को तुरंत सूचित करें।',
      'मदद आने तक व्यक्ति को अकेला न छोड़ें और आराम से बैठाएं/लिटाएं।',
    ],
    safetyNote:
      'महत्वपूर्ण सूचना: SevaSetu Awaaz हर आपातकालीन स्थिति को पहचान नहीं सकता। चेतावनी न दिखने का मतलब यह नहीं है कि स्थिति सुरक्षित है—शक होने पर तुरंत 112 या 108 पर कॉल करें।',
  },
  en: {
    title: 'Get Urgent Emergency Help Now',
    subtitle: 'What you described may be a life-threatening warning sign. Normal questions have stopped so you can act immediately.',
    stepsTitle: 'Immediate steps:',
    steps: [
      'Call 112 (National Emergency) or 108 (Ambulance) right away.',
      'Alert someone nearby or a family member immediately.',
      'Stay with the person and keep them as calm and comfortable as possible.',
    ],
    safetyNote:
      'Important: Automated screening cannot detect every emergency, and the absence of an alert does not guarantee safety. If symptoms feel serious, call 112 or 108 or visit a hospital immediately.',
  },
};

export const EmergencyScreen: React.FC<EmergencyScreenProps> = ({
  emergency,
  language,
  onReplayGuidance,
  onReturnSafely,
}) => {
  const copy = HEADLINES[language] || HEADLINES.en;

  return (
    <section
      role="alertdialog"
      aria-modal="true"
      aria-labelledby="emergency-title"
      aria-live="assertive"
      className="mx-auto w-full max-w-2xl py-4 sm:py-8"
    >
      <div className="rounded-3xl border-4 border-red-600 bg-red-50 p-6 shadow-lg sm:p-8">
        <div className="flex items-center gap-3">
          <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-red-600 text-white">
            <AlertOctagon className="h-8 w-8" aria-hidden="true" />
          </div>
          <div>
            <span className="inline-block rounded-full bg-red-600 px-3 py-0.5 text-xs font-extrabold uppercase tracking-wider text-white">
              Emergency Warning Sign Detected
            </span>
            <h1 id="emergency-title" className="mt-1 text-2xl font-extrabold text-red-950 sm:text-3xl">
              {copy.title}
            </h1>
          </div>
        </div>

        <p className="mt-4 text-base font-medium leading-relaxed text-red-900">
          {copy.subtitle}
        </p>

        {emergency.matched_labels && emergency.matched_labels.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2">
            {emergency.matched_labels.map((label) => (
              <span
                key={label}
                className="rounded-full border border-red-300 bg-white px-3 py-1 text-xs font-bold text-red-800"
              >
                {label}
              </span>
            ))}
          </div>
        )}

        {/* Prominent 112 and 108 Emergency Dialers */}
        <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2">
          <a
            href="tel:112"
            className="flex min-h-[64px] items-center justify-center gap-3 rounded-2xl bg-red-700 px-6 text-lg font-extrabold text-white shadow-md transition hover:bg-red-800 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-red-400"
          >
            <PhoneCall className="h-6 w-6" aria-hidden="true" />
            <span>Call 112 — Emergency</span>
          </a>

          <a
            href="tel:108"
            className="flex min-h-[64px] items-center justify-center gap-3 rounded-2xl border-2 border-red-700 bg-white px-6 text-lg font-extrabold text-red-800 shadow-sm transition hover:bg-red-100 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-red-300"
          >
            <PhoneCall className="h-6 w-6" aria-hidden="true" />
            <span>Call 108 — Ambulance</span>
          </a>
        </div>

        <div className="mt-6 rounded-2xl border border-red-200 bg-white p-4">
          <h2 className="text-sm font-extrabold text-red-950">{copy.stepsTitle}</h2>
          <ul className="mt-2.5 list-disc space-y-2 pl-5 text-sm text-red-900">
            {copy.steps.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ul>
          <p className="mt-3 border-t border-red-100 pt-2.5 text-xs font-medium text-red-800">
            {copy.safetyNote}
          </p>
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={onReplayGuidance}
            className="inline-flex min-h-[46px] items-center gap-2 rounded-xl border border-red-300 bg-white px-4 text-sm font-bold text-red-900 hover:bg-red-100"
          >
            <Volume2 className="h-4 w-4" aria-hidden="true" />
            <span>Replay Voice Guidance</span>
          </button>

          <button
            type="button"
            onClick={onReturnSafely}
            className="inline-flex min-h-[46px] items-center gap-2 rounded-xl px-4 text-xs font-semibold text-red-800 underline hover:bg-red-100"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>It was not an emergency / Start over</span>
          </button>
        </div>
      </div>
    </section>
  );
};
