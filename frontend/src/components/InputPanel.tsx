import { useEffect, useState } from "react";
import { ChevronDown, FileText, FileUp, Loader2, X } from "lucide-react";
import type {
  ContractType,
  HealthResponse,
  PipelineMode,
  ProviderChoice,
  SampleContract,
  UserRole,
} from "../types";

interface InputPanelProps {
  samples: SampleContract[];
  loading: boolean;
  health: HealthResponse | null;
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
  health,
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
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    if (!loading) return;
    setElapsed(0);
    const timer = setInterval(() => setElapsed((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, [loading]);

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
    <div className="px-4 py-12 sm:px-6 lg:py-16">
      <div className="mx-auto mb-10 max-w-3xl text-center">
        <h1 className="text-4xl leading-[1.15] text-balance sm:text-5xl lg:text-6xl">
          Kiểm tra hợp đồng <span className="block text-leaf">trước khi ký</span>
        </h1>
        <p className="mt-5 text-xl text-mute">
          Dán hợp đồng vào đây để biết điều nào trái luật, điều nào bất lợi và nên sửa ra sao.
          Thông tin cá nhân được che trước khi phân tích.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="card mx-auto max-w-4xl space-y-6 p-5 shadow-[0_20px_60px_rgb(0_0_0/0.08)] sm:p-8"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex rounded-full bg-sand p-1" role="group" aria-label="Cách nhập hợp đồng">
            {(
              [
                ["text", "Dán văn bản", FileText],
                ["file", "Tải file lên", FileUp],
              ] as const
            ).map(([key, label, Icon]) => (
              <button
                key={key}
                type="button"
                aria-pressed={inputMode === key}
                onClick={() => setInputMode(key)}
                className={`inline-flex min-h-11 items-center gap-2 rounded-full px-5 text-base font-semibold ${
                  inputMode === key ? "bg-leaf text-white" : "text-ink hover:bg-line/50"
                }`}
              >
                <Icon aria-hidden="true" className="h-5 w-5" />
                {label}
              </button>
            ))}
          </div>
          {samples.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-base text-mute">Dùng thử:</span>
              {samples.map((s) => (
                <button key={s.id} type="button" onClick={() => handleLoadSample(s)} className="btn">
                  {s.id === "labor_trap" ? "Mẫu HĐ Lao động" : "Mẫu HĐ Dịch vụ"}
                </button>
              ))}
            </div>
          )}
        </div>

        {inputMode === "text" ? (
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={12}
            aria-label="Nội dung hợp đồng"
            placeholder="Điều 1. Công việc và địa điểm làm việc..."
            className="field p-4 text-lg leading-relaxed"
          />
        ) : (
          <label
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
            className={`flex cursor-pointer flex-col items-center rounded-2xl border-2 border-dashed p-10 text-center focus-within:border-advocate ${
              dragActive ? "border-advocate bg-advocate-soft" : "border-mute/60 hover:bg-sand"
            }`}
          >
            <input
              type="file"
              accept=".pdf,.docx,.txt,.md"
              className="sr-only"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null);
                e.target.value = ""; // allow picking the same file again after removing it
              }}
            />
            <FileUp aria-hidden="true" className="mb-3 h-10 w-10" />
            {file ? (
              <span className="flex items-center gap-2 font-semibold wrap-anywhere">
                {file.name} ({(file.size / 1024).toFixed(1)} KB)
                <button
                  type="button"
                  aria-label="Bỏ file này"
                  onClick={(e) => {
                    e.preventDefault();
                    setFile(null);
                  }}
                  className="grid h-11 w-11 shrink-0 place-items-center rounded-lg hover:bg-line/50"
                >
                  <X aria-hidden="true" className="h-5 w-5" />
                </button>
              </span>
            ) : (
              <>
                <span className="font-semibold">Kéo thả file vào đây hoặc bấm để chọn</span>
                <span className="text-base text-mute">Hỗ trợ .pdf, .docx, .txt, .md</span>
              </>
            )}
          </label>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
            <label className="flex flex-col gap-1.5 text-base font-semibold">
              Bạn là ai trong hợp đồng?
              <select
                value={userRole}
                onChange={(e) => setUserRole(e.target.value as UserRole)}
                className="field font-normal"
              >
                <option value="employee">Người lao động (Employee)</option>
                <option value="freelancer">Freelancer / Nhà cung cấp</option>
                <option value="employer">Doanh nghiệp (Employer)</option>
              </select>
            </label>
            <label className="flex flex-col gap-1.5 text-base font-semibold">
              Loại hợp đồng
              <select
                value={contractType}
                onChange={(e) => setContractType(e.target.value as ContractType)}
                className="field font-normal"
              >
                <option value="auto">Tự động nhận diện</option>
                <option value="labor_contract">Hợp đồng Lao động</option>
                <option value="service_contract">Hợp đồng Dịch vụ / B2B</option>
              </select>
            </label>
        </div>

        <details className="group/adv border-y border-line">
          <summary className="flex min-h-14 items-center justify-between gap-4 text-base font-semibold">
            Tùy chọn kỹ thuật
            <ChevronDown
              aria-hidden="true"
              className="h-6 w-6 shrink-0 transition-transform group-open/adv:rotate-180"
            />
          </summary>
          <div className="grid gap-4 pb-5 sm:grid-cols-2">
            <label className="flex flex-col gap-1.5 text-base font-semibold">
              Chế độ Pipeline
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value as PipelineMode)}
                className="field font-normal"
              >
                <option value="full">Full (Agentic RAG + Debate + MCP)</option>
                <option value="agentic_rag">Agentic RAG</option>
                <option value="simple_rag">Simple RAG</option>
                <option value="zero_shot">Zero-Shot Baseline</option>
              </select>
            </label>
            <label className="flex flex-col gap-1.5 text-base font-semibold">
              LLM Provider
              <select
                value={provider}
                onChange={(e) => setProvider(e.target.value as ProviderChoice)}
                className="field font-normal"
              >
                <option value="default">Mặc định (.env)</option>
                <option value="heuristic">Offline Heuristic (0ms, không tốn API)</option>
                <option value="gemini">Google Gemini</option>
                <option value="openai">OpenAI</option>
                <option value="ollama">Ollama Local</option>
              </select>
            </label>
            {health && (
              <p className="text-base text-mute sm:col-span-2">
                Mặc định đang dùng: {health.llm_provider}, {health.fast_model}. Có{" "}
                {health.mcp.tools.length} công cụ MCP.
              </p>
            )}
          </div>
        </details>

        <button type="submit" disabled={!canSubmit} className="btn btn-primary min-h-14 px-8 text-lg">
          {loading && <Loader2 aria-hidden="true" className="h-5 w-5 animate-spin" />}
          {loading ? "Đang kiểm tra..." : "Kiểm tra hợp đồng"}
        </button>

        {loading && (
          <p className="rounded-2xl bg-sand px-5 py-4">
            <span role="status">
              Hệ thống đang tra luật và tranh luận từng điều, có thể mất 1 đến 2 phút.
            </span>{" "}
            Đã chạy {elapsed} giây.
          </p>
        )}
      </form>
    </div>
  );
}
