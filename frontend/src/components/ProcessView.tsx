import type { ReactNode } from "react";
import {
  BookOpen,
  Calculator,
  ChevronDown,
  Gavel,
  Shield,
  UserCheck,
  UserSearch,
  Users,
  type LucideIcon,
} from "lucide-react";
import type { ClauseFinding, TraceEvent, ViolationType } from "../types";
import { VERDICTS } from "../verdict";

interface ProcessViewProps {
  finding: ClauseFinding;
  trace: TraceEvent[]; // only the events of this clause
}

function Step({
  icon: Icon,
  title,
  children,
}: {
  icon: LucideIcon;
  title: string;
  children: ReactNode;
}) {
  return (
    <li className="relative grid grid-cols-[2.75rem_minmax(0,1fr)] gap-4 pb-7 last:pb-0 not-last:before:absolute not-last:before:left-[1.3rem] not-last:before:top-11 not-last:before:bottom-0 not-last:before:w-0.5 not-last:before:bg-line">
      <span className="grid h-11 w-11 place-items-center rounded-full bg-leaf text-white">
        <Icon aria-hidden="true" className="h-5 w-5" />
      </span>
      <div className="pt-1.5">
        <h3 className="text-lg">{title}</h3>
        {children}
      </div>
    </li>
  );
}

function Verdict({ type }: { type: ViolationType }) {
  return <strong className={VERDICTS[type].text}>{VERDICTS[type].label}</strong>;
}

export function ProcessView({ finding, trace }: ProcessViewProps) {
  const find = (step: string) => trace.find((ev) => ev.step === step);
  const retrieve = find("rag_retrieve");
  const route = find("rag_route");
  const rules = find("mcp_rule_check");
  const specialist = find("specialist_analysis");
  const debateEvent = find("multi_agent_debate");
  const debate = finding.debate_summary;

  const citationCount = retrieve?.detail.match(/(\d+) citations/)?.[1];
  const violations = (rules?.metadata.violations as string[] | undefined) ?? [];
  const initial = (specialist?.metadata.violation_type ??
    debateEvent?.metadata.before ??
    finding.violation_type) as ViolationType;
  const confidence = specialist?.detail.match(/conf=([\d.]+)/)?.[1];

  return (
    <details className="group/process">
      <summary className="btn w-fit">
        Xem cách hệ thống kết luận
        <ChevronDown
          aria-hidden="true"
          className="h-5 w-5 transition-transform group-open/process:rotate-180"
        />
      </summary>

      <ol className="mt-6">
        {(route || retrieve) && (
          <Step icon={BookOpen} title="Tra luật">
            {route ? (
              <p>Điều khoản hành chính thông thường, không cần tra luật.</p>
            ) : (
              <p>
                Tìm được {citationCount} điều luật để đối chiếu.
                {find("rag_rewrite") &&
                  " Kết quả đầu chưa đủ sát, nên hệ thống viết lại câu tra cứu."}
                {find("rag_web_fallback") && " Sau đó tra thêm văn bản cập nhật."}
              </p>
            )}
          </Step>
        )}

        {rules && (
          <Step icon={Calculator} title="Công cụ kiểm tra số liệu">
            <p>
              {violations.length > 0
                ? `Phát hiện ${violations.length} lỗi so với quy định.`
                : "Không phát hiện lỗi so với quy định."}
            </p>
          </Step>
        )}

        <Step icon={UserSearch} title="Chuyên viên đánh giá">
          <p>
            Gắn nhãn <Verdict type={initial} />
            {confidence && `, độ tin cậy ${Math.round(Number(confidence) * 100)}%`}.
          </p>
        </Step>

        {debate ? (
          <>
            <Step icon={Users} title={`Hai bên tranh luận (${debate.rounds} vòng)`}>
              {debate.rounds > 1 && <p className="text-mute">Đây là lời ở vòng cuối.</p>}
              <div className="mt-3 space-y-4">
                <div className="max-w-[92%] rounded-2xl rounded-tl-sm bg-advocate-soft px-5 py-4">
                  <strong className="mb-1 flex items-center gap-2 text-base text-advocate">
                    <UserCheck aria-hidden="true" className="h-5 w-5 shrink-0" />
                    Advocate, bảo vệ người ký
                  </strong>
                  <p className="whitespace-pre-wrap">{debate.advocate_view}</p>
                </div>
                <div className="ml-auto max-w-[92%] rounded-2xl rounded-tr-sm bg-counsel-soft px-5 py-4">
                  <strong className="mb-1 flex items-center gap-2 text-base text-counsel">
                    <Shield aria-hidden="true" className="h-5 w-5 shrink-0" />
                    Counsel, tìm ngoại lệ hợp pháp
                  </strong>
                  <p className="whitespace-pre-wrap">{debate.counsel_view}</p>
                </div>
              </div>
            </Step>

            <Step icon={Gavel} title="Judge chốt">
              <p>
                {initial === finding.violation_type ? (
                  <>
                    Giữ nhãn <Verdict type={finding.violation_type} />.
                  </>
                ) : (
                  <>
                    Đổi nhãn từ <Verdict type={initial} /> sang{" "}
                    <Verdict type={finding.violation_type} />.
                  </>
                )}
              </p>
              <p className="mt-2 whitespace-pre-wrap">{debate.judge_verdict}</p>
            </Step>
          </>
        ) : (
          <Step icon={Gavel} title="Kết luận">
            <p>
              {specialist?.metadata.mode === "full"
                ? "Không cần tranh luận, vì điều khoản ổn và độ tin cậy đủ cao."
                : "Chế độ đang chọn không có bước tranh luận."}
            </p>
          </Step>
        )}
      </ol>
    </details>
  );
}
