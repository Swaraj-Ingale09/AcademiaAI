import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import api from "@/services/api";
import { queryKeys } from "./queryKeys";

interface GrammarIssue {
  type: string;
  original: string;
  suggestion: string;
  explanation: string;
  severity: string;
  position_start: number;
  position_end: number;
}

interface GrammarResult {
  corrected_text: string;
  issues: GrammarIssue[];
  score: number;
  issue_count: number;
}

export function useGrammarCheck() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (payload: { text: string; mode: string }) => {
      const { data } = await api.post<GrammarResult>("/plagiarism/grammar/", payload);
      return data;
    },
    onSuccess: (data) => {
      const count = data.issues?.length || 0;
      toast.success(`Found ${count} issue${count !== 1 ? "s" : ""}`);
      queryClient.invalidateQueries({ queryKey: queryKeys.grammar.history() });
    },
    onError: (err: any) => {
      const msg = err.response?.data?.message || err.response?.data?.detail || err.response?.data?.error || "Grammar check failed";
      toast.error(msg);
    },
  });
}

export function useGrammarHistory() {
  return useQuery({
    queryKey: queryKeys.grammar.history(),
    queryFn: async () => {
      const { data } = await api.get("/plagiarism/grammar-checks/");
      return data.results || data;
    },
  });
}
