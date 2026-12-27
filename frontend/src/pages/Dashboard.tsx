import { useAuthStore } from "@/stores/authStore";
import AdminDashboard from "@/pages/AdminDashboard";
import UserDashboard from "@/pages/UserDashboard";

/**
 * /dashboard renders by role:
 *
 *   is_admin (staff/superuser) → system monitoring: platform-wide health,
 *                                metrics, users, feature usage, audit stream.
 *   everyone else             → personal workspace: their own quota,
 *                                feature usage, results, activity feed.
 *
 * The split is presentational — the server independently403s non-staff
 * from /api/admin/* and /api/metrics/, so a forged client-side flag only
 * yields error states, never data.
 */
export default function Dashboard() {
  const isAdmin = useAuthStore((s) => s.user?.is_admin) ?? false;
  return isAdmin ? <AdminDashboard /> : <UserDashboard />;
}
