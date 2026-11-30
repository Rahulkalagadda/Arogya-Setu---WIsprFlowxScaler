import React from 'react';
import {
  AlertTriangle,
  Building2,
  Calendar,
  CheckCircle2,
  Clock,
  RefreshCw,
  Stethoscope,
  UserCheck,
  XCircle,
} from 'lucide-react';
import { BookingStep, MedoraBookingState, ResolvedLanguage } from '../../types/awaaz';

interface MedoraBookingPanelProps {
  language: ResolvedLanguage;
  booking: MedoraBookingState;
  medoraError?: string | null;
  onAction: (action: string, value?: unknown) => void;
  onReviewSummary?: () => void;
}

const STEP_LABELS: Record<ResolvedLanguage, Record<BookingStep, string>> = {
  en: {
    state_location: 'State / City',
    hospital: 'Hospital',
    department: 'Department',
    doctor: 'Doctor',
    date_slot: 'Date & Time',
    patient_phone: 'Mobile Number',
    patient_name: 'Patient Name',
    final_confirm: 'Confirm Details',
    booked: 'Confirmed',
    cancelled: 'Cancelled',
  },
  hi: {
    state_location: 'राज्य / शहर',
    hospital: 'अस्पताल',
    department: 'विभाग',
    doctor: 'डॉक्टर',
    date_slot: 'तारीख व समय',
    patient_phone: 'मोबाइल नंबर',
    patient_name: 'मरीज का नाम',
    final_confirm: 'पुष्टि करें',
    booked: 'बुक हो गया',
    cancelled: 'रद्द',
  },
  mr: {
    state_location: 'राज्य / शहर',
    hospital: 'रुग्णालय',
    department: 'विभाग',
    doctor: 'डॉक्टर',
    date_slot: 'तारीख व वेळ',
    patient_phone: 'मोबाईल क्रमांक',
    patient_name: 'रुग्णाचे नाव',
    final_confirm: 'खात्री करा',
    booked: 'बुक झाले',
    cancelled: 'रद्द',
  },
};

const PANEL_TITLE: Record<ResolvedLanguage, string> = {
  en: 'Medora Hospital Appointment',
  hi: 'Medora अस्पताल अपॉइंटमेंट',
  mr: 'Medora रुग्णालय अपॉइंटमेंट',
};

export const MedoraBookingPanel: React.FC<MedoraBookingPanelProps> = ({
  language,
  booking,
  medoraError,
  onAction,
  onReviewSummary,
}) => {
  const labels = STEP_LABELS[language] || STEP_LABELS.en;
  const stepLabel = labels[booking.step] || booking.step;

  return (
    <div className="mb-4 rounded-3xl border border-teal-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Building2 className="h-4 w-4 text-teal-700" aria-hidden="true" />
          <h2 className="text-sm font-extrabold text-slate-900">
            {PANEL_TITLE[language] || PANEL_TITLE.en}
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {booking.is_demo_simulated && (
            <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-bold text-amber-900">
              DEMO ONLY — NOT REAL MEDORA BOOKING
            </span>
          )}
          <span className="rounded-full bg-teal-50 px-2.5 py-0.5 text-xs font-bold text-teal-800">
            {stepLabel}
          </span>
        </div>
      </div>

      {medoraError && (
        <div
          role="alert"
          className="mt-3 flex items-start gap-2 rounded-2xl border border-amber-300 bg-amber-50 p-3 text-xs font-medium text-amber-950"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
          <span>Medora status: {medoraError}</span>
        </div>
      )}

      {/* Selected Summary Strip */}
      <div className="mt-3 grid grid-cols-1 gap-2 text-xs text-slate-700 sm:grid-cols-2">
        {booking.selected_hospital && (
          <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2">
            <Building2 className="h-3.5 w-3.5 shrink-0 text-teal-700" aria-hidden="true" />
            <span className="truncate font-semibold">{booking.selected_hospital.name}</span>
          </div>
        )}
        {booking.selected_doctor && (
          <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2">
            <Stethoscope className="h-3.5 w-3.5 shrink-0 text-teal-700" aria-hidden="true" />
            <span className="truncate font-semibold">
              {booking.selected_doctor.name} ({booking.selected_department || booking.selected_doctor.department})
            </span>
          </div>
        )}
        {booking.selected_date && (
          <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2">
            <Calendar className="h-3.5 w-3.5 shrink-0 text-teal-700" aria-hidden="true" />
            <span className="font-semibold">
              {booking.selected_date}
              {booking.selected_slot ? ` · ${booking.selected_slot.start}` : ''}
            </span>
          </div>
        )}
        {booking.patient_name && (
          <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2">
            <UserCheck className="h-3.5 w-3.5 shrink-0 text-teal-700" aria-hidden="true" />
            <span className="truncate font-semibold">
              {booking.patient_name}
              {booking.patient_masked_phone ? ` (${booking.patient_masked_phone})` : ''}
            </span>
          </div>
        )}
      </div>

      {/* Accessible tap-to-select alternatives */}
      {booking.step === 'hospital' && booking.visible_hospitals.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-2">
          {booking.visible_hospitals.map((h) => (
            <button
              key={h.branch_id}
              type="button"
              onClick={() => onAction('select_hospital', h.branch_id)}
              className="rounded-xl border border-teal-300 bg-teal-50/70 px-3 py-1.5 text-xs font-bold text-teal-900 hover:bg-teal-100"
            >
              {h.name}
              {h.city ? ` · ${h.city}` : ''}
            </button>
          ))}
        </div>
      )}

      {booking.step === 'department' && booking.visible_departments.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-2">
          {booking.visible_departments.map((d) => (
            <button
              key={d.name}
              type="button"
              onClick={() => onAction('select_department', d.name)}
              className="rounded-xl border border-teal-300 bg-teal-50/70 px-3 py-1.5 text-xs font-bold text-teal-900 hover:bg-teal-100"
            >
              {d.name}
            </button>
          ))}
        </div>
      )}

      {booking.step === 'doctor' && booking.visible_doctors.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-2">
          {booking.visible_doctors.map((doc) => (
            <button
              key={doc.id}
              type="button"
              onClick={() => onAction('select_doctor', doc.id)}
              className="rounded-xl border border-teal-300 bg-teal-50/70 px-3 py-1.5 text-xs font-bold text-teal-900 hover:bg-teal-100"
            >
              {doc.name}
            </button>
          ))}
        </div>
      )}

      {booking.step === 'date_slot' && booking.visible_slots.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-2">
          {booking.visible_slots.map((s) => (
            <button
              key={s.start}
              type="button"
              onClick={() => onAction('select_slot', s.start)}
              className="inline-flex items-center gap-1 rounded-xl border border-teal-300 bg-teal-50/70 px-3 py-1.5 text-xs font-bold text-teal-900 hover:bg-teal-100"
            >
              <Clock className="h-3 w-3" aria-hidden="true" />
              <span>{s.start}</span>
            </button>
          ))}
        </div>
      )}

      {booking.step === 'final_confirm' && (
        <div className="mt-3 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => onAction('confirm_booking')}
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl bg-teal-700 px-4 text-xs font-bold text-white hover:bg-teal-800"
          >
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            <span>Confirm Appointment</span>
          </button>
          <button
            type="button"
            onClick={() => onAction('reject_confirmation')}
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Change Details</span>
          </button>
          <button
            type="button"
            onClick={() => onAction('cancel')}
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl border border-red-200 bg-red-50 px-3 text-xs font-semibold text-red-800 hover:bg-red-100"
          >
            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Cancel</span>
          </button>
        </div>
      )}

      {booking.step === 'booked' && booking.booking_result && (
        <div className="mt-3 rounded-2xl border border-emerald-300 bg-emerald-50 p-3.5 text-xs text-emerald-950">
          <div className="flex items-center gap-2 font-extrabold">
            <CheckCircle2 className="h-4 w-4 text-emerald-700" aria-hidden="true" />
            <span>
              Appointment Confirmed
              {booking.booking_result.is_demo_simulated ? ' (DEMO ONLY)' : ' (Medora 2.0)'}
            </span>
          </div>
          <p className="mt-1">
            <strong>Reference:</strong> {booking.booking_result.reference} ·{' '}
            <strong>Status:</strong> {booking.booking_result.status}
          </p>
          {onReviewSummary && (
            <button
              type="button"
              onClick={onReviewSummary}
              className="mt-2.5 inline-flex min-h-[38px] items-center gap-1.5 rounded-xl bg-emerald-700 px-3.5 text-xs font-bold text-white hover:bg-emerald-800"
            >
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>View in Review Summary</span>
            </button>
          )}
        </div>
      )}
    </div>
  );
};
