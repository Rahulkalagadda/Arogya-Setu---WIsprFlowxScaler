import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Building2,
  ClipboardCheck,
  Clock,
  Volume2,
  CheckCircle2,
  RefreshCw,
  ArrowLeft,
  BellRing,
  Mic
} from 'lucide-react';
import { voiceService } from '../services/api';
import { ClinicHandoffRecord } from '../hooks/useConversationalVoice';
import { toast } from 'sonner';

const ReceptionistDesk: React.FC = () => {
  const [queue, setQueue] = useState<ClinicHandoffRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [slotInputs, setSlotInputs] = useState<Record<string, string>>({});
  const [clinicInputs, setClinicInputs] = useState<Record<string, string>>({});
  const [assigningId, setAssigningId] = useState<string | null>(null);

  const loadQueue = async () => {
    setLoading(true);
    try {
      const res = await voiceService.getClinicQueue();
      setQueue(res?.queue || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    document.title = 'Clinic Receptionist Desk | SevaSetu Awaaz';
    void loadQueue();
  }, []);

  const handleAssignSlot = async (item: ClinicHandoffRecord) => {
    setAssigningId(item.id);
    try {
      const slot = slotInputs[item.id] || '11:15 AM Today';
      const clinic = clinicInputs[item.id] || item.clinic_name || 'Primary Health Centre (PHC)';
      const res = await voiceService.assignClinicSlot(item.id, {
        assigned_slot: slot,
        clinic_name: clinic,
        reminder_label: '30 minutes before visit'
      });
      if (res?.handoff) {
        setQueue((prev) => prev.map((q) => (q.id === item.id ? res.handoff : q)));
        toast.success(`Assigned Token ${res.handoff.queue_token} (${slot}) & dispatched spoken confirmation!`);
        if (res.spoken_confirmation) {
          const audio = new Audio(voiceService.getStreamTtsUrl(res.spoken_confirmation, item.language, 'auto'));
          audio.play().catch(() => {});
        }
      }
    } catch {
      toast.error('Failed to assign slot.');
    } finally {
      setAssigningId(null);
    }
  };

  const playSpokenSummary = (text: string, lang: string) => {
    const audio = new Audio(voiceService.getStreamTtsUrl(text, lang, 'auto'));
    audio.play().catch(() => toast.error('Audio playback blocked by browser.'));
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 p-4 sm:p-8">
      <div className="max-w-5xl mx-auto space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-5">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-teal-500 to-emerald-600 flex items-center justify-center text-slate-950 shadow-lg">
              <Building2 className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl sm:text-2xl font-black tracking-tight text-white">
                SevaSetu Awaaz — Clinic Receptionist Desk
              </h1>
              <p className="text-xs text-slate-400">
                Clear pre-visit patient symptom summaries (no diagnosis / no prescription) for fast queue slots &amp; reminders.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={loadQueue}
              className="px-3.5 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-semibold flex items-center gap-1.5"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh Queue
            </button>
            <Link
              to="/voice"
              className="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1.5"
            >
              <Mic className="w-3.5 h-3.5" />
              Open Voice AI
            </Link>
            <Link
              to="/"
              className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold flex items-center gap-1.5"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Home
            </Link>
          </div>
        </div>

        {queue.length === 0 ? (
          <div className="p-10 rounded-3xl bg-slate-900/70 border border-slate-800 text-center space-y-3">
            <ClipboardCheck className="w-10 h-10 text-teal-400 mx-auto" />
            <h2 className="text-base font-bold text-white">No Patient Voice Summaries Queued Yet</h2>
            <p className="text-xs text-slate-400 max-w-md mx-auto">
              Start a SevaSetu Awaaz Voice consultation, speak symptoms, and confirm the summary to send it straight to this clinic counter.
            </p>
            <Link
              to="/voice"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold"
            >
              <Mic className="w-4 h-4" />
              Start Voice AI Demo
            </Link>
          </div>
        ) : (
          <div className="space-y-4">
            {queue.map((item) => (
              <div
                key={item.id}
                className="p-5 rounded-3xl bg-slate-900/80 border border-slate-800 space-y-3.5 shadow-xl"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                      {item.patient_label} {item.patient_age ? `(${item.patient_age})` : ''}
                    </span>
                    <span className="px-2 py-0.5 rounded-md text-[10px] font-mono bg-slate-800 text-slate-300 border border-slate-700 uppercase">
                      Lang: {item.language}
                    </span>
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                        item.status === 'Slot Assigned'
                          ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
                          : 'bg-amber-500/20 text-amber-300 border border-amber-500/40'
                      }`}
                    >
                      {item.status}
                    </span>
                  </div>

                  {item.queue_token && (
                    <span className="text-sm font-mono font-black text-emerald-400">
                      Token: {item.queue_token}
                    </span>
                  )}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  <div className="p-3 rounded-2xl bg-slate-950/70 border border-slate-800 space-y-1">
                    <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                      Patient Own-Words Summary ({item.language})
                    </p>
                    <p className="text-slate-100 leading-relaxed">{item.patient_summary}</p>
                    <button
                      type="button"
                      onClick={() => playSpokenSummary(item.patient_summary, item.language)}
                      className="mt-1 inline-flex items-center gap-1 text-[11px] text-cyan-300 hover:text-cyan-200 font-semibold"
                    >
                      <Volume2 className="w-3.5 h-3.5" />
                      Hear Patient Summary
                    </button>
                  </div>

                  <div className="p-3 rounded-2xl bg-slate-950/70 border border-slate-800 space-y-1">
                    <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                      Structured Receptionist Intake Note
                    </p>
                    <p className="text-slate-200 font-mono text-[11px] leading-relaxed">
                      {item.receptionist_summary}
                    </p>
                    {item.duration && (
                      <p className="text-[11px] text-slate-400">Duration: {item.duration}</p>
                    )}
                  </div>
                </div>

                {item.assigned_slot ? (
                  <div className="p-3 rounded-2xl bg-emerald-500/10 border border-emerald-500/30 flex flex-wrap items-center justify-between gap-2 text-xs text-emerald-200">
                    <div className="flex items-center gap-2">
                      <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                      <span>
                        Slot Arranged: <strong>{item.assigned_slot}</strong> at{' '}
                        <strong>{item.clinic_name}</strong>
                      </span>
                      <span className="inline-flex items-center gap-1 text-emerald-300/80">
                        <BellRing className="w-3 h-3" /> {item.reminder_label || 'Reminder active'}
                      </span>
                    </div>
                    {item.spoken_confirmation && (
                      <button
                        type="button"
                        onClick={() => playSpokenSummary(item.spoken_confirmation!, item.language)}
                        className="px-3 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center gap-1.5"
                      >
                        <Volume2 className="w-3.5 h-3.5" />
                        Replay Spoken Confirmation
                      </button>
                    )}
                  </div>
                ) : (
                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <input
                      type="text"
                      value={clinicInputs[item.id] ?? item.clinic_name ?? 'Primary Health Centre (PHC)'}
                      onChange={(e) => setClinicInputs((p) => ({ ...p, [item.id]: e.target.value }))}
                      placeholder="Clinic Name"
                      className="px-3 py-1.5 rounded-xl bg-slate-950 border border-slate-700 text-xs text-slate-200"
                    />
                    <input
                      type="text"
                      value={slotInputs[item.id] ?? '11:15 AM Today'}
                      onChange={(e) => setSlotInputs((p) => ({ ...p, [item.id]: e.target.value }))}
                      placeholder="Queue Slot Time"
                      className="px-3 py-1.5 rounded-xl bg-slate-950 border border-slate-700 text-xs text-slate-200"
                    />
                    <button
                      type="button"
                      disabled={assigningId === item.id}
                      onClick={() => handleAssignSlot(item)}
                      className="px-4 py-1.5 rounded-xl bg-teal-500 hover:bg-teal-400 text-slate-950 text-xs font-bold flex items-center gap-1.5"
                    >
                      <Clock className="w-3.5 h-3.5" />
                      {assigningId === item.id ? 'Assigning…' : 'Arrange Queue Slot & Send Confirmation'}
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default ReceptionistDesk;
