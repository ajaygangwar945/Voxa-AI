import { useEffect, useState } from "react";
import { BarChart3, HelpCircle, Smile, TrendingUp } from "lucide-react";
import { api } from "../services/api";

export default function AnalyticsPage() {
  const [data, setData] = useState(null);

  useEffect(() => {
    api.getAnalytics().then(setData).catch(() => {});
  }, []);

  if (!data) {
    return <div className="text-sm text-slate-400">Loading analytics...</div>;
  }

  const kpis = [
    { label: "Total Calls", value: data.total_calls },
    { label: "Total Leads", value: data.total_leads },
    { label: "Hot Leads", value: data.hot_leads },
    { label: "Demos Booked", value: data.booked_appointments },
    { label: "Conversion Rate", value: `${data.conversion_rate}%` },
    { label: "Avg Lead Score", value: `${data.avg_lead_score}/100` },
  ];

  const totalSentiment =
    (data.sentiment_breakdown?.positive || 0) +
      (data.sentiment_breakdown?.neutral || 0) +
      (data.sentiment_breakdown?.negative || 0) || 1;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-2xl font-bold text-white">Sales & Conversation Analytics</h2>
        <p className="text-sm text-slate-400">
          Real-time funnel conversion, sentiment telemetry, and customer FAQ intelligence.
        </p>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
        {kpis.map((k) => (
          <div key={k.label} className="glass-panel p-4">
            <div className="text-xs text-slate-400">{k.label}</div>
            <div className="text-2xl font-bold text-white mt-1">{k.value}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Lead Tier Funnel */}
        <div className="glass-panel p-5 space-y-4">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-indigo-400" />
            Lead Qualification Breakdown
          </h3>
          {[
            { label: "Hot Leads", count: data.hot_leads, color: "bg-rose-500" },
            { label: "Warm Leads", count: data.warm_leads, color: "bg-amber-400" },
            { label: "Cold Leads", count: data.cold_leads, color: "bg-sky-400" },
          ].map((row) => {
            const pct = Math.round((row.count / Math.max(data.total_leads, 1)) * 100);
            return (
              <div key={row.label} className="space-y-1">
                <div className="flex justify-between text-xs text-slate-300">
                  <span>{row.label}</span>
                  <span>
                    {row.count} ({pct}%)
                  </span>
                </div>
                <div className="w-full h-2.5 rounded-full bg-slate-800 overflow-hidden">
                  <div className={`h-full ${row.color}`} style={{ width: `${pct}%` }} />
                </div>
              </div>
            );
          })}
        </div>

        {/* Sentiment Distribution */}
        <div className="glass-panel p-5 space-y-4">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <Smile className="w-4 h-4 text-emerald-400" />
            Customer Call Sentiment
          </h3>
          {[
            { key: "positive", label: "Positive", color: "bg-emerald-500" },
            { key: "neutral", label: "Neutral", color: "bg-slate-400" },
            { key: "negative", label: "Negative", color: "bg-rose-500" },
          ].map((item) => {
            const count = data.sentiment_breakdown?.[item.key] || 0;
            const pct = Math.round((count / totalSentiment) * 100);
            return (
              <div key={item.key} className="space-y-1">
                <div className="flex justify-between text-xs text-slate-300">
                  <span>{item.label}</span>
                  <span>
                    {count} ({pct}%)
                  </span>
                </div>
                <div className="w-full h-2.5 rounded-full bg-slate-800 overflow-hidden">
                  <div className={`h-full ${item.color}`} style={{ width: `${pct}%` }} />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Top FAQs */}
      <div className="glass-panel p-5 space-y-3">
        <h3 className="text-sm font-semibold text-white flex items-center gap-2">
          <HelpCircle className="w-4 h-4 text-cyan-400" />
          Frequently Asked Customer Questions
        </h3>
        {data.top_faqs?.length ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {data.top_faqs.map((faq, idx) => (
              <div
                key={idx}
                className="p-3 rounded-xl bg-slate-950/70 border border-slate-800 flex items-center justify-between text-xs"
              >
                <span className="text-slate-200">{faq.question}</span>
                <span className="px-2 py-0.5 rounded-md bg-indigo-500/20 text-indigo-300 font-semibold">
                  {faq.count}x
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-slate-400 flex items-center gap-2">
            <BarChart3 className="w-4 h-4" /> Complete more voice calls to surface recurring customer FAQs.
          </p>
        )}
      </div>
    </div>
  );
}
