import { useEffect, useState } from "react";
import { Check, Save } from "lucide-react";
import { api } from "../services/api";

export default function SettingsPage({ onSettingsUpdated }) {
  const [form, setForm] = useState(null);
  const [integrations, setIntegrations] = useState({});
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    api.getSettings().then((res) => {
      setForm(res.settings);
      setIntegrations(res.integrations || {});
    });
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    const res = await api.updateSettings(form);
    setForm(res.settings);
    setSaved(true);
    if (onSettingsUpdated) onSettingsUpdated(res.settings);
    setTimeout(() => setSaved(false), 2500);
  };

  if (!form) return <div className="text-sm text-slate-400">Loading settings...</div>;

  return (
    <div className="space-y-5 max-w-4xl">
      <div>
        <h2 className="text-2xl font-bold text-white">Agent & Integration Settings</h2>
        <p className="text-sm text-slate-400">
          Customize persona, greeting, voice synthesis cadence, and inspect live backend integrations.
        </p>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          { label: "Database", value: integrations.database_mode === "mongodb" ? "MongoDB" : "Local JSON" },
          { label: "Gemini LLM", value: integrations.gemini_connected ? "Connected" : "Fallback Mode" },
          { label: "Google Calendar", value: integrations.google_calendar_connected ? "Connected" : "Local Slots" },
          { label: "SMTP Email", value: integrations.smtp_connected ? "Connected" : "Simulated Log" },
        ].map((item) => (
          <div key={item.label} className="glass-panel p-3.5 text-xs">
            <div className="text-slate-400">{item.label}</div>
            <div className="text-slate-100 font-semibold mt-1">{item.value}</div>
          </div>
        ))}
      </div>

      <form onSubmit={handleSave} className="glass-panel p-6 space-y-4 text-sm">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="text-xs text-slate-400 block mb-1">Agent Name</label>
            <input
              type="text"
              value={form.agent_name}
              onChange={(e) => setForm({ ...form, agent_name: e.target.value })}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-white"
            />
          </div>
          <div>
            <label className="text-xs text-slate-400 block mb-1">Company Name</label>
            <input
              type="text"
              value={form.company_name}
              onChange={(e) => setForm({ ...form, company_name: e.target.value })}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-white"
            />
          </div>
        </div>

        <div>
          <label className="text-xs text-slate-400 block mb-1">Opening Greeting</label>
          <textarea
            rows={2}
            value={form.greeting}
            onChange={(e) => setForm({ ...form, greeting: e.target.value })}
            className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-white"
          />
        </div>

        <div>
          <label className="text-xs text-slate-400 block mb-1">System Instructions</label>
          <textarea
            rows={3}
            value={form.system_instructions}
            onChange={(e) => setForm({ ...form, system_instructions: e.target.value })}
            className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-white"
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="text-xs text-slate-400 block mb-1">Tone</label>
            <select
              value={form.tone}
              onChange={(e) => setForm({ ...form, tone: e.target.value })}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-white"
            >
              <option value="consultative">Consultative</option>
              <option value="friendly">Friendly</option>
              <option value="executive">Executive</option>
            </select>
          </div>
          <div>
            <label className="text-xs text-slate-400 block mb-1">
              Voice Speed ({form.voice_rate}x)
            </label>
            <input
              type="range"
              min="0.7"
              max="1.4"
              step="0.05"
              value={form.voice_rate}
              onChange={(e) => setForm({ ...form, voice_rate: parseFloat(e.target.value) })}
              className="w-full mt-2"
            />
          </div>
          <div>
            <label className="text-xs text-slate-400 block mb-1">
              Voice Pitch ({form.voice_pitch})
            </label>
            <input
              type="range"
              min="0.7"
              max="1.4"
              step="0.05"
              value={form.voice_pitch}
              onChange={(e) => setForm({ ...form, voice_pitch: parseFloat(e.target.value) })}
              className="w-full mt-2"
            />
          </div>
        </div>

        <button
          type="submit"
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold transition"
        >
          {saved ? <Check className="w-4 h-4" /> : <Save className="w-4 h-4" />}
          {saved ? "Settings Saved" : "Save Configuration"}
        </button>
      </form>
    </div>
  );
}
