import React from 'react';
import { Copy, Trash2, Volume2, X } from 'lucide-react';
import { ResolvedLanguage, SavedSummaryRecord } from '../../types/awaaz';

interface SavedSummariesDrawerProps {
  isOpen: boolean;
  summaries: SavedSummaryRecord[];
  onClose: () => void;
  onDelete: (id: string) => void;
  onReplay: (text: string, lang: ResolvedLanguage) => void;
}

export const SavedSummariesDrawer: React.FC<SavedSummariesDrawerProps> = ({
  isOpen,
  summaries,
  onClose,
  onDelete,
  onReplay,
}) => {
  if (!isOpen) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="saved-drawer-title"
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-sm"
    >
      <div className="flex h-full w-full max-w-md flex-col border-l border-slate-200 bg-white p-5 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 pb-3">
          <div>
            <h2 id="saved-drawer-title" className="text-lg font-extrabold text-slate-900">
              Saved Summaries
            </h2>
            <p className="text-xs text-slate-600">Stored only with your explicit save consent.</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close saved summaries"
            className="rounded-xl p-2 text-slate-500 hover:bg-slate-100"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <div className="mt-4 flex-1 space-y-3 overflow-y-auto">
          {summaries.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">
              No summaries saved yet. After confirming a summary, you can choose to save it here.
            </div>
          ) : (
            summaries.map((item) => (
              <article
                key={item.id}
                className="rounded-2xl border border-slate-200 bg-slate-50 p-4"
              >
                <div className="flex items-center justify-between gap-2 text-[11px] font-bold uppercase text-slate-500">
                  <span>
                    {item.language.toUpperCase()} · {item.subject_label || item.speaker_context.replace('_', ' ')}
                  </span>
                  <span>{item.created_at ? new Date(item.created_at).toLocaleDateString() : ''}</span>
                </div>
                <p className="mt-2 text-sm leading-relaxed text-slate-900">
                  {item.confirmed_summary}
                </p>
                <div className="mt-3 flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => onReplay(item.confirmed_summary, item.language)}
                    className="inline-flex min-h-[36px] items-center gap-1 rounded-xl border border-slate-300 bg-white px-2.5 text-xs font-semibold text-slate-800 hover:bg-slate-100"
                  >
                    <Volume2 className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
                    <span>Replay</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => navigator.clipboard?.writeText(item.confirmed_summary)}
                    className="inline-flex min-h-[36px] items-center gap-1 rounded-xl border border-slate-300 bg-white px-2.5 text-xs font-semibold text-slate-800 hover:bg-slate-100"
                  >
                    <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Copy</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => onDelete(item.id)}
                    aria-label="Delete saved summary"
                    className="ml-auto inline-flex min-h-[36px] items-center gap-1 rounded-xl px-2.5 text-xs font-semibold text-red-700 hover:bg-red-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Delete</span>
                  </button>
                </div>
              </article>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
