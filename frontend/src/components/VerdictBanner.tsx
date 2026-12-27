import type { AuditReport } from "../types";
import { VERDICTS, VERDICT_ORDER } from "../verdict";

export function VerdictBanner({ report }: { report: AuditReport }) {
  const { safety_score: score, findings } = report;
  const counts = {
    ILLEGAL: report.illegal_count,
    UNFAVORABLE: report.unfavorable_count,
    SAFE: report.safe_count,
  };
  const worst = VERDICT_ORDER.find((type) => counts[type] > 0) ?? "SAFE";

  const [lead, highlight, note] = {
    ILLEGAL: [
      "Chưa nên ký.",
      `Có ${counts.ILLEGAL} điều trái luật.`,
      "Hãy yêu cầu sửa các điều bên dưới trước khi ký. Mỗi điều đều có câu sửa để bạn sao chép.",
    ],
    UNFAVORABLE: [
      "Nên thương lượng.",
      `Có ${counts.UNFAVORABLE} điều bất lợi.`,
      "Không phát hiện điều trái luật, nhưng bạn nên đề nghị sửa các điều bất lợi bên dưới.",
    ],
    SAFE: [
      "Hợp đồng ổn.",
      "Chưa phát hiện vấn đề.",
      `Đã kiểm tra ${findings.length} điều, không thấy điều nào trái luật hoặc bất lợi.`,
    ],
  }[worst];

  return (
    <section className="px-4 py-12 sm:px-6 lg:py-16">
      <div className="mx-auto grid max-w-6xl items-center gap-10 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div>
          <h1 className="text-4xl leading-[1.15] sm:text-5xl lg:text-6xl">
            {lead} <span className={`block ${VERDICTS[worst].text}`}>{highlight}</span>
          </h1>
          <p className="mt-5 max-w-xl text-xl text-mute">{note}</p>
        </div>

        <div className="card p-7 shadow-[0_20px_60px_rgb(0_0_0/0.08)]">
          <h2 className="font-sans text-xl font-bold">Điểm an toàn</h2>
          <div className="relative mx-auto my-4 h-40 w-40">
            <svg viewBox="0 0 100 100" className="h-full w-full -rotate-90" aria-hidden="true">
              <circle cx="50" cy="50" r="43" fill="none" strokeWidth="9" className="stroke-line" />
              {score > 0 && (
                <circle
                  cx="50"
                  cy="50"
                  r="43"
                  fill="none"
                  strokeWidth="9"
                  strokeLinecap="round"
                  pathLength="100"
                  strokeDasharray={`${score} 100`}
                  stroke="currentColor"
                  className={VERDICTS[worst].text}
                />
              )}
            </svg>
            <p className="absolute inset-0 flex flex-col items-center justify-center leading-none">
              <strong className="text-4xl">{score}</strong>
              <span className="mt-1.5 text-base text-mute">trên 100</span>
            </p>
          </div>
          <ul className="space-y-3">
            {VERDICT_ORDER.map((type) => {
              const { icon: Icon, label, text } = VERDICTS[type];
              return (
                <li key={type} className={text}>
                  <div className="flex items-center gap-2 text-base font-semibold">
                    <Icon aria-hidden="true" className="h-5 w-5" />
                    {label}
                    <span className="ml-auto">{counts[type]} điều</span>
                  </div>
                  <div className="mt-1 h-2 overflow-hidden rounded-full bg-sand">
                    <div
                      className="h-full rounded-full bg-current"
                      style={{ width: `${(counts[type] / findings.length) * 100}%` }}
                    />
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      </div>
    </section>
  );
}
