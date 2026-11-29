import React from 'react';
import { AlertCircle, Loader2, Mic, Pause, Volume2 } from 'lucide-react';
import { VoiceConversationState } from '../../types/awaaz';

interface VoiceOrbProps {
  state: VoiceConversationState;
  audioLevel: number;
  onPrimaryTap: () => void;
}

const STATE_LABELS: Record<VoiceConversationState, string> = {
  connecting: 'Connecting',
  greeting: 'Greeting',
  listening: 'Listening',
  processing: 'Processing',
  speaking: 'Speaking',
  paused: 'Paused',
  error: 'Error',
};

export const VoiceOrb: React.FC<VoiceOrbProps> = ({ state, audioLevel, onPrimaryTap }) => {
  const scaleFactor = state === 'listening' ? 1 + Math.min(0.16, (audioLevel / 100) * 0.16) : 1;

  const ringClass =
    state === 'listening'
      ? 'bg-teal-500/20 border-teal-500/40'
      : state === 'speaking' || state === 'greeting'
        ? 'bg-sky-500/20 border-sky-500/40 animate-awaaz-breathe'
        : state === 'processing'
          ? 'bg-amber-500/20 border-amber-500/40'
          : state === 'error'
            ? 'bg-red-500/20 border-red-500/40'
            : 'bg-slate-300/30 border-slate-300';

  const coreClass =
    state === 'listening'
      ? 'bg-teal-700 text-white shadow-lg shadow-teal-700/25'
      : state === 'speaking' || state === 'greeting'
        ? 'bg-sky-700 text-white shadow-lg shadow-sky-700/25'
        : state === 'processing'
          ? 'bg-amber-600 text-white shadow-lg shadow-amber-600/25'
          : state === 'error'
            ? 'bg-red-600 text-white shadow-lg shadow-red-600/25'
            : state === 'paused'
              ? 'bg-slate-600 text-white'
              : 'bg-slate-700 text-white';

  return (
    <div className="flex flex-col items-center">
      <div className="relative flex h-44 w-44 items-center justify-center sm:h-48 sm:w-48">
        <div
          className={`absolute inset-0 rounded-full border-2 transition-transform duration-150 ${ringClass}`}
          style={{ transform: `scale(${scaleFactor})` }}
          aria-hidden="true"
        />

        <button
          type="button"
          onClick={onPrimaryTap}
          aria-label={`Voice control: ${STATE_LABELS[state]}`}
          className={`relative z-10 flex h-32 w-32 flex-col items-center justify-center rounded-full transition-all focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-600/35 sm:h-36 sm:w-36 ${coreClass}`}
        >
          {state === 'connecting' || state === 'processing' ? (
            <Loader2 className="h-9 w-9 animate-spin" aria-hidden="true" />
          ) : state === 'speaking' || state === 'greeting' ? (
            <Volume2 className="h-9 w-9" aria-hidden="true" />
          ) : state === 'paused' ? (
            <Pause className="h-9 w-9" aria-hidden="true" />
          ) : state === 'error' ? (
            <AlertCircle className="h-9 w-9" aria-hidden="true" />
          ) : (
            <Mic className="h-9 w-9" aria-hidden="true" />
          )}
          <span className="mt-2 text-xs font-bold uppercase tracking-wider">
            {STATE_LABELS[state]}
          </span>
        </button>
      </div>

      {/* Tactile audio meter */}
      <div className="mt-2 flex h-5 items-center gap-1" aria-hidden="true">
        {[0.3, 0.6, 0.9, 1, 0.85, 0.55, 0.35].map((weight, idx) => {
          const activeHeight =
            state === 'listening'
              ? Math.max(4, Math.min(20, Math.round((audioLevel / 100) * 20 * weight + 4)))
              : state === 'speaking' || state === 'greeting'
                ? Math.round(12 * weight + 4)
                : 4;
          return (
            <span
              key={idx}
              className={`w-1.5 rounded-full transition-all duration-100 ${
                state === 'listening'
                  ? 'bg-teal-700'
                  : state === 'speaking' || state === 'greeting'
                    ? 'bg-sky-600 animate-awaaz-wave'
                    : 'bg-slate-300'
              }`}
              style={{ height: `${activeHeight}px`, animationDelay: `${idx * 90}ms` }}
            />
          );
        })}
      </div>
    </div>
  );
};
