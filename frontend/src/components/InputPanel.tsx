import { useRef, useState } from "react";
import {
  FileText,
  FileUp,
  Loader2,
  Play,
  Sparkles,
  X,
} from "lucide-react";
import type {
  ContractType,
  PipelineMode,
  ProviderChoice,
  SampleContract,
  UserRole,
} from "../types";

interface InputPanelProps {
  samples: SampleContract[];
  loading: boolean;
  onSubmitText: (params: {
    text: string;
    user_role: UserRole;
    contract_type: ContractType;
    mode: PipelineMode;
    provider: ProviderChoice;
  }) => void;
  onSubmitFile: (params: {
    file: File;
    user_role: UserRole;
    contract_type: ContractType;
    mode: PipelineMode;
    provider: ProviderChoice;
  }) => void;
}

export function InputPanel({
  samples,
  loading,
  onSubmitText,
  onSubmitFile,
}: InputPanelProps) {
  const [inputMode, setInputMode] = useState<"text" | "file">("text");
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [userRole, setUserRole] = useState<UserRole>("employee");
  const [contractType, setContractType] = useState<ContractType>("auto");
  const [mode, setMode] = useState<PipelineMode>("full");
  const [provider, setProvider] = useState<ProviderChoice>("default");
  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const handleLoadSample = (sample: SampleContract) => {
    setInputMode("text");
    setText(sample.text);
    setUserRole(sample.user_role);
    setContractType(sample.contract_type);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (inputMode === "file") {
      if (!file) return;
      onSubmitFile({
        file,
        user_role: userRole,
        contract_type: contractType,
        mode,
        provider,
      });
    } else {
      if (!text.trim()) return;
      onSubmitText({
        text: text.trim(),
        user_role: userRole,
        contract_type: contractType,
        mode,
        provider,
      });
    }
  };

  const canSubmit =
    !loading && (inputMode === "file" ? Boolean(file) : text.trim().length >= 5);

  return (
    <form
      onSubmit={handleSubmit}
      className="mx-auto max-w-5xl rounded-2xl border border-slate-800 bg-slate-900/70 p-6 shadow-2xl shadow-black/40 backdrop-blur"
    >
      {/* Header + Quick samples */}
      <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-white">
            Tải lên hoặc dán nội dung hợp đồng cần thẩm định
          </h2>
          <p className="text-sm text-slate-400">
            Tự động ẩn danh PII, phân tích song song 5 nhóm điều khoản, truy hồi luật qua MCP và tranh luận đa tác tử.
          </p>
        </div>
        {samples.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            {samples.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => handleLoadSample(s)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500/30 bg-indigo-500/10 px-3 py-1.5 text-xs font-medium text-indigo-300 transition hover:bg-indigo-500/20"
              >
                <Sparkles className="h-3.5 w-3.5" />
                {s.id === "labor_trap" ? "Mẫu HĐ Lao động" : "Mẫu HĐ Dịch vụ"}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Mode switch: Text vs File */}
      <div className="mb-4 inline-flex rounded-xl border border-slate-800 bg-slate-950/70 p-1">
        <button
          type="button"
          onClick={() => setInputMode("text")}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-1.5 text-sm font-medium transition ${
            inputMode === "text"
              ? "bg-indigo-600 text-white shadow"
              : "text-slate-400 hover:text-slate-200"
          }`}
        >
          <FileText className="h-4 w-4" />
          Dán văn bản
        </button>
        <button
          type="button"
          onClick={() => setInputMode("file")}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-1.5 text-sm font-medium transition ${
            inputMode === "file"
              ? "bg-indigo-600 text-white shadow"
              : "text-slate-400 hover:text-slate-200"
          }`}
        >
          <FileUp className="h-4 w-4" />
          Tải file (.pdf, .docx, .txt)
        </button>
      </div>

      {/* Input body */}
      {inputMode === "text" ? (
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={10}
          placeholder="Dán nội dung hợp đồng tiếng Việt (VD: Điều 1..., Điều 2...) hoặc bấm nút 'Mẫu HĐ Lao động' ở góc trên để thử nhanh..."
          className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 p-4 font-mono text-sm leading-relaxed text-slate-100 placeholder-slate-500 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20"
        />
      ) : (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            const dropped = e.dataTransfer.files?.[0];
            if (dropped) setFile(dropped);
          }}
          onClick={() => fileInputRef.current?.click()}
          className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed p-10 text-center transition ${
            dragActive
              ? "border-indigo-400 bg-indigo-500/10"
              : "border-slate-700 bg-slate-950/60 hover:border-slate-500"
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx,.txt,.md"
            className="hidden"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
          <FileUp className="mb-3 h-10 w-10 text-indigo-400" />
          {file ? (
            <div className="flex items-center gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-sm text-emerald-300">
              <FileText className="h-4 w-4" />
              <span className="font-medium">{file.name}</span>
              <span className="text-xs text-emerald-400/80">
                ({(file.size / 1024).toFixed(1)} KB)
              </span>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  setFile(null);
                }}
                className="ml-1 rounded p-0.5 hover:bg-emerald-500/20"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : (
            <>
              <p className="text-sm font-medium text-slate-200">
                Kéo thả file vào đây hoặc bấm để chọn từ máy
              </p>
              <p className="mt-1 text-xs text-slate-400">
                Hỗ trợ định dạng .pdf, .docx, .txt, .md
              </p>
            </>
          )}
        </div>
      )}

      {/* Configuration Row */}
      <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <label className="flex flex-col gap-1.5 text-xs font-medium text-slate-400">
          Vai trò người ký
          <select
            value={userRole}
            onChange={(e) => setUserRole(e.target.value as UserRole)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
          >
            <option value="employee">Người lao động (Employee)</option>
            <option value="freelancer">Freelancer / Nhà cung cấp</option>
            <option value="employer">Doanh nghiệp (Employer)</option>
          </select>
        </label>

        <label className="flex flex-col gap-1.5 text-xs font-medium text-slate-400">
          Loại hợp đồng
          <select
            value={contractType}
            onChange={(e) => setContractType(e.target.value as ContractType)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
          >
            <option value="auto">Tự động nhận diện</option>
            <option value="labor_contract">Hợp đồng Lao động</option>
            <option value="service_contract">Hợp đồng Dịch vụ / B2B</option>
          </select>
        </label>

        <label className="flex flex-col gap-1.5 text-xs font-medium text-slate-400">
          Chế độ Pipeline
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value as PipelineMode)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
          >
            <option value="full">Full (Agentic RAG + Debate + MCP)</option>
            <option value="agentic_rag">Agentic RAG</option>
            <option value="simple_rag">Simple RAG</option>
            <option value="zero_shot">Zero-Shot Baseline</option>
          </select>
        </label>

        <label className="flex flex-col gap-1.5 text-xs font-medium text-slate-400">
          LLM Provider
          <select
            value={provider}
            onChange={(e) => setProvider(e.target.value as ProviderChoice)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
          >
            <option value="default">Mặc định (.env)</option>
            <option value="heuristic">Offline Heuristic (0ms, không tốn API)</option>
            <option value="gemini">Google Gemini</option>
            <option value="openai">OpenAI</option>
            <option value="ollama">Ollama Local</option>
          </select>
        </label>
      </div>

      {/* Submit */}
      <div className="mt-6 flex items-center justify-end">
        <button
          type="submit"
          disabled={!canSubmit}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white shadow-lg shadow-indigo-600/25 transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Đang thẩm định hợp đồng...
            </>
          ) : (
            <>
              <Play className="h-4 w-4" />
              Bắt đầu rà soát rủi ro
            </>
          )}
        </button>
      </div>
    </form>
  );
}
