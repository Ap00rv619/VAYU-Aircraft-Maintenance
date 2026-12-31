# VAYU — Aircraft Maintenance Frontend

React + Vite frontend for the existing Django REST Framework Aircraft Maintenance Management System.

## 1. Requirements
- Node.js 18+ (Node 20 LTS recommended)
- npm
- Existing Django backend running locally

## 2. Setup
```bash
cd iaf_aircraft_maintenance_frontend
npm install
cp .env.example .env
```

Edit `.env`:
```env
VITE_API_BASE_URL=http://127.0.0.1:8000/api/
VITE_PROFILE_ENDPOINT=
VITE_ROLE_CLAIM=role
```

Run:
```bash
npm run dev
```
Open the URL printed by Vite, normally `http://localhost:5173`.

Build:
```bash
npm run build
npm run preview
```

## 3. Backend route assumptions
The API route names used by the frontend are centrally defined in `src/config.js`. Routes confirmed from the project history include:
- `POST token/`
- `POST token/refresh/`
- `maintenance-records/` (router CRUD)
- `maintenance-records/<id>/parts/` (parts usage)
- `parts/`
- `audit-logs/`
- `users/create/`
- `reports/monthly/csv/`
- `reports/monthly/pdf/`
- `replication-status/`

Dashboard route defaults are set to:
- `dashboard/summary/`
- `dashboard/aircraft-statistics/`
- `dashboard/category-statistics/`
- `dashboard/monthly-statistics/`

**Important:** verify the dashboard route names against your final `maintenance/urls.py` and update `src/config.js` if they differ. The route list above reflects the route names established in the project work, but the exact URL prefix and dashboard path spelling must match the backend's final URL configuration.

## 4. Optional endpoints
The record form tries to load `categories/` and `technicians/` to populate dropdowns. If these endpoints differ or are not exposed, update the two URLs in `src/pages/RecordForm.jsx`. The form requires the responsible technician, matching the backend business rule.

The user profile endpoint is optional. If the JWT includes a role claim, the app reads `role` by default. Set `VITE_ROLE_CLAIM` to the actual claim name, or set `VITE_PROFILE_ENDPOINT` to an authenticated endpoint that returns the current user and role. If no role claim is present, the UI reports `UNKNOWN`; backend permissions remain authoritative.

## 5. CORS
For local development, configure Django CORS to allow `http://localhost:5173` and `http://127.0.0.1:5173` if your project uses `django-cors-headers`. Do not use `CORS_ALLOW_ALL_ORIGINS=True` in production.

## 6. Pages
- Login — obtains JWT access and refresh tokens.
- Operations overview — summary metrics, aircraft statistics, overdue records and parts count source.
- Maintenance records — list, client-side search/status filter, create and edit.
- Record details — defect details and parts usage.
- Parts inventory — list and JSON-based create (keeps payload aligned with the real serializer).
- Reports — monthly statistics and PDF/CSV downloads.
- Audit trail — read-only audit events.
- Personnel & access — user creation.
- Database replication — replication connection and lag information.

## 7. Security notes
- Tokens are stored in `sessionStorage`, not long-lived `localStorage`, and are cleared on sign-out or failed refresh. This is a practical SPA baseline, not a substitute for a production security review.
- HTTPS/TLS is intentionally a deployment task, as agreed for this project.
- The backend must enforce all permissions. Hiding a menu or route in React is only user experience, never a security boundary.
- Never commit real credentials or production `.env` values.
- Configure allowed origins, secure cookies (if adopted), HTTPS, HSTS and reverse-proxy headers during deployment.

## 8. Known integration checkpoints
Before declaring the UI fully integrated, verify:
1. `VITE_API_BASE_URL` includes the correct `/api/` prefix.
2. Dashboard summary URL and response fields.
3. Categories and technicians list endpoints.
4. Part serializer's exact fields and parts-usage request payload (`part`, `quantity`).
5. AuditLog serializer field names.
6. Role claim/profile endpoint.
7. Whether the overdue action URL is `maintenance-records/overdue/`.
8. Browser CORS and report download response headers.

The UI handles paginated DRF list responses (`results`) for most list screens. Adjust field renderers if your serializers use different nested field names.
