import { useQuery } from "@tanstack/react-query";
import api from "@/services/api";
import { queryKeys } from "./queryKeys";

export interface Paper {
  title: string;
  authors: string[];
  year: number;
  abstract: string;
  url: string;
  source: string;
  citation_count?: number;
}

interface SearchResponse {
  results: Paper[];
  count: number;
  source: string;
}

export function useResearchSearch(query: string, source: string, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.research.search(query, source),
    queryFn: async () => {
      const { data } = await api.get<SearchResponse>("/documents/citations/search/", {
        params: { q: query, source, limit: 20 },
      });
      return { results: data.results || [], total: data.count || 0 };
    },
    enabled,
  });
}
