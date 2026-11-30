import { useEffect, useState } from "react";
import Sidebar from "./components/Sidebar";
import { useVoiceAgent } from "./hooks/useVoiceAgent";
import AnalyticsPage from "./pages/AnalyticsPage";
import AppointmentsPage from "./pages/AppointmentsPage";
import CallHistoryPage from "./pages/CallHistoryPage";
import CrmDashboardPage from "./pages/CrmDashboardPage";
import KnowledgeBasePage from "./pages/KnowledgeBasePage";
import SettingsPage from "./pages/SettingsPage";
import VoiceAgentPage from "./pages/VoiceAgentPage";
import { api } from "./services/api";

export default function App() {
  const [activePage, setActivePage] = useState("voice");
  const [health, setHealth] = useState(null);
  const [settings, setSettings] = useState({ voice_rate: 1.0, voice_pitch: 1.0 });

  const voiceHook = useVoiceAgent({
    voiceRate: settings.voice_rate,
    voicePitch: settings.voice_pitch,
  });

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth({ status: "offline" }));
    api
      .getSettings()
      .then((res) => {
        if (res.settings) setSettings(res.settings);
      })
      .catch(() => {});
  }, []);

  return (
    <div className="min-h-screen flex bg-slate-950 text-slate-100">
      <Sidebar activePage={activePage} onNavigate={setActivePage} health={health} />
      <main className="flex-1 p-6 md:p-8 overflow-y-auto">
        {activePage === "voice" && <VoiceAgentPage agentSettings={{ settings, voiceHook }} />}
        {activePage === "crm" && <CrmDashboardPage />}
        {activePage === "appointments" && <AppointmentsPage />}
        {activePage === "analytics" && <AnalyticsPage />}
        {activePage === "knowledge" && <KnowledgeBasePage />}
        {activePage === "history" && <CallHistoryPage />}
        {activePage === "settings" && <SettingsPage onSettingsUpdated={setSettings} />}
      </main>
    </div>
  );
}
