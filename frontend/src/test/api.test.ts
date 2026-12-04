/**
 * Tests for the Axios instance in src/services/api.ts
 *
 * We use MSW to intercept requests and assert on:
 *   1. The request interceptor attaches the Authorization header from localStorage
 *   2. The response interceptor refreshes the token on a 401
 *   3. window.location.href is set to /login when refresh fails
 *
 * Because api.ts uses a module-level singleton with shared `isRefreshing` /
 * `failedQueue` state, we isolate each test properly via beforeEach cleanup.
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { http, HttpResponse } from 'msw';
import { server } from './mocks/server';

// ─── Helpers ───────────────────────────────────────────────────────────────

function seedTokens(access: string, refresh = 'mock-refresh-token') {
  localStorage.setItem('tokens', JSON.stringify({ access, refresh }));
}

// ─── Tests ─────────────────────────────────────────────────────────────────

describe('api.ts – request interceptor', () => {
  beforeEach(() => localStorage.clear());

  it('attaches Authorization header when tokens exist in localStorage', async () => {
    seedTokens('my-access-token');

    let capturedAuthHeader: string | undefined;

    server.use(
      http.get('http://localhost/api/health/', ({ request }) => {
        capturedAuthHeader = request.headers.get('Authorization') ?? undefined;
        return HttpResponse.json({ status: 'ok' });
      })
    );

    // Dynamically import api to pick up the fresh localStorage state
    const { default: api } = await import('../services/api');
    await api.get('/health/');

    expect(capturedAuthHeader).toBe('Bearer my-access-token');
  });

  it('does NOT attach Authorization header when no token is present', async () => {
    localStorage.removeItem('tokens');

    let capturedAuthHeader: string | null = null;

    server.use(
      http.get('http://localhost/api/health/', ({ request }) => {
        capturedAuthHeader = request.headers.get('Authorization');
        return HttpResponse.json({ status: 'ok' });
      })
    );

    const { default: api } = await import('../services/api');
    await api.get('/health/');

    expect(capturedAuthHeader).toBeNull();
  });
});

describe('api.ts – response interceptor', () => {
  beforeEach(() => localStorage.clear());

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('retries the original request with a new token after a successful token refresh', async () => {
    seedTokens('expired-access-token');

    let healthCallCount = 0;

    server.use(
      // First call → 401, second call (after refresh) → 200
      http.get('http://localhost/api/health/', () => {
        healthCallCount += 1;
        if (healthCallCount === 1) {
          return HttpResponse.json({ detail: 'Unauthorized' }, { status: 401 });
        }
        return HttpResponse.json({ status: 'ok' });
      }),
      // Refresh endpoint succeeds
      http.post('http://localhost/api/auth/token/refresh/', () =>
        HttpResponse.json({ access: 'refreshed-access-token' }, { status: 200 })
      )
    );

    const { default: api } = await import('../services/api');
    const res = await api.get('/health/');

    expect(res.data).toEqual({ status: 'ok' });
    expect(healthCallCount).toBe(2);

    const stored = JSON.parse(localStorage.getItem('tokens') || 'null');
    expect(stored?.access).toBe('refreshed-access-token');
  });

  it('redirects to /login and clears tokens when token refresh fails', async () => {
    seedTokens('expired-access-token');

    // Proxy window.location so href *writes* are captured while href *reads*
    // still resolve to a real absolute URL (jsdom XHR needs it to build URLs).
    let redirectedTo = '';
    const realLocation = window.location;
    const stub: Record<string, any> = {
      get href() { return redirectedTo || realLocation.href; },
      set href(v: string) { redirectedTo = v; },
      assign: (u: string) => realLocation.assign(u),
      replace: (u: string) => realLocation.replace(u),
      reload: () => realLocation.reload(),
      toString: () => realLocation.href,
    };
    for (const p of ['origin', 'protocol', 'host', 'hostname', 'port', 'pathname', 'search', 'hash']) {
      Object.defineProperty(stub, p, { get: () => (realLocation as any)[p], configurable: true });
    }
    Object.defineProperty(window, 'location', {
      value: stub,
      writable: true,
      configurable: true,
    });

    server.use(
      http.get('http://localhost/api/health/', () =>
        HttpResponse.json({ detail: 'Unauthorized' }, { status: 401 })
      ),
      http.post('http://localhost/api/auth/token/refresh/', () =>
        HttpResponse.json({ detail: 'Token expired' }, { status: 401 })
      )
    );

    const { default: api } = await import('../services/api');

    // The interceptor swallows the error after redirecting; catch to prevent
    // an unhandled rejection in the test
    try {
      await api.get('/health/');
    } catch {
      // expected – interceptor rejects after refresh failure
    }

    expect(redirectedTo).toBe('/login');
    expect(localStorage.getItem('tokens')).toBeNull();

    // Restore the real Location object
    Object.defineProperty(window, 'location', {
      value: realLocation,
      writable: true,
      configurable: true,
    });
  });
});
