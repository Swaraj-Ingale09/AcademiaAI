import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import api from "@/services/api";
import { queryKeys } from "./queryKeys";

interface ParaphraseResult {
  output: string;
  original_word_count: number;
  rewritten_word_count: number;
  change_percentage: number;
  mode: string;
}

export function useParaphrase() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (payload: { text: string; mode: string; synonym_level: number }) => {
      const { data } = await api.post<ParaphraseResult>("/plagiarism/paraphrase/", payload);
      return data;
    },
    onSuccess: () => {
      toast.success("Paraphrased successfully");
      queryClient.invalidateQueries({ queryKey: queryKeys.paraphrase.history() });
    },
    onError: (err: any) => {
      const msg = err.response?.data?.message || err.response?.data?.detail || err.response?.data?.error || "Paraphrasing failed";
      toast.error(msg);
    },
  });
}

export function useParaphraseHistory() {
  return useQuery({
    queryKey: queryKeys.paraphrase.history(),
    queryFn: async () => {
      const { data } = await api.get("/plagiarism/rewrite-history/");
      return data.results || data;
    },
  });
}
