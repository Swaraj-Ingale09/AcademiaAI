import { useMutation } from "@tanstack/react-query";
import toast from "react-hot-toast";
import api from "@/services/api";

/** Modes accepted by POST /api/plagiarism/humanize/ (HumanizeRequestSerializer). */
export const HUMANIZE_MODES = ["standard", "aggressive", "academic"] as const;
export type HumanizeMode = (typeof HUMANIZE_MODES)[number];

/** Response of POST /api/plagiarism/humanize/ (HumanizeView). */
export interface HumanizeResult {
  output: string;
  original_word_count: number;
  humanized_word_count: number;
  mode: HumanizeMode;
  duration_ms: number;
}

export function useHumanize() {
  return useMutation({
    mutationFn: async (payload: { text: string; mode: HumanizeMode }) => {
      const { data } = await api.post<HumanizeResult>("/plagiarism/humanize/", payload);
      return data;
    },
    onSuccess: (data) => {
      toast.success(`Humanized in ${(data.duration_ms / 1000).toFixed(1)}s`);
    },
    onError: (err: any) => {
      const msg =
        err.response?.data?.error ||
        err.response?.data?.detail ||
        err.message ||
        "Humanization failed";
      toast.error(msg);
    },
  });
}
