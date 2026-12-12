const API_BASE = "http://localhost:5000/api";

let csrfToken = "";

async function apiFetch(path, options = {}) {
  const fetchOptions = {
    credentials: "include",
    ...options,
    headers: {
      ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(csrfToken && ["POST","PUT","PATCH","DELETE"].includes(options.method)
          ? {"X-CSRF-Token": csrfToken} : {}),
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
  if (data?.csrf_token) csrfToken = data.csrf_token;
  return data;
}

function showAlert(containerId, message, type = "info") {
  const el = document.getElementById(containerId);
  if (!el) return;
  el.textContent = String(message);
  const close = document.createElement("button");
  close.type = "button";
  close.className = "btn-close";
  close.setAttribute("aria-label", "Close");
  close.addEventListener("click", () => { el.replaceChildren(); el.className = ""; });
  el.appendChild(close);
  el.setAttribute("role", "alert");
  el.className = `alert alert-dismissible py-2 alert-${["success", "danger", "warning", "info"].includes(type) ? type : "info"}`;
}

