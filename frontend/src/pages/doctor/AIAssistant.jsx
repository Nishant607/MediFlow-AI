import React from 'react';
import DoctorLayout from '../../components/doctor/DoctorLayout';
import ChatWindow from '../../components/ai/ChatWindow';

const DoctorAIAssistantPage = () => {
  return (
    <DoctorLayout>
      <div className="p-6 md:p-8 max-w-5xl mx-auto space-y-6">

        {/* ── Page Header ──────────────────────────────────── */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
                AI Assistant
              </h1>
            </div>
            <p className="text-sm text-slate-500 mt-0.5">
              Ask about your schedule, your patients' recorded history, your reviews and hospital information
            </p>
          </div>
        </div>

        {/* ── Chat Window Container ────────────────────────── */}
        <ChatWindow />

      </div>
    </DoctorLayout>
  );
};

export default DoctorAIAssistantPage;
