import {
  BarChart3,
  BookOpen,
  Calendar,
  History,
  Mic,
  Settings,
  Users,
  Sparkles,
} from "lucide-react";

const NAV_ITEMS = [
  { id: "voice", label: "Voice Agent", icon: Mic },
  { id: "crm", label: "CRM Pipeline", icon: Users },
  { id: "appointments", label: "Appointments", icon: Calendar },
  { id: "analytics", label: "Analytics", icon: BarChart3 },
  { id: "knowledge", label: "Knowledge Base", icon: BookOpen },
  { id: "history", label: "Call History", icon: History },
  { id: "settings", label: "Agent Settings", icon: Settings },
];

export default function Sidebar({ activePage, onNavigate, health }) {
  return (
    <aside className="w-64 shrink-0 border-r border-slate-800/90 bg-slate-950/90 flex flex-col justify-between p-4">
      <div>
        <div className="flex items-center gap-3 px-2 py-3 mb-6">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-400 flex items-center justify-center shadow-lg shadow-indigo-500/25">
            <Sparkles className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="font-bold text-base tracking-tight text-white">Voxa-AI</h1>
            <p className="text-xs text-slate-400">Autonomous Sales Agent</p>
          </div>
        </div>

        <nav className="space-y-1">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const active = activePage === id;
            return (
              <button
                key={id}
                onClick={() => onNavigate(id)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all ${
                  active
                    ? "bg-indigo-600/20 text-indigo-300 border border-indigo-500/30"
                    : "text-slate-400 hover:text-slate-200 hover:bg-slate-900/70"
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      <div className="p-3 rounded-xl bg-slate-900/80 border border-slate-800 text-xs space-y-1.5">
        <div className="flex items-center justify-between">
          <span className="text-slate-400">Backend API</span>
          <span
            className={`inline-flex items-center gap-1.5 font-medium ${
              health?.status === "ok" ? "text-emerald-400" : "text-amber-400"
            }`}
          >
            <span
              className={`w-2 h-2 rounded-full ${
                health?.status === "ok" ? "bg-emerald-400" : "bg-amber-400"
              }`}
            />
            {health?.status === "ok" ? "Online" : "Connecting"}
          </span>
        </div>
        <div className="flex items-center justify-between text-slate-400">
          <span>LLM Mode</span>
          <span className="text-slate-200">
            {health?.gemini_enabled ? "Gemini Live" : "Demo Fallback"}
          </span>
        </div>
        <div className="flex items-center justify-between text-slate-400">
          <span>Storage</span>
          <span className="text-slate-200">
            {health?.database_mode === "mongodb" ? "MongoDB" : "Local JSON"}
          </span>
        </div>
      </div>
    </aside>
  );
}
