import { useState } from "react";
import { Loader2, Send } from "lucide-react";
import type { ChatTurn } from "../types";

interface FollowUpChatProps {
  turns: ChatTurn[];
  loading: boolean;
  onSend: (question: string) => void;
}

const QUICK_PROMPTS = [
  "Điều khoản nào nguy hiểm nhất trong hợp đồng này?",
  "Tôi cần yêu cầu sửa những điểm nào trước khi ký?",
  "Hợp đồng này còn thiếu nội dung bắt buộc nào theo BLLĐ 2019?",
];

export function FollowUpChat({ turns, loading, onSend }: FollowUpChatProps) {
  const [input, setInput] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = input.trim();
    if (!q || loading) return;
    setInput("");
    onSend(q);
  };

  return (
    <section className="bg-ink px-4 py-14 text-white sm:px-6">
      <div className="mx-auto max-w-6xl">
        <h2 className="mb-5 text-3xl sm:text-4xl">Hỏi thêm về hợp đồng này</h2>
        <div className="mb-4 flex flex-wrap gap-2">
          {QUICK_PROMPTS.map((q) => (
            <button
              key={q}
              type="button"
              disabled={loading}
              onClick={() => onSend(q)}
              className="btn border-white/40 bg-transparent text-left font-normal text-white hover:bg-white/15"
            >
              {q}
            </button>
          ))}
        </div>

        {turns.length > 0 && (
          <div aria-live="polite" className="mb-4 space-y-3">
            {turns.map((turn, idx) => (
              <div
                key={idx}
                className={`w-fit max-w-[92%] whitespace-pre-wrap rounded-2xl px-5 py-3 ${
                  turn.role === "user" ? "ml-auto bg-white/15" : "bg-white text-ink"
                }`}
              >
                {turn.content}
              </div>
            ))}
          </div>
        )}

        <form onSubmit={handleSubmit} className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            aria-label="Câu hỏi về hợp đồng"
            placeholder="Ví dụ: Tôi có phải nộp bằng gốc không?"
            className="field flex-1 rounded-full"
          />
          <button
            type="submit"
            disabled={loading || input.trim().length < 2}
            className="btn border-transparent"
          >
            {loading ? (
              <Loader2 aria-hidden="true" className="h-5 w-5 animate-spin" />
            ) : (
              <Send aria-hidden="true" className="h-5 w-5" />
            )}
            Gửi
          </button>
        </form>
      </div>
    </section>
  );
}
