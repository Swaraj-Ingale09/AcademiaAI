import { useMutation } from "@tanstack/react-query";
import toast from "react-hot-toast";
import api from "@/services/api";

interface ParagraphScore {
  text: string;
  score: number;
  word_count: number;
}

interface AIResult {
  overall_score: number;
  confidence: number;
  is_ai: boolean;
  paragraph_scores: ParagraphScore[];
  sentence_scores: { text: string; score: number }[];
  metrics: Record<string, number>;
}

export function useAIDetect() {
  return useMutation({
    mutationFn: async (text: string) => {
      const { data } = await api.post<AIResult>("/plagiarism/ai-detect/", { text });
      return data;
    },
    onSuccess: () => {
      toast.success("AI detection complete");
    },
    onError: (err: any) => {
      const msg = err.response?.data?.message || err.response?.data?.detail || err.response?.data?.error || "Detection failed";
      toast.error(msg);
    },
  });
}
