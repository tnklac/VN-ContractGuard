import { useState } from "react";
import { Loader2, MessageSquare, Send } from "lucide-react";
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
    <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <MessageSquare className="h-4 w-4 text-indigo-400" />
          <h3 className="text-sm font-semibold text-white">
            Hỏi đáp nối tiếp (SessionMemory + Reasoning LLM)
          </h3>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {QUICK_PROMPTS.map((q) => (
            <button
              key={q}
              type="button"
              disabled={loading}
              onClick={() => onSend(q)}
              className="rounded-lg border border-slate-700/80 bg-slate-950/70 px-2.5 py-1 text-xs text-slate-300 transition hover:border-indigo-500/40 hover:text-indigo-200 disabled:opacity-50"
            >
              {q}
            </button>
          ))}
        </div>
      </div>

      {turns.length > 0 && (
        <div className="mb-4 max-h-64 space-y-3 overflow-y-auto rounded-xl border border-slate-800/80 bg-slate-950/60 p-4">
          {turns.map((turn, idx) => (
            <div
              key={idx}
              className={`flex ${
                turn.role === "user" ? "justify-end" : "justify-start"
              }`}
            >
              <div
                className={`max-w-[85%] rounded-xl px-3.5 py-2.5 text-sm leading-relaxed whitespace-pre-wrap ${
                  turn.role === "user"
                    ? "bg-indigo-600 text-white"
                    : "border border-slate-800 bg-slate-900 text-slate-200"
                }`}
              >
                {turn.content}
              </div>
            </div>
          ))}
        </div>
      )}

      <form onSubmit={handleSubmit} className="flex gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Đặt câu hỏi về bất kỳ điều khoản nào trong báo cáo..."
          className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm text-slate-100 placeholder-slate-500 outline-none focus:border-indigo-500"
        />
        <button
          type="submit"
          disabled={loading || input.trim().length < 2}
          className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Send className="h-4 w-4" />
          )}
          Gửi
        </button>
      </form>
    </div>
  );
}
