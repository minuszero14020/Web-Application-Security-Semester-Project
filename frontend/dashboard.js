let currentUser = null;
let adminRoleDirectory = [];

async function loadProfile() {
  try {
    const res = await apiFetch("/users/me");
    currentUser = res.user;
    document.getElementById("userBanner").textContent = `${currentUser.full_name} — ${currentUser.role}`;
    document.getElementById("profFullName").value = currentUser.full_name || "";
    document.getElementById("profPhone").value = currentUser.phone || "";
    document.getElementById("profRole").value = currentUser.role || "";
    document.getElementById("patientAppointmentPanel").hidden = currentUser.role !== "patient";
    document.getElementById("clinicAppointmentsPanel").hidden = !["doctor", "admin"].includes(currentUser.role);
    document.getElementById("createRecordForm").hidden = currentUser.role === "patient";
    document.getElementById("uploadFileForm").hidden = currentUser.role === "patient";
    document.getElementById("adminPanel").hidden = currentUser.role !== "admin";
  } catch (err) {
    window.location.href = "index.html";
  }
}

async function loadDoctors(q = "") {
  const data = await apiFetch(`/doctors?q=${encodeURIComponent(q)}`);
  const ul = document.getElementById("doctorsList");
  ul.replaceChildren();
  data.doctors.forEach((doc) => {
    const li = document.createElement("li");
    li.className = "list-group-item px-0";
    li.textContent = `#${doc.id} ${doc.full_name} — ${doc.specialization || "General"} — ${doc.email}`;
    ul.appendChild(li);
  });
  if (q === "" && currentUser?.role === "patient") {
    const select = document.getElementById("apptDoctorId");
    const previousId = select.value;
    select.replaceChildren();
    const placeholder = new Option("Choose a doctor", "");
    placeholder.disabled = true;
    select.add(placeholder);
    data.doctors.forEach((doc) => {
      select.add(new Option(`${doc.full_name} — ${doc.specialization || "General"}`, doc.id));
    });
    if (previousId && data.doctors.some((doc) => String(doc.id) === previousId)) {
      select.value = previousId;
    } else {
      select.value = "";
    }
  }
}

async function loadAdminUsers() {
  const data = await apiFetch("/admin/users");
  adminRoleDirectory = data.users.filter((user) => user.id !== currentUser.id);
  const select = document.getElementById("adminRoleUser");
  select.replaceChildren();
  adminRoleDirectory.forEach((user) => {
    select.add(new Option(`${user.full_name} — ${user.username}`, user.id));
  });
  syncAdminRole();
  return data.users;
}

function syncAdminRole() {
  const user = adminRoleDirectory.find((item) => String(item.id) === document.getElementById("adminRoleUser").value);
  if (user) document.getElementById("adminRoleValue").value = user.role;
}

function showAdminTable(title, columns, rows) {
  const output = document.getElementById("adminOutput");
  output.replaceChildren();
  const heading = document.createElement("div");
  heading.className = "fw-semibold mb-2";
  heading.textContent = title;
  output.appendChild(heading);
  if (!rows.length) {
    const empty = document.createElement("div");
    empty.textContent = "No entries found.";
    output.appendChild(empty);
    return;
  }

  const wrapper = document.createElement("div");
  wrapper.className = "table-responsive";
  const table = document.createElement("table");
  table.className = "table table-sm table-striped align-middle mb-0";
  const head = document.createElement("thead");
  const headerRow = document.createElement("tr");
  columns.forEach(([label]) => {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = label;
    headerRow.appendChild(cell);
  });
  head.appendChild(headerRow);
  table.appendChild(head);
  const body = document.createElement("tbody");
  rows.forEach((item) => {
    const row = document.createElement("tr");
    columns.forEach(([, value]) => {
      const cell = document.createElement("td");
      cell.textContent = String(value(item) ?? "—");
      row.appendChild(cell);
    });
    body.appendChild(row);
  });
  table.appendChild(body);
  wrapper.appendChild(table);
  output.appendChild(wrapper);
}

async function displayRecord(recordId) {
  const data = await apiFetch(`/records/${recordId}`);
  const record = data.record;
  const output = document.getElementById("recordOutput");
  output.classList.remove("text-muted");
  output.replaceChildren();

  const title = document.createElement("div");
  title.className = "fw-semibold mb-2";
  title.textContent = `Medical Record #${record.id}`;
  output.appendChild(title);

  const details = [
    ["Patient", record.patient_name || `Patient #${record.patient_id}`],
    ["Doctor", record.doctor_name || `Doctor #${record.doctor_id}`],
    ["Appointment", `#${record.appointment_id}`],
    ["Diagnosis", record.diagnosis],
    ["Prescription", record.prescription],
    ["Created", record.created_at],
  ];
  details.forEach(([label, value]) => {
    const row = document.createElement("div");
    row.className = "mb-1";
    const name = document.createElement("strong");
    name.textContent = `${label}: `;
    row.append(name, document.createTextNode(String(value || "—")));
    output.appendChild(row);
  });

  const linksDiv = document.getElementById("recordFilesLinks");
  linksDiv.replaceChildren();
  (record.files || []).forEach((file) => {
    const link = document.createElement("a");
    link.href = `${API_BASE}/files/${file.id}`;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.className = "btn btn-outline-secondary btn-sm me-2 mb-1";
    link.textContent = `Open File #${file.id}: ${file.original_filename}`;
    linksDiv.appendChild(link);
  });
}

async function loadAppointments() {
  if (!["doctor", "admin"].includes(currentUser?.role)) return;
  const data = await apiFetch("/appointments");
  const tbody = document.getElementById("apptsTbody");
  tbody.replaceChildren();

  data.appointments.forEach((appt) => {
    const tr = document.createElement("tr");

    const tdId = document.createElement("td");
    tdId.textContent = appt.id;

    const tdPatient = document.createElement("td");
    tdPatient.textContent = `${appt.patient_name} #${appt.patient_id}`;

    const tdDoctor = document.createElement("td");
    tdDoctor.textContent = `${appt.doctor_name} #${appt.doctor_id}`;

    // Symptoms are plain text, including values saved by older builds.
    const tdSymptoms = document.createElement("td");
    tdSymptoms.textContent = appt.symptoms;

    const tdStatus = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = "badge bg-secondary";
    badge.textContent = appt.status;
    tdStatus.appendChild(badge);

    const tdActions = document.createElement("td");
    const next = appt.status === "REQUESTED" ? "CONFIRMED" :
      appt.status === "CONFIRMED" ? "COMPLETED" : null;
    if (next && ["doctor", "admin"].includes(currentUser?.role)) {
      const button = document.createElement("button");
      button.className = "btn btn-sm btn-outline-primary";
      button.textContent = next === "CONFIRMED" ? "Confirm" : "Complete";
      button.addEventListener("click", () => setStatus(appt.id, next));
      tdActions.appendChild(button);
    }

    tr.append(tdId, tdPatient, tdDoctor, tdSymptoms, tdStatus, tdActions);
    tbody.appendChild(tr);
  });
}

async function setStatus(apptId, status) {
  try {
    await apiFetch(`/appointments/${apptId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    showAlert("dashAlert", `Appointment #${apptId} updated to ${status}`, "success");
    await loadAppointments();
  } catch (err) {
    showAlert("dashAlert", err.message, "danger");
  }
}

document.getElementById("profileForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    await apiFetch("/users/me", {
      method: "PUT",
      body: JSON.stringify({
        full_name: document.getElementById("profFullName").value.trim(),
        phone: document.getElementById("profPhone").value.trim(),
      }),
    });
    showAlert("dashAlert", "Profile updated.", "success");
    await loadProfile();
  } catch (err) {
    showAlert("dashAlert", err.message, "danger");
  }
});

document.getElementById("docSearchBtn").addEventListener("click", () => {
  loadDoctors(document.getElementById("docSearchInput").value).catch((e) => showAlert("dashAlert", e.message, "danger"));
});

document.getElementById("apptForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    await apiFetch("/appointments", {
      method: "POST",
      body: JSON.stringify({
        doctor_id: Number(document.getElementById("apptDoctorId").value),
        appointment_date: document.getElementById("apptDate").value.trim(),
        symptoms: document.getElementById("apptSymptoms").value,
      }),
    });
    document.getElementById("apptSymptoms").value = "";
    showAlert("dashAlert", "Appointment requested.", "success");
  } catch (err) {
    showAlert("dashAlert", err.message, "danger");
  }
});

document.getElementById("refreshApptsBtn").addEventListener("click", () => {
  loadAppointments().catch((e) => showAlert("dashAlert", e.message, "danger"));
});

document.getElementById("viewRecordBtn").addEventListener("click", async () => {
  try {
    const recId = document.getElementById("viewRecordId").value;
    await displayRecord(recId);
  } catch (err) {
    showAlert("dashAlert", err.message, "danger");
  }
});

document.getElementById("createRecordForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const data = await apiFetch("/records", {
      method: "POST",
      body: JSON.stringify({
        appointment_id: Number(document.getElementById("recApptId").value),
        diagnosis: document.getElementById("recDiag").value.trim(),
        prescription: document.getElementById("recPresc").value.trim(),
        internal_notes: document.getElementById("recNotes").value.trim() || null,
      }),
    });
    document.getElementById("viewRecordId").value = data.record.id;
    await displayRecord(data.record.id);
    showAlert("dashAlert", `Medical record #${data.record.id} issued.`, "success");
    await loadAppointments();
  } catch (err) {
    showAlert("dashAlert", err.message, "danger");
  }
});

document.getElementById("uploadFileForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const recId = document.getElementById("uploadRecId").value;
    const fileInput = document.getElementById("uploadFileInput");
    const fd = new FormData();
    fd.append("file", fileInput.files[0]);
    const data = await apiFetch(`/records/${recId}/files`, {
      method: "POST",
      body: fd,
    });
    showAlert("dashAlert", `Uploaded file #${data.file.id}: ${data.file.original_filename}`, "success");
  } catch (err) {
    showAlert("dashAlert", err.message, "danger");
  }
});

document.getElementById("loadAdminUsersBtn").addEventListener("click", async () => {
  try {
    const users = await loadAdminUsers();
    showAdminTable("Users", [
      ["ID", (user) => user.id],
      ["Name", (user) => user.full_name],
      ["Username", (user) => user.username],
      ["Role", (user) => user.role],
      ["Email", (user) => user.email],
      ["Phone", (user) => user.phone],
    ], users);
  } catch (err) {
    showAlert("dashAlert", err.message, "danger");
  }
});

document.getElementById("adminRoleUser").addEventListener("change", syncAdminRole);

document.getElementById("changeRoleBtn").addEventListener("click", async () => {
  const userId = document.getElementById("adminRoleUser").value;
  const role = document.getElementById("adminRoleValue").value;
  if (!userId) return;
  try {
    const data = await apiFetch(`/admin/users/${userId}/role`, {
      method: "PATCH",
      body: JSON.stringify({ role }),
    });
    await loadAdminUsers();
    showAlert("dashAlert", `Role updated to ${data.user.role}.`, "success");
  } catch (err) {
    showAlert("dashAlert", err.message, "danger");
  }
});

document.getElementById("loadAuditLogsBtn").addEventListener("click", async () => {
  try {
    const data = await apiFetch("/admin/audit-logs");
    showAdminTable("Audit Logs", [
      ["Time", (log) => log.created_at],
      ["User", (log) => log.username || `User #${log.user_id}`],
      ["Action", (log) => log.action],
      ["Target", (log) => [log.target_type, log.target_id].filter(Boolean).join(" #")],
      ["Details", (log) => log.details],
      ["IP Address", (log) => log.ip_address],
    ], data.audit_logs);
  } catch (err) {
    showAlert("dashAlert", err.message, "danger");
  }
});

document.getElementById("logoutBtn").addEventListener("click", async () => {
  await apiFetch("/auth/logout", { method: "POST" });
  window.location.href = "index.html";
});

(async function init() {
  await loadProfile();
  if (currentUser?.role === "admin") {
    loadAdminUsers().catch((e) => showAlert("dashAlert", e.message, "danger"));
  }
  await Promise.all([loadDoctors(""), loadAppointments()]);
})();
