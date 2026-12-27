import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  Cpu,
  Download,
  FilePlus2,
  Scale,
  Server,
} from "lucide-react";
import {
  auditContractFile,
  auditContractText,
  fetchHealth,
  fetchSampleContracts,
  getExportUrl,
  sendFollowUp,
} from "./api";
import { ClauseInspector } from "./components/ClauseInspector";
import { FollowUpChat } from "./components/FollowUpChat";
import { InputPanel } from "./components/InputPanel";
import { SummaryCards } from "./components/SummaryCards";
import type {
  AuditResponse,
  ChatTurn,
  HealthResponse,
  SampleContract,
  ViolationType,
} from "./types";

export default function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [samples, setSamples] = useState<SampleContract[]>([]);
  const [auditData, setAuditData] = useState<AuditResponse | null>(null);
  const [selectedClauseId, setSelectedClauseId] = useState<string | null>(null);
  const [filter, setFilter] = useState<"ALL" | ViolationType>("ALL");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [chatTurns, setChatTurns] = useState<ChatTurn[]>([]);
  const [chatLoading, setChatLoading] = useState(false);

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => {});
    fetchSampleContracts().then(setSamples).catch(() => {});
  }, []);

  const filteredFindings = useMemo(() => {
    if (!auditData) return [];
    if (filter === "ALL") return auditData.report.findings;
    return auditData.report.findings.filter((f) => f.violation_type === filter);
  }, [auditData, filter]);

  const selectedFinding = useMemo(() => {
    if (!auditData) return null;
    return (
      auditData.report.findings.find((f) => f.clause_id === selectedClauseId) ??
      filteredFindings[0] ??
      auditData.report.findings[0] ??
      null
    );
  }, [auditData, selectedClauseId, filteredFindings]);

  const handleAuditSuccess = (res: AuditResponse) => {
    setAuditData(res);
    setChatTurns([]);
    setFilter("ALL");
    const firstRisky =
      res.report.findings.find((f) => f.violation_type === "ILLEGAL") ??
      res.report.findings.find((f) => f.violation_type === "UNFAVORABLE") ??
      res.report.findings[0];
    setSelectedClauseId(firstRisky?.clause_id ?? null);
  };

  const handleSubmitText = async (
    params: Parameters<typeof auditContractText>[0]
  ) => {
    setLoading(true);
    setError(null);
    try {
      const res = await auditContractText(params);
      handleAuditSuccess(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Đã xảy ra lỗi khi rà soát.");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmitFile = async (
    params: Parameters<typeof auditContractFile>[0]
  ) => {
    setLoading(true);
    setError(null);
    try {
      const res = await auditContractFile(params);
      handleAuditSuccess(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Đã xảy ra lỗi khi đọc file.");
    } finally {
      setLoading(false);
    }
  };

  const handleSendFollowUp = async (question: string) => {
    if (!auditData) return;
    setChatTurns((prev) => [...prev, { role: "user", content: question }]);
    setChatLoading(true);
    try {
      const res = await sendFollowUp(auditData.session_id, question);
      setChatTurns((prev) => [...prev, { role: "assistant", content: res.answer }]);
    } catch (err) {
      setChatTurns((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Lỗi khi trả lời: ${err instanceof Error ? err.message : "Unknown error"}`,
        },
      ]);
    } finally {
      setChatLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 shadow-lg shadow-indigo-600/30">
              <Scale className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-white">
                VN-ContractGuard
              </h1>
              <p className="text-[11px] text-slate-400">
                Agentic RAG · Hybrid Multi-Agent Debate · MCP
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {health && (
              <div className="hidden items-center gap-2 rounded-full border border-slate-800 bg-slate-900 px-3 py-1 text-xs text-slate-300 md:inline-flex">
                <Cpu className="h-3.5 w-3.5 text-indigo-400" />
                <span>{health.llm_provider}</span>
                <span className="text-slate-600">·</span>
                <Server className="h-3.5 w-3.5 text-emerald-400" />
                <span>{health.mcp.tools.length} MCP tools</span>
              </div>
            )}

            {auditData && (
              <>
                <a
                  href={getExportUrl(auditData.session_id, "markdown")}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-indigo-500/50 hover:text-white"
                >
                  <Download className="h-3.5 w-3.5" />
                  Export .md
                </a>
                <a
                  href={getExportUrl(auditData.session_id, "json")}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-indigo-500/50 hover:text-white"
                >
                  <Download className="h-3.5 w-3.5" />
                  JSON
                </a>
                <button
                  type="button"
                  onClick={() => {
                    setAuditData(null);
                    setError(null);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white transition hover:bg-indigo-500"
                >
                  <FilePlus2 className="h-3.5 w-3.5" />
                  Hợp đồng mới
                </button>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {error && (
          <div className="mb-5 flex items-center gap-2.5 rounded-xl border border-rose-500/40 bg-rose-950/40 px-4 py-3 text-sm text-rose-200">
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-400" />
            <span>{error}</span>
          </div>
        )}

        {!auditData ? (
          <div className="py-4">
            <InputPanel
              samples={samples}
              loading={loading}
              onSubmitText={handleSubmitText}
              onSubmitFile={handleSubmitFile}
            />
          </div>
        ) : (
          <div className="space-y-6">
            {/* Metadata bar */}
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
              <div className="flex flex-wrap items-center gap-2">
                {auditData.filename && (
                  <span className="rounded bg-slate-900 px-2 py-1 font-medium text-slate-200">
                    File: {auditData.filename}
                  </span>
                )}
                <span>
                  Loại HĐ:{" "}
                  <strong className="text-slate-200">
                    {auditData.report.contract_type}
                  </strong>
                </span>
                <span>·</span>
                <span>
                  Vai trò:{" "}
                  <strong className="text-slate-200">
                    {auditData.report.user_role}
                  </strong>
                </span>
                <span>·</span>
                <span>
                  Models:{" "}
                  <strong className="text-indigo-300">
                    {auditData.fast_model}
                  </strong>{" "}
                  /{" "}
                  <strong className="text-purple-300">
                    {auditData.reasoning_model}
                  </strong>
                </span>
              </div>
              <span className="font-mono text-[11px] text-slate-500">
                session: {auditData.session_id}
              </span>
            </div>

            {/* KPI Summary Cards */}
            <SummaryCards data={auditData} />

            {/* Split-pane: Left Clauses list + Right Inspector */}
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              <div className="flex flex-col rounded-2xl border border-slate-800 bg-slate-900/75 lg:col-span-4">
                <div className="border-b border-slate-800 p-4">
                  <div className="mb-3 text-sm font-semibold text-white">
                    Điều khoản hợp đồng ({filteredFindings.length})
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {(
                      [
                        ["ALL", "Tất cả"],
                        ["ILLEGAL", "Trái luật"],
                        ["UNFAVORABLE", "Bất lợi"],
                        ["SAFE", "An toàn"],
                      ] as const
                    ).map(([key, label]) => (
                      <button
                        key={key}
                        type="button"
                        onClick={() => setFilter(key)}
                        className={`rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                          filter === key
                            ? "bg-indigo-600 text-white"
                            : "bg-slate-800/80 text-slate-400 hover:text-slate-200"
                        }`}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="max-h-[540px] divide-y divide-slate-800/70 overflow-y-auto">
                  {filteredFindings.map((f) => {
                    const isSelected = selectedFinding?.clause_id === f.clause_id;
                    const borderAccent =
                      f.violation_type === "ILLEGAL"
                        ? "border-l-rose-500"
                        : f.violation_type === "UNFAVORABLE"
                          ? "border-l-amber-500"
                          : "border-l-emerald-500";
                    const dotColor =
                      f.violation_type === "ILLEGAL"
                        ? "bg-rose-500"
                        : f.violation_type === "UNFAVORABLE"
                          ? "bg-amber-500"
                          : "bg-emerald-500";
                    return (
                      <button
                        key={f.clause_id}
                        type="button"
                        onClick={() => setSelectedClauseId(f.clause_id)}
                        className={`w-full border-l-4 p-4 text-left transition ${borderAccent} ${
                          isSelected
                            ? "bg-indigo-500/10"
                            : "hover:bg-slate-800/40"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono text-xs font-semibold text-indigo-300">
                            {f.clause_id}
                          </span>
                          <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-300">
                            <span className={`h-2 w-2 rounded-full ${dotColor}`} />
                            {f.violation_type}
                          </span>
                        </div>
                        <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-slate-300">
                          {f.original_text}
                        </p>
                        {f.legal_citations.length > 0 && (
                          <div className="mt-2 flex flex-wrap gap-1">
                            {f.legal_citations.map((c, i) => (
                              <span
                                key={i}
                                className="rounded bg-rose-500/15 px-1.5 py-0.5 text-[10px] font-medium text-rose-300"
                              >
                                {c.law_short} · {c.article}
                              </span>
                            ))}
                          </div>
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="lg:col-span-8">
                <ClauseInspector
                  finding={selectedFinding}
                  report={auditData.report}
                />
              </div>
            </div>

            {/* Follow-up Q&A */}
            <FollowUpChat
              turns={chatTurns}
              loading={chatLoading}
              onSend={handleSendFollowUp}
            />
          </div>
        )}
      </main>
    </div>
  );
}
