/* Fetch wrappers for the configurator JSON API.
   Every call resolves to {status, body}; network failures throw. */

async function jsonFetch(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  let body = null;
  try {
    body = await response.json();
  } catch {
    body = { status: "error", detail: `Non-JSON response (HTTP ${response.status})` };
  }
  return { status: response.status, body };
}

export const getParameters = () => jsonFetch("/api/parameters/");

export const configure = (payload) =>
  jsonFetch("/api/configure/", { method: "POST", body: JSON.stringify(payload) });

export const optimise = (payload) =>
  jsonFetch("/api/optimise/", { method: "POST", body: JSON.stringify(payload) });

export const getJob = (jobId) => jsonFetch(`/api/jobs/${jobId}/`);

export const cancelJob = (jobId) =>
  jsonFetch(`/api/jobs/${jobId}/cancel/`, { method: "POST", body: "{}" });

export const getResults = (jobId) =>
  jsonFetch(`/api/results/?job=${encodeURIComponent(jobId)}`);
