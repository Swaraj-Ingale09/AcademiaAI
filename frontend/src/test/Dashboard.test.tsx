/**
 * Tests for the role-based /dashboard switcher (src/pages/Dashboard.tsx)
 *
 * The contract:
 *   is_admin (staff/superuser) → AdminDashboard  (system monitoring + admin panel)
 *   everyone else             → UserDashboard   (personal workspace)
 *
 * Regular users must never hit admin-only endpoints (/api/metrics/,
 * /api/admin/*) — the server would 403 them anyway, but the client
 * shouldn't even try (no403 storms, no error toasts).
 */

import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { http, HttpResponse } from 'msw';

import { server } from './mocks/server';
import Dashboard from '../pages/Dashboard';
import { useAuthStore } from '../stores/authStore';
import type { User } from '../types';

// ─── Helpers ────────────────────────────────────────────────────────────────

const baseUser: User = {
  id: 1,
  email: 'test@example.com',
  username: 'testuser',
  university: 'MIT',
  role: 'student',
  is_premium: false,
  storage_used: 0,
  storage_used_mb: 12.4,
  storage_limit: 1073741824,
  storage_limit_mb: 1024,
  scans_this_month: 4,
  scans_limit: 50,
  can_scan: true,
  email_verified: true,
};

function renderDashboard() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

/** Counts calls to an endpoint by shadowing its handler. */
function trackCalls(path: string): { count: () => number } {
  let calls = 0;
  server.use(
    http.get(`http://localhost${path}`, () => {
      calls += 1;
      return HttpResponse.json({}, { status: 200 });
    })
  );
  return { count: () => calls };
}

// ─── Setup ──────────────────────────────────────────────────────────────────

beforeEach(() => {
  localStorage.clear();
});

afterEach(() => {
  useAuthStore.setState({ user: null, tokens: null, loading: false });
});

// ─── Tests ──────────────────────────────────────────────────────────────────

describe('Dashboard role switch', () => {
  it('renders the personal workspace for a regular user', async () => {
    useAuthStore.setState({ user: { ...baseUser, is_admin: false } });

    renderDashboard();

    // UserDashboard markers: folio label + quota section + activity feed
    expect(await screen.findByText(/your workspace/i)).toBeInTheDocument();
    expect(await screen.findByRole('heading', { name: /your quota/i })).toBeInTheDocument();
    expect(await screen.findByRole('heading', { name: /recent activity/i })).toBeInTheDocument();

    // Admin console must NOT be rendered
    expect(screen.queryByText(/system monitoring/i)).not.toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: /platform overview/i })).not.toBeInTheDocument();
  });

  it('never calls admin-only endpoints for a regular user', async () => {
    useAuthStore.setState({ user: { ...baseUser, is_admin: false } });

    const metrics = trackCalls('/api/metrics/');
    const overview = trackCalls('/api/admin/overview/');
    const users = trackCalls('/api/admin/users/');

    renderDashboard();

    // Wait for the personal dashboard to fully hydrate…
    await screen.findByRole('heading', { name: /recent activity/i });

    // …then the admin endpoints must still be untouched.
    expect(metrics.count()).toBe(0);
    expect(overview.count()).toBe(0);
    expect(users.count()).toBe(0);
  });

  it('renders the admin console for a staff user', async () => {
    useAuthStore.setState({ user: { ...baseUser, is_admin: true } });

    renderDashboard();

    expect(await screen.findByRole('heading', { name: /system monitoring/i })).toBeInTheDocument();
    expect(await screen.findByRole('heading', { name: /platform overview/i })).toBeInTheDocument();
    expect(await screen.findByRole('heading', { name: /feature usage/i })).toBeInTheDocument();
    expect(await screen.findByRole('heading', { name: /users/i })).toBeInTheDocument();
    expect(await screen.findByRole('heading', { name: /activity stream/i })).toBeInTheDocument();

    // Personal workspace must NOT be rendered
    expect(screen.queryByRole('heading', { name: /your quota/i })).not.toBeInTheDocument();
  });

  it('admin console does call the admin APIs', async () => {
    useAuthStore.setState({ user: { ...baseUser, is_admin: true } });

    const overview = trackCalls('/api/admin/overview/');
    const metrics = trackCalls('/api/metrics/');

    renderDashboard();
    await screen.findByRole('heading', { name: /platform overview/i });

    expect(overview.count()).toBeGreaterThan(0);
    expect(metrics.count()).toBeGreaterThan(0);
  });

  it('fails closed to the personal workspace when is_admin is absent', async () => {
    // Older backend / cached profile without the flag → regular view only.
    const { is_admin: _omitted, ...legacyUser } = baseUser;
    useAuthStore.setState({ user: legacyUser as User });

    renderDashboard();

    expect(await screen.findByRole('heading', { name: /your quota/i })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: /system monitoring/i })).not.toBeInTheDocument();
  });
});
