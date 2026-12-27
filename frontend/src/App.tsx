import { useEffect, useRef, useState } from "react";
import { Download, FilePlus2, OctagonAlert, Scale } from "lucide-react";
import {
  auditContractFile,
  auditContractText,
  fetchHealth,
  fetchSampleContracts,
  getExportUrl,
  sendFollowUp,
} from "./api";
import { ClauseItem } from "./components/ClauseItem";
import { FollowUpChat } from "./components/FollowUpChat";
import { InputPanel } from "./components/InputPanel";
import { LoadingPanel } from "./components/LoadingPanel";
import { TechDetails } from "./components/TechDetails";
import { VerdictBanner } from "./components/VerdictBanner";
import type {
  AuditResponse,
  ChatTurn,
  HealthResponse,
  SampleContract,
} from "./types";
import { VERDICTS, VERDICT_ORDER } from "./verdict";

export default function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [samples, setSamples] = useState<SampleContract[]>([]);
  const [auditData, setAuditData] = useState<AuditResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [chatTurns, setChatTurns] = useState<ChatTurn[]>([]);
  const [chatLoading, setChatLoading] = useState(false);
  const [formKey, setFormKey] = useState(0);
  const resultRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => {});
    fetchSampleContracts().then(setSamples).catch(() => {});
  }, []);

  // Results live below the form on the same page, so bring them into view.
  useEffect(() => {
    if (loading || auditData || error) resultRef.current?.scrollIntoView();
  }, [loading, auditData, error]);

  const handleAuditSuccess = (res: AuditResponse) => {
    setAuditData(res);
    setChatTurns([]);
  };

  const handleSubmitText = async (
    params: Parameters<typeof auditContractText>[0]
  ) => {
    setLoading(true);
    setError(null);
    setAuditData(null);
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
    setAuditData(null);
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

  const report = auditData?.report;
  const groups = VERDICT_ORDER.map((type) => ({
    type,
    findings: report?.findings.filter((f) => f.violation_type === type) ?? [],
  })).filter((g) => g.findings.length > 0);

  return (
    <div className="min-h-screen">
      <header className="z-10 border-b border-line bg-paper px-4 sm:sticky sm:top-0 sm:px-6">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 py-4">
          <div className="flex items-center gap-3 text-xl font-bold">
            <span className="grid h-10 w-10 place-items-center rounded-full bg-leaf text-white">
              <Scale aria-hidden="true" className="h-5 w-5" />
            </span>
            VN-ContractGuard
          </div>
          {auditData && (
            <div className="flex flex-wrap gap-2">
              <a href={getExportUrl(auditData.session_id, "markdown")} className="btn">
                <Download aria-hidden="true" className="h-5 w-5" />
                Tải báo cáo
              </a>
              <a href={getExportUrl(auditData.session_id, "json")} className="btn">
                Tải JSON
              </a>
              <button
                type="button"
                onClick={() => {
                  setAuditData(null);
                  setError(null);
                  setFormKey((k) => k + 1);
                  window.scrollTo(0, 0);
                }}
                className="btn btn-primary"
              >
                <FilePlus2 aria-hidden="true" className="h-5 w-5" />
                Hợp đồng mới
              </button>
            </div>
          )}
        </div>
      </header>

      <main>
        <InputPanel
          key={formKey}
          samples={samples}
          loading={loading}
          health={health}
          onSubmitText={handleSubmitText}
          onSubmitFile={handleSubmitFile}
        />

        <div ref={resultRef} className="border-t border-line empty:hidden sm:scroll-mt-18">
          {error && (
            <div className="px-4 py-10 sm:px-6">
              <div
                role="alert"
                className="mx-auto flex max-w-6xl items-center gap-3 rounded-2xl bg-bad-soft px-5 py-4 text-bad"
              >
                <OctagonAlert aria-hidden="true" className="h-6 w-6 shrink-0" />
                {error}
              </div>
            </div>
          )}

          {loading && <LoadingPanel />}

          {auditData && report && (
            <div key={auditData.session_id}>
              <VerdictBanner report={report} />

              <div className="bg-sand px-4 py-14 sm:px-6">
                <div className="mx-auto max-w-6xl space-y-12">
                  {groups.map(({ type, findings }, groupIdx) => {
                    const { icon: Icon, group, text } = VERDICTS[type];
                    return (
                      <section key={type} className="space-y-4">
                        <h2 className={`flex items-center gap-3 text-3xl ${text}`}>
                          <Icon aria-hidden="true" className="h-7 w-7 shrink-0" />
                          {group} ({findings.length})
                        </h2>
                        {findings.map((f, idx) => (
                          <ClauseItem
                            key={f.clause_id}
                            finding={f}
                            trace={report.reasoning_trace.filter((ev) =>
                              ev.detail.startsWith(`[${f.clause_id}]`)
                            )}
                            defaultOpen={groupIdx === 0 && idx === 0 && type !== "SAFE"}
                          />
                        ))}
                      </section>
                    );
                  })}

                  {report.missing_mandatory_clauses.length > 0 && (
                    <section className="card rounded-tl-[3.75rem] rounded-br-[3.75rem] px-8 py-9 sm:px-12">
                      <h2 className="mb-3 text-2xl">Hợp đồng còn thiếu nội dung bắt buộc</h2>
                      <ul className="list-disc space-y-1 pl-6">
                        {report.missing_mandatory_clauses.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </section>
                  )}
                </div>
              </div>

              <FollowUpChat turns={chatTurns} loading={chatLoading} onSend={handleSendFollowUp} />

              <div className="px-4 py-10 sm:px-6">
                <div className="mx-auto max-w-6xl">
                  <TechDetails data={auditData} />
                </div>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
