import axiosClient from './axiosClient';

export const askAssistant = async (message) => {
  const response = await axiosClient.post('/ai-assistant/assistant/', { message });
  return response.data;
};

export const clearMessages = () => axiosClient.delete('/ai-assistant/messages/');

/** Carries out a card the user confirmed, through the same endpoints the pages use. Returns a short result. */
export const confirmAction = async ({ type, params }) => {
  switch (type) {
    case 'book_appointment':
      await axiosClient.post('/appointments/', params);
      return 'Appointment booked.';
    case 'cancel_appointment':
      await axiosClient.patch(`/appointments/${params.appointment_id}/cancel/`);
      return 'Appointment cancelled.';
    case 'approve_doctor':
      await axiosClient.patch(`/doctors/${params.doctor_id}/approve/`);
      return 'Doctor approved.';
    case 'send_reminders': {
      const response = await axiosClient.post('/notifications/trigger-reminders/');
      return response.data?.message || 'Reminders sent.';
    }
    default:
      throw new Error(`Unknown action: ${type}`);
  }
};

export const getMessageHistory = async () => {
  const response = await axiosClient.get('/ai-assistant/messages/');
  return response.data;
};

export const uploadDocument = async (formData) => {
  const response = await axiosClient.post('/ai-assistant/documents/', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

export const listDocuments = async () => {
  const response = await axiosClient.get('/ai-assistant/documents/');
  return response.data;
};

export const toggleDocumentActive = async (id) => {
  const response = await axiosClient.patch(`/ai-assistant/documents/${id}/toggle-active/`);
  return response.data;
};

export const deleteDocument = async (id) => {
  const response = await axiosClient.delete(`/ai-assistant/documents/${id}/`);
  return response.data;
};

export const summarizeReport = async (reportId) => {
  const response = await axiosClient.post(`/ai-assistant/reports/${reportId}/summarize/`);
  return response.data;
};

export const getPatientAISummary = async (patientId) => {
  const response = await axiosClient.post(`/ai-assistant/patients/${patientId}/summary/`);
  return response.data;
};

