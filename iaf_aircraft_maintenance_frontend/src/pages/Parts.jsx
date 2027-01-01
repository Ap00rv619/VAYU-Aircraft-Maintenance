
import React, { useEffect, useState } from "react";
import { Plus, RefreshCw } from "lucide-react";

import {
  api,
  endpoints,
  errorMessage,
  unwrapList,
} from "../api";

import { useAuth } from "../auth";

import {
  PageHeading,
  Panel,
  Loading,
  ErrorNotice,
  Table,
  Field,
} from "../components/UI";

export default function Parts() {
  const { user } = useAuth();

  // Only Admin and Superuser can manage catalogue parts.
  const role = String(
    user?.role || user?.user_role?.name || ""
  ).toUpperCase();

  const canManageParts = ["SUPERUSER", "ADMIN"].includes(role);

  const [rows, setRows] = useState([]);
  const [busy, setBusy] = useState(true);
  const [creating, setCreating] = useState(false);

  const [error, setError] = useState("");
  const [show, setShow] = useState(false);

  // Form fields
  const [form, setForm] = useState({
    part_number: "",
    name: "",
    description: "",
  });

  // Load spare parts inventory.
  const load = async () => {
    setBusy(true);
    setError("");

    try {
      const response = await api.get(endpoints.parts);
      setRows(unwrapList(response.data));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  // Update form fields.
  const handleChange = (e) => {
    const { name, value } = e.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  };

  // Reset form and open modal.
  const openCreateForm = () => {
    if (!canManageParts) {
      setError("You are not authorised to add spare parts.");
      return;
    }

    setError("");

    setForm({
      part_number: "",
      name: "",
      description: "",
    });

    setShow(true);
  };

  // Create a new catalogue part.
  const create = async (e) => {
    e.preventDefault();

    if (!canManageParts) {
      setError("You are not authorised to add spare parts.");
      return;
    }

    setCreating(true);
    setError("");

    try {
      const payload = {
        part_number: form.part_number.trim(),
        name: form.name.trim(),
        description: form.description.trim(),
      };

      await api.post(endpoints.parts, payload);

      setShow(false);

      setForm({
        part_number: "",
        name: "",
        description: "",
      });

      await load();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setCreating(false);
    }
  };

  return (
    <>
      <PageHeading
        title="Parts inventory"
        subtitle="Review spare parts available to maintenance teams."
        action={
          canManageParts ? (
            <button
              type="button"
              className="primary-button"
              onClick={openCreateForm}
            >
              <Plus size={17} />
              Add part
            </button>
          ) : null
        }
      />

      {error && (
        <ErrorNotice
          message={error}
          retry={load}
        />
      )}

      <Panel
        title="Inventory register"
        subtitle={`${rows.length} parts returned by the API`}
        action={
          <button
            type="button"
            className="icon-button"
            onClick={load}
            title="Refresh inventory"
          >
            <RefreshCw size={16} />
          </button>
        }
      >
        {busy ? (
          <Loading />
        ) : (
          <Table
            columns={[
              { key: "part_number", label: "Part number" },
              { key: "name", label: "Description" },
              { key: "description", label: "Additional details" },
              { key: "id", label: "Part ID" },
            ]}
            rows={rows}
          />
        )}
      </Panel>

      {/* Add Part modal */}
      {show && canManageParts && (
        <div
          className="modal-backdrop"
          onMouseDown={(e) => {
            if (
              e.target === e.currentTarget &&
              !creating
            ) {
              setShow(false);
            }
          }}
        >
          <form
            className="modal-card"
            onSubmit={create}
          >
            <div className="modal-head">
              <h2>Add spare part</h2>

              <button
                type="button"
                className="icon-button"
                onClick={() => setShow(false)}
                disabled={creating}
              >
                ×
              </button>
            </div>

            <p className="muted">
              Enter the spare part details to add it to the inventory catalogue.
            </p>

            <Field label="Part number">
              <input
                type="text"
                name="part_number"
                value={form.part_number}
                onChange={handleChange}
                placeholder="e.g. SP-009"
                required
              />
            </Field>

            <Field label="Part name">
              <input
                type="text"
                name="name"
                value={form.name}
                onChange={handleChange}
                placeholder="e.g. Aircraft Fuel Filter"
                required
              />
            </Field>

            <Field label="Description">
              <textarea
                name="description"
                value={form.description}
                onChange={handleChange}
                placeholder="Enter spare part details..."
                rows="4"
                required
              />
            </Field>

            <div className="modal-actions">
              <button
                type="button"
                className="secondary-button"
                onClick={() => setShow(false)}
                disabled={creating}
              >
                Cancel
              </button>

              <button
                type="submit"
                className="primary-button"
                disabled={creating}
              >
                {creating ? "Creating..." : "Create part"}
              </button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}
