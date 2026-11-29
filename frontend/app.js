const API_BASE = "http://localhost:5000/api";

async function apiFetch(path, options = {}) {
  const fetchOptions = {
    credentials: "include",
    ...options,
    headers: {
      ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(options.headers || {}),
    },
  };

  const response = await fetch(`${API_BASE}${path}`, fetchOptions);
  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const errMsg = typeof data === "object" && data.error ? data.error : `HTTP ${response.status}`;
    throw new Error(errMsg);
  }
  return data;
}

function showAlert(containerId, message, type = "info") {
  const el = document.getElementById(containerId);
  if (!el) return;
  el.innerHTML = `<div class="alert alert-${type} alert-dismissible fade show py-2" role="alert">
    <span>${String(message)}</span>
    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
  </div>`;
}

