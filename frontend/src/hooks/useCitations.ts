import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import api from "@/services/api";
import { queryKeys } from "./queryKeys";

export interface Citation {
  id: number;
  title: string;
  authors: string[];
  year: string;
  doi: string;
  url: string;
  formatted_citation: string;
  citation_style: string;
  verified: boolean;
}

export function useCitations() {
  const queryClient = useQueryClient();

  const listQuery = useQuery({
    queryKey: queryKeys.citations.list(),
    queryFn: async () => {
      const { data } = await api.get("/documents/citations/");
      return (data.results || data) as Citation[];
    },
  });

  const generateFromDOI = useMutation({
    mutationFn: async (payload: { doi: string; citation_style: string }) => {
      const { data } = await api.post("/documents/citations/create/", {
        doi: payload.doi,
        citation_style: payload.citation_style,
      });
      return data as Citation;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.citations.list() });
      toast.success("Citation generated from DOI");
    },
    onError: (err: any) => {
      const msg = err.response?.data?.message || err.response?.data?.detail || err.response?.data?.error || "DOI lookup failed";
      toast.error(msg);
    },
  });

  const generateFromURL = useMutation({
    mutationFn: async (payload: { url: string; citation_style: string }) => {
      const { data } = await api.post("/documents/citations/create/", {
        url: payload.url,
        citation_style: payload.citation_style,
        title: payload.url,
      });
      return data as Citation;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.citations.list() });
      toast.success("Citation generated from URL");
    },
    onError: (err: any) => {
      const msg = err.response?.data?.message || err.response?.data?.detail || err.response?.data?.error || "URL citation failed";
      toast.error(msg);
    },
  });

  return {
    citations: listQuery.data ?? [],
    isLoading: listQuery.isLoading,
    generateFromDOI,
    generateFromURL,
  };
}
