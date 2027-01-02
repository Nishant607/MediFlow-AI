import api from './axiosClient';

export const getEmergencyContacts = () =>
  api.get('/departments/emergency-contacts/').then((res) => res.data);

export const getHospitalSettings = () =>
  api.get('/departments/hospital-settings/').then((res) => res.data);

export const updateHospitalSettings = (details) =>
  api.put('/departments/hospital-settings/', details).then((res) => res.data);
