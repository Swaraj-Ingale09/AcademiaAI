import { http, HttpResponse } from 'msw';

// Base URL matches the api.ts default: "/api" (relative path).
// MSW intercepts at the path level when using setupServer for Node.
// We use a wildcard base so tests work regardless of VITE_API_URL.
const base = 'http://localhost';

export const handlers = [
  // ─── Auth ──────────────────────────────────────────────────────────────────

  http.post(`${base}/api/auth/login/`, () => {
    return HttpResponse.json(
      { access: 'mock-access-token', refresh: 'mock-refresh-token' },
      { status: 200 }
    );
  }),

  http.get(`${base}/api/auth/profile/`, () => {
    return HttpResponse.json(
      {
        id: 1,
        email: 'test@example.com',
        username: 'testuser',
        university: 'MIT',
        role: 'student',
        is_premium: false,
        storage_used: 0,
        storage_used_mb: 0,
        storage_limit: 1073741824,
        storage_limit_mb: 1024,
        scans_this_month: 0,
        scans_limit: 50,
        can_scan: true,
      },
      { status: 200 }
    );
  }),

  http.post(`${base}/api/auth/register/`, () => {
    return HttpResponse.json(
      {
        user: {
          id: 2,
          email: 'new@example.com',
          username: 'newuser',
          university: 'MIT',
          role: 'student',
          is_premium: false,
          storage_used: 0,
          storage_used_mb: 0,
          storage_limit: 1073741824,
          storage_limit_mb: 1024,
          scans_this_month: 0,
          scans_limit: 50,
          can_scan: true,
        },
        tokens: { access: 'tok', refresh: 'ref' },
      },
      { status: 201 }
    );
  }),

  http.post(`${base}/api/auth/token/refresh/`, () => {
    return HttpResponse.json({ access: 'new-access-token' }, { status: 200 });
  }),

  http.post(`${base}/api/auth/logout/`, () => {
    return HttpResponse.json({ detail: 'signed out' }, { status: 204 });
  }),

  // ─── Plagiarism ────────────────────────────────────────────────────────────

  http.post(`${base}/api/plagiarism/check/`, () => {
    return HttpResponse.json(
      { scan_id: '123', status: 'submitted' },
      { status: 202 }
    );
  }),

  http.get(`${base}/api/plagiarism/status/123/`, () => {
    return HttpResponse.json(
      {
        scan_id: '123',
        status: 'completed',
        overall_score: 12.5,
        ai_generated_score: 8.0,
        word_count: 250,
        sources_searched: 50,
        scan_duration_ms: 1200,
        scanned_at: '2026-01-01T00:00:00Z',
        matches: [],
      },
      { status: 200 }
    );
  }),

  // ─── Health ────────────────────────────────────────────────────────────────

  http.get(`${base}/api/health/`, () => {
    return HttpResponse.json(
      { status: 'ok', database: 'connected', redis: 'connected', disk_usage: 42 },
      { status: 200 }
    );
  }),

  http.get(`${base}/api/metrics/`, () => {
    return HttpResponse.json(
      {
        total_scans: 128,
        scans_last_30_days: 42,
        active_users_30_days: 17,
        avg_scan_time_ms: 1850,
        error_rate_percent: 0.8,
        period: '30_days',
      },
      { status: 200 }
    );
  }),

  // ─── Personal dashboard (regular users) ────────────────────────────────────

  http.get(`${base}/api/auth/stats/`, () => {
    return HttpResponse.json(
      {
        total_scans: 12,
        total_rewrites: 7,
        total_grammar_checks: 5,
        total_documents: 3,
        scans_this_month: 4,
        scans_limit: 50,
        storage_used_mb: 12.4,
        storage_limit_mb: 1024,
        is_premium: false,
      },
      { status: 200 }
    );
  }),

  http.get(`${base}/api/auth/activity/`, () => {
    return HttpResponse.json(
      {
        results: [
          {
            kind: 'scan',
            id: 1,
            title: 'Thesis draft',
            created_at: '2026-12-20T10:30:00Z',
            score: 12.5,
            status: 'completed',
            detail: {
              ai_generated_score: 8.2,
              word_count: 2400,
              sentence_count: 142,
              sources_searched: 50,
              scan_duration_ms: 1850,
              matches_count: 3,
            },
          },
          {
            kind: 'grammar',
            id: 2,
            title: 'Grammar check · standard',
            created_at: '2026-12-19T15:00:00Z',
            score: 88.0,
            status: 'completed',
            detail: { issue_count: 6, mode: 'standard', duration_ms: 640 },
          },
        ],
      },
      { status: 200 }
    );
  }),

  // ─── Admin console (staff only —403 otherwise) ─────────────────────────────

  http.get(`${base}/api/admin/overview/`, () => {
    return HttpResponse.json(
      {
        users: {
          total: 42,
          active_30d: 17,
          new_7d: 3,
          new_30d: 9,
          premium: 6,
          verified: 39,
          by_role: { student: 30, researcher: 8, advisor: 4 },
        },
        scans: {
          total: 128,
          last_30d: 42,
          completed: 126,
          failed: 2,
          success_rate_percent: 98.4,
          avg_duration_ms: 1850,
          avg_similarity_percent: 14.2,
        },
        activity: {
          logins_30d: 64,
          events_30d: 310,
          error_rate_percent: 0.65,
          scans_per_active_user: 2.5,
        },
        period: '30_days',
      },
      { status: 200 }
    );
  }),

  http.get(`${base}/api/admin/users/`, () => {
    return HttpResponse.json(
      {
        count: 2,
        next: null,
        previous: null,
        results: [
          {
            id: 1,
            email: 'test@example.com',
            username: 'testuser',
            role: 'student',
            university: 'MIT',
            is_premium: false,
            email_verified: true,
            is_active: true,
            scans_this_month: 4,
            scans_limit: 50,
            storage_used_mb: 12.4,
            date_joined: '2026-01-01T00:00:00Z',
            last_login: '2026-12-20T10:00:00Z',
            total_scans: 12,
            last_ip: '203.0.113.9',
            status: 'active',
          },
          {
            id: 2,
            email: 'second@example.com',
            username: 'seconduser',
            role: 'researcher',
            university: 'ETH Zurich',
            is_premium: true,
            email_verified: true,
            is_active: true,
            scans_this_month: 1,
            scans_limit: 999999,
            storage_used_mb: 3.1,
            date_joined: '2026-02-01T00:00:00Z',
            last_login: '2026-12-18T08:00:00Z',
            total_scans: 5,
            last_ip: '198.51.100.4',
            status: 'active',
          },
        ],
      },
      { status: 200 }
    );
  }),

  http.get(`${base}/api/admin/feature-usage/`, () => {
    const daily = Array.from({ length: 30 }, (_, i) => {
      const d = new Date(2026, 11, 1 + i);
      const iso = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
      return {
        date: iso,
        scans: i % 4,
        ai_detects: i % 3,
        paraphrases: i % 5,
        humanizes: i % 2,
        grammar_checks: i % 6,
        documents: i % 7 === 0 ? 1 : 0,
      };
    });
    return HttpResponse.json(
      {
        period_days: 30,
        totals: {
          scans: 128,
          ai_detects: 54,
          paraphrases: 41,
          humanizes: 22,
          grammar_checks: 63,
          documents: 18,
          citations: 30,
          format_checks: 12,
        },
        daily,
      },
      { status: 200 }
    );
  }),

  http.get(`${base}/api/admin/activity/`, () => {
    return HttpResponse.json(
      {
        count: 2,
        next: null,
        previous: null,
        results: [
          {
            id: 1,
            action: 'login',
            user_email: 'test@example.com',
            resource_type: 'auth',
            resource_id: null,
            ip_address: '203.0.113.9',
            user_agent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0',
            details: {},
            created_at: '2026-12-20T10:00:00Z',
          },
          {
            id: 2,
            action: 'scan_completed',
            user_email: 'second@example.com',
            resource_type: 'plagiarism',
            resource_id: 128,
            ip_address: '198.51.100.4',
            user_agent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_6) Safari/605.1',
            details: { score: 12.5, words: 2400 },
            created_at: '2026-12-20T09:45:00Z',
          },
        ],
      },
      { status: 200 }
    );
  }),

  http.get(`${base}/api/admin/actions/`, () => {
    return HttpResponse.json(
      { actions: ['login', 'register', 'scan_completed', 'scan_started', 'ai_detect'] },
      { status: 200 }
    );
  }),
];
