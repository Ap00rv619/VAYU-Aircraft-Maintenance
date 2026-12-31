
import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";

import {
  Activity,
  Airplay,
  Boxes,
  ClipboardList,
  FileBarChart2,
  Gauge,
  History,
  LogOut,
  Menu,
  Plane,
  ShieldCheck,
  Users,
  X,
  RadioTower,
  ChevronDown,
  UserRound,
  Repeat,
  Settings
} from "lucide-react";

import { useAuth } from "../auth";

// Sidebar navigation configuration.
const nav = [
  { to: "/", label: "Operations overview", icon: Gauge },
  { to: "/records", label: "Maintenance records", icon: ClipboardList },
  { to: "/parts", label: "Parts inventory", icon: Boxes },
  { to: "/reports", label: "Reports & analytics", icon: FileBarChart2 },
  { to: "/audit", label: "Audit trail", icon: History },
  { to: "/admin", label: "Personnel & access", icon: Users, admin: true },
  { to: "/replication", label: "Database status", icon: RadioTower, admin: true }
];

export default function Layout() {

  // State for sidebar visibility.
  const [open, setOpen] = useState(false);

  // State for account dropdown visibility.
  const [accountOpen, setAccountOpen] = useState(false);

  // Get authenticated user and logout function.
  const { user, logout } = useAuth();

  const navigate = useNavigate();

  // Check whether current user has administrative access.
  const hasAdminAccess = ["ADMIN", "SUPERUSER"].includes(
    user?.role?.toUpperCase()
  );

  // Log out current user and redirect to login page.
  const signOut = () => {
    setAccountOpen(false);
    logout();
    navigate("/login", { replace: true });
  };

  // Switch User logs out the current account.
  // The next user must authenticate with their own credentials.
  const switchUser = () => {
    setAccountOpen(false);
    logout();
    navigate("/login", { replace: true });
  };

  return (

    <div className="app-shell">

      {/* Sidebar navigation */}
      <aside className={`sidebar ${open ? "sidebar-open" : ""}`}>

        {/* VAYU branding */}
        <div className="brand">

          <div className="brand-mark">
            <Plane size={23} />
          </div>

          <div>
            <strong>VAYU</strong>
            <small>MAINTENANCE COMMAND</small>
          </div>

          <button
            className="icon-button mobile-close"
            onClick={() => setOpen(false)}
          >
            <X />
          </button>

        </div>

        {/* Unit identification */}
        <div className="unit-label">
          <span className="live-dot" />
          AIRCRAFT ENGINEERING
        </div>

        {/* Navigation links */}
        <nav className="nav-list">

          {nav
            .filter(item => !item.admin || hasAdminAccess)
            .map(item => {

              const Icon = item.icon;

              return (
                <NavLink
                  end={item.to === "/"}
                  to={item.to}
                  key={item.to}
                  onClick={() => setOpen(false)}
                  className={({ isActive }) =>
                    `nav-link ${isActive ? "active" : ""}`
                  }
                >
                  <Icon size={18} />
                  <span>{item.label}</span>
                </NavLink>
              );

            })}

        </nav>

        {/* Sidebar footer */}
        <div className="sidebar-bottom">

          <div className="secure-note">
            <ShieldCheck size={17} />

            <span>
              SECURE OPERATIONS
              <br />
              <b>ACCESS CONTROL ENABLED</b>
            </span>
          </div>

          <button
            className="logout-button"
            onClick={signOut}
          >
            <LogOut size={17} />
            Sign out
          </button>

        </div>

      </aside>

      {/* Sidebar background overlay */}
      {open && (
        <div
          className="scrim"
          onClick={() => setOpen(false)}
        />
      )}

      {/* Main application area */}
      <main className="main-area">

        {/* Top navigation bar */}
        <header className="topbar">

          <button
            className="icon-button mobile-menu"
            onClick={() => setOpen(true)}
          >
            <Menu />
          </button>

          <div className="crumb">
            <span>OPERATIONS</span>
            <b>/</b>
            AIRCRAFT MAINTENANCE SYSTEM
          </div>

          {/* User account dropdown */}
          <div className="account-wrapper">

            <button
              className="user-chip"
              onClick={() => setAccountOpen(!accountOpen)}
            >

              <div className="user-avatar">
                {(user?.username || "U").slice(0, 1).toUpperCase()}
              </div>

              <div className="user-info">
                <strong>
                  {user?.username || "Signed-in user"}
                </strong>

                <small>
                  {user?.role || "ROLE NOT AVAILABLE"}
                </small>
              </div>

              <ChevronDown size={16} />

            </button>

            {/* Dropdown menu */}
            {accountOpen && (

              <div className="account-dropdown">

                <div className="account-dropdown-header">

                  <UserRound size={18} />

                  <div>
                    <strong>
                      {user?.username || "User"}
                    </strong>

                    <small>
                      {user?.role || "Unknown role"}
                    </small>
                  </div>

                </div>

                <div className="account-divider" />

                {/* Switch account */}
                <button
                  className="account-menu-item"
                  onClick={switchUser}
                >
                  <Repeat size={17} />
                  Switch User
                </button>

                {/* Sign out */}
                <button
                  className="account-menu-item danger"
                  onClick={signOut}
                >
                  <LogOut size={17} />
                  Sign out
                </button>

              </div>

            )}

          </div>

        </header>

        {/* Page content */}
        <div
          className="page-content"
          onClick={() => {
            if (accountOpen) setAccountOpen(false);
          }}
        >
          <Outlet />
        </div>

        {/* Application footer */}
        <footer className="footer">
          <span>
            VAYU · AIRCRAFT MAINTENANCE MANAGEMENT
          </span>

          <span>
            OPERATIONAL READINESS · SERVICEABILITY · ACCOUNTABILITY
          </span>
        </footer>

      </main>

    </div>
  );
}
