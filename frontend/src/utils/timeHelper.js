/**
 * Utility helpers to standardise time and date formatting to user-friendly 12-hour AM/PM format.
 */

export const format12Hour = (timeStr) => {
  if (!timeStr) return '';
  const trimmed = String(timeStr).trim();
  if (trimmed.toLowerCase().includes('am') || trimmed.toLowerCase().includes('pm')) {
    return trimmed;
  }
  const parts = trimmed.split(':');
  if (parts.length < 2) return trimmed;
  
  let h = parseInt(parts[0], 10);
  if (isNaN(h)) return trimmed;
  const m = parts[1].slice(0, 2);
  const period = h >= 12 ? 'PM' : 'AM';
  h = h % 12;
  if (h === 0) h = 12;
  const hStr = h < 10 ? `0${h}` : `${h}`;
  return `${hStr}:${m} ${period}`;
};

export const formatTimeRange = (rangeStr) => {
  if (!rangeStr) return '';
  return rangeStr.replace(/\b(\d{1,2}):(\d{2})(?::\d{2})?\b/g, (match) => format12Hour(match));
};
