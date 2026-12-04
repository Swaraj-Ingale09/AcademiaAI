import { useMutation } from "@tanstack/react-query";
import toast from "react-hot-toast";
import api from "@/services/api";

export interface WritingMetrics {
  readability_score: number;
  grade_level: string;
  flesch_kincaid: number;
  coleman_liau: number;
  automated_readability: number;
  word_count: number;
  sentence_count: number;
  paragraph_count: number;
  avg_words_per_sentence: number;
  avg_chars_per_word: number;
  passive_voice_pct: number;
  adverb_density: number;
  vocabulary_richness: number;
  sentence_variety: number;
  transition_density: number;
  issues: { type: string; severity: string; message: string }[];
  suggestions: string[];
}

export function useWritingAnalysis() {
  return useMutation({
    mutationFn: async (text: string) => {
      const { data } = await api.post<WritingMetrics>("/writing/analyze/", { text });
      return data;
    },
    onSuccess: () => {
      toast.success("Writing analysis complete");
    },
    onError: (err: any) => {
      const msg = err.response?.data?.error || "Analysis failed";
      toast.error(msg);
    },
  });
}
