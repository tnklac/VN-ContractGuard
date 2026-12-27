import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";

export function LoadingPanel() {
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => setElapsed((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  return (
    <div className="flex min-h-[70vh] flex-col items-center justify-center gap-4 px-4 text-center">
      <Loader2 aria-hidden="true" className="h-12 w-12 animate-spin text-leaf" />
      <h2 role="status" className="text-3xl">
        Đang kiểm tra hợp đồng
      </h2>
      <p className="max-w-xl text-mute">
        Hệ thống đang tra luật và tranh luận từng điều, thường mất 1 đến 2 phút, hợp đồng dài có thể lâu hơn.
      </p>
      <p>Đã chạy {elapsed} giây</p>
    </div>
  );
}
