import React, { useState, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  User,
  Mail,
  Phone,
  Calendar,
  Heart,
  AlertTriangle,
  Bell,
  Shield,
  CheckCircle2,
  RefreshCw,
  Save,
  ArrowRight,
  Info,
  Clock,
  Sparkles,
  Camera,
  Trash2,
  Lock,
  Eye,
  EyeOff,
  KeyRound,
  Send,
  AlertCircle,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { updateCurrentUser, forgotPassword } from '../../api/authApi';
import PageWrapper from '../../components/common/PageWrapper';
import useProfilePhoto from '../../hooks/useProfilePhoto';
import { getApiError } from '../../utils/apiError';

// Older registrations stored "male"; the options below use "Male".
const formatGender = (value) => (value ? value.charAt(0).toUpperCase() + value.slice(1) : '');

/* ── Toggle Switch Component ──────────────────────────────── */
const ToggleSwitch = ({ checked, onChange, disabled = false }) => (
  <button
    type="button"
    role="switch"
    aria-checked={checked}
    disabled={disabled}
    onClick={() => onChange(!checked)}
    className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${
      checked ? 'bg-[#007ABF]' : 'bg-slate-200'
    } ${disabled ? 'opacity-50 cursor-not-allowed' : ''}`}
  >
    <span
      aria-hidden="true"
      className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow-sm ring-0 transition duration-200 ease-in-out ${
        checked ? 'translate-x-5' : 'translate-x-0'
      }`}
    />
  </button>
);

const PatientSettingsPage = () => {
  const { currentUser, setCurrentUser } = useAuth();
  const patientProfile = currentUser?.patient_profile || {};

  // Profile photo hook
  const { photoUrl, uploading, uploadError, handlePhotoChange, removePhoto } =
    useProfilePhoto(currentUser?.email);
  const photoInputRef = useRef(null);

  // Storage key scoped to user
  const storageKey = `mediflow_settings_patient_${currentUser?.email || 'default'}`;

  // Initial name decomposition with safe fallbacks
  const rawFullName = currentUser?.full_name || 'Patient';
  const nameParts = rawFullName.trim().split(' ');
  const defaultFirstName = nameParts[0] || 'Patient';
  const defaultLastName = nameParts.slice(1).join(' ') || '';

  // 1. Profile State
  const [firstName, setFirstName] = useState(defaultFirstName);
  const [lastName, setLastName] = useState(defaultLastName);
  const [phone, setPhone] = useState(patientProfile.phone || '');
  const [dob, setDob] = useState(patientProfile.date_of_birth || '');
  const [gender, setGender] = useState(formatGender(patientProfile.gender));
  const [bloodGroup, setBloodGroup] = useState(patientProfile.blood_group || '');

  // 2. Emergency Contact State
  const [emergencyName, setEmergencyName] = useState(patientProfile.emergency_contact_name || '');
  const [emergencyRelation, setEmergencyRelation] = useState(patientProfile.emergency_contact_relation || '');
  const [emergencyPhone, setEmergencyPhone] = useState(patientProfile.emergency_contact_phone || '');

  // 3. Clinical & Medical Alert Notes
  const [allergies, setAllergies] = useState(patientProfile.allergies || '');
  const [chronicConditions, setChronicConditions] = useState(patientProfile.chronic_conditions || '');
  const [preferredLanguage, setPreferredLanguage] = useState('English');

  // 4. Notification Toggles
  const [notifAppointment, setNotifAppointment] = useState(true);
  const [notifReports, setNotifReports] = useState(true);
  const [notifTips, setNotifTips] = useState(true);

  // 5. Toast Feedback
  const [toastMessage, setToastMessage] = useState('');

  // 6. Security & Password Credentials
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [passwordMsg, setPasswordMsg] = useState({ type: '', text: '' });
  const [showCurrentPassword, setShowCurrentPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  // Inline OTP reset state
  const [showOtpReset, setShowOtpReset] = useState(false);
  const [resetOtp, setResetOtp] = useState('');
  const [otpSent, setOtpSent] = useState(false);
  const [otpLoading, setOtpLoading] = useState(false);
  const [otpMsg, setOtpMsg] = useState({ type: '', text: '' });

  // Load persisted preferences on mount
  useEffect(() => {
    try {
      const saved = localStorage.getItem(storageKey);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (parsed.firstName) setFirstName(parsed.firstName);
        if (parsed.lastName !== undefined) setLastName(parsed.lastName);
        if (parsed.phone) setPhone(parsed.phone);
        if (parsed.dob) setDob(parsed.dob);
        if (parsed.gender) setGender(formatGender(parsed.gender));
        if (parsed.bloodGroup) setBloodGroup(parsed.bloodGroup);
        if (parsed.emergencyName) setEmergencyName(parsed.emergencyName);
        if (parsed.emergencyRelation) setEmergencyRelation(parsed.emergencyRelation);
        if (parsed.emergencyPhone) setEmergencyPhone(parsed.emergencyPhone);
        if (parsed.allergies) setAllergies(parsed.allergies);
        if (parsed.chronicConditions) setChronicConditions(parsed.chronicConditions);
        if (parsed.preferredLanguage) setPreferredLanguage(parsed.preferredLanguage);
        if (parsed.notifAppointment !== undefined) setNotifAppointment(parsed.notifAppointment);
        if (parsed.notifReports !== undefined) setNotifReports(parsed.notifReports);
        if (parsed.notifTips !== undefined) setNotifTips(parsed.notifTips);
      }
    } catch (e) {
      console.error('Failed to load patient settings', e);
    }
  }, [storageKey]);

  const triggerToast = (msg) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(''), 3500);
  };

  // Save Settings
  const handleSave = async (e) => {
    e.preventDefault();
    const updatedFullName = `${firstName} ${lastName}`.trim() || 'Patient';

    const payload = {
      firstName,
      lastName,
      fullName: updatedFullName,
      phone,
      dob,
      gender,
      bloodGroup,
      emergencyName,
      emergencyRelation,
      emergencyPhone,
      allergies,
      chronicConditions,
      preferredLanguage,
      notifAppointment,
      notifReports,
      notifTips,
      updatedAt: new Date().toISOString(),
    };

    try {
      await updateCurrentUser({
        full_name: updatedFullName,
        phone,
        date_of_birth: dob,
        gender,
        blood_group: bloodGroup,
        emergency_contact_name: emergencyName,
        emergency_contact_relation: emergencyRelation,
        emergency_contact_phone: emergencyPhone,
        allergies,
        chronic_conditions: chronicConditions,
      });
      localStorage.setItem(storageKey, JSON.stringify(payload));

      if (currentUser && setCurrentUser) {
        setCurrentUser({
          ...currentUser,
          full_name: updatedFullName,
          patient_profile: {
            ...currentUser.patient_profile,
            phone,
            date_of_birth: dob,
            gender,
            blood_group: bloodGroup,
            emergency_contact_name: emergencyName,
            emergency_contact_relation: emergencyRelation,
            emergency_contact_phone: emergencyPhone,
            allergies,
            chronic_conditions: chronicConditions,
          },
        });
      }
      triggerToast('Patient profile & medical preferences saved successfully!');
    } catch (err) {
      console.error('Error saving settings', err);
      triggerToast(getApiError(err, 'Could not save settings. Please try again.'));
    }
  };

  // Reset Settings
  const handleReset = () => {
    setFirstName(defaultFirstName);
    setLastName(defaultLastName);
    setPhone(patientProfile.phone || '');
    setDob(patientProfile.date_of_birth || '');
    setGender(formatGender(patientProfile.gender));
    setBloodGroup(patientProfile.blood_group || '');
    setEmergencyName(patientProfile.emergency_contact_name || '');
    setEmergencyRelation(patientProfile.emergency_contact_relation || '');
    setEmergencyPhone(patientProfile.emergency_contact_phone || '');
    setAllergies(patientProfile.allergies || '');
    setChronicConditions(patientProfile.chronic_conditions || '');
    setPreferredLanguage('English');
    setNotifAppointment(true);
    setNotifReports(true);
    setNotifTips(true);
    try {
      localStorage.removeItem(storageKey);
      if (currentUser && setCurrentUser) {
        setCurrentUser({
          ...currentUser,
          full_name: rawFullName,
        });
      }
      triggerToast('Settings reset to default profile.');
    } catch (err) {
      console.error(err);
    }
  };

  // Inline OTP Request Handler
  const handleSendResetOtp = async () => {
    setOtpLoading(true);
    setOtpMsg({ type: '', text: '' });
    try {
      const email = currentUser?.email;
      if (!email) throw new Error('No user email found');
      await forgotPassword(email);
      setOtpSent(true);
      setOtpMsg({ type: 'success', text: `Verification OTP dispatched to ${email}. Please check your inbox!` });
    } catch (err) {
      setOtpMsg({ type: 'error', text: err.response?.data?.detail || 'Failed to dispatch OTP. Please try again.' });
    } finally {
      setOtpLoading(false);
    }
  };

  // Inline OTP Password Reset
  const handleOtpPasswordReset = async (e) => {
    e.preventDefault();
    if (!resetOtp.trim() || !newPassword || !confirmPassword) {
      setPasswordMsg({ type: 'error', text: 'Please enter the 6-digit OTP code, new password, and confirmation.' });
      return;
    }
    if (newPassword.length < 8) {
      setPasswordMsg({ type: 'error', text: 'New password must be at least 8 characters long.' });
      return;
    }
    if (newPassword !== confirmPassword) {
      setPasswordMsg({ type: 'error', text: 'New passwords do not match.' });
      return;
    }
    try {
      await updateCurrentUser({
        reset_otp: resetOtp.trim(),
        new_password: newPassword.trim(),
      });
      setPasswordMsg({ type: 'success', text: 'Password reset successfully via OTP! Your account credentials have been updated.' });
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      setResetOtp('');
      setShowOtpReset(false);
      setOtpSent(false);
      setOtpMsg({ type: '', text: '' });
      setTimeout(() => setPasswordMsg({ type: '', text: '' }), 4000);
    } catch (err) {
      setPasswordMsg({ type: 'error', text: err.response?.data?.detail || 'Invalid or expired OTP verification code.' });
    }
  };

  // Standard Password Update
  const handlePasswordUpdate = async (e) => {
    e.preventDefault();
    if (!currentPassword.trim() || !newPassword || !confirmPassword) {
      setPasswordMsg({ type: 'error', text: 'Please fill out all password fields.' });
      return;
    }
    if (newPassword.length < 8) {
      setPasswordMsg({ type: 'error', text: 'New password must be at least 8 characters long.' });
      return;
    }
    if (newPassword !== confirmPassword) {
      setPasswordMsg({ type: 'error', text: 'New passwords do not match.' });
      return;
    }
    try {
      await updateCurrentUser({
        current_password: currentPassword.trim(),
        new_password: newPassword.trim(),
      });
      setPasswordMsg({ type: 'success', text: 'Password credentials validated and updated securely in database.' });
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      setTimeout(() => setPasswordMsg({ type: '', text: '' }), 4000);
    } catch (err) {
      const errDetail = err.response?.data?.detail || 'Current password is incorrect. Click "Forgot Password" below to reset via OTP.';
      setPasswordMsg({ type: 'error', text: errDetail });
    }
  };

  const initials = `${(firstName || 'P')[0] || 'P'}${(lastName || '')[0] || ''}`.toUpperCase();

  return (
    <PageWrapper className="p-4 sm:p-6 md:p-8">
      <div className="w-full max-w-7xl mx-auto space-y-6">

        {/* ── Page Header ───────────────────────────────────── */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/80">
          <div>
            <h1 className="text-2xl sm:text-3xl font-bold font-display text-slate-900 tracking-tight">
              Patient Account &amp; Medical Settings
            </h1>
            <p className="text-xs sm:text-sm text-slate-500 mt-1">
              Manage your personal demographics, clinical emergency contacts, and care notification preferences
            </p>
          </div>
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold bg-blue-50 text-[#007ABF] border border-blue-200/80">
              <span className="w-2 h-2 rounded-full bg-[#007ABF] animate-pulse" />
              Active Patient Portal
            </span>
          </div>
        </div>

        {/* ── Toast Notification ────────────────────────────── */}
        <AnimatePresence>
          {toastMessage && (
            <motion.div
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className="bg-emerald-50 border border-emerald-200 text-emerald-800 p-4 rounded-2xl text-xs sm:text-sm font-bold flex items-center gap-2.5 shadow-sm"
            >
              <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
              <span>{toastMessage}</span>
            </motion.div>
          )}
        </AnimatePresence>

        {/* ── 2-Column Responsive Layout ────────────────────── */}
        <form onSubmit={handleSave} className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">

          {/* ══════════ COLUMN 1: PATIENT IDENTITY CARD ══════════ */}
          <div className="lg:col-span-1 bg-white rounded-3xl border border-slate-200/90 shadow-clinic p-6 space-y-6 lg:sticky lg:top-6">
            <div className="text-center space-y-3">
              {/* ── Photo Upload Area ── */}
              <div className="relative w-24 h-24 mx-auto">
                {photoUrl ? (
                  <img
                    src={photoUrl}
                    alt="Profile"
                    className="w-24 h-24 rounded-full object-cover border-4 border-white shadow-md"
                  />
                ) : (
                  <div className="w-24 h-24 rounded-full bg-gradient-to-tr from-[#007ABF] to-sky-400 text-white text-3xl font-extrabold flex items-center justify-center shadow-md border-4 border-white">
                    {initials}
                  </div>
                )}
                {/* Camera Button */}
                <button
                  type="button"
                  onClick={() => photoInputRef.current?.click()}
                  disabled={uploading}
                  title="Upload profile photo"
                  className="absolute bottom-0 right-0 w-7 h-7 rounded-full bg-[#007ABF] text-white flex items-center justify-center shadow-md hover:bg-[#005A9C] transition-colors disabled:opacity-60"
                >
                  {uploading ? (
                    <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Camera className="w-3.5 h-3.5" />
                  )}
                </button>
                {/* Hidden file input */}
                <input
                  ref={photoInputRef}
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  className="hidden"
                  onChange={handlePhotoChange}
                />
              </div>

              {/* Upload error */}
              {uploadError && (
                <p className="text-xs text-rose-600 font-medium">{uploadError}</p>
              )}

              {/* Remove photo button */}
              {photoUrl && (
                <button
                  type="button"
                  onClick={removePhoto}
                  className="inline-flex items-center gap-1 text-xs text-rose-500 hover:text-rose-700 font-medium transition-colors"
                >
                  <Trash2 className="w-3 h-3" />
                  Remove photo
                </button>
              )}

              <div>
                <h2 className="text-lg font-bold text-slate-900">
                  {firstName} {lastName}
                </h2>
                <p className="text-xs text-slate-400 mt-0.5">{currentUser?.email || 'patient@mediflow.ai'}</p>
                <div className="mt-2.5 inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-blue-50 text-[#005A9C] border border-blue-100">
                  <Heart className="w-3.5 h-3.5 text-rose-500 fill-rose-500" />
                  Blood Group: {bloodGroup || 'Not Specified'}
                </div>
              </div>
            </div>

            {/* Quick Profile Summary Box */}
            <div className="border-t border-slate-100 pt-5 space-y-3 text-xs">
              <div className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-2 text-slate-400">
                  <Phone className="w-4 h-4 text-slate-400" />
                  Phone
                </span>
                <span className="font-semibold text-slate-800">{phone || 'Not Provided'}</span>
              </div>
              <div className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-2 text-slate-400">
                  <Calendar className="w-4 h-4 text-slate-400" />
                  DOB
                </span>
                <span className="font-semibold text-slate-800">{dob || 'Not Set'}</span>
              </div>
              <div className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-2 text-slate-400">
                  <User className="w-4 h-4 text-slate-400" />
                  Gender
                </span>
                <span className="font-semibold text-slate-800">{gender}</span>
              </div>
              <div className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-2 text-slate-400">
                  <Shield className="w-4 h-4 text-slate-400" />
                  Record Status
                </span>
                <span className="font-bold text-emerald-600">Confidential / Active</span>
              </div>
            </div>

            {/* Quick Navigation Links */}
            <div className="border-t border-slate-100 pt-5 space-y-2">
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-2">
                Quick Patient Portals
              </p>
              <Link
                to="/patient/appointments"
                className="flex items-center justify-between p-2.5 rounded-xl hover:bg-slate-50 text-xs font-semibold text-slate-700 transition-colors"
              >
                <span>My Appointments</span>
                <ArrowRight className="w-3.5 h-3.5 text-slate-400" />
              </Link>
              <Link
                to="/patient/medical-records"
                className="flex items-center justify-between p-2.5 rounded-xl hover:bg-slate-50 text-xs font-semibold text-slate-700 transition-colors"
              >
                <span>Diagnostic &amp; Lab Records</span>
                <ArrowRight className="w-3.5 h-3.5 text-slate-400" />
              </Link>
              <Link
                to="/patient/billing"
                className="flex items-center justify-between p-2.5 rounded-xl hover:bg-slate-50 text-xs font-semibold text-slate-700 transition-colors"
              >
                <span>Invoices &amp; Receipts</span>
                <ArrowRight className="w-3.5 h-3.5 text-slate-400" />
              </Link>
            </div>
          </div>

          {/* ══════════ COLUMN 2 & 3: FORMS & PREFERENCES ══════════ */}
          <div className="lg:col-span-2 space-y-6">

            {/* Section 1: Demographics & Profile */}
            <div className="bg-white rounded-3xl border border-slate-200/90 shadow-clinic p-6 sm:p-7 space-y-5">
              <div className="border-b border-slate-100 pb-4">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <User className="w-4 h-4 text-[#007ABF]" />
                  Personal Information &amp; Demographics
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Update your legal name, contact details, and vital medical tags
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    First Name
                  </label>
                  <input
                    type="text"
                    value={firstName}
                    onChange={(e) => setFirstName(e.target.value)}
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Last Name
                  </label>
                  <input
                    type="text"
                    value={lastName}
                    onChange={(e) => setLastName(e.target.value)}
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Registered Email (Verified)
                  </label>
                  <input
                    type="email"
                    value={currentUser?.email || 'patient@mediflow.ai'}
                    disabled
                    className="w-full bg-slate-50 border border-slate-200 text-slate-400 text-sm rounded-xl px-3.5 py-2.5 cursor-not-allowed select-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Phone Number
                  </label>
                  <input
                    type="text"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="+91 98765 43210"
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Date of Birth
                  </label>
                  <input
                    type="date"
                    value={dob}
                    onChange={(e) => setDob(e.target.value)}
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Gender
                  </label>
                  <select
                    value={gender}
                    onChange={(e) => setGender(e.target.value)}
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                  >
                    <option value="">Select Gender</option>
                    <option value="Male">Male</option>
                    <option value="Female">Female</option>
                    <option value="Other">Other</option>
                    <option value="Prefer not to say">Prefer not to say</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Blood Group
                  </label>
                  <select
                    value={bloodGroup}
                    onChange={(e) => setBloodGroup(e.target.value)}
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all font-bold text-rose-600"
                  >
                    <option value="">Select Blood Group</option>
                    <option value="A+">A+</option>
                    <option value="A-">A-</option>
                    <option value="B+">B+</option>
                    <option value="B-">B-</option>
                    <option value="O+">O+</option>
                    <option value="O-">O-</option>
                    <option value="AB+">AB+</option>
                    <option value="AB-">AB-</option>
                  </select>
                </div>
              </div>
            </div>

            {/* Section 2: Clinical Emergency Contacts */}
            <div className="bg-white rounded-3xl border border-slate-200/90 shadow-clinic p-6 sm:p-7 space-y-5">
              <div className="border-b border-slate-100 pb-4">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Phone className="w-4 h-4 text-rose-500" />
                  Clinical Emergency Safety Contacts
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Designated person to reach in the event of medical emergencies or hospital admissions
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Emergency Contact Name
                  </label>
                  <input
                    type="text"
                    value={emergencyName}
                    onChange={(e) => setEmergencyName(e.target.value)}
                    placeholder="Full Name"
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Relationship
                  </label>
                  <select
                    value={emergencyRelation}
                    onChange={(e) => setEmergencyRelation(e.target.value)}
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                  >
                    <option value="">Select Relationship</option>
                    <option value="Spouse">Spouse</option>
                    <option value="Parent">Parent</option>
                    <option value="Sibling">Sibling</option>
                    <option value="Child">Child</option>
                    <option value="Guardian">Guardian</option>
                    <option value="Other">Other</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Emergency Phone
                  </label>
                  <input
                    type="text"
                    value={emergencyPhone}
                    onChange={(e) => setEmergencyPhone(e.target.value)}
                    placeholder="+91 98765 01234"
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all font-mono"
                  />
                </div>
              </div>
            </div>

            {/* Section 3: Health Alerts & Medical Notes */}
            <div className="bg-white rounded-3xl border border-slate-200/90 shadow-clinic p-6 sm:p-7 space-y-5">
              <div className="border-b border-slate-100 pb-4">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-amber-500" />
                  Health Alerts &amp; Clinical Notes
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Informed to attending physicians before prescribing treatments and medication
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Known Drug/Food Allergies
                  </label>
                  <input
                    type="text"
                    value={allergies}
                    onChange={(e) => setAllergies(e.target.value)}
                    placeholder="e.g. Penicillin, Peanuts, None"
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Chronic Conditions
                  </label>
                  <input
                    type="text"
                    value={chronicConditions}
                    onChange={(e) => setChronicConditions(e.target.value)}
                    placeholder="e.g. Hypertension, None"
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Preferred Language
                  </label>
                  <select
                    value={preferredLanguage}
                    onChange={(e) => setPreferredLanguage(e.target.value)}
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                  >
                    <option value="English">English</option>
                    <option value="Hindi">Hindi (हिंदी)</option>
                    <option value="Spanish">Spanish (Español)</option>
                  </select>
                </div>
              </div>
            </div>

            {/* Section 4: Communication & Reminder Notifications */}
            <div className="bg-white rounded-3xl border border-slate-200/90 shadow-clinic p-6 sm:p-7 space-y-5">
              <div className="border-b border-slate-100 pb-4">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Bell className="w-4 h-4 text-[#007ABF]" />
                  Appointment &amp; Care Notifications
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Stay updated on scheduled doctor consultations and diagnostic reports
                </p>
              </div>

              <div className="space-y-3.5">
                <div className="flex items-center justify-between p-3.5 rounded-2xl bg-slate-50 border border-slate-100">
                  <div>
                    <p className="text-xs font-bold text-slate-800">
                      Appointment Reminders (SMS &amp; Email)
                    </p>
                    <p className="text-[11px] text-slate-500">
                      Receive alerts 24 hours and 2 hours before scheduled consultations
                    </p>
                  </div>
                  <ToggleSwitch checked={notifAppointment} onChange={setNotifAppointment} />
                </div>

                <div className="flex items-center justify-between p-3.5 rounded-2xl bg-slate-50 border border-slate-100">
                  <div>
                    <p className="text-xs font-bold text-slate-800">
                      Lab &amp; Diagnostic Result Ready Alerts
                    </p>
                    <p className="text-[11px] text-slate-500">
                      Instant notification once doctor signs and releases lab records
                    </p>
                  </div>
                  <ToggleSwitch checked={notifReports} onChange={setNotifReports} />
                </div>

                <div className="flex items-center justify-between p-3.5 rounded-2xl bg-slate-50 border border-slate-100">
                  <div>
                    <p className="text-xs font-bold text-slate-800">
                      Preventive Health Tips &amp; Vaccine Schedules
                    </p>
                    <p className="text-[11px] text-slate-500">
                      Periodic wellness advice and routine seasonal checkup notices
                    </p>
                  </div>
                  <ToggleSwitch checked={notifTips} onChange={setNotifTips} />
                </div>
              </div>
            </div>

            {/* Section 5: Password & Security Credentials */}
            <div className="bg-white rounded-3xl border border-slate-200/90 shadow-clinic p-6 sm:p-7 space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-4">
                <div>
                  <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                    <Lock className="w-4 h-4 text-[#007ABF]" />
                    Security &amp; Password Credentials
                  </h3>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Update your patient account authentication credentials or reset via OTP
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    setShowOtpReset(!showOtpReset);
                    setPasswordMsg({ type: '', text: '' });
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-sky-200 bg-sky-50 hover:bg-sky-100 text-sky-700 text-xs font-bold transition-all shadow-xs self-start sm:self-auto"
                >
                  <KeyRound className="w-3.5 h-3.5 text-[#007ABF]" />
                  {showOtpReset ? 'Use Current Password Instead' : 'Forgot Password? Reset via OTP'}
                </button>
              </div>

              {passwordMsg.text && (
                <div
                  className={`p-3.5 rounded-xl border text-xs font-semibold flex items-center gap-2 ${
                    passwordMsg.type === 'error'
                      ? 'bg-rose-50 border-rose-200 text-rose-700'
                      : 'bg-emerald-50 border-emerald-200 text-emerald-700'
                  }`}
                >
                  {passwordMsg.type === 'error' ? (
                    <AlertCircle className="w-4 h-4 text-rose-500 shrink-0" />
                  ) : (
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  )}
                  <span>{passwordMsg.text}</span>
                </div>
              )}

              {showOtpReset ? (
                /* ── INLINE OTP RESET FORM ── */
                <div className="space-y-4 bg-sky-50/50 p-5 rounded-2xl border border-sky-100">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white p-3.5 rounded-xl border border-sky-200 text-xs text-slate-700">
                    <div>
                      <span className="font-bold text-slate-800">Dispatch OTP to registered email:</span>{' '}
                      <span className="font-mono text-[#005A9C]">{currentUser?.email}</span>
                    </div>
                    <button
                      type="button"
                      onClick={handleSendResetOtp}
                      disabled={otpLoading}
                      className="inline-flex items-center gap-1.5 bg-[#007ABF] hover:bg-[#005A9C] text-white px-4 py-2 rounded-lg text-xs font-bold transition-all disabled:opacity-50 shrink-0 shadow-xs"
                    >
                      {otpLoading ? (
                        <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      ) : (
                        <Send className="w-3.5 h-3.5" />
                      )}
                      {otpSent ? 'Resend Code' : 'Send Verification OTP'}
                    </button>
                  </div>

                  {otpMsg.text && (
                    <div className={`p-3 rounded-xl border text-xs font-semibold ${
                      otpMsg.type === 'error' ? 'bg-rose-50 border-rose-200 text-rose-700' : 'bg-emerald-50 border-emerald-200 text-emerald-700'
                    }`}>
                      {otpMsg.text}
                    </div>
                  )}

                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                      6-Digit Verification Code (OTP)
                    </label>
                    <input
                      type="text"
                      maxLength={6}
                      value={resetOtp}
                      onChange={(e) => setResetOtp(e.target.value)}
                      placeholder="Enter 6-digit OTP received on email"
                      className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all font-mono tracking-widest"
                    />
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                        New Password
                      </label>
                      <div className="relative">
                        <input
                          type={showNewPassword ? 'text' : 'password'}
                          value={newPassword}
                          onChange={(e) => setNewPassword(e.target.value)}
                          placeholder="••••••••"
                          className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 pr-10 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                        />
                        <button
                          type="button"
                          onClick={() => setShowNewPassword(!showNewPassword)}
                          className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                        >
                          {showNewPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                        </button>
                      </div>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                        Confirm New Password
                      </label>
                      <div className="relative">
                        <input
                          type={showConfirmPassword ? 'text' : 'password'}
                          value={confirmPassword}
                          onChange={(e) => setConfirmPassword(e.target.value)}
                          placeholder="••••••••"
                          className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 pr-10 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                        />
                        <button
                          type="button"
                          onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                          className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                        >
                          {showConfirmPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                        </button>
                      </div>
                    </div>
                  </div>

                  <div className="pt-2 flex justify-end">
                    <button
                      type="button"
                      onClick={handleOtpPasswordReset}
                      className="inline-flex items-center gap-2 bg-[#007ABF] hover:bg-[#005A9C] text-white px-5 py-2.5 rounded-xl text-xs font-bold transition-all shadow-sm"
                    >
                      Reset Password via OTP
                    </button>
                  </div>
                </div>
              ) : (
                /* ── STANDARD CURRENT PASSWORD FORM ── */
                <div className="space-y-4">
                  <div>
                    <div className="flex items-center justify-between mb-1.5">
                      <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600">
                        Current Password
                      </label>
                      <button
                        type="button"
                        onClick={() => setShowOtpReset(true)}
                        className="text-[11px] font-bold text-[#007ABF] hover:underline"
                      >
                        Forgot Current Password?
                      </button>
                    </div>
                    <div className="relative">
                      <input
                        type={showCurrentPassword ? 'text' : 'password'}
                        value={currentPassword}
                        onChange={(e) => setCurrentPassword(e.target.value)}
                        placeholder="Enter your current password"
                        className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 pr-10 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                      />
                      <button
                        type="button"
                        onClick={() => setShowCurrentPassword(!showCurrentPassword)}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                      >
                        {showCurrentPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                      </button>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                        New Password
                      </label>
                      <div className="relative">
                        <input
                          type={showNewPassword ? 'text' : 'password'}
                          value={newPassword}
                          onChange={(e) => setNewPassword(e.target.value)}
                          placeholder="••••••••"
                          className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 pr-10 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                        />
                        <button
                          type="button"
                          onClick={() => setShowNewPassword(!showNewPassword)}
                          className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                        >
                          {showNewPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                        </button>
                      </div>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                        Confirm New Password
                      </label>
                      <div className="relative">
                        <input
                          type={showConfirmPassword ? 'text' : 'password'}
                          value={confirmPassword}
                          onChange={(e) => setConfirmPassword(e.target.value)}
                          placeholder="••••••••"
                          className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 pr-10 focus:outline-none focus:border-[#007ABF] focus:ring-2 focus:ring-[#007ABF]/15 transition-all"
                        />
                        <button
                          type="button"
                          onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                          className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                        >
                          {showConfirmPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                        </button>
                      </div>
                    </div>
                  </div>

                  <div className="pt-2 flex justify-end">
                    <button
                      type="button"
                      onClick={handlePasswordUpdate}
                      className="inline-flex items-center gap-2 bg-slate-900 hover:bg-black text-white px-5 py-2.5 rounded-xl text-xs font-bold transition-all shadow-sm"
                    >
                      Update Password
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* Bottom Actions Bar */}
            <div className="bg-white rounded-3xl border border-slate-200/90 shadow-clinic p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="flex items-center gap-2 text-xs text-slate-500">
                <Shield className="w-4 h-4 text-emerald-600 shrink-0" />
                <span>All changes are strictly protected under patient health privacy standards.</span>
              </div>
              <div className="flex items-center gap-3 shrink-0">
                <button
                  type="button"
                  onClick={handleReset}
                  className="px-4 py-2.5 border border-slate-200 hover:bg-slate-50 text-slate-700 text-xs font-bold rounded-xl transition-all"
                >
                  Reset Defaults
                </button>
                <button
                  type="submit"
                  className="inline-flex items-center gap-2 bg-[#007ABF] hover:bg-[#0068A3] text-white px-6 py-2.5 rounded-xl text-xs font-bold transition-all shadow-sm hover:shadow"
                >
                  <Save className="w-4 h-4" />
                  Save Changes
                </button>
              </div>
            </div>

          </div>
        </form>

      </div>
    </PageWrapper>
  );
};

export default PatientSettingsPage;
