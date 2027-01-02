import React from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, CheckCircle2, ClipboardCheck } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

const RESULT_LINKS = {
  patient: { to: '/patient/appointments', label: 'View my appointments' },
  doctor: { to: '/doctor/schedule', label: 'View my schedule' },
  admin: { to: '/admin/appointments', label: 'View appointments' },
};

const resultLink = (type, role) => {
  if (type === 'send_reminders') return null;
  if (type === 'approve_doctor') return { to: '/admin/staff', label: 'View staff' };
  return RESULT_LINKS[role];
};

/** Something the assistant prepared. Nothing happens until the user presses Confirm. */
const ActionCard = ({ action, onConfirm, onDismiss }) => {
  const { role } = useAuth();
  const { status = 'waiting', result, error } = action;
  const link = resultLink(action.type, role);

  return (
    <div
      data-testid="assistant-action"
      className="w-[88%] max-w-sm mt-2 bg-white border border-[#005A9C]/30 rounded-2xl shadow-sm overflow-hidden"
    >
      <div className="px-4 py-2.5 bg-[#005A9C]/5 border-b border-[#005A9C]/15 flex items-center gap-2 text-sm font-bold text-[#005A9C]">
        <ClipboardCheck className="w-4 h-4 shrink-0" />
        {action.title}
      </div>
      <dl className="px-4 py-3 space-y-1.5 text-xs">
        {action.details.map(([label, value]) => (
          <div key={label} className="flex gap-3">
            <dt className="w-24 shrink-0 text-slate-500">{label}</dt>
            <dd className="font-semibold text-slate-800 break-words min-w-0">{value}</dd>
          </div>
        ))}
      </dl>

      <div className="px-4 pb-3.5">
        {error && (
          <p role="alert" className="mb-2.5 flex items-start gap-1.5 text-xs text-rose-700">
            <AlertCircle className="w-4 h-4 shrink-0" />
            {error}
          </p>
        )}
        {status === 'done' && (
          <div className="text-xs font-semibold text-emerald-700 space-y-2">
            <p role="status" className="flex items-start gap-1.5">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              {result}
            </p>
            {/* A full page load, so a page that is already open shows the change. */}
            {link && (
              <Link to={link.to} reloadDocument className="inline-block text-[#005A9C] underline">
                {link.label}
              </Link>
            )}
          </div>
        )}
        {status === 'dismissed' && <p className="text-xs text-slate-500">Not done. Nothing was changed.</p>}
        {(status === 'waiting' || status === 'working') && (
          <div className="flex gap-2">
            <button
              type="button"
              onClick={onConfirm}
              disabled={status === 'working'}
              className="flex-1 bg-[#005A9C] hover:bg-[#00477D] disabled:opacity-60 text-white text-xs font-bold py-2.5 rounded-xl"
            >
              {status === 'working' ? 'Please wait...' : 'Confirm'}
            </button>
            <button
              type="button"
              onClick={onDismiss}
              disabled={status === 'working'}
              className="flex-1 bg-white hover:bg-slate-50 disabled:opacity-60 text-slate-700 border border-slate-300 text-xs font-bold py-2.5 rounded-xl"
            >
              No, leave it
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

export default ActionCard;
