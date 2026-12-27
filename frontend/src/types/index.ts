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
  /** Server-computed (is_staff || is_superuser), read-only. Gates the
   *  system-monitoring dashboard; regular accounts never see it. */
  is_admin?: boolean;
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

/* ── Dashboard APIs ──────────────────────────────────────────────────── */

/** One row of GET /api/auth/activity/ — summary + expandable detail, no text bodies. */
export interface ActivityItem {
  kind: "scan" | "paraphrase" | "humanize" | "grammar" | "document";
  id: number;
  title: string;
  created_at: string | null;
  /** scan → similarity %, rewrite → change %, grammar → quality score, document → null */
  score: number | null;
  status: string;
  detail: Record<string, string | number>;
}

/** GET /api/admin/overview/ */
export interface AdminOverview {
  users: {
    total: number;
    active_30d: number;
    new_7d: number;
    new_30d: number;
    premium: number;
    verified: number;
    by_role: Record<string, number>;
  };
  scans: {
    total: number;
    last_30d: number;
    completed: number;
    failed: number;
    success_rate_percent: number;
    avg_duration_ms: number;
    avg_similarity_percent: number;
  };
  activity: {
    logins_30d: number;
    events_30d: number;
    error_rate_percent: number;
    scans_per_active_user: number;
  };
  period: string;
}

/** One row of GET /api/admin/users/ */
export interface AdminUserRow {
  id: number;
  email: string;
  username: string;
  role: string;
  university: string;
  is_premium: boolean;
  email_verified: boolean;
  is_active: boolean;
  scans_this_month: number;
  scans_limit: number;
  storage_used_mb: number;
  date_joined: string;
  last_login: string | null;
  total_scans: number;
  last_ip: string | null;
  status: "active" | "unverified" | "disabled";
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

/** GET /api/admin/feature-usage/ */
export interface FeatureUsage {
  period_days: number;
  totals: Record<string, number>;
  daily: Array<Record<string, number> & { date: string }>;
}

/** One row of GET /api/admin/activity/ — the audit stream. */
export interface AuditEntry {
  id: number;
  action: string;
  user_email: string | null;
  resource_type: string;
  resource_id: number | null;
  ip_address: string | null;
  user_agent: string;
  details: Record<string, unknown>;
  created_at: string;
}
