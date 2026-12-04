/**
 * Tests for the Zustand authStore (src/stores/authStore.ts)
 *
 * The store uses Axios (api.ts) under the hood; MSW intercepts those requests
 * via the global setup in src/test/setup.ts.
 *
 * We reset the store to a known state before every test by calling
 * useAuthStore.setState() directly – this avoids cross-test pollution
 * without having to re-import the module.
 */

import { describe, it, expect, beforeEach } from 'vitest';
import { http, HttpResponse } from 'msw';
import { server } from './mocks/server';
import { useAuthStore } from '../stores/authStore';

// Vitest's jsdom provides localStorage; we clear it before each test.
beforeEach(() => {
  localStorage.clear();
  // Reset the store to pristine state
  useAuthStore.setState({
    user: null,
    tokens: null,
    loading: true,
  });
});

// ─── login() ───────────────────────────────────────────────────────────────

describe('authStore – login()', () => {
  it('stores tokens in state and localStorage, then sets user from profile', async () => {
    const { login } = useAuthStore.getState();

    await login('test@example.com', 'password123');

    const state = useAuthStore.getState();
    expect(state.tokens).toEqual({
      access: 'mock-access-token',
      refresh: 'mock-refresh-token',
    });
    expect(state.user).not.toBeNull();
    expect(state.user?.email).toBe('test@example.com');
    expect(state.user?.username).toBe('testuser');

    const stored = JSON.parse(localStorage.getItem('tokens') || 'null');
    expect(stored?.access).toBe('mock-access-token');
  });

  it('throws when the server returns 401 bad credentials', async () => {
    // Override the login handler for this test only
    server.use(
      http.post('http://localhost/api/auth/login/', () =>
        HttpResponse.json({ detail: 'Invalid credentials' }, { status: 401 })
      )
    );

    const { login } = useAuthStore.getState();

    await expect(login('bad@example.com', 'wrongpass')).rejects.toThrow();
    // State should remain empty
    expect(useAuthStore.getState().tokens).toBeNull();
    expect(useAuthStore.getState().user).toBeNull();
  });
});

// ─── logout() ──────────────────────────────────────────────────────────────

describe('authStore – logout()', () => {
  it('clears user, tokens from state and removes localStorage entry', async () => {
    // Seed state as if user is logged in
    localStorage.setItem(
      'tokens',
      JSON.stringify({ access: 'acc', refresh: 'ref' })
    );
    useAuthStore.setState({
      user: {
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
      tokens: { access: 'acc', refresh: 'ref' },
    });

    // logout() clears state server-side first (async) — await it
    await useAuthStore.getState().logout();

    const state = useAuthStore.getState();
    expect(state.user).toBeNull();
    expect(state.tokens).toBeNull();
    expect(localStorage.getItem('tokens')).toBeNull();
  });
});

// ─── fetchProfile() ────────────────────────────────────────────────────────

describe('authStore – fetchProfile()', () => {
  it('sets loading=false without making a request when no token exists', async () => {
    // Ensure no token in localStorage
    localStorage.removeItem('tokens');
    useAuthStore.setState({ loading: true });

    await useAuthStore.getState().fetchProfile();

    expect(useAuthStore.getState().loading).toBe(false);
    expect(useAuthStore.getState().user).toBeNull();
  });

  it('clears tokens from state and localStorage on a 401 from the profile endpoint', async () => {
    // Seed a token so fetchProfile actually makes the request
    localStorage.setItem(
      'tokens',
      JSON.stringify({ access: 'expired-token', refresh: 'ref' })
    );
    useAuthStore.setState({
      tokens: { access: 'expired-token', refresh: 'ref' },
      loading: true,
    });

    // Force the profile endpoint to return 401 for this test
    server.use(
      http.get('http://localhost/api/auth/profile/', () =>
        HttpResponse.json({ detail: 'Unauthorized' }, { status: 401 })
      )
    );

    await useAuthStore.getState().fetchProfile();

    const state = useAuthStore.getState();
    expect(state.user).toBeNull();
    expect(state.tokens).toBeNull();
    expect(state.loading).toBe(false);
    expect(localStorage.getItem('tokens')).toBeNull();
  });
});
