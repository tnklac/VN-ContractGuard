import { CheckCircle2, OctagonAlert, TriangleAlert } from "lucide-react";
import type { ViolationType } from "./types";

export const VERDICTS = {
  ILLEGAL: {
    label: "Trái luật",
    group: "Phải sửa",
    icon: OctagonAlert,
    text: "text-bad",
    soft: "bg-bad-soft",
  },
  UNFAVORABLE: {
    label: "Bất lợi",
    group: "Nên thương lượng",
    icon: TriangleAlert,
    text: "text-warn",
    soft: "bg-warn-soft",
  },
  SAFE: {
    label: "Ổn",
    group: "Ổn",
    icon: CheckCircle2,
    text: "text-ok",
    soft: "bg-ok-soft",
  },
} as const;

export const VERDICT_ORDER: ViolationType[] = ["ILLEGAL", "UNFAVORABLE", "SAFE"];
