export interface User {
  id: number;
  email: string;
  username: string;
  university: string;
  role: "student" | "researcher" | "advisor";
  is_premium: boolean;
  storage_used: number;
  storage_used_mb: number;
  storage_limit: number;
  storage_limit_mb: number;
  scans_this_month: number;
  scans_limit: number;
  can_scan: boolean;
  email_verified?: boolean;
}

export interface Tokens {
  access: string;
  refresh: string;
}

export interface RegisterResponse {
  user: User;
  tokens: Tokens;
  message?: string;
  /** Present only when the backend runs in DEBUG — lets dev users verify
   *  without a real mail server (console backend never delivers mail). */
  verification_url?: string;
}

export interface PlagiarismScan {
  id: number;
  document_name: string;
  original_text: string;
  overall_score: number;
  ai_generated_score: number;
  word_count: number;
  sentence_count: number;
  status: "pending" | "processing" | "completed" | "failed";
  scan_duration_ms: number;
  sources_searched: number;
  scanned_at: string;
  matches: PlagiarismMatch[];
  ai_result?: AIScanResult;
}

export interface PlagiarismMatch {
  id: number;
  matched_text: string;
  source_url: string;
  source_title: string;
  source_snippet: string;
  similarity_score: number;
  match_type: "exact" | "paraphrased" | "structural" | "ai";
  position_start: number;
  position_end: number;
  confidence: number;
  engine: string;
}

export interface AIScanResult {
  overall_score: number;
  confidence: number;
  paragraph_scores: ParagraphScore[];
  sentence_scores: SentenceScore[];
  metrics: Record<string, number>;
}

export interface ParagraphScore {
  text: string;
  score: number;
  word_count: number;
}

export interface SentenceScore {
  text: string;
  score: number;
}

export interface RewriteHistory {
  id: number;
  original_text: string;
  rewritten_text: string;
  mode: string;
  original_word_count: number;
  rewritten_word_count: number;
  change_percentage: number;
  created_at: string;
}

export interface GrammarCheck {
  id: number;
  text: string;
  corrected_text: string;
  issues: GrammarIssue[];
  score: number;
  mode: string;
  issue_count: number;
}

export interface GrammarIssue {
  type: "grammar" | "spelling" | "punctuation" | "style" | "clarity";
  original: string;
  suggestion: string;
  explanation: string;
  severity: "low" | "medium" | "high";
  position_start: number;
  position_end: number;
}

export interface Document {
  id: number;
  title: string;
  doc_type: string;
  format_standard: string;
  content: Record<string, unknown>;
  status: string;
  word_count: number;
  created_at: string;
  updated_at: string;
}

export interface StandardsCheck {
  id: number;
  standard: string;
  passed: boolean;
  score: number;
  issues: FormatIssue[];
  checked_at: string;
}

export interface FormatIssue {
  type: string;
  line: number;
  message: string;
  suggestion: string;
}

export interface Citation {
  id: number;
  doi: string;
  title: string;
  authors: string[];
  year: string;
  journal: string;
  volume: string;
  issue: string;
  pages: string;
  url: string;
  publisher: string;
  citation_style: string;
  formatted_citation: string;
  verified: boolean;
  created_at: string;
}

export interface SearchResult {
  id?: string;
  title: string;
  authors: string[];
  year?: number;
  abstract?: string;
  journal?: string;
  doi?: string;
  url: string;
  citation_count?: number;
}

export interface UserStats {
  total_scans: number;
  total_rewrites: number;
  total_grammar_checks: number;
  total_documents: number;
  scans_this_month: number;
  scans_limit: number;
  storage_used_mb: number;
  storage_limit_mb: number;
  is_premium: boolean;
}
