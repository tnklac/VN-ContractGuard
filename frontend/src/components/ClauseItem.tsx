import { useState } from "react";
import { Check, ChevronDown, Copy } from "lucide-react";
import type { ClauseFinding, TraceEvent } from "../types";
import { VERDICTS } from "../verdict";
import { ProcessView } from "./ProcessView";

interface ClauseItemProps {
  finding: ClauseFinding;
  trace: TraceEvent[];
  defaultOpen: boolean;
}

export function ClauseItem({ finding, trace, defaultOpen }: ClauseItemProps) {
  const [copied, setCopied] = useState(false);
  const isSafe = finding.violation_type === "SAFE";

  // "Điều 2. Thử việc\nNội dung..." -> title + body
  const lineBreak = finding.original_text.indexOf("\n");
  const title =
    lineBreak > 0 ? finding.original_text.slice(0, lineBreak) : finding.original_text;
  const body =
    lineBreak > 0 ? finding.original_text.slice(lineBreak + 1) : finding.original_text;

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
    <details open={defaultOpen} className="group/clause card">
      <summary className="flex min-h-16 items-center justify-between gap-4 rounded-3xl px-5 py-4 text-lg font-semibold sm:px-7 sm:text-xl">
        <span className="line-clamp-2">{title}</span>
        <ChevronDown
          aria-hidden="true"
          className="h-6 w-6 shrink-0 transition-transform group-open/clause:rotate-180"
        />
      </summary>

      <div className="space-y-8 px-5 pb-7 pt-1 sm:px-7">
        {isSafe ? (
          <p className="whitespace-pre-wrap">{body}</p>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            <div className={`rounded-2xl p-5 ${VERDICTS[finding.violation_type].soft}`}>
              <h3 className="mb-2 text-lg">Hợp đồng đang ghi</h3>
              <p className="whitespace-pre-wrap">{body}</p>
            </div>
            <div className="rounded-2xl bg-ok-soft p-5">
              <h3 className="mb-2 text-lg">Nên sửa thành</h3>
              <p className="whitespace-pre-wrap">{finding.suggested_redline}</p>
              <button type="button" onClick={handleCopyRedline} className="btn mt-4">
                {copied ? (
                  <Check aria-hidden="true" className="h-5 w-5" />
                ) : (
                  <Copy aria-hidden="true" className="h-5 w-5" />
                )}
                <span aria-live="polite">{copied ? "Đã sao chép" : "Sao chép câu sửa"}</span>
              </button>
            </div>
          </div>
        )}

        {(!isSafe || finding.legal_citations.length > 0) && (
          <div>
            <h3 className="mb-2 text-xl">Căn cứ pháp lý</h3>
            {finding.legal_citations.length === 0 ? (
              <p className="text-mute">
                Hệ thống không trích dẫn được điều luật nào cho điều khoản này.
              </p>
            ) : (
              <ul className="divide-y divide-line">
                {finding.legal_citations.map((cit, idx) => (
                  <li key={`${cit.article}-${idx}`} className="py-3 first:pt-0">
                    <strong className="block">
                      {cit.article}, {cit.law}
                    </strong>
                    {cit.summary}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        <ProcessView finding={finding} trace={trace} />
      </div>
    </details>
  );
}
