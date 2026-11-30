import { useEffect, useState } from "react";
import { ChevronDown, ChevronUp, History } from "lucide-react";
import { api } from "../services/api";

export default function CallHistoryPage() {
  const [calls, setCalls] = useState([]);
  const [openId, setOpenId] = useState(null);

  useEffect(() => {
    api.getCalls().then((res) => {
      const list = res.calls || [];
      setCalls(list);
      if (list.length) setOpenId(list[0].call_id);
    });
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-2xl font-bold text-white">Call History & AI Summaries</h2>
        <p className="text-sm text-slate-400">
          Review full call transcripts, sentiment analysis, AI summaries, and next follow-up actions.
        </p>
      </div>

      <div className="space-y-3">
        {calls.map((c) => {
          const isOpen = openId === c.call_id;
          return (
            <div key={c.call_id} className="glass-panel p-4 space-y-3">
              <div
                onClick={() => setOpenId(isOpen ? null : c.call_id)}
                className="flex flex-wrap items-center justify-between gap-3 cursor-pointer"
              >
                <div className="flex items-center gap-3">
                  <History className="w-5 h-5 text-indigo-400" />
                  <div>
                    <div className="text-sm font-semibold text-white">
                      {c.call_id} • {c.lead_tier_snapshot} ({c.lead_score_snapshot}/100)
                    </div>
                    <div className="text-xs text-slate-400">
                      {c.language} • {c.duration_sec}s • Sentiment: {c.sentiment}
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="px-2.5 py-0.5 rounded-full text-xs bg-slate-800 text-slate-300">
                    {c.transcript?.length || 0} turns
                  </span>
                  {isOpen ? (
                    <ChevronUp className="w-4 h-4 text-slate-400" />
                  ) : (
                    <ChevronDown className="w-4 h-4 text-slate-400" />
                  )}
                </div>
              </div>

              {c.summary && (
                <div className="p-3 rounded-xl bg-slate-950/70 border border-slate-800 text-xs space-y-1">
                  <div className="text-cyan-300 font-semibold">AI Call Summary</div>
                  <p className="text-slate-200">{c.summary}</p>
                  {c.next_action && (
                    <p className="text-emerald-300 pt-1">Next Action: {c.next_action}</p>
                  )}
                </div>
              )}

              {isOpen && (
                <div className="space-y-2 border-t border-slate-800 pt-3">
                  {(c.transcript || []).map((m) => (
                    <div key={m.id} className="text-xs flex gap-2">
                      <span
                        className={`font-semibold uppercase w-20 shrink-0 ${
                          m.role === "customer" ? "text-indigo-300" : "text-cyan-300"
                        }`}
                      >
                        {m.role}:
                      </span>
                      <span className="text-slate-300">{m.text}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
