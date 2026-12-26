import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Lock,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import type { AuditResponse } from "../types";

interface SummaryCardsProps {
  data: AuditResponse;
}

export function SummaryCards({ data }: SummaryCardsProps) {
  const { report } = data;
  const score = report.safety_score;

  const scoreColor =
    score >= 80
      ? "text-emerald-400"
      : score >= 55
        ? "text-amber-400"
        : "text-rose-400";

  const riskBadge =
    report.overall_risk === "HIGH"
      ? "border-rose-500/40 bg-rose-500/15 text-rose-300"
      : report.overall_risk === "MEDIUM"
        ? "border-amber-500/40 bg-amber-500/15 text-amber-300"
        : "border-emerald-500/40 bg-emerald-500/15 text-emerald-300";

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {/* Safety Score */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
            Điểm an toàn
          </span>
          <span
            className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${riskBadge}`}
          >
            Rủi ro {report.overall_risk}
          </span>
        </div>
        <div className="mt-3 flex items-baseline gap-2">
          <span className={`text-3xl font-bold ${scoreColor}`}>{score}</span>
          <span className="text-sm text-slate-500">/ 100</span>
        </div>
        <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
          <div
            className={`h-full rounded-full transition-all ${
              score >= 80
                ? "bg-emerald-500"
                : score >= 55
                  ? "bg-amber-500"
                  : "bg-rose-500"
            }`}
            style={{ width: `${Math.min(Math.max(score, 0), 100)}%` }}
          />
        </div>
      </div>

      {/* Verdict breakdown */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
          Phân loại {report.findings.length} điều khoản
        </span>
        <div className="mt-3 grid grid-cols-3 gap-2 text-center">
          <div className="rounded-xl border border-rose-500/20 bg-rose-500/10 py-2">
            <div className="flex items-center justify-center gap-1 text-lg font-bold text-rose-400">
              <AlertOctagon className="h-4 w-4" />
              {report.illegal_count}
            </div>
            <div className="text-[11px] text-rose-300/80">Trái luật</div>
          </div>
          <div className="rounded-xl border border-amber-500/20 bg-amber-500/10 py-2">
            <div className="flex items-center justify-center gap-1 text-lg font-bold text-amber-400">
              <AlertTriangle className="h-4 w-4" />
              {report.unfavorable_count}
            </div>
            <div className="text-[11px] text-amber-300/80">Bất lợi</div>
          </div>
          <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/10 py-2">
            <div className="flex items-center justify-center gap-1 text-lg font-bold text-emerald-400">
              <CheckCircle2 className="h-4 w-4" />
              {report.safe_count}
            </div>
            <div className="text-[11px] text-emerald-300/80">An toàn</div>
          </div>
        </div>
      </div>

      {/* PII & Missing Mandatory */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
          Bảo mật &amp; Checklist
        </span>
        <div className="mt-3 space-y-2 text-sm">
          <div className="flex items-center justify-between text-slate-300">
            <span className="inline-flex items-center gap-1.5 text-slate-400">
              <Lock className="h-4 w-4 text-indigo-400" />
              PII đã ẩn danh
            </span>
            <span className="font-semibold text-white">
              {report.pii_masked_count} mục
            </span>
          </div>
          <div className="flex items-center justify-between text-slate-300">
            <span className="inline-flex items-center gap-1.5 text-slate-400">
              {report.missing_mandatory_clauses.length > 0 ? (
                <ShieldAlert className="h-4 w-4 text-amber-400" />
              ) : (
                <ShieldCheck className="h-4 w-4 text-emerald-400" />
              )}
              Thiếu mục bắt buộc
            </span>
            <span className="font-semibold text-white">
              {report.missing_mandatory_clauses.length} mục
            </span>
          </div>
        </div>
      </div>

      {/* System Metrics */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
            Vận hành Agentic
          </span>
          <Activity className="h-4 w-4 text-indigo-400" />
        </div>
        <div className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1.5 text-xs">
          <div className="flex justify-between">
            <span className="text-slate-400">Độ trễ:</span>
            <span className="font-semibold text-slate-100">
              {report.metrics.latency_seconds.toFixed(2)}s
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-400">MCP calls:</span>
            <span className="font-semibold text-emerald-300">
              {report.metrics.mcp_calls_success}/{report.metrics.mcp_calls_total}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-400">Debate:</span>
            <span className="font-semibold text-indigo-300">
              {report.metrics.debate_triggered_count} điều
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-400">Self-correct:</span>
            <span className="font-semibold text-amber-300">
              {report.metrics.self_corrections} lần
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
