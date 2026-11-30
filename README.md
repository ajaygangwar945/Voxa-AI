# Voxa-AI — Autonomous AI Sales Voice Agent

An end-to-end Agentic AI SaaS application built with **React + Vite + Tailwind CSS + Web Speech API** on the frontend and **FastAPI + WebSockets + LangGraph + Gemini + RAG Vector Search + MongoDB (with local JSON fallback)** on the backend.

## Architecture Overview

1. **Real-Time Voice Console (`VoiceAgentPage.jsx` + `useVoiceAgent.js`)**: Uses browser `SpeechRecognition` (STT) and `speechSynthesis` (TTS) over a low-latency WebSocket (`/ws/voice/{call_id}`), with automatic mic pause while speaking (echo guard) and text fallback.
2. **LangGraph Sales Agent (`backend/app/agent/graph.py`)**: Executes `perceive_and_extract -> retrieve_knowledge -> plan_and_act -> generate_response`.
3. **RAG Knowledge Base (`backend/app/rag/`)**: Validates `.pdf` uploads (`%PDF` header + size limit), extracts & chunks pages, indexes embeddings into ChromaDB (or persistent NumPy cosine fallback), and wraps retrieved context inside `<untrusted_knowledge_context>` tags against prompt injection.
4. **Lead Qualification & Appointment Confirmation Gate**: Scores leads (`0-100`, `Hot / Warm / Cold`) and enforces explicit confirmation before `book_appointment()` commits a conflict-checked calendar slot and logs confirmation emails.
5. **Non-Blocking Post-Call Analytics (`backend/app/services/analytics_service.py`)**: Summarizes transcripts, scores sentiment, and extracts FAQs asynchronously after the call ends.

## Quick Local Run (No Docker Needed)

### 1. Backend
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in Chrome or Edge.

## Run with Docker Compose
```powershell
docker compose up --build
```
