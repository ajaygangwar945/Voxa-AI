import { useState } from "react";
import {
  CalendarCheck,
  CheckCircle2,
  Cpu,
  Globe,
  Mic,
  MicOff,
  PhoneCall,
  PhoneOff,
  Send,
  ShieldAlert,
  Volume2,
} from "lucide-react";

const DEMO_PROMPTS = [
  "Hi, I need inventory management software for 2,000 products. My budget is ₹50,000 and we want to deploy this month.",
  "What does your Growth Plan include and does it support GST billing?",
  "My name is Arjun Verma, email arjun@vermatraders.in. Can we schedule a demo for the first available slot?",
  "Yes, please confirm and book the demo.",
];

export default function VoiceAgentPage({ agentSettings }) {
  const {
    speechSupported,
    callActive,
    callId,
    language,
    setLanguage,
    isListening,
    isSpeaking,
    isMuted,
    isProcessing,
    interimText,
    transcript,
    lead,
    sentiment,
    availableSlots,
    pendingSlot,
    bookedAppointment,
    confirmationRequired,
    ragHits,
    toolsLog,
    error,
    startCall,
    endCall,
    toggleMute,
    sendTextMessage,
    confirmSlotBooking,
  } = agentSettings.voiceHook;

  const [textInput, setTextInput] = useState("");
  const [confirmName, setConfirmName] = useState("");
  const [confirmEmail, setConfirmEmail] = useState("");

  const handleSend = (e) => {
    e.preventDefault();
    if (!textInput.trim()) return;
    sendTextMessage(textInput);
    setTextInput("");
  };

  const tierColor =
    lead?.tier === "Hot"
      ? "bg-rose-500/20 text-rose-300 border-rose-500/40"
      : lead?.tier === "Warm"
      ? "bg-amber-500/20 text-amber-300 border-amber-500/40"
      : "bg-sky-500/20 text-sky-300 border-sky-500/40";

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white">Real-Time AI Sales Voice Agent</h2>
          <p className="text-sm text-slate-400">
            Speak naturally or use text fallback. The agent qualifies leads, searches RAG docs, and books demos.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-sm">
            <Globe className="w-4 h-4 text-slate-400" />
            <select
              value={language}
              disabled={callActive}
              onChange={(e) => setLanguage(e.target.value)}
              className="bg-transparent text-slate-200 focus:outline-none"
            >
              <option value="en-IN" className="bg-slate-900">English (India)</option>
              <option value="en-US" className="bg-slate-900">English (US)</option>
              <option value="en-GB" className="bg-slate-900">English (UK)</option>
              <option value="hi-IN" className="bg-slate-900">Hindi (India)</option>
            </select>
          </div>

          {!callActive ? (
            <button
              onClick={() => startCall(language)}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-500 hover:from-indigo-500 hover:to-cyan-400 text-white font-semibold shadow-lg shadow-indigo-500/25 transition"
            >
              <PhoneCall className="w-4 h-4" />
              Talk to AI Sales Agent
            </button>
          ) : (
            <div className="flex items-center gap-2">
              <button
                onClick={toggleMute}
                className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border text-sm font-medium transition ${
                  isMuted
                    ? "bg-amber-500/20 border-amber-500/40 text-amber-300"
                    : "bg-slate-800 border-slate-700 text-slate-200 hover:bg-slate-700"
                }`}
              >
                {isMuted ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                {isMuted ? "Unmute Mic" : "Mute Mic"}
              </button>
              <button
                onClick={endCall}
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white font-semibold transition"
              >
                <PhoneOff className="w-4 h-4" />
                End Call
              </button>
            </div>
          )}
        </div>
      </div>

      {/* AI Transparency & Speech Status Banner */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 rounded-xl bg-indigo-950/40 border border-indigo-500/25 text-xs text-indigo-200">
        <div className="flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-indigo-400 shrink-0" />
          <span>
            AI Disclosure: Customers are informed they are speaking with an AI sales advisor; transcripts & CRM records are saved on call activity.
          </span>
        </div>
        {!speechSupported && (
          <span className="text-amber-300 font-medium">
            Web Speech STT unavailable in this browser — use Chrome/Edge for mic or type below.
          </span>
        )}
      </div>

      {error && (
        <div className="px-4 py-3 rounded-xl bg-rose-950/50 border border-rose-500/40 text-sm text-rose-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left: Voice Console & Live Transcript */}
        <div className="lg:col-span-7 glass-panel p-5 flex flex-col h-[620px]">
          <div className="flex items-center justify-between pb-4 border-b border-slate-800">
            <div className="flex items-center gap-3">
              <div
                className={`w-12 h-12 rounded-full flex items-center justify-center border transition ${
                  isSpeaking
                    ? "bg-cyan-500/20 border-cyan-400 text-cyan-300 animate-voice-pulse"
                    : isListening
                    ? "bg-emerald-500/20 border-emerald-400 text-emerald-300 animate-voice-pulse"
                    : callActive
                    ? "bg-indigo-500/20 border-indigo-400 text-indigo-300"
                    : "bg-slate-800 border-slate-700 text-slate-400"
                }`}
              >
                {isSpeaking ? <Volume2 className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
              </div>
              <div>
                <div className="text-sm font-semibold text-white">
                  {!callActive
                    ? "Ready to Start Call"
                    : isSpeaking
                    ? "Agent Speaking (Mic paused for echo guard)"
                    : isProcessing
                    ? "Agent Thinking & Running Tools..."
                    : isListening
                    ? "Listening to Customer..."
                    : isMuted
                    ? "Microphone Muted (Text mode active)"
                    : "Call Connected"}
                </div>
                <div className="text-xs text-slate-400">
                  {callId ? `Call ID: ${callId}` : "Click 'Talk to AI Sales Agent' to connect WebSocket"}
                </div>
              </div>
            </div>
            {callActive && (
              <span className="px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                Live Session
              </span>
            )}
          </div>

          {/* Transcript stream */}
          <div className="flex-1 overflow-y-auto py-4 space-y-3 pr-1">
            {transcript.length === 0 && (
              <div className="h-full flex flex-col items-center justify-center text-center text-slate-400 px-6">
                <PhoneCall className="w-10 h-10 mb-3 text-slate-600" />
                <p className="text-sm font-medium text-slate-300">No active conversation yet</p>
                <p className="text-xs mt-1 max-w-md">
                  Start the call and speak naturally—or use the quick demo phrases below to test the full LangGraph qualification and booking pipeline.
                </p>
              </div>
            )}

            {transcript.map((msg) => (
              <div
                key={msg.id}
                className={`flex flex-col ${
                  msg.role === "customer" ? "items-end" : "items-start"
                }`}
              >
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
                    msg.role === "customer"
                      ? "bg-indigo-600 text-white rounded-br-sm"
                      : "bg-slate-800/90 text-slate-100 border border-slate-700/80 rounded-bl-sm"
                  }`}
                >
                  <div className="text-[11px] uppercase tracking-wider opacity-70 mb-1">
                    {msg.role === "customer" ? "Customer" : "AI Sales Agent"}
                  </div>
                  <p>{msg.text}</p>
                  {msg.tools_used?.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-2">
                      {msg.tools_used.map((tool, i) => (
                        <span
                          key={`${tool}_${i}`}
                          className="px-2 py-0.5 rounded-md bg-slate-950/70 border border-slate-700 text-[10px] font-mono text-cyan-300"
                        >
                          {tool}()
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}

            {interimText && (
              <div className="flex justify-end">
                <div className="max-w-[80%] rounded-2xl px-4 py-2 text-xs italic bg-indigo-950/60 border border-indigo-500/30 text-indigo-200">
                  Hearing: "{interimText}..."
                </div>
              </div>
            )}
          </div>

          {/* Demo quick prompts & text input */}
          <div className="pt-3 border-t border-slate-800 space-y-2.5">
            {callActive && (
              <div className="flex flex-wrap gap-1.5">
                {DEMO_PROMPTS.map((sample, idx) => (
                  <button
                    key={idx}
                    onClick={() => sendTextMessage(sample)}
                    className="text-[11px] px-2.5 py-1 rounded-lg bg-slate-800/80 hover:bg-slate-700 text-slate-300 border border-slate-700 transition truncate max-w-[260px]"
                    title={sample}
                  >
                    Demo Turn {idx + 1}: {sample}
                  </button>
                ))}
              </div>
            )}

            <form onSubmit={handleSend} className="flex gap-2">
              <input
                type="text"
                value={textInput}
                onChange={(e) => setTextInput(e.target.value)}
                disabled={!callActive}
                placeholder={
                  callActive
                    ? "Type a customer message (or speak into your microphone)..."
                    : "Start the call first to send messages..."
                }
                className="flex-1 bg-slate-950 border border-slate-800 rounded-xl px-4 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500 disabled:opacity-50"
              />
              <button
                type="submit"
                disabled={!callActive || !textInput.trim()}
                className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 text-white transition"
              >
                <Send className="w-4 h-4" />
              </button>
            </form>
          </div>
        </div>

        {/* Right: Live Agent Memory, Lead Score, RAG & Booking */}
        <div className="lg:col-span-5 space-y-4">
          {/* Live Lead Qualification */}
          <div className="glass-panel p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <Cpu className="w-4 h-4 text-indigo-400" />
                Live Lead Qualification & Memory
              </h3>
              <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border ${tierColor}`}>
                {lead ? `${lead.tier} Lead • ${lead.score}/100` : "Awaiting Call"}
              </span>
            </div>

            <div className="w-full h-2.5 rounded-full bg-slate-800 overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-sky-500 via-amber-400 to-rose-500 transition-all duration-500"
                style={{ width: `${lead?.score || 0}%` }}
              />
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-2.5 rounded-xl bg-slate-950/70 border border-slate-800">
                <div className="text-slate-400">Customer Name</div>
                <div className="text-slate-100 font-medium mt-0.5">
                  {lead?.name || "Not captured"}
                </div>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-950/70 border border-slate-800">
                <div className="text-slate-400">Email</div>
                <div className="text-slate-100 font-medium mt-0.5 truncate">
                  {lead?.email || "Not captured"}
                </div>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-950/70 border border-slate-800">
                <div className="text-slate-400">Budget (INR)</div>
                <div className="text-slate-100 font-medium mt-0.5">
                  {lead?.budget_inr ? `₹${lead.budget_inr.toLocaleString("en-IN")}` : "Not captured"}
                </div>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-950/70 border border-slate-800">
                <div className="text-slate-400">Timeline / Sentiment</div>
                <div className="text-slate-100 font-medium mt-0.5 capitalize">
                  {lead?.timeline || "Unknown"} • {sentiment}
                </div>
              </div>
              <div className="col-span-2 p-2.5 rounded-xl bg-slate-950/70 border border-slate-800">
                <div className="text-slate-400">Captured Requirements</div>
                <div className="text-slate-100 mt-0.5">
                  {lead?.requirements || "Listening for customer needs..."}
                </div>
              </div>
            </div>
          </div>

          {/* Appointment Confirmation / Booking Card */}
          <div className="glass-panel p-5 space-y-3">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <CalendarCheck className="w-4 h-4 text-cyan-400" />
              Appointment Automation
            </h3>

            {bookedAppointment ? (
              <div className="p-3.5 rounded-xl bg-emerald-950/40 border border-emerald-500/40 text-xs space-y-1">
                <div className="flex items-center gap-2 text-emerald-300 font-semibold">
                  <CheckCircle2 className="w-4 h-4" />
                  Demo Booked & Synced to CRM
                </div>
                <p className="text-slate-200">
                  {bookedAppointment.date} • {bookedAppointment.start_time} – {bookedAppointment.end_time}
                </p>
                <p className="text-slate-400">
                  Confirmation logged for {bookedAppointment.customer_email}
                </p>
              </div>
            ) : pendingSlot && confirmationRequired ? (
              <div className="p-3.5 rounded-xl bg-amber-950/30 border border-amber-500/40 space-y-2.5 text-xs">
                <div className="text-amber-200 font-semibold">
                  Confirmation Gate: {pendingSlot.date} at {pendingSlot.start_time}
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="text"
                    placeholder={lead?.name && lead.name !== "Anonymous Prospect" ? lead.name : "Customer Name"}
                    value={confirmName}
                    onChange={(e) => setConfirmName(e.target.value)}
                    className="bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-white"
                  />
                  <input
                    type="email"
                    placeholder={lead?.email || "Customer Email"}
                    value={confirmEmail}
                    onChange={(e) => setConfirmEmail(e.target.value)}
                    className="bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-white"
                  />
                </div>
                <button
                  onClick={() =>
                    confirmSlotBooking(
                      pendingSlot.slot_id,
                      confirmName || (lead?.name !== "Anonymous Prospect" ? lead?.name : ""),
                      confirmEmail || lead?.email || ""
                    )
                  }
                  className="w-full py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold transition"
                >
                  Confirm & Book Appointment
                </button>
              </div>
            ) : availableSlots.length > 0 ? (
              <div className="space-y-1.5">
                <div className="text-xs text-slate-400">Next Available Slots:</div>
                <div className="grid grid-cols-2 gap-2">
                  {availableSlots.slice(0, 4).map((slot) => (
                    <button
                      key={slot.slot_id}
                      disabled={!callActive}
                      onClick={() =>
                        sendTextMessage(`Let's book the slot on ${slot.date} at ${slot.start_time}`)
                      }
                      className="text-left p-2 rounded-xl bg-slate-950/70 hover:bg-slate-800 border border-slate-800 text-xs transition disabled:opacity-50"
                    >
                      <div className="text-slate-200 font-medium">{slot.date}</div>
                      <div className="text-cyan-300">{slot.start_time}</div>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-400">
                Available slots appear once a call begins or the customer expresses demo interest.
              </p>
            )}
          </div>

          {/* RAG Context Hits */}
          <div className="glass-panel p-4 space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-white">RAG Knowledge Retrieved</span>
              <span className="text-slate-400">{toolsLog.length} tool calls</span>
            </div>
            {ragHits.length > 0 ? (
              <div className="space-y-1.5 max-h-32 overflow-y-auto">
                {ragHits.map((hit) => (
                  <div
                    key={hit.chunk_id}
                    className="p-2 rounded-lg bg-slate-950/70 border border-slate-800 text-[11px] text-slate-300"
                  >
                    <div className="text-indigo-300 font-medium mb-0.5">
                      {hit.filename} (p.{hit.page}) • score {hit.score}
                    </div>
                    <p className="line-clamp-2">{hit.content}</p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">
                Product documentation snippets retrieved during the conversation appear here.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
