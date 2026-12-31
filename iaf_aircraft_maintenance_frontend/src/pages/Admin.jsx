
import React, { useCallback, useEffect, useState } from "react";
import {
  UserPlus,
  RefreshCw,
  ShieldCheck,
  Users,
  UserX,
  UserCheck
} from "lucide-react";

import { api, endpoints, errorMessage, unwrapList } from "../api";
import { useAuth } from "../auth";
import { PageHeading, Panel, Field, Loading, ErrorNotice } from "../components/UI";

export default function Admin() {

  const { user } = useAuth();

  // Identify the logged-in user's role.
  const isSuperUser = user?.role === "SUPERUSER";

  // Personnel directory data.
  const [technicians, setTechnicians] = useState([]);
  const [admins, setAdmins] = useState([]);

  // Loading and error states.
  const [busy, setBusy] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  // Account creation form.
  const [form, setForm] = useState({
    username: "",
    email: "",
    password: "",
    role: isSuperUser ? "TECHNICIAN" : "TECHNICIAN",
    employee_id: "",
    full_name: "",
    contact: ""
  });

  // Update a form field.
  const change = (e) => {
    setForm({
      ...form,
      [e.target.name]: e.target.value
    });
  };

  // Load personnel directories.
  const load = useCallback(async () => {

    setBusy(true);
    setError("");

    try {

      // Technician directory is available to both ADMIN and SUPERUSER.
      const technicianResponse = await api.get("technicians/");

      setTechnicians(
        unwrapList(technicianResponse.data)
      );

      // Only SUPERUSER can access the Admin directory.
      if (isSuperUser) {

        const adminResponse = await api.get("users/admins/");

        setAdmins(
          unwrapList(adminResponse.data)
        );

      } else {

        setAdmins([]);

      }

    } catch (err) {

      setError(errorMessage(err));

    } finally {

      setBusy(false);

    }

  }, [isSuperUser]);

  // Load data when the page opens.
  useEffect(() => {
    load();
  }, [load]);

  // Create an account.
  const submit = async (e) => {

    e.preventDefault();

    setSaving(true);
    setError("");
    setMessage("");

    try {

      // Prepare the account creation payload.
      const payload = {
        username: form.username,
        email: form.email,
        password: form.password,
        role: form.role
      };

      // Technician accounts require additional personnel details.
      if (form.role === "TECHNICIAN") {

        payload.employee_id = form.employee_id;
        payload.full_name = form.full_name;
        payload.contact = form.contact;

      }

      await api.post(endpoints.createUser, payload);

      setMessage("Account created successfully.");

      // Reset the form.
      setForm({
        username: "",
        email: "",
        password: "",
        role: "TECHNICIAN",
        employee_id: "",
        full_name: "",
        contact: ""
      });

      // Refresh the personnel directories.
      await load();

    } catch (err) {

      setError(errorMessage(err));

    } finally {

      setSaving(false);

    }

  };

  // Deactivate or reactivate a technician.
  const changeTechnicianStatus = async (technician) => {

    const userId = technician.user_id;

    if (!userId) {
      setError("This technician has no linked login account.");
      return;
    }

    const currentlyActive = technician.is_active;

    const action = currentlyActive
      ? "deactivate"
      : "reactivate";

    const confirmed = window.confirm(
      `Are you sure you want to ${action} ${technician.full_name}'s account?`
    );

    if (!confirmed) return;

    setError("");
    setMessage("");

    try {

      const endpoint = currentlyActive
        ? `users/${userId}/deactivate-technician/`
        : `users/${userId}/reactivate-technician/`;

      const response = await api.post(endpoint);

      setMessage(
        response.data?.message || "Technician account updated successfully."
      );

      await load();

    } catch (err) {

      setError(errorMessage(err));

    }

  };

  // Deactivate or reactivate an ADMIN account.
  const changeAdminStatus = async (admin) => {

    const action = admin.is_active
      ? "revoke"
      : "reactivate";

    const confirmed = window.confirm(
      `Are you sure you want to ${action} Admin account ${admin.username}?`
    );

    if (!confirmed) return;

    setError("");
    setMessage("");

    try {

      const endpoint = admin.is_active
        ? `users/${admin.id}/revoke-admin/`
        : `users/${admin.id}/reactivate-admin/`;

      const response = await api.post(endpoint);

      setMessage(
        response.data?.message || "Admin account updated successfully."
      );

      await load();

    } catch (err) {

      setError(errorMessage(err));

    }

  };

  return (
    <>

      <PageHeading
        title="Personnel & access"
        subtitle="Manage authorised personnel and account access within the aircraft engineering unit."
        action={
          <button
            className="secondary-button"
            onClick={load}
            disabled={busy}
          >
            <RefreshCw size={16} />
            Refresh directory
          </button>
        }
      />

      {/* Success and error messages */}
      {message && (
        <div className="notice success">
          <ShieldCheck size={16} />
          {message}
        </div>
      )}

      {error && (
        <ErrorNotice
          message={error}
          retry={load}
        />
      )}

      {/* Personnel summary */}
      <div className="personnel-summary">

        <div className="personnel-summary-card">
          <div className="personnel-summary-icon">
            <Users size={20} />
          </div>
          <div>
            <small>Total technicians</small>
            <strong>{technicians.length}</strong>
          </div>
        </div>

        {isSuperUser && (
          <div className="personnel-summary-card">
            <div className="personnel-summary-icon">
              <ShieldCheck size={20} />
            </div>
            <div>
              <small>Total admins</small>
              <strong>{admins.length}</strong>
            </div>
          </div>
        )}

        <div className="personnel-summary-card">
          <div className="personnel-summary-icon">
            <UserCheck size={20} />
          </div>
          <div>
            <small>Active technicians</small>
            <strong>
              {technicians.filter(t => t.is_active === true).length}
            </strong>
          </div>
        </div>

      </div>

      {/* Create account form */}
      <Panel
        title="Create user account"
        subtitle={
          isSuperUser
            ? "SUPERUSER can create ADMIN and TECHNICIAN accounts."
            : "ADMIN can create TECHNICIAN accounts."
        }
      >

        <form className="personnel-form" onSubmit={submit}>

          <div className="personnel-form-grid">

            <Field label="Username" required>
              <input
                name="username"
                value={form.username}
                onChange={change}
                required
                maxLength="150"
                placeholder="Enter username"
              />
            </Field>

            <Field label="Email address">
              <input
                type="email"
                name="email"
                value={form.email}
                onChange={change}
                placeholder="Enter email address"
              />
            </Field>

            <Field label="Temporary password" required>
              <input
                type="password"
                name="password"
                value={form.password}
                onChange={change}
                required
                minLength="8"
                placeholder="Minimum 8 characters"
              />
            </Field>

            <Field label="Account role" required>
              <select
                name="role"
                value={form.role}
                onChange={change}
              >
                <option value="TECHNICIAN">TECHNICIAN</option>

                {isSuperUser && (
                  <option value="ADMIN">ADMIN</option>
                )}

              </select>
            </Field>

            {/* Technician-specific fields */}
            {form.role === "TECHNICIAN" && (
              <>

                <Field label="Employee ID" required>
                  <input
                    name="employee_id"
                    value={form.employee_id}
                    onChange={change}
                    required
                    placeholder="Example: TECH-013"
                  />
                </Field>

                <Field label="Full name" required>
                  <input
                    name="full_name"
                    value={form.full_name}
                    onChange={change}
                    required
                    placeholder="Technician full name"
                  />
                </Field>

                <Field label="Contact number" required>
                  <input
                    name="contact"
                    value={form.contact}
                    onChange={change}
                    required
                    maxLength="15"
                    placeholder="Contact number"
                  />
                </Field>

              </>
            )}

          </div>

          <button
            type="submit"
            className="primary-button"
            disabled={saving}
          >
            <UserPlus size={17} />
            {saving ? "Creating account..." : "Create account"}
          </button>

        </form>

      </Panel>

      {/* Technician directory */}
      <Panel
        title="Technician directory"
        subtitle="Personnel profiles and technician login access."
      >

        {busy ? (
          <Loading />
        ) : technicians.length === 0 ? (
          <div className="empty">
            No technicians found.
          </div>
        ) : (

          <div className="table-wrap">

            <table>

              <thead>
                <tr>
                  <th>Employee ID</th>
                  <th>Full name</th>
                  <th>Username</th>
                  <th>Email</th>
                  <th>Contact</th>
                  <th>Account status</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>

                {technicians.map((technician) => (

                  <tr key={technician.id}>

                    <td>
                      <strong>{technician.employee_id}</strong>
                    </td>

                    <td>{technician.full_name}</td>

                    <td>{technician.username || "—"}</td>

                    <td>{technician.email || "—"}</td>

                    <td>{technician.contact || "—"}</td>

                    <td>
                      <span className={
                        `personnel-status ${
                          technician.is_active
                            ? "active"
                            : "inactive"
                        }`
                      }>
                        {technician.is_active ? "ACTIVE" : "INACTIVE"}
                      </span>
                    </td>

                    <td>

                      {technician.user_id ? (
                        <button
                          className={
                            technician.is_active
                              ? "personnel-action deactivate"
                              : "personnel-action reactivate"
                          }
                          onClick={() =>
                            changeTechnicianStatus(technician)
                          }
                        >
                          {technician.is_active ? (
                            <>
                              <UserX size={14} />
                              Deactivate
                            </>
                          ) : (
                            <>
                              <UserCheck size={14} />
                              Reactivate
                            </>
                          )}
                        </button>
                      ) : (
                        <span className="muted">
                          No login account
                        </span>
                      )}

                    </td>

                  </tr>

                ))}

              </tbody>

            </table>

          </div>

        )}

      </Panel>

      {/* Admin directory - SUPERUSER only */}
      {isSuperUser && (

        <Panel
          title="Admin directory"
          subtitle="Administrative accounts and access control. SUPERUSER access only."
        >

          {busy ? (
            <Loading />
          ) : admins.length === 0 ? (
            <div className="empty">
              No admin accounts found.
            </div>
          ) : (

            <div className="table-wrap">

              <table>

                <thead>
                  <tr>
                    <th>Username</th>
                    <th>Email</th>
                    <th>Role</th>
                    <th>Account status</th>
                    <th>Last login</th>
                    <th>Action</th>
                  </tr>
                </thead>

                <tbody>

                  {admins.map((admin) => (

                    <tr key={admin.id}>

                      <td>
                        <strong>{admin.username}</strong>
                      </td>

                      <td>{admin.email || "—"}</td>

                      <td>{admin.role}</td>

                      <td>
                        <span className={
                          `personnel-status ${
                            admin.is_active
                              ? "active"
                              : "inactive"
                          }`
                        }>
                          {admin.is_active ? "ACTIVE" : "INACTIVE"}
                        </span>
                      </td>

                      <td>
                        {admin.last_login
                          ? new Date(admin.last_login).toLocaleString()
                          : "Never logged in"}
                      </td>

                      <td>

                        <button
                          className={
                            admin.is_active
                              ? "personnel-action deactivate"
                              : "personnel-action reactivate"
                          }
                          onClick={() => changeAdminStatus(admin)}
                        >
                          {admin.is_active ? (
                            <>
                              <UserX size={14} />
                              Revoke
                            </>
                          ) : (
                            <>
                              <UserCheck size={14} />
                              Reactivate
                            </>
                          )}
                        </button>

                      </td>

                    </tr>

                  ))}

                </tbody>

              </table>

            </div>

          )}

        </Panel>

      )}

      {/* Access control information */}
      <Panel title="Access control policy">

        <ul className="notes-list">

          <li>SUPERUSER has complete administrative visibility and control.</li>

          <li>ADMIN can create, deactivate and reactivate TECHNICIAN accounts.</li>

          <li>TECHNICIAN accounts cannot manage personnel or access administration.</li>

          <li>Deactivated accounts cannot log in.</li>

          <li>Deactivation preserves technician profiles and historical maintenance records.</li>

          <li>Account changes are recorded in the system audit trail.</li>

        </ul>

      </Panel>

    </>
  );
}
