import { useEffect, useState } from "react";
import { FileText, Search, Trash2, Upload } from "lucide-react";
import { api } from "../services/api";

export default function KnowledgeBasePage() {
  const [docs, setDocs] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState([]);
  const [statusMsg, setStatusMsg] = useState("");

  const loadDocs = async () => {
    const res = await api.getDocuments();
    setDocs(res.documents || []);
  };

  useEffect(() => {
    loadDocs();
  }, []);

  const handleUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setStatusMsg("");
    try {
      const res = await api.uploadPdf(file);
      setStatusMsg(`Indexed "${res.document.filename}" into ${res.document.chunk_count} vector chunks.`);
      await loadDocs();
    } catch (err) {
      setStatusMsg(err.message);
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleDelete = async (docId) => {
    await api.deleteDocument(docId);
    await loadDocs();
  };

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;
    const res = await api.searchKnowledge(query);
    setHits(res.hits || []);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white">RAG Knowledge Base</h2>
          <p className="text-sm text-slate-400">
            Upload company product PDFs. Chunks are indexed into the vector store for grounded sales answers.
          </p>
        </div>

        <label className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-semibold cursor-pointer transition">
          <Upload className="w-4 h-4" />
          {uploading ? "Indexing PDF..." : "Upload Product PDF"}
          <input type="file" accept=".pdf,application/pdf" onChange={handleUpload} className="hidden" />
        </label>
      </div>

      {statusMsg && (
        <div className="px-4 py-2.5 rounded-xl bg-indigo-950/50 border border-indigo-500/40 text-sm text-indigo-200">
          {statusMsg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 glass-panel p-5 space-y-3">
          <h3 className="text-sm font-semibold text-white">Indexed Documents ({docs.length})</h3>
          <div className="space-y-2.5">
            {docs.map((doc) => (
              <div
                key={doc.doc_id}
                className="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800 flex items-start justify-between gap-4"
              >
                <div className="flex items-start gap-3">
                  <FileText className="w-5 h-5 text-cyan-400 shrink-0 mt-0.5" />
                  <div>
                    <div className="text-sm font-medium text-white">{doc.filename}</div>
                    <div className="text-xs text-slate-400">
                      {doc.chunk_count} chunks • {(doc.size_bytes / 1024).toFixed(1)} KB
                    </div>
                    {doc.preview && (
                      <p className="text-xs text-slate-400 mt-1 line-clamp-2">{doc.preview}</p>
                    )}
                  </div>
                </div>
                <button
                  onClick={() => handleDelete(doc.doc_id)}
                  className="text-slate-500 hover:text-rose-400 transition"
                  title="Delete document"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Live Retrieval Tester */}
        <div className="lg:col-span-5 glass-panel p-5 space-y-4">
          <h3 className="text-sm font-semibold text-white">Test Vector Retrieval</h3>
          <form onSubmit={handleSearch} className="flex gap-2">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask about pricing, SKUs, onboarding..."
              className="flex-1 bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-sm text-white"
            />
            <button
              type="submit"
              className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-white"
            >
              <Search className="w-4 h-4" />
            </button>
          </form>
          <div className="space-y-2 max-h-80 overflow-y-auto">
            {hits.map((h) => (
              <div key={h.chunk_id} className="p-3 rounded-xl bg-slate-950/70 border border-slate-800 text-xs">
                <div className="flex justify-between text-indigo-300 font-medium mb-1">
                  <span>{h.filename} (p.{h.page})</span>
                  <span>sim {h.score}</span>
                </div>
                <p className="text-slate-300">{h.content}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
