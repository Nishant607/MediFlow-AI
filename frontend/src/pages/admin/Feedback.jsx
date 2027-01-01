import React, { useState, useEffect, useMemo } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  MessageSquare,
  Star,
  HeartHandshake,
  AlertCircle,
  Search,
  Filter,
  CheckCircle2,
  Clock,
  Reply,
  X,
  FileSpreadsheet,
  Printer,
  RefreshCw,
  Loader2,
} from 'lucide-react';
import AdminLayout from '../../components/admin/AdminLayout';
import Skeleton from '../../components/common/Skeleton';
import EmptyState from '../../components/common/EmptyState';
import { getFeedbackList, respondToFeedback } from '../../api/appointmentsApi';
import { exportToCSV, printMedicalReport } from '../../utils/reportGenerator';
import { formatDoctorName } from '../../utils/nameHelper';
import { toLocalDateString } from '../../utils/date';

// Stat card with left accent border
const StatCard = ({ label, value, icon: Icon, borderColor, iconBg, iconColor, subtext }) => (
  <motion.div
    whileHover={{ y: -2 }}
    transition={{ duration: 0.18 }}
    className="bg-white rounded-2xl border border-slate-200/80 shadow-sm hover:shadow-md p-5 flex items-center gap-4 relative overflow-hidden transition-all"
  >
    <div className={`absolute left-0 top-0 bottom-0 w-1 rounded-l-2xl ${borderColor}`} />
    <div className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${iconBg}`}>
      <Icon className={`w-5 h-5 ${iconColor}`} />
    </div>
    <div className="min-w-0 flex-1">
      <p className="text-2xl font-extrabold text-slate-900 leading-none mb-0.5">{value}</p>
      <p className="text-xs text-slate-500 font-medium">{label}</p>
      {subtext && <p className="text-[10px] text-slate-400 mt-1">{subtext}</p>}
    </div>
  </motion.div>
);

const formatReviewDate = (dateStr) => {
  if (!dateStr) return '—';
  try {
    return new Date(dateStr).toLocaleDateString('en-IN', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  } catch {
    return dateStr;
  }
};

const AdminFeedbackPage = () => {
  const [reviews, setReviews] = useState([]);
  const [summary, setSummary] = useState({
    average_rating: null,
    total_reviews: 0,
    satisfaction_rate: 0,
    open_grievances: 0,
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [ratingFilter, setRatingFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [selectedReview, setSelectedReview] = useState(null);
  const [adminReplyText, setAdminReplyText] = useState('');
  const [savingReply, setSavingReply] = useState(false);
  const [toastMessage, setToastMessage] = useState('');

  const triggerToast = (msg) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(''), 3500);
  };

  const fetchFeedback = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await getFeedbackList();
      setReviews(Array.isArray(data?.results) ? data.results : []);
      if (data?.summary) {
        setSummary(data.summary);
      }
    } catch (err) {
      console.error('Failed to fetch feedback', err);
      setError('Failed to load patient feedback. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchFeedback();
  }, []);

  // Derived filtered list
  const filteredReviews = useMemo(() => {
    const q = searchQuery.toLowerCase().trim();
    return reviews.filter((item) => {
      const patientName = (item.patient_name || '').toLowerCase();
      const doctorName = (item.doctor_name || '').toLowerCase();
      const deptName = (item.department_name || '').toLowerCase();
      const comment = (item.comment || '').toLowerCase();

      const matchesSearch =
        !q ||
        patientName.includes(q) ||
        doctorName.includes(q) ||
        deptName.includes(q) ||
        comment.includes(q);

      const matchesRating =
        ratingFilter === 'ALL'
          ? true
          : ratingFilter === 'CRITICAL'
          ? item.rating <= 2
          : item.rating === Number(ratingFilter);

      const matchesStatus =
        statusFilter === 'ALL' ? true : item.status === statusFilter;

      return matchesSearch && matchesRating && matchesStatus;
    });
  }, [reviews, searchQuery, ratingFilter, statusFilter]);

  /* ── Export Handlers ─────────────────────────────────────── */
  const handleExportPDF = () => {
    if (!reviews.length) return;
    const toExport = filteredReviews.length ? filteredReviews : reviews;
    const resolvedCount = reviews.filter((r) => r.status === 'RESOLVED').length;
    const criticalCount = reviews.filter((r) => r.rating <= 2).length;

    printMedicalReport({
      title: 'Patient Feedback & Ratings Report',
      subtitle: `Exported on ${new Date().toLocaleDateString('en-IN', {
        day: 'numeric',
        month: 'long',
        year: 'numeric',
      })}`,
      summaryCards: [
        { label: 'Total Reviews', value: summary.total_reviews },
        {
          label: 'Average Rating',
          value: summary.average_rating !== null ? `${summary.average_rating} / 5` : '—',
        },
        { label: 'Resolved', value: resolvedCount },
        { label: 'Critical (<=2★)', value: criticalCount },
      ],
      columns: ['Patient', 'Doctor', 'Department', 'Rating', 'Status', 'Date', 'Comment'],
      data: toExport.map((r) => [
        r.patient_name || 'Patient',
        formatDoctorName(r.doctor_name),
        r.department_name || 'General',
        `${r.rating} / 5`,
        r.status === 'RESOLVED' ? 'Resolved' : 'Under Review',
        formatReviewDate(r.created_at),
        (r.comment || 'No comment').slice(0, 80) + ((r.comment || '').length > 80 ? '…' : ''),
      ]),
      facilityName: 'MediFlow AI Hospital',
    });
  };

  const handleExportCSVFn = () => {
    if (!reviews.length) return;
    const toExport = filteredReviews.length ? filteredReviews : reviews;
    exportToCSV(
      `feedback_report_${toLocalDateString(new Date())}`,
      ['Patient Name', 'Doctor', 'Department', 'Rating (out of 5)', 'Status', 'Date', 'Comment', 'Admin Note'],
      toExport.map((r) => [
        r.patient_name || 'Patient',
        formatDoctorName(r.doctor_name),
        r.department_name || 'General',
        r.rating,
        r.status === 'RESOLVED' ? 'Resolved' : 'Under Review',
        formatReviewDate(r.created_at),
        r.comment || '',
        r.admin_note || '',
      ])
    );
  };

  const openModal = (review) => {
    setSelectedReview(review);
    setAdminReplyText(review.admin_note || '');
  };

  const handleResolveReview = async (id) => {
    setSavingReply(true);
    setError('');
    try {
      const res = await respondToFeedback(id, {
        admin_note: adminReplyText.trim(),
        status: 'RESOLVED',
      });
      const updated = res?.feedback;
      setReviews((prev) =>
        prev.map((r) =>
          r.id === id
            ? updated || { ...r, status: 'RESOLVED', admin_note: adminReplyText.trim() }
            : r
        )
      );
      setSummary((prev) => {
        const wasOpen = selectedReview?.status === 'UNDER_REVIEW';
        return {
          ...prev,
          open_grievances: wasOpen ? Math.max(0, (prev.open_grievances || 1) - 1) : prev.open_grievances,
        };
      });
      setSelectedReview(null);
      triggerToast('Review response saved & marked as resolved!');
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to save feedback response.');
    } finally {
      setSavingReply(false);
    }
  };

  return (
    <AdminLayout>
      <div className="p-4 sm:p-6 lg:p-8 space-y-8 max-w-[1400px]">
        {/* ── Page Header ──────────────────────────────────── */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h2 className="text-2xl font-bold text-slate-900 leading-tight">
              Feedback &amp; Reviews
            </h2>
            <p className="text-sm text-slate-500 mt-0.5">
              Live Patient Experience, Doctor Ratings &amp; Grievance Redressal
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={fetchFeedback}
              disabled={loading}
              className="inline-flex items-center gap-2 px-3.5 py-2 border border-slate-200 rounded-xl text-xs font-bold text-slate-600 bg-white hover:bg-slate-50 transition-colors shadow-sm disabled:opacity-40"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
            <button
              onClick={handleExportPDF}
              disabled={!reviews.length}
              className="inline-flex items-center gap-2 px-4 py-2 border border-slate-200 rounded-xl text-xs font-bold text-slate-700 bg-white hover:bg-slate-50 transition-colors shadow-sm disabled:opacity-40"
            >
              <Printer className="w-3.5 h-3.5" />
              Print PDF
            </button>
            <button
              onClick={handleExportCSVFn}
              disabled={!reviews.length}
              className="inline-flex items-center gap-2 px-4 py-2 bg-[#0EA5C9] rounded-xl text-xs font-bold text-white hover:bg-[#0B8BAA] transition-colors shadow-sm disabled:opacity-40"
            >
              <FileSpreadsheet className="w-3.5 h-3.5" />
              Export CSV
            </button>
          </div>
        </div>

        {/* Global Toast */}
        <AnimatePresence>
          {toastMessage && (
            <motion.div
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className="bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-3 rounded-xl text-sm font-semibold flex items-center gap-2.5 shadow-2xs"
            >
              <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
              <span>{toastMessage}</span>
            </motion.div>
          )}
        </AnimatePresence>

        {error && (
          <div className="bg-rose-50 border border-rose-200 text-rose-700 px-4 py-3 rounded-xl text-sm font-semibold flex items-center gap-2.5">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* ── 1. Top Stats Cards Row (100% Real DB Metrics) ──── */}
        <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
          <StatCard
            label="Average Rating"
            value={summary.average_rating !== null ? `${summary.average_rating} / 5.0` : '—'}
            icon={Star}
            borderColor="bg-amber-400"
            iconBg="bg-amber-50"
            iconColor="text-amber-500"
            subtext={`Based on ${summary.total_reviews} verified consultation(s)`}
          />
          <StatCard
            label="Total Reviews"
            value={summary.total_reviews}
            icon={MessageSquare}
            borderColor="bg-blue-500"
            iconBg="bg-blue-50"
            iconColor="text-blue-600"
            subtext="Completed patient consultations"
          />
          <StatCard
            label="Patient Satisfaction"
            value={summary.total_reviews > 0 ? `${summary.satisfaction_rate}%` : '—'}
            icon={HeartHandshake}
            borderColor="bg-emerald-500"
            iconBg="bg-emerald-50"
            iconColor="text-emerald-600"
            subtext="4★ & 5★ positive ratings"
          />
          <StatCard
            label="Open Grievances"
            value={summary.open_grievances}
            icon={AlertCircle}
            borderColor="bg-rose-500"
            iconBg="bg-rose-50"
            iconColor="text-rose-600"
            subtext="Pending admin review"
          />
        </div>

        {/* ── 2. Patient Reviews Table & Directory ─────────── */}
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
          {/* Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-4 p-4 sm:px-6 border-b border-slate-100">
            <div className="flex items-center gap-2 bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2 w-full sm:w-72">
              <Search className="w-4 h-4 text-slate-400 shrink-0" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search reviews, doctors, patients..."
                className="bg-transparent text-sm text-slate-700 placeholder:text-slate-400 focus:outline-none w-full"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <div className="flex items-center gap-1.5 text-xs text-slate-500 font-semibold">
                <Filter className="w-3.5 h-3.5 text-slate-400" />
                <span>Filter:</span>
              </div>
              <select
                value={ratingFilter}
                onChange={(e) => setRatingFilter(e.target.value)}
                className="px-3 py-1.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-bold text-slate-700 focus:outline-none"
              >
                <option value="ALL">All Ratings</option>
                <option value="5">5 Stars</option>
                <option value="4">4 Stars</option>
                <option value="3">3 Stars</option>
                <option value="CRITICAL">Critical (1-2 Stars)</option>
              </select>

              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="px-3 py-1.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-bold text-slate-700 focus:outline-none"
              >
                <option value="ALL">All Status</option>
                <option value="UNDER_REVIEW">Under Review</option>
                <option value="RESOLVED">Resolved</option>
              </select>
            </div>
          </div>

          {/* Table Body */}
          {loading ? (
            <div className="p-6 space-y-3">
              <Skeleton className="h-14 rounded-xl" />
              <Skeleton className="h-14 rounded-xl" />
              <Skeleton className="h-14 rounded-xl" />
            </div>
          ) : filteredReviews.length === 0 ? (
            <div className="p-8">
              <EmptyState
                icon={MessageSquare}
                title={reviews.length === 0 ? 'No patient feedback yet' : 'No matching feedback entries'}
                description={
                  reviews.length === 0
                    ? 'Once doctors complete consultations, patients receive an automatic prompt to rate their doctor and share feedback.'
                    : 'Try adjusting your search query or rating/status filters.'
                }
              />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs text-slate-600">
                <thead className="bg-slate-50 text-slate-500 uppercase font-bold text-[11px] border-b border-slate-200">
                  <tr>
                    <th className="px-6 py-4">Patient</th>
                    <th className="px-6 py-4">Specialty &amp; Doctor</th>
                    <th className="px-6 py-4">Rating</th>
                    <th className="px-6 py-4">Comment</th>
                    <th className="px-6 py-4">Date</th>
                    <th className="px-6 py-4">Status</th>
                    <th className="px-6 py-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredReviews.map((item) => (
                    <tr key={item.id} className="hover:bg-slate-50/80 transition-colors">
                      <td className="px-6 py-4 font-bold text-slate-800 whitespace-nowrap">
                        <div className="flex items-center gap-2.5">
                          <div className="w-7 h-7 rounded-full bg-slate-100 text-slate-700 flex items-center justify-center text-[11px] font-bold">
                            {(item.patient_name || 'P').charAt(0).toUpperCase()}
                          </div>
                          <span>{item.patient_name || 'Patient'}</span>
                        </div>
                      </td>

                      <td className="px-6 py-4 whitespace-nowrap">
                        <p className="font-bold text-slate-800">{item.department_name || 'General'}</p>
                        <p className="text-[11px] text-slate-400">{formatDoctorName(item.doctor_name)}</p>
                      </td>

                      <td className="px-6 py-4 whitespace-nowrap">
                        <div className="flex items-center gap-1 text-amber-500">
                          {[...Array(5)].map((_, i) => (
                            <Star
                              key={i}
                              className={`w-3.5 h-3.5 ${
                                i < item.rating ? 'fill-amber-400 text-amber-400' : 'text-slate-200'
                              }`}
                            />
                          ))}
                        </div>
                      </td>

                      <td className="px-6 py-4 max-w-xs">
                        <p className="text-slate-700 font-medium line-clamp-2 leading-relaxed">
                          {item.comment ? `"${item.comment}"` : <span className="text-slate-400 italic">No written comment</span>}
                        </p>
                        {item.admin_note && (
                          <span className="text-[10px] text-[#0EA5C9] font-bold block mt-1">
                            ✓ Admin note attached
                          </span>
                        )}
                      </td>

                      <td className="px-6 py-4 text-slate-400 whitespace-nowrap font-mono text-[11px]">
                        {formatReviewDate(item.created_at)}
                      </td>

                      <td className="px-6 py-4 whitespace-nowrap">
                        {item.status === 'RESOLVED' ? (
                          <span className="inline-flex items-center gap-1 bg-emerald-50 border border-emerald-200 text-emerald-700 text-[10px] px-2.5 py-1 rounded-full font-bold">
                            <CheckCircle2 className="w-3 h-3 text-emerald-600" />
                            Resolved
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 bg-amber-50 border border-amber-200 text-amber-700 text-[10px] px-2.5 py-1 rounded-full font-bold">
                            <Clock className="w-3 h-3 text-amber-600" />
                            Under Review
                          </span>
                        )}
                      </td>

                      <td className="px-6 py-4 text-right whitespace-nowrap">
                        <button
                          onClick={() => openModal(item)}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white border border-slate-200 hover:border-[#0EA5C9] text-[#0EA5C9] font-bold rounded-xl shadow-2xs hover:bg-sky-50/50 transition-colors"
                        >
                          <Reply className="w-3.5 h-3.5" />
                          Respond
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="p-4 border-t border-slate-100 text-xs text-slate-400 flex items-center justify-between">
            <span>Showing {filteredReviews.length} feedback entries</span>
            <span className="font-medium text-slate-500">Live MediFlow Patient Experience Log</span>
          </div>
        </div>

        {/* ── 3. Feedback Response Modal ────────────────────── */}
        <AnimatePresence>
          {selectedReview && (
            <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-xs">
              <motion.div
                initial={{ opacity: 0, scale: 0.95 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.95 }}
                className="bg-white rounded-2xl border border-slate-200 shadow-2xl p-6 w-full max-w-lg space-y-5"
              >
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-2.5">
                    <div className="w-8 h-8 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center">
                      <Star className="w-4 h-4 fill-amber-400 text-amber-400" />
                    </div>
                    <div>
                      <h3 className="text-base font-bold text-slate-900">
                        Review from {selectedReview.patient_name || 'Patient'}
                      </h3>
                      <p className="text-[11px] text-slate-400">
                        {selectedReview.department_name || 'General'} &bull; {formatDoctorName(selectedReview.doctor_name)}
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={() => setSelectedReview(null)}
                    disabled={savingReply}
                    className="p-1 rounded-lg hover:bg-slate-100 text-slate-400 hover:text-slate-600"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>

                <div className="space-y-4 text-xs">
                  <div className="p-4 bg-slate-50 rounded-xl border border-slate-200/80 space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-slate-700">Patient Comment</span>
                      <div className="flex items-center gap-0.5 text-amber-500">
                        {[...Array(selectedReview.rating)].map((_, i) => (
                          <Star key={i} className="w-3 h-3 fill-amber-400 text-amber-400" />
                        ))}
                      </div>
                    </div>
                    <p className="text-slate-600 italic leading-relaxed">
                      {selectedReview.comment ? `"${selectedReview.comment}"` : 'No written comment provided.'}
                    </p>
                  </div>

                  <div className="space-y-1.5">
                    <label className="font-bold text-slate-700 block">
                      Administrative Action / Redressal Note
                    </label>
                    <textarea
                      rows={3}
                      placeholder="Write response or action taken for the patient..."
                      value={adminReplyText}
                      onChange={(e) => setAdminReplyText(e.target.value)}
                      className="w-full px-3.5 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-slate-800 font-medium focus:bg-white focus:outline-none focus:border-[#0EA5C9]"
                    />
                  </div>
                </div>

                <div className="flex items-center justify-end gap-2.5 pt-2">
                  <button
                    type="button"
                    disabled={savingReply}
                    onClick={() => setSelectedReview(null)}
                    className="px-4 py-2 border border-slate-200 hover:bg-slate-50 text-slate-700 font-bold rounded-xl text-xs"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    disabled={savingReply}
                    onClick={() => handleResolveReview(selectedReview.id)}
                    className="px-5 py-2 bg-[#0EA5C9] hover:bg-[#0b8cb0] text-white font-bold rounded-xl text-xs shadow-xs inline-flex items-center gap-1.5 disabled:opacity-50"
                  >
                    {savingReply && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                    {savingReply ? 'Saving...' : 'Mark as Resolved'}
                  </button>
                </div>
              </motion.div>
            </div>
          )}
        </AnimatePresence>
      </div>
    </AdminLayout>
  );
};

export default AdminFeedbackPage;
