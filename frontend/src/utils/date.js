/**
 * Calendar dates in the user's own time zone.
 * Do not use toISOString() for these: it converts to UTC, which in India is still
 * "yesterday" until 5:30 in the morning.
 */
export const toLocalDateString = (date) => {
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${date.getFullYear()}-${month}-${day}`;
};

export const getTodayString = () => toLocalDateString(new Date());

/** Parses "YYYY-MM-DD" as midnight local time instead of midnight UTC. */
export const parseLocalDate = (dateStr) => new Date(`${dateStr}T00:00:00`);
