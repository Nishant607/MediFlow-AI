/** Returns the first readable message from an API error, or the fallback. */
export const getApiError = (err, fallback) => {
  if (!err.response) return 'Could not reach the server. Please try again in a moment.';
  if (err.response.status >= 500) return fallback;

  let detail = err.response.data?.detail ?? err.response.data;
  while (detail && typeof detail === 'object') {
    detail = Object.values(detail)[0];
  }
  return typeof detail === 'string' && detail ? detail : fallback;
};
