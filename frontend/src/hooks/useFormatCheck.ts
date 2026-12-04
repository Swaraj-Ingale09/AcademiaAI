import { useMutation } from "@tanstack/react-query";
import toast from "react-hot-toast";
import api from "@/services/api";

interface FormatIssue {
  type: string;
  message: string;
  suggestion?: string;
  line?: number;
}

interface FormatResult {
  standard: string;
  compliant: boolean;
  score: number;
  issues: FormatIssue[];
}

export function useFormatCheck() {
  return useMutation({
    mutationFn: async (payload: { text?: string; standards: string[]; file?: File; document_id?: number }) => {
      if (payload.file) {
        const fd = new FormData();
        fd.append("file", payload.file);
        fd.append("standards", payload.standards.join(","));
        const { data } = await api.post<{ results: FormatResult[] }>("/documents/check-format/", fd, {
          headers: { "Content-Type": "multipart/form-data" },
        });
        return data.results;
      }
      const body: Record<string, any> = {
        standards: payload.standards,
      };
      if (payload.document_id) {
        body.document_id = payload.document_id;
      } else {
        body.text = payload.text;
      }
      const { data } = await api.post<{ results: FormatResult[] }>("/documents/check-format/", body);
      return data.results;
    },
    onSuccess: () => {
      toast.success("Format check complete");
    },
    onError: (err: any) => {
      const msg = err.response?.data?.message || err.response?.data?.detail || err.response?.data?.error || "Check failed";
      toast.error(msg);
    },
  });
}
