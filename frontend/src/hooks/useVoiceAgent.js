import { useCallback, useEffect, useRef, useState } from "react";

export function useVoiceAgent({ voiceRate = 1.0, voicePitch = 1.0 } = {}) {
  const [callActive, setCallActive] = useState(false);
  const [callId, setCallId] = useState(null);
  const [leadId, setLeadId] = useState(null);
  const [language, setLanguage] = useState("en-IN");
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [interimText, setInterimText] = useState("");
  const [transcript, setTranscript] = useState([]);
  const [lead, setLead] = useState(null);
  const [sentiment, setSentiment] = useState("neutral");
  const [availableSlots, setAvailableSlots] = useState([]);
  const [pendingSlot, setPendingSlot] = useState(null);
  const [bookedAppointment, setBookedAppointment] = useState(null);
  const [confirmationRequired, setConfirmationRequired] = useState(false);
  const [ragHits, setRagHits] = useState([]);
  const [toolsLog, setToolsLog] = useState([]);
  const [error, setError] = useState("");

  const wsRef = useRef(null);
  const recognitionRef = useRef(null);
  const callActiveRef = useRef(false);
  const isMutedRef = useRef(false);
  const isSpeakingRef = useRef(false);
  const langRef = useRef("en-IN");

  useEffect(() => {
    isMutedRef.current = isMuted;
  }, [isMuted]);

  useEffect(() => {
    langRef.current = language;
  }, [language]);

  const speechSupported =
    typeof window !== "undefined" &&
    Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);

  const stopRecognition = useCallback(() => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.onend = null;
        recognitionRef.current.stop();
      } catch {
        // Ignore stop race
      }
      recognitionRef.current = null;
    }
    setIsListening(false);
  }, []);

  const startRecognition = useCallback(() => {
    if (!speechSupported || !callActiveRef.current || isMutedRef.current || isSpeakingRef.current) {
      return;
    }
    if (recognitionRef.current) return;

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const rec = new SpeechRecognition();
    rec.lang = langRef.current;
    rec.continuous = true;
    rec.interimResults = true;

    rec.onstart = () => setIsListening(true);

    rec.onresult = (event) => {
      let interim = "";
      let finalChunk = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const piece = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalChunk += piece;
        } else {
          interim += piece;
        }
      }
      setInterimText(interim.trim());
      if (finalChunk.trim() && wsRef.current?.readyState === WebSocket.OPEN) {
        const text = finalChunk.trim();
        setInterimText("");
        setTranscript((prev) => [
          ...prev,
          { id: `u_${Date.now()}`, role: "customer", text, timestamp: new Date().toISOString() },
        ]);
        setIsProcessing(true);
        wsRef.current.send(
          JSON.stringify({ type: "customer_message", text, language: langRef.current })
        );
      }
    };

    rec.onerror = (evt) => {
      if (evt.error === "not-allowed") {
        setError("Microphone permission denied. You can still type messages below.");
        setIsMuted(true);
      }
    };

    rec.onend = () => {
      recognitionRef.current = null;
      setIsListening(false);
      if (callActiveRef.current && !isMutedRef.current && !isSpeakingRef.current) {
        setTimeout(() => startRecognition(), 250);
      }
    };

    recognitionRef.current = rec;
    try {
      rec.start();
    } catch {
      recognitionRef.current = null;
    }
  }, [speechSupported]);

  const speakText = useCallback(
    (text) => {
      if (typeof window === "undefined" || !("speechSynthesis" in window) || !text) {
        startRecognition();
        return;
      }
      window.speechSynthesis.cancel();
      // Echo prevention: pause STT while agent speaks
      isSpeakingRef.current = true;
      setIsSpeaking(true);
      stopRecognition();

      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = langRef.current;
      utterance.rate = voiceRate;
      utterance.pitch = voicePitch;

      const finishSpeech = () => {
        isSpeakingRef.current = false;
        setIsSpeaking(false);
        if (callActiveRef.current && !isMutedRef.current) {
          startRecognition();
        }
      };

      utterance.onend = finishSpeech;
      utterance.onerror = finishSpeech;
      window.speechSynthesis.speak(utterance);
    },
    [startRecognition, stopRecognition, voicePitch, voiceRate]
  );

  const startCall = useCallback(
    (selectedLang = language) => {
      setError("");
      setLanguage(selectedLang);
      langRef.current = selectedLang;

      const newCallId = `call_${Date.now().toString(36)}`;
      setCallId(newCallId);
      setTranscript([]);
      setToolsLog([]);
      setPendingSlot(null);
      setBookedAppointment(null);
      setConfirmationRequired(false);
      setRagHits([]);

      const envWsUrl = (import.meta.env.VITE_WS_URL || "").replace(/\/+$/, "");
      const envApiUrl = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");
      let wsBase = envWsUrl;
      if (!wsBase && envApiUrl) {
        wsBase = envApiUrl.replace(/^http:/, "ws:").replace(/^https:/, "wss:");
      }
      if (!wsBase) {
        const protocol = window.location.protocol === "https:" ? "wss" : "ws";
        wsBase = `${protocol}://${window.location.host}`;
      }
      const wsUrl = `${wsBase}/ws/voice/${newCallId}?language=${encodeURIComponent(
        selectedLang
      )}`;

      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        callActiveRef.current = true;
        setCallActive(true);
      };

      ws.onmessage = (evt) => {
        const data = JSON.parse(evt.data);
        setIsProcessing(false);

        if (data.type === "greeting") {
          setLeadId(data.lead_id);
          setLead(data.lead);
          setAvailableSlots(data.available_slots || []);
          setTranscript([
            {
              id: `a_${Date.now()}`,
              role: "agent",
              text: data.text,
              timestamp: new Date().toISOString(),
              tools_used: [],
            },
          ]);
          speakText(data.text);
        } else if (data.type === "agent_reply") {
          setLead(data.lead || null);
          if (data.sentiment) setSentiment(data.sentiment);
          if (data.available_slots) setAvailableSlots(data.available_slots);
          setPendingSlot(data.pending_slot || null);
          if (data.booked_appointment) setBookedAppointment(data.booked_appointment);
          setConfirmationRequired(Boolean(data.confirmation_required));
          if (data.rag_hits) setRagHits(data.rag_hits);
          if (data.tools_used?.length) {
            setToolsLog((prev) => [...prev, ...data.tools_used]);
          }
          setTranscript((prev) => [
            ...prev,
            {
              id: `a_${Date.now()}`,
              role: "agent",
              text: data.text,
              timestamp: new Date().toISOString(),
              tools_used: data.tools_used || [],
            },
          ]);
          speakText(data.text);
        } else if (data.type === "error") {
          setError(data.message || "Agent error occurred.");
        }
      };

      ws.onerror = () => {
        setError("WebSocket connection failed. Ensure FastAPI backend is running on port 8000.");
      };

      ws.onclose = () => {
        callActiveRef.current = false;
        setCallActive(false);
        stopRecognition();
      };
    },
    [language, speakText, stopRecognition]
  );

  const sendTextMessage = useCallback((text) => {
    const clean = text.trim();
    if (!clean || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
    setTranscript((prev) => [
      ...prev,
      { id: `u_${Date.now()}`, role: "customer", text: clean, timestamp: new Date().toISOString() },
    ]);
    setIsProcessing(true);
    wsRef.current.send(
      JSON.stringify({ type: "customer_message", text: clean, language: langRef.current })
    );
  }, []);

  const confirmSlotBooking = useCallback((slotId, customerName, customerEmail) => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
    setIsProcessing(true);
    wsRef.current.send(
      JSON.stringify({
        type: "confirm_booking",
        slot_id: slotId,
        customer_name: customerName,
        customer_email: customerEmail,
      })
    );
  }, []);

  const endCall = useCallback(() => {
    callActiveRef.current = false;
    setCallActive(false);
    stopRecognition();
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    isSpeakingRef.current = false;
    setIsSpeaking(false);
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "end_call" }));
      wsRef.current.close();
    }
    wsRef.current = null;
  }, [stopRecognition]);

  const toggleMute = useCallback(() => {
    setIsMuted((prev) => {
      const next = !prev;
      isMutedRef.current = next;
      if (next) {
        stopRecognition();
      } else if (callActiveRef.current && !isSpeakingRef.current) {
        startRecognition();
      }
      return next;
    });
  }, [startRecognition, stopRecognition]);

  useEffect(() => {
    return () => {
      stopRecognition();
      if (wsRef.current) wsRef.current.close();
    };
  }, [stopRecognition]);

  return {
    speechSupported,
    callActive,
    callId,
    leadId,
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
  };
}
