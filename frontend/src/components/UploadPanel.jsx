import { useRef, useState } from "react";
import { uploadPDF } from "../api/api";

const MAX_FILE_SIZE = 25 * 1024 * 1024;

function UploadPanel({ onUploaded }) {
  const fileInputRef = useRef(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [message, setMessage] = useState("");
  const [isError, setIsError] = useState(false);
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [dragActive, setDragActive] = useState(false);

  function chooseFile(file) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setSelectedFile(null);
      setIsError(true);
      setMessage("Choose a PDF file to continue.");
      return;
    }
    if (file.size > MAX_FILE_SIZE) {
      setSelectedFile(null);
      setIsError(true);
      setMessage("This file is larger than 25 MB. Choose a smaller PDF.");
      return;
    }
    setSelectedFile(file);
    setMessage("");
    setIsError(false);
  }

  async function handleUpload() {
    if (!selectedFile || loading) return;
    setLoading(true);
    setProgress(0);
    setMessage("Uploading and indexing your PDF…");
    setIsError(false);
    try {
      const result = await uploadPDF(selectedFile, (value) => setProgress(value));
      setMessage(`${result.filename} is ready · ${result.pages} pages · ${result.chunks} sections`);
      setSelectedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      onUploaded?.();
    } catch (error) {
      const detail = error.response?.data?.detail;
      const networkMessage = error.code === "ERR_NETWORK"
        ? "Could not reach the API. Check your connection and try again."
        : "Upload failed. Please try again.";
      setMessage(typeof detail === "string" ? detail : networkMessage);
      setIsError(true);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="surface-card flex min-h-[390px] flex-col p-5 sm:p-7" aria-labelledby="upload-title">
      <div className="mb-5 flex items-center gap-3">
        <span className="icon-tile" aria-hidden="true">↥</span>
        <div>
          <h2 id="upload-title" className="text-xl font-bold tracking-tight text-slate-900">Add a study document</h2>
          <p className="mt-0.5 text-sm text-slate-500">Upload a text-based PDF to build your study space.</p>
        </div>
      </div>

      <div
        onDragOver={(event) => { event.preventDefault(); setDragActive(true); }}
        onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setDragActive(false); }}
        onDrop={(event) => { event.preventDefault(); setDragActive(false); chooseFile(event.dataTransfer.files[0]); }}
        className={`flex flex-1 flex-col items-center justify-center rounded-2xl border border-dashed px-4 py-8 text-center transition ${dragActive ? "border-blue-500 bg-blue-50" : "border-slate-300 bg-slate-50/70 hover:border-blue-300"}`}
      >
        <input ref={fileInputRef} type="file" accept="application/pdf,.pdf" className="sr-only" onChange={(event) => { chooseFile(event.target.files[0]); }} aria-label="Choose a PDF file" />
        <div className="mb-4 grid h-14 w-14 place-items-center rounded-2xl bg-white text-2xl text-blue-600 shadow-sm" aria-hidden="true">▤</div>
        {selectedFile ? (
          <>
            <p className="max-w-full break-all font-semibold text-slate-900">{selectedFile.name}</p>
            <p className="mt-1 text-sm text-slate-500">{(selectedFile.size / (1024 * 1024)).toFixed(1)} MB · Ready to index</p>
          </>
        ) : (
          <>
            <p className="font-semibold text-slate-900">{dragActive ? "Drop your PDF here" : "Drop your PDF here"}</p>
            <p className="mt-1 text-sm text-slate-500">or choose a file from your device</p>
          </>
        )}
        <div className="mt-5 flex flex-wrap justify-center gap-2">
          <button type="button" onClick={() => fileInputRef.current?.click()} disabled={loading} className="button-secondary">
            {selectedFile ? "Change file" : "Choose PDF"}
          </button>
          {selectedFile && <button type="button" onClick={handleUpload} disabled={loading} className="button-primary disabled:cursor-wait disabled:opacity-70">
            {loading ? "Indexing…" : "Upload PDF"}
          </button>}
        </div>
        <p className="mt-4 text-xs text-slate-400">PDF only · Maximum 25 MB</p>
        {loading && <div className="mt-4 h-1.5 w-full max-w-sm overflow-hidden rounded-full bg-slate-200" aria-label={`Upload progress ${progress}%`}><div className="h-full rounded-full bg-blue-600 transition-all" style={{ width: `${Math.max(progress, 8)}%` }} /></div>}
        {message && <p role={isError ? "alert" : "status"} className={`mt-4 max-w-lg text-sm font-medium ${isError ? "text-rose-700" : "text-emerald-700"}`}>{message}</p>}
      </div>
    </section>
  );
}

export default UploadPanel;
