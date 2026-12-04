/**
 * Tests for the Login page (src/pages/Login.tsx)
 *
 * We wrap the component in MemoryRouter so react-router-dom hooks work,
 * and in a Toaster from react-hot-toast so toast messages are rendered
 * into the DOM.
 */

import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { http, HttpResponse } from 'msw';
import React from 'react';
import { Toaster } from 'react-hot-toast';

import { server } from './mocks/server';
import Login from '../pages/Login';
import { useAuthStore } from '../stores/authStore';

// ─── Mock react-router navigate ────────────────────────────────────────────
// We spy on useNavigate so we can assert navigation without a full router.
const mockNavigate = vi.fn();
vi.mock('react-router-dom', async (importOriginal) => {
  const actual = await importOriginal<typeof import('react-router-dom')>();
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  };
});

// ─── Helpers ───────────────────────────────────────────────────────────────

function renderLogin() {
  return render(
    React.createElement(
      MemoryRouter,
      null,
      React.createElement(Toaster, { position: 'top-right' }),
      React.createElement(Login)
    )
  );
}

// ─── Setup ─────────────────────────────────────────────────────────────────

beforeEach(() => {
  mockNavigate.mockReset();
  localStorage.clear();
  useAuthStore.setState({ user: null, tokens: null, loading: false });
});

// ─── Tests ─────────────────────────────────────────────────────────────────

describe('Login page', () => {
  it('renders email and password fields', () => {
    renderLogin();

    expect(screen.getByLabelText(/email address/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/^password$/i)).toBeInTheDocument();
  });

  it('shows an error toast on failed login (server returns 401)', async () => {
    server.use(
      http.post('http://localhost/api/auth/login/', () =>
        HttpResponse.json({ detail: 'Invalid credentials' }, { status: 401 })
      )
    );

    renderLogin();
    const user = userEvent.setup();

    await user.type(screen.getByLabelText(/email address/i), 'bad@example.com');
    await user.type(screen.getByLabelText(/^password$/i), 'wrongpass');
    await user.click(screen.getByRole('button', { name: /sign in/i }));

    // react-hot-toast renders toasts asynchronously; wait for message
    await waitFor(() => {
      expect(
        screen.getByText(/invalid credentials/i)
      ).toBeInTheDocument();
    });

    // Must NOT navigate away
    expect(mockNavigate).not.toHaveBeenCalled();
  });

  it('navigates to /dashboard on successful login', async () => {
    renderLogin();
    const user = userEvent.setup();

    await user.type(
      screen.getByLabelText(/email address/i),
      'test@example.com'
    );
    await user.type(screen.getByLabelText(/^password$/i), 'correctpass');
    await user.click(screen.getByRole('button', { name: /sign in/i }));

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith('/dashboard');
    });
  });

  it('disables the submit button while loading', async () => {
    // Use a slow handler so the button stays disabled long enough to observe
    server.use(
      http.post('http://localhost/api/auth/login/', async () => {
        await new Promise((r) => setTimeout(r, 200));
        return HttpResponse.json(
          { access: 'mock-access-token', refresh: 'mock-refresh-token' },
          { status: 200 }
        );
      })
    );

    renderLogin();
    const user = userEvent.setup();

    await user.type(
      screen.getByLabelText(/email address/i),
      'test@example.com'
    );
    await user.type(screen.getByLabelText(/^password$/i), 'correctpass');

    const submitBtn = screen.getByRole('button', { name: /sign in/i });
    expect(submitBtn).not.toBeDisabled(); // not loading yet

    await user.click(submitBtn);

    // Immediately after click the button should be disabled (loading=true)
    await waitFor(() => {
      expect(submitBtn).toBeDisabled();
    });

    // Wait for request to finish so cleanup doesn't warn about pending state
    await waitFor(() => {
      expect(submitBtn).not.toBeDisabled();
    });
  });
});
