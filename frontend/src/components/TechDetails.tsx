import { ChevronDown } from "lucide-react";
import type { AuditResponse } from "../types";

export function TechDetails({ data }: { data: AuditResponse }) {
  const { report } = data;
  const { metrics } = report;

  const rows: [string, string | number][] = [
    ["Loại hợp đồng", report.contract_type],
    ["Vai trò người ký", report.user_role],
    ["Mức rủi ro", report.overall_risk],
    ["Mô hình AI", `${data.fast_model} / ${data.reasoning_model}`],
    ["Thời gian xử lý", `${metrics.latency_seconds.toFixed(2)} giây`],
    ["Gọi công cụ MCP", `${metrics.mcp_calls_success}/${metrics.mcp_calls_total} thành công`],
    ["Số điều phải tranh luận", metrics.debate_triggered_count],
    ["Số lần tự sửa truy vấn", metrics.self_corrections],
    ["Thông tin cá nhân đã che", `${report.pii_masked_count} mục`],
    ["Mã phiên", data.session_id],
  ];
  if (data.filename) rows.unshift(["File", data.filename]);

  return (
    <details className="group/tech card">
      <summary className="flex min-h-16 items-center justify-between gap-4 rounded-3xl px-5 py-4 text-lg font-semibold sm:px-7">
        Chi tiết kỹ thuật
        <ChevronDown
          aria-hidden="true"
          className="h-6 w-6 shrink-0 transition-transform group-open/tech:rotate-180"
        />
      </summary>
      <div className="space-y-6 px-5 pb-7 text-base sm:px-7">
        <dl className="grid gap-x-10 sm:grid-cols-2">
          {rows.map(([label, value]) => (
            <div key={label} className="flex justify-between gap-4 border-b border-line py-2">
              <dt className="text-mute">{label}</dt>
              <dd className="text-right font-semibold wrap-anywhere">{value}</dd>
            </div>
          ))}
        </dl>
        <div>
          <h3 className="mb-2">Nhật ký LangGraph và MCP ({report.reasoning_trace.length} bước)</h3>
          <ol className="divide-y divide-line">
            {report.reasoning_trace.map((ev, idx) => (
              <li key={idx} className="py-2 wrap-anywhere">
                <strong>{ev.step}</strong> <span className="text-mute">{ev.agent}</span>
                <br />
                {ev.detail}
              </li>
            ))}
          </ol>
        </div>
      </div>
    </details>
  );
}
