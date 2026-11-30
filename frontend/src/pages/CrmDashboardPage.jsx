import { useEffect, useState } from "react";
import { RefreshCw, Search, Users } from "lucide-react";
import { api } from "../services/api";

const TIERS = ["", "Hot", "Warm", "Cold"];
const STATUSES = ["New", "Contacted", "Qualified", "Demo Booked", "Closed", "Lost"];

export default function CrmDashboardPage() {
  const [leads, setLeads] = useState([]);
  const [tierFilter, setTierFilter] = useState("");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadLeads = async () => {
    setLoading(true);
    try {
      const data = await api.getLeads(tierFilter);
      setLeads(data.leads || []);
      if (data.leads?.length && !selected) {
        setSelected(data.leads[0]);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadLeads();
  }, [tierFilter]);

  const handleStatusChange = async (leadId, newStatus) => {
    const res = await api.updateLead(leadId, { status: newStatus });
    setLeads((prev) => prev.map((l) => (l.id === leadId ? res.lead : l)));
    if (selected?.id === leadId) setSelected(res.lead);
  };

  const filtered = leads.filter((l) => {
    const q = query.toLowerCase();
    return (
      !q ||
      (l.name || "").toLowerCase().includes(q) ||
      (l.email || "").toLowerCase().includes(q) ||
      (l.requirements || "").toLowerCase().includes(q)
    );
  });

  const badgeForTier = (tier) => {
    if (tier === "Hot") return "bg-rose-500/20 text-rose-300 border-rose-500/40";
    if (tier === "Warm") return "bg-amber-500/20 text-amber-300 border-amber-500/40";
    return "bg-sky-500/20 text-sky-300 border-sky-500/40";
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white">CRM Lead Pipeline</h2>
          <p className="text-sm text-slate-400">
            Every voice conversation automatically creates, scores, and updates leads here.
          </p>
        </div>
        <button
          onClick={loadLeads}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-sm text-slate-200 transition"
        >
          <RefreshCw className="w-4 h-4" />
          Refresh
        </button>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-2">
          {TIERS.map((t) => (
            <button
              key={t || "all"}
              onClick={() => setTierFilter(t)}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold border transition ${
                tierFilter === t
                  ? "bg-indigo-600/30 border-indigo-500 text-indigo-200"
                  : "bg-slate-900 border-slate-800 text-slate-400 hover:text-slate-200"
              }`}
            >
              {t || "All Tiers"}
            </button>
          ))}
        </div>
        <div className="relative w-72">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search name, email, or need..."
            className="w-full bg-slate-900 border border-slate-800 rounded-xl pl-9 pr-3 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8 glass-panel overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-950/70 text-xs uppercase text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">Budget</th>
                  <th className="px-4 py-3">Score</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80">
                {loading ? (
                  <tr>
                    <td colSpan={4} className="px-4 py-8 text-center text-slate-400">
                      Loading CRM leads...
                    </td>
                  </tr>
                ) : filtered.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-4 py-8 text-center text-slate-400">
                      No leads match this filter yet.
                    </td>
                  </tr>
                ) : (
                  filtered.map((lead) => (
                    <tr
                      key={lead.id}
                      onClick={() => setSelected(lead)}
                      className={`cursor-pointer hover:bg-slate-800/40 transition ${
                        selected?.id === lead.id ? "bg-indigo-950/30" : ""
                      }`}
                    >
                      <td className="px-4 py-3">
                        <div className="font-medium text-white">{lead.name}</div>
                        <div className="text-xs text-slate-400">{lead.email || "No email"}</div>
                      </td>
                      <td className="px-4 py-3 text-slate-300">
                        {lead.budget_inr ? `₹${lead.budget_inr.toLocaleString("en-IN")}` : "—"}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border ${badgeForTier(
                            lead.tier
                          )}`}
                        >
                          {lead.tier} ({lead.score})
                        </span>
                      </td>
                      <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                        <select
                          value={lead.status}
                          onChange={(e) => handleStatusChange(lead.id, e.target.value)}
                          className="bg-slate-950 border border-slate-700 rounded-lg px-2 py-1 text-xs text-slate-200"
                        >
                          {STATUSES.map((s) => (
                            <option key={s} value={s}>
                              {s}
                            </option>
                          ))}
                        </select>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="lg:col-span-4 glass-panel p-5 space-y-4">
          {selected ? (
            <>
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-indigo-500/20 border border-indigo-500/30 flex items-center justify-center text-indigo-300">
                  <Users className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-semibold text-white">{selected.name}</h3>
                  <p className="text-xs text-slate-400">{selected.company || selected.id}</p>
                </div>
              </div>
              <div className="text-xs space-y-2 border-t border-slate-800 pt-3">
                <div>
                  <span className="text-slate-400">Email:</span>{" "}
                  <span className="text-slate-200">{selected.email || "—"}</span>
                </div>
                <div>
                  <span className="text-slate-400">Timeline:</span>{" "}
                  <span className="text-slate-200">{selected.timeline || "—"}</span>
                </div>
                <div>
                  <span className="text-slate-400">Requirements:</span>{" "}
                  <p className="text-slate-200 mt-1">{selected.requirements || "—"}</p>
                </div>
              </div>
              <div className="border-t border-slate-800 pt-3 space-y-1.5">
                <div className="text-xs font-semibold text-slate-300">
                  Score Breakdown ({selected.score}/100)
                </div>
                {(selected.score_breakdown?.reasons || []).map((r, i) => (
                  <div key={i} className="text-xs text-emerald-300/90">
                    • {r}
                  </div>
                ))}
              </div>
            </>
          ) : (
            <p className="text-sm text-slate-400">Select a lead to inspect score details.</p>
          )}
        </div>
      </div>
    </div>
  );
}
