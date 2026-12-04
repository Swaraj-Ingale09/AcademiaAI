import { useMutation } from "@tanstack/react-query";
import toast from "react-hot-toast";
import api from "@/services/api";

interface HumanizeResult {
  output: string;
  original_word_count: number;
  humanized_word_count: number;
  mode: string;
}

export function useHumanize() {
  return useMutation({
    mutationFn: async (payload: { text: string; mode: string }) => {
      const { data } = await api.post<HumanizeResult>("/plagiarism/humanize/", payload);
      return data;
    },
    onSuccess: () => {
      toast.success("Text humanized successfully");
    },
    onError: (err: any) => {
      const msg = err.response?.data?.message || err.response?.data?.detail || err.response?.data?.error || "Humanization failed";
      toast.error(msg);
    },
  });
}
