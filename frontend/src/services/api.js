const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");

async function request(path, options = {}) {
  const token = localStorage.getItem("voxa_token");
  const headers = { ...(options.headers || {}) };
  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  health: () => request("/health"),

  // CRM & Analytics
  getLeads: (tier = "", status = "") => {
    const params = new URLSearchParams();
    if (tier) params.set("tier", tier);
    if (status) params.set("status", status);
    const qs = params.toString();
    return request(`/api/leads${qs ? `?${qs}` : ""}`);
  },
  updateLead: (leadId, payload) =>
    request(`/api/leads/${leadId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  getCalls: () => request("/api/calls"),
  getAnalytics: () => request("/api/analytics"),
  getNotifications: () => request("/api/notifications"),

  // Appointments
  getAppointments: () => request("/api/appointments"),
  getSlots: (daysAhead = 5) => request(`/api/appointments/slots?days_ahead=${daysAhead}`),
  bookAppointment: (payload) =>
    request("/api/appointments/book", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  cancelAppointment: (apptId) =>
    request(`/api/appointments/${apptId}/cancel`, { method: "POST" }),

  // Knowledge Base
  getDocuments: () => request("/api/knowledge/documents"),
  uploadPdf: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/api/knowledge/upload", { method: "POST", body: form });
  },
  searchKnowledge: (q) => request(`/api/knowledge/search?q=${encodeURIComponent(q)}`),
  deleteDocument: (docId) => request(`/api/knowledge/${docId}`, { method: "DELETE" }),

  // Settings
  getSettings: () => request("/api/settings"),
  updateSettings: (payload) =>
    request("/api/settings", { method: "PUT", body: JSON.stringify(payload) }),
};
