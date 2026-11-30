import { useEffect, useState } from "react";
import { Calendar, Clock, Mail, XCircle } from "lucide-react";
import { api } from "../services/api";

export default function AppointmentsPage() {
  const [appointments, setAppointments] = useState([]);
  const [slots, setSlots] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [leads, setLeads] = useState([]);
  const [form, setForm] = useState({
    lead_id: "",
    slot_id: "",
    customer_name: "",
    customer_email: "",
    topic: "CloudStock Pro Live Demo",
  });
  const [msg, setMsg] = useState("");

  const loadAll = async () => {
    const [aRes, sRes, nRes, lRes] = await Promise.all([
      api.getAppointments(),
      api.getSlots(5),
      api.getNotifications(),
      api.getLeads(),
    ]);
    setAppointments(aRes.appointments || []);
    const avail = (sRes.slots || []).filter((s) => s.available);
    setSlots(avail);
    setNotifications(nRes.notifications || []);
    setLeads(lRes.leads || []);
    if (avail.length && !form.slot_id) {
      setForm((f) => ({ ...f, slot_id: avail[0].slot_id }));
    }
    if (lRes.leads?.length && !form.lead_id) {
      const first = lRes.leads[0];
      setForm((f) => ({
        ...f,
        lead_id: first.id,
        customer_name: first.name,
        customer_email: first.email || "",
      }));
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleBook = async (e) => {
    e.preventDefault();
    setMsg("");
    try {
      await api.bookAppointment({ ...form, confirmed: true });
      setMsg("Appointment booked and confirmation email logged.");
      await loadAll();
    } catch (err) {
      setMsg(err.message);
    }
  };

  const handleCancel = async (id) => {
    await api.cancelAppointment(id);
    await loadAll();
  };

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-2xl font-bold text-white">Appointments & Calendar Automation</h2>
        <p className="text-sm text-slate-400">
          Conflict-checked demo bookings created by the AI agent or manually by sales reps.
        </p>
      </div>

      {msg && (
        <div className="px-4 py-2.5 rounded-xl bg-indigo-950/50 border border-indigo-500/40 text-sm text-indigo-200">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Booked Meetings */}
        <div className="lg:col-span-7 space-y-4">
          <div className="glass-panel p-5 space-y-3">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <Calendar className="w-4 h-4 text-cyan-400" />
              Scheduled Meetings ({appointments.length})
            </h3>
            {appointments.length === 0 ? (
              <p className="text-sm text-slate-400">
                No appointments booked yet. Complete a voice call or book a slot on the right.
              </p>
            ) : (
              <div className="space-y-2.5">
                {appointments.map((appt) => (
                  <div
                    key={appt.id}
                    className="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800 flex items-center justify-between gap-4"
                  >
                    <div>
                      <div className="text-sm font-semibold text-white">{appt.customer_name}</div>
                      <div className="text-xs text-slate-400">{appt.customer_email} • {appt.topic}</div>
                      <div className="text-xs text-cyan-300 mt-1">
                        {appt.date} • {appt.start_time} – {appt.end_time} ({appt.calendar_provider})
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-xs font-medium ${
                          appt.status === "confirmed"
                            ? "bg-emerald-500/20 text-emerald-300"
                            : "bg-slate-800 text-slate-400"
                        }`}
                      >
                        {appt.status}
                      </span>
                      {appt.status === "confirmed" && (
                        <button
                          onClick={() => handleCancel(appt.id)}
                          className="text-slate-400 hover:text-rose-400 transition"
                          title="Cancel booking"
                        >
                          <XCircle className="w-4 h-4" />
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Email Notification Audit Log */}
          <div className="glass-panel p-5 space-y-3">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <Mail className="w-4 h-4 text-indigo-400" />
              Email Notifications & Alerts ({notifications.length})
            </h3>
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {notifications.length === 0 ? (
                <p className="text-xs text-slate-400">No confirmation emails dispatched yet.</p>
              ) : (
                notifications.map((n) => (
                  <div key={n.id} className="p-3 rounded-xl bg-slate-950/70 border border-slate-800 text-xs">
                    <div className="flex justify-between text-slate-300 font-medium">
                      <span>{n.subject}</span>
                      <span className="text-emerald-300 uppercase">{n.status}</span>
                    </div>
                    <div className="text-slate-400 mt-0.5">To: {n.to_email}</div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Manual Slot Booking */}
        <div className="lg:col-span-5 glass-panel p-5 space-y-4 h-fit">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <Clock className="w-4 h-4 text-indigo-400" />
            Book Available Slot
          </h3>
          <form onSubmit={handleBook} className="space-y-3 text-sm">
            <div>
              <label className="text-xs text-slate-400 block mb-1">Lead</label>
              <select
                value={form.lead_id}
                onChange={(e) => {
                  const chosen = leads.find((l) => l.id === e.target.value);
                  setForm({
                    ...form,
                    lead_id: e.target.value,
                    customer_name: chosen?.name || form.customer_name,
                    customer_email: chosen?.email || form.customer_email,
                  });
                }}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-white"
              >
                {leads.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.name} ({l.tier})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs text-slate-400 block mb-1">Available Time Slot</label>
              <select
                value={form.slot_id}
                onChange={(e) => setForm({ ...form, slot_id: e.target.value })}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-white"
              >
                {slots.slice(0, 16).map((s) => (
                  <option key={s.slot_id} value={s.slot_id}>
                    {s.date} — {s.start_time}
                  </option>
                ))}
              </select>
            </div>
            <input
              type="text"
              required
              placeholder="Customer Name"
              value={form.customer_name}
              onChange={(e) => setForm({ ...form, customer_name: e.target.value })}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-white"
            />
            <input
              type="email"
              required
              placeholder="Customer Email"
              value={form.customer_email}
              onChange={(e) => setForm({ ...form, customer_email: e.target.value })}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-white"
            />
            <button
              type="submit"
              className="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold transition"
            >
              Confirm & Book Demo
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
