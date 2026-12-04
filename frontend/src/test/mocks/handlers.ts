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
];
