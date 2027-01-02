import React, { useState, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  User,
  Phone,
  Stethoscope,
  Award,
  Clock,
  CheckCircle2,
  Shield,
  Lock,
  Bell,
  AlertCircle,
  Calendar,
  Save,
  RotateCcw,
  Sparkles,
  FileCheck,
  Camera,
  Trash2,
  Eye,
  EyeOff,
  KeyRound,
  Send,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { updateCurrentUser, forgotPassword } from '../../api/authApi';
import DoctorLayout from '../../components/doctor/DoctorLayout';
import useProfilePhoto from '../../hooks/useProfilePhoto';
import { formatDoctorName } from '../../utils/nameHelper';
import { getApiError } from '../../utils/apiError';

/* ── Toggle Switch Component ──────────────────────────────── */
const ToggleSwitch = ({ checked, onChange, disabled = false }) => (
  <button
    type="button"
    role="switch"
    aria-checked={checked}
    disabled={disabled}
    onClick={() => onChange(!checked)}
    className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${
      checked ? 'bg-[#0EA5C9]' : 'bg-slate-200'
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

const SPECIALIZATIONS = [
  'Cardiology', 'Neurology', 'Pediatrics', 'Orthopedics', 'General Medicine', 'Dermatology', 'Emergency Care',
];

const DoctorSettingsPage = () => {
  const { currentUser, setCurrentUser } = useAuth();
  const doctorProfile = currentUser?.doctor_profile || {};
  const isApproved = doctorProfile.is_approved;

  // Profile photo hook
  const { photoUrl, uploading, uploadError, handlePhotoChange, removePhoto } =
    useProfilePhoto();
  const photoInputRef = useRef(null);

  const preferences = currentUser?.preferences || {};

  // Name splitting with safe fallback
  const rawFullName = currentUser?.full_name || 'Practitioner';
  const nameParts = rawFullName.trim().split(' ');
  const defaultFirstName = nameParts[0] || 'Doctor';
  const defaultLastName = nameParts.slice(1).join(' ') || '';

  // 1. Practitioner Profile State
  const [firstName, setFirstName] = useState(defaultFirstName);
  const [lastName, setLastName] = useState(defaultLastName);
  const [phone, setPhone] = useState(preferences.phone || '');
  const [specialization, setSpecialization] = useState(
    doctorProfile.specialization || 'Cardiologist'
  );
  const [qualification, setQualification] = useState(
    doctorProfile.qualification || 'MBBS, MD (Medicine)'
  );
  const [experience, setExperience] = useState(
    doctorProfile.experience_years ? String(doctorProfile.experience_years) : '8'
  );
  const [availableTime, setAvailableTime] = useState(
    doctorProfile.available_time || 'Mon-Sat, 09:00 - 17:00'
  );
  const [licenseNumber, setLicenseNumber] = useState(preferences.license_number || '');

  // 2. Consultation Preferences
  const [showAssistant, setShowAssistant] = useState(preferences.show_assistant !== false);

  // 3. Email switches
  const [emailBookings, setEmailBookings] = useState(preferences.email_bookings !== false);
  const [emailReminders, setEmailReminders] = useState(preferences.email_reminders !== false);

  // 4. Security Passwords & Visibility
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

  // 5. Toast Feedback
  const [toastMessage, setToastMessage] = useState('');

  const triggerToast = (msg) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(''), 3500);
  };

  // Save Doctor Profile
  const handleSaveProfile = async (e) => {
    e.preventDefault();
    const updatedFullName = `${firstName} ${lastName}`.trim() || 'Doctor';

    try {
      const savedUser = await updateCurrentUser({
        full_name: updatedFullName,
        specialization,
        qualification,
        experience_years: parseInt(experience, 10) || 0,
        available_time: availableTime,
        preferences: {
          phone,
          license_number: licenseNumber,
          show_assistant: showAssistant,
          email_bookings: emailBookings,
          email_reminders: emailReminders,
        },
      });
      setCurrentUser(savedUser);
      triggerToast('Settings saved to your account.');
    } catch (err) {
      console.error(err);
      triggerToast(getApiError(err, 'Could not save doctor profile.'));
    }
  };

  // Undo Changes
  const handleReset = () => {
    setFirstName(defaultFirstName);
    setLastName(defaultLastName);
    setPhone(preferences.phone || '');
    setSpecialization(doctorProfile.specialization || 'Cardiologist');
    setQualification(doctorProfile.qualification || 'MBBS, MD (Medicine)');
    setExperience(doctorProfile.experience_years ? String(doctorProfile.experience_years) : '8');
    setAvailableTime(doctorProfile.available_time || 'Mon-Sat, 09:00 - 17:00');
    setLicenseNumber(preferences.license_number || '');
    setShowAssistant(preferences.show_assistant !== false);
    setEmailBookings(preferences.email_bookings !== false);
    setEmailReminders(preferences.email_reminders !== false);
    triggerToast('Unsaved changes were undone.');
  };

  // Inline OTP Request Handler
  const handleSendResetOtp = async () => {
    setOtpLoading(true);
    setOtpMsg({ type: '', text: '' });
    try {
      const email = currentUser?.email || 'doctor@mediflow.ai';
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

  const initials = `${(firstName || 'D')[0] || 'D'}${(lastName || '')[0] || ''}`.toUpperCase();

  return (
    <DoctorLayout>
      <div className="w-full max-w-7xl mx-auto p-4 sm:p-6 lg:p-8 space-y-6">

        {/* ── Page Header ───────────────────────────────────── */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/80">
          <div>
            <h1 className="text-2xl sm:text-3xl font-bold font-display text-slate-900 tracking-tight">
              Practitioner Profile &amp; Clinical Settings
            </h1>
            <p className="text-xs sm:text-sm text-slate-500 mt-1">
              Manage your clinical credentials, consultation hours, AI assistance, and high-priority patient alerts
            </p>
          </div>

          <div className="flex items-center gap-2">
            {isApproved ? (
              <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <CheckCircle2 className="w-3.5 h-3.5" />
                Verified Practitioner
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold bg-amber-50 text-amber-700 border border-amber-200">
                <Clock className="w-3.5 h-3.5" />
                Pending Verification
              </span>
            )}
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
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">

          {/* ══════════ COLUMN 1: PRACTITIONER CARD ══════════ */}
          <div className="lg:col-span-1 bg-white rounded-3xl border border-slate-200/90 shadow-sm p-6 space-y-6 lg:sticky lg:top-6">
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
                  <div className="w-24 h-24 rounded-full bg-gradient-to-tr from-[#0EA5C9] to-sky-400 text-white text-3xl font-extrabold flex items-center justify-center shadow-md border-4 border-white">
                    {initials}
                  </div>
                )}
                {/* Camera Button */}
                <button
                  type="button"
                  onClick={() => photoInputRef.current?.click()}
                  disabled={uploading}
                  title="Upload profile photo"
                  className="absolute bottom-0 right-0 w-7 h-7 rounded-full bg-[#0EA5C9] text-white flex items-center justify-center shadow-md hover:bg-[#0B7EA0] transition-colors disabled:opacity-60"
                >
                  {uploading ? (
                    <RotateCcw className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Camera className="w-3.5 h-3.5" />
                  )}
                </button>
                <input
                  ref={photoInputRef}
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  className="hidden"
                  onChange={handlePhotoChange}
                />
              </div>

              {uploadError && (
                <p className="text-xs text-rose-600 font-medium">{uploadError}</p>
              )}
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
                  {formatDoctorName(`${firstName} ${lastName}`)}
                </h2>
                <p className="text-xs text-slate-400 mt-0.5">{currentUser?.email || 'doctor@mediflow.ai'}</p>
                <div className="mt-2.5 inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-[#E0F4F9] text-[#0B7EA0] border border-[#0EA5C9]/20">
                  <Stethoscope className="w-3.5 h-3.5" />
                  {specialization}
                </div>
              </div>
            </div>

            {/* Quick Credentials Box */}
            <div className="border-t border-slate-100 pt-5 space-y-3 text-xs">
              <div className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-2 text-slate-400">
                  <Award className="w-4 h-4 text-slate-400" />
                  Qualifications
                </span>
                <span className="font-semibold text-slate-800 text-right truncate max-w-[150px]">
                  {qualification}
                </span>
              </div>
              <div className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-2 text-slate-400">
                  <Clock className="w-4 h-4 text-slate-400" />
                  Experience
                </span>
                <span className="font-semibold text-slate-800">{experience} Years</span>
              </div>
              <div className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-2 text-slate-400">
                  <Calendar className="w-4 h-4 text-slate-400" />
                  Hours
                </span>
                <span className="font-semibold text-slate-800 truncate max-w-[150px]">{availableTime}</span>
              </div>
              <div className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-2 text-slate-400">
                  <FileCheck className="w-4 h-4 text-slate-400" />
                  License ID
                </span>
                <span className="font-mono font-bold text-slate-800">{licenseNumber || 'Not added'}</span>
              </div>
              <div className="flex items-center justify-between text-slate-600">
                <span className="flex items-center gap-2 text-slate-400">
                  <Shield className="w-4 h-4 text-slate-400" />
                  Clinical Status
                </span>
                <span className={`font-bold ${isApproved ? 'text-emerald-600' : 'text-amber-600'}`}>
                  {isApproved ? 'Authorized' : 'Pending Review'}
                </span>
              </div>
            </div>
          </div>

          {/* ══════════ COLUMN 2 & 3: SETTINGS FORMS ══════════ */}
          <div className="lg:col-span-2 space-y-6">

            {/* Form 1: Practitioner Credentials */}
            <form onSubmit={handleSaveProfile} className="bg-white rounded-3xl border border-slate-200/90 shadow-sm p-6 sm:p-7 space-y-5">
              <div className="border-b border-slate-100 pb-4">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <User className="w-4 h-4 text-[#0EA5C9]" />
                  Practitioner Profile Information
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Update your contact info, medical credentials, and clinical availability hours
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
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#0EA5C9] focus:ring-2 focus:ring-[#0EA5C9]/15 transition-all"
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
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#0EA5C9] focus:ring-2 focus:ring-[#0EA5C9]/15 transition-all"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Attending Email (Verified)
                  </label>
                  <input
                    type="email"
                    value={currentUser?.email || 'doctor@mediflow.ai'}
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
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#0EA5C9] focus:ring-2 focus:ring-[#0EA5C9]/15 transition-all"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Specialization
                  </label>
                  <select
                    value={specialization}
                    onChange={(e) => setSpecialization(e.target.value)}
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#0EA5C9] focus:ring-2 focus:ring-[#0EA5C9]/15 transition-all"
                  >
                    {!SPECIALIZATIONS.includes(specialization) && (
                      <option value={specialization}>{specialization}</option>
                    )}
                    {SPECIALIZATIONS.map((name) => (
                      <option key={name} value={name}>{name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Qualifications
                  </label>
                  <input
                    type="text"
                    value={qualification}
                    onChange={(e) => setQualification(e.target.value)}
                    placeholder="e.g. MBBS, MD"
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#0EA5C9] focus:ring-2 focus:ring-[#0EA5C9]/15 transition-all"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Experience (Years)
                  </label>
                  <input
                    type="number"
                    min="0"
                    max="60"
                    value={experience}
                    onChange={(e) => setExperience(e.target.value)}
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#0EA5C9] focus:ring-2 focus:ring-[#0EA5C9]/15 transition-all"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Consultation Hours
                  </label>
                  <input
                    type="text"
                    value={availableTime}
                    onChange={(e) => setAvailableTime(e.target.value)}
                    placeholder="e.g. Mon-Sat, 09:00 - 17:00"
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#0EA5C9] focus:ring-2 focus:ring-[#0EA5C9]/15 transition-all"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                    Medical Registration / License ID
                  </label>
                  <input
                    type="text"
                    value={licenseNumber}
                    onChange={(e) => setLicenseNumber(e.target.value)}
                    placeholder="e.g. MCI-748291"
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#0EA5C9] focus:ring-2 focus:ring-[#0EA5C9]/15 transition-all font-mono"
                  />
                </div>
              </div>

              {/* Consultation Care Preferences */}
              <div className="border-t border-slate-100 pt-4 space-y-3.5">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-600">
                  Consultation Room Preferences
                </h4>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">
                      Slot Duration
                    </label>
                    <p className="text-sm font-semibold text-slate-800">30 minutes (same for every doctor)</p>
                  </div>

                  <div className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-100 sm:col-span-2">
                    <div>
                      <p className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                        <Sparkles className="w-3.5 h-3.5 text-[#0EA5C9]" />
                        AI Assistant Button
                      </p>
                      <p className="text-[11px] text-slate-500">
                        Show the chat button on every page
                      </p>
                    </div>
                    <ToggleSwitch checked={showAssistant} onChange={setShowAssistant} />
                  </div>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="border-t border-slate-100 pt-4 flex items-center justify-between">
                <button
                  type="button"
                  onClick={handleReset}
                  className="px-4 py-2 border border-slate-200 hover:bg-slate-50 text-slate-700 text-xs font-bold rounded-xl transition-all"
                >
                  Undo Changes
                </button>
                <button
                  type="submit"
                  className="inline-flex items-center gap-2 bg-[#0EA5C9] hover:bg-[#0B7EA0] text-white px-5 py-2.5 rounded-xl text-xs font-bold transition-all shadow-sm"
                >
                  <Save className="w-4 h-4" />
                  Save Practitioner Profile
                </button>
              </div>
            </form>
          </div>
        </div>

        {/* ══════════ FULL-WIDTH BALANCED SECTIONS (0 WHITESPACE GAP) ══════════ */}
        <div className="space-y-6">

          {/* Form 2: Clinical Notifications */}
          <div className="bg-white rounded-3xl border border-slate-200/90 shadow-sm p-6 sm:p-7 space-y-5">
            <div className="border-b border-slate-100 pb-4">
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Bell className="w-4 h-4 text-[#0EA5C9]" />
                Email Notifications
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Choose which emails you get, then press Save Practitioner Profile. Everything also appears under the bell icon.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="flex items-center justify-between p-3.5 rounded-2xl bg-slate-50 border border-slate-100">
                <div>
                  <p className="text-xs font-bold text-slate-800">Bookings &amp; Cancellations</p>
                  <p className="text-[11px] text-slate-500">Email when a patient books or an appointment is cancelled</p>
                </div>
                <ToggleSwitch checked={emailBookings} onChange={setEmailBookings} />
              </div>

              <div className="flex items-center justify-between p-3.5 rounded-2xl bg-slate-50 border border-slate-100">
                <div>
                  <p className="text-xs font-bold text-slate-800">Appointment Reminders</p>
                  <p className="text-[11px] text-slate-500">Email the day before each appointment</p>
                </div>
                <ToggleSwitch checked={emailReminders} onChange={setEmailReminders} />
              </div>
            </div>
          </div>

          {/* Form 3: Password & Security Credentials */}
          <div className="bg-white rounded-3xl border border-slate-200/90 shadow-sm p-6 sm:p-7 space-y-5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-4">
              <div>
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Lock className="w-4 h-4 text-[#0EA5C9]" />
                  Security &amp; Password Credentials
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Update your practitioner account authentication credentials or reset via OTP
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
                <KeyRound className="w-3.5 h-3.5 text-[#0EA5C9]" />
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
              <form onSubmit={handleOtpPasswordReset} className="space-y-4 bg-sky-50/50 p-5 rounded-2xl border border-sky-100">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white p-3.5 rounded-xl border border-sky-200 text-xs text-slate-700">
                  <div>
                    <span className="font-bold text-slate-800">Dispatch OTP to registered email:</span>{' '}
                    <span className="font-mono text-[#0B7EA0]">{currentUser?.email || 'doctor@mediflow.ai'}</span>
                  </div>
                  <button
                    type="button"
                    onClick={handleSendResetOtp}
                    disabled={otpLoading}
                    className="inline-flex items-center gap-1.5 bg-[#0EA5C9] hover:bg-[#0B7EA0] text-white px-4 py-2 rounded-lg text-xs font-bold transition-all disabled:opacity-50 shrink-0 shadow-xs"
                  >
                    {otpLoading ? (
                      <RotateCcw className="w-3.5 h-3.5 animate-spin" />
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
                    className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#0EA5C9] focus:ring-2 focus:ring-[#0EA5C9]/15 transition-all font-mono tracking-widest"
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
                        className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 pr-10 focus:outline-none focus:border-[#0EA5C9] focus:ring-2 focus:ring-[#0EA5C9]/15 transition-all"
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
                        className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 pr-10 focus:outline-none focus:border-[#0EA5C9] focus:ring-2 focus:ring-[#0EA5C9]/15 transition-all"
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
                    type="submit"
                    className="inline-flex items-center gap-2 bg-[#0EA5C9] hover:bg-[#0B7EA0] text-white px-5 py-2.5 rounded-xl text-xs font-bold transition-all shadow-sm"
                  >
                    Reset Password via OTP
                  </button>
                </div>
              </form>
            ) : (
              /* ── STANDARD CURRENT PASSWORD FORM ── */
              <form onSubmit={handlePasswordUpdate} className="space-y-4">
                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600">
                      Current Password
                    </label>
                    <button
                      type="button"
                      onClick={() => setShowOtpReset(true)}
                      className="text-[11px] font-bold text-[#0EA5C9] hover:underline"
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
                      className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 pr-10 focus:outline-none focus:border-[#0EA5C9] focus:ring-2 focus:ring-[#0EA5C9]/15 transition-all"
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
                        className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 pr-10 focus:outline-none focus:border-[#0EA5C9] focus:ring-2 focus:ring-[#0EA5C9]/15 transition-all"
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
                        className="w-full bg-white border border-slate-300 text-slate-800 text-sm rounded-xl px-3.5 py-2.5 pr-10 focus:outline-none focus:border-[#0EA5C9] focus:ring-2 focus:ring-[#0EA5C9]/15 transition-all"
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
                    type="submit"
                    className="inline-flex items-center gap-2 bg-slate-900 hover:bg-black text-white px-5 py-2.5 rounded-xl text-xs font-bold transition-all shadow-sm"
                  >
                    Update Password
                  </button>
                </div>
              </form>
            )}
          </div>

        </div>

      </div>
    </DoctorLayout>
  );
};

export default DoctorSettingsPage;
