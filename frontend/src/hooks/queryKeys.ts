export const queryKeys = {
  plagiarism: {
    all: ["plagiarism"] as const,
    check: (text: string) => ["plagiarism", "check", text] as const,
    history: () => ["plagiarism", "history"] as const,
  },
  aiDetection: {
    all: ["aiDetection"] as const,
    detect: (text: string) => ["aiDetection", "detect", text] as const,
  },
  paraphrase: {
    all: ["paraphrase"] as const,
    rewrite: (text: string, mode: string) => ["paraphrase", "rewrite", text, mode] as const,
    history: () => ["paraphrase", "history"] as const,
  },
  grammar: {
    all: ["grammar"] as const,
    check: (text: string, mode: string) => ["grammar", "check", text, mode] as const,
    history: () => ["grammar", "history"] as const,
  },
  humanize: {
    all: ["humanize"] as const,
    process: (text: string, mode: string) => ["humanize", "process", text, mode] as const,
  },
  formatCheck: {
    all: ["formatCheck"] as const,
    check: (text: string, standards: string[]) => ["formatCheck", "check", text, standards] as const,
  },
  citations: {
    all: ["citations"] as const,
    list: () => ["citations", "list"] as const,
  },
  research: {
    all: ["research"] as const,
    search: (query: string, source: string) => ["research", "search", query, source] as const,
  },
  user: {
    all: ["user"] as const,
    stats: () => ["user", "stats"] as const,
    documents: () => ["user", "documents"] as const,
  },
} as const;
