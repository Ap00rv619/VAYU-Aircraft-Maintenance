const trimSlash = (value) => value.replace(/\/+$/, "");

export const API_BASE_URL = trimSlash(
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/"
) + "/";

export const PROFILE_ENDPOINT = "users/me/";
export const ROLE_CLAIM = import.meta.env.VITE_ROLE_CLAIM || "role";

/*
 * Endpoint paths are relative to VITE_API_BASE_URL.
 * The routes below reflect the routes established in the Django project.
 * If your urls.py uses a different dashboard path, change it here only.
 */
export const API = {
  login: "token/",
  refresh: "token/refresh/",
  maintenanceRecords: "maintenance-records/",
  parts: "parts/",
  auditLogs: "audit-logs/",
  createUser: "users/create/",
  dashboardSummary: "dashboard/summary/",
  aircraftStatistics: "dashboard/aircraft-statistics/",
  categoryStatistics: "dashboard/category-statistics/",
  monthlyStatistics: "dashboard/monthly-statistics/",
  monthlyCsv: "reports/monthly/csv/",
  monthlyPdf: "reports/monthly/pdf/",
  replicationStatus: "replication-status/"
};

export const STATUS_OPTIONS = ["OPEN", "IN_PROGRESS", "CLOSED"];
export const ROLE_OPTIONS = ["SUPERUSER", "ADMIN", "TECHNICIAN"];
