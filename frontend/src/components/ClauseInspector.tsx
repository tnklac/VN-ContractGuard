import { useState } from "react";
import {
  BookOpen,
  Check,
  Copy,
  Gavel,
  GitBranch,
  Scale,
  Shield,
  ShieldAlert,
  UserCheck,
} from "lucide-react";
import type { AuditReport, ClauseFinding } from "../types";

interface ClauseInspectorProps {
  finding: ClauseFinding | null;
  report: AuditReport;
}

const CATEGORY_LABELS: Record<string, string> = {
  probation_salary: "Thử việc & Lương",
  termination_penalty: "Chấm dứt & Phạt",
  confidentiality_ip: "Bảo mật & SHTT",
  working_time_leave: "Thời giờ & Nghỉ phép",
  admin_general: "Hành chính / Chung",
};

export function ClauseInspector({ finding, report }: ClauseInspectorProps) {
  const [tab, setTab] = useState<"analysis" | "debate" | "trace">("analysis");
  const [copied, setCopied] = useState(false);

  if (!finding) {
    return (
      <div className="flex h-full min-h-[420px] items-center justify-center rounded-2xl border border-slate-800 bg-slate-900/60 p-8 text-sm text-slate-400">
        Chọn một điều khoản ở cột bên trái để xem chi tiết phân tích, trích dẫn luật và tranh luận đa tác tử.
      </div>
    );
  }

  const verdictStyle =
    finding.violation_type === "ILLEGAL"
      ? "border-rose-500/40 bg-rose-500/15 text-rose-300"
      : finding.violation_type === "UNFAVORABLE"
        ? "border-amber-500/40 bg-amber-500/15 text-amber-300"
        : "border-emerald-500/40 bg-emerald-500/15 text-emerald-300";

  const handleCopyRedline = async () => {
    try {
      await navigator.clipboard.writeText(finding.suggested_redline);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // ignore clipboard errors
    }
  };

  return (
    <div className="flex flex-col rounded-2xl border border-slate-800 bg-slate-900/75">
      {/* Clause header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 px-5 py-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-lg bg-slate-800 px-2.5 py-1 font-mono text-xs font-semibold text-indigo-300">
            {finding.clause_id}
          </span>
          <span
            className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${verdictStyle}`}
          >
            {finding.violation_type} · {finding.severity}
          </span>
          <span className="rounded-full border border-slate-700 bg-slate-800/80 px-2.5 py-0.5 text-xs text-slate-300">
            {CATEGORY_LABELS[finding.category] ?? finding.category}
          </span>
          <span className="rounded-full border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-0.5 text-xs text-indigo-300">
            {finding.rag_strategy_used}
          </span>
          {finding.self_corrected && (
            <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-xs text-amber-300">
              RAG Self-Corrected
            </span>
          )}
        </div>
        <div className="text-xs text-slate-400">
          Độ tin cậy:{" "}
          <span className="font-semibold text-slate-100">
            {(finding.confidence_score * 100).toFixed(0)}%
          </span>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 border-b border-slate-800 px-5 pt-2">
        <button
          type="button"
          onClick={() => setTab("analysis")}
          className={`inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-sm font-medium transition ${
            tab === "analysis"
              ? "border-indigo-500 text-indigo-300"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          <BookOpen className="h-4 w-4" />
          Phân tích &amp; Redline
        </button>
        <button
          type="button"
          onClick={() => setTab("debate")}
          className={`inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-sm font-medium transition ${
            tab === "debate"
              ? "border-indigo-500 text-indigo-300"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          <Scale className="h-4 w-4" />
          Multi-Agent Debate
          {finding.debate_summary && (
            <span className="rounded-full bg-indigo-500/20 px-1.5 py-0.5 text-[10px] text-indigo-300">
              {finding.debate_summary.rounds}v
            </span>
          )}
        </button>
        <button
          type="button"
          onClick={() => setTab("trace")}
          className={`inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-sm font-medium transition ${
            tab === "trace"
              ? "border-indigo-500 text-indigo-300"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          <GitBranch className="h-4 w-4" />
          Reasoning Trace &amp; Checklist
        </button>
      </div>

      {/* Tab content */}
      <div className="max-h-[540px] overflow-y-auto p-5">
        {tab === "analysis" && (
          <div className="space-y-5">
            {/* Before vs After Redline Diff */}
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              <div className="rounded-xl border border-rose-500/20 bg-rose-950/20 p-4">
                <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-rose-300">
                  Điều khoản gốc (Original)
                </div>
                <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-200">
                  {finding.original_text}
                </p>
              </div>

              <div className="rounded-xl border border-emerald-500/25 bg-emerald-950/20 p-4">
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-emerald-300">
                    Đề xuất sửa đổi (Suggested Redline)
                  </span>
                  <button
                    type="button"
                    onClick={handleCopyRedline}
                    className="inline-flex items-center gap-1 rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-1 text-[11px] font-medium text-emerald-300 transition hover:bg-emerald-500/20"
                  >
                    {copied ? (
                      <>
                        <Check className="h-3 w-3" /> Đã copy
                      </>
                    ) : (
                      <>
                        <Copy className="h-3 w-3" /> Copy
                      </>
                    )}
                  </button>
                </div>
                <p className="whitespace-pre-wrap text-sm leading-relaxed text-emerald-100">
                  {finding.suggested_redline}
                </p>
              </div>
            </div>

            {/* Legal Citations */}
            <div>
              <h3 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                Căn cứ pháp lý trích dẫn ({finding.legal_citations.length})
              </h3>
              {finding.legal_citations.length === 0 ? (
                <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 text-sm text-slate-400">
                  Không có trích dẫn vi phạm luật bắt buộc cho điều khoản này (
                  {finding.violation_type}).
                </div>
              ) : (
                <div className="space-y-2.5">
                  {finding.legal_citations.map((cit, idx) => (
                    <div
                      key={`${cit.law_short}-${cit.article}-${idx}`}
                      className="rounded-xl border border-slate-800 bg-slate-950/80 p-4"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-indigo-300">
                          {cit.law} — {cit.article}
                        </span>
                        <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[11px] text-slate-300">
                          score: {cit.score.toFixed(2)}
                        </span>
                      </div>
                      <p className="mt-1.5 text-sm leading-relaxed text-slate-300">
                        {cit.summary}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {tab === "debate" && (
          <div>
            {!finding.debate_summary ? (
              <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-6 text-center text-sm text-slate-400">
                Điều khoản này không kích hoạt vòng <strong>Selective Multi-Agent Debate</strong> (an toàn với độ tin cậy cao hoặc đang chạy ở chế độ baseline không bật Debate).
              </div>
            ) : (
              <div className="space-y-4">
                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <div className="rounded-xl border border-sky-500/25 bg-sky-950/20 p-4">
                    <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-sky-300">
                      <UserCheck className="h-4 w-4" />
                      Advocate Agent (Bảo vệ người ký)
                    </div>
                    <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-200">
                      {finding.debate_summary.advocate_view}
                    </p>
                  </div>

                  <div className="rounded-xl border border-purple-500/25 bg-purple-950/20 p-4">
                    <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-purple-300">
                      <Shield className="h-4 w-4" />
                      Corporate Counsel Agent (Ngoại lệ &amp; Pháp chế)
                    </div>
                    <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-200">
                      {finding.debate_summary.counsel_view}
                    </p>
                  </div>
                </div>

                <div className="rounded-xl border border-indigo-500/35 bg-indigo-950/30 p-4">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-indigo-300">
                      <Gavel className="h-4 w-4" />
                      Judge Agent — Phán quyết cuối cùng (Reasoning LLM)
                    </span>
                    <span className="rounded-full bg-indigo-500/20 px-2.5 py-0.5 text-[11px] font-medium text-indigo-200">
                      {finding.debate_summary.rounds} vòng tranh luận
                    </span>
                  </div>
                  <p className="whitespace-pre-wrap text-sm leading-relaxed text-indigo-100">
                    {finding.debate_summary.judge_verdict}
                  </p>
                </div>
              </div>
            )}
          </div>
        )}

        {tab === "trace" && (
          <div className="space-y-5">
            {report.missing_mandatory_clauses.length > 0 && (
              <div className="rounded-xl border border-amber-500/30 bg-amber-950/20 p-4">
                <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-amber-300">
                  <ShieldAlert className="h-4 w-4" />
                  Điều khoản bắt buộc bị thiếu (MCP Resource Checklist)
                </div>
                <ul className="list-disc space-y-1 pl-5 text-sm text-amber-100/90">
                  {report.missing_mandatory_clauses.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            )}

            <div>
              <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
                Nhật ký thực thi LangGraph + MCP ({report.reasoning_trace.length} bước)
              </h3>
              <ol className="relative space-y-3 border-l border-slate-800 pl-4">
                {report.reasoning_trace.map((ev, idx) => (
                  <li key={idx} className="relative">
                    <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full border-2 border-slate-900 bg-indigo-500" />
                    <div className="rounded-lg border border-slate-800/80 bg-slate-950/70 px-3.5 py-2.5">
                      <div className="flex flex-wrap items-center gap-2 text-xs">
                        <span className="font-mono font-semibold text-indigo-300">
                          {ev.step}
                        </span>
                        <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[11px] text-slate-300">
                          {ev.agent}
                        </span>
                      </div>
                      <p className="mt-1 text-xs leading-relaxed text-slate-300">
                        {ev.detail}
                      </p>
                    </div>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
