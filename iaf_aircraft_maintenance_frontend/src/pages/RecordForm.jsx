
import React, { useEffect, useState } from "react";

import {
  api,
  endpoints,
  errorMessage,
  unwrapList,
} from "../api";

import { Field } from "../components/UI";

export default function RecordForm({ record, onClose, onSaved }) {

  const [form, setForm] = useState({
    aircraft_serial_no: record?.aircraft_serial_no || "",
    defect_description: record?.defect_description || "",
    status: record?.status || "OPEN",

    category:
      typeof record?.category === "object"
        ? record.category?.id || ""
        : record?.category || "",

    responsible_technician:
      typeof record?.responsible_technician === "object"
        ? record.responsible_technician?.id || ""
        : record?.responsible_technician || "",
  });

  const [categories, setCategories] = useState([]);
  const [technicians, setTechnicians] = useState([]);

  const [loadingOptions, setLoadingOptions] = useState(true);
  const [optionsError, setOptionsError] = useState("");

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // Load categories and technicians.
  useEffect(() => {

    const loadOptions = async () => {

      setLoadingOptions(true);
      setOptionsError("");

      try {

        const [categoryResponse, technicianResponse] =
          await Promise.all([
            api.get("categories/"),
            api.get("technicians/"),
          ]);

        setCategories(unwrapList(categoryResponse.data));
        setTechnicians(unwrapList(technicianResponse.data));

      } catch (err) {

        setOptionsError(errorMessage(err));

      } finally {

        setLoadingOptions(false);

      }

    };

    loadOptions();

  }, []);

  // Handle form input changes.
  const change = (e) => {

    const { name, value } = e.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));

  };

  // Display technician name.
  const getTechnicianName = (technician) => {

    const technicianUser = technician.user || {};

    const fullName = [
      technicianUser.first_name,
      technicianUser.last_name,
    ].filter(Boolean).join(" ");

    return (
      technician.employee_id ||
      technician.full_name ||
      fullName ||
      technicianUser.username ||
      technician.username ||
      technician.name ||
      `Technician ${technician.id}`
    );

  };

  // Save maintenance record.
  const submit = async (e) => {

    e.preventDefault();

    setBusy(true);
    setError("");

    const payload = {
      aircraft_serial_no: form.aircraft_serial_no,
      defect_description: form.defect_description,
      category: Number(form.category),
      responsible_technician: Number(
        form.responsible_technician
      ),
    };

    // Send status only when it has actually changed.
    if (record && form.status !== record.status) {

      if (
        record.status !== "OPEN" ||
        form.status !== "IN_PROGRESS"
      ) {

        setError(
          "Only OPEN records can be changed to IN_PROGRESS."
        );

        setBusy(false);
        return;

      }

      payload.status = form.status;

    }

    try {

      if (record) {

        await api.patch(
          `${endpoints.maintenanceRecords}${record.id}/`,
          payload
        );

      } else {

        await api.post(
          endpoints.maintenanceRecords,
          payload
        );

      }

      await onSaved();

    } catch (err) {

      setError(errorMessage(err));

    } finally {

      setBusy(false);

    }

  };

  return (

    <div
      className="modal-backdrop"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) {
          onClose();
        }
      }}
    >

      <form
        className="modal-card"
        onSubmit={submit}
      >

        <div className="modal-head">

          <div>

            <div className="eyebrow">
              ENGINEERING REGISTER
            </div>

            <h2>
              {record
                ? "Edit maintenance record"
                : "Create maintenance record"}
            </h2>

          </div>

          <button
            type="button"
            className="icon-button"
            onClick={onClose}
          >
            ×
          </button>

        </div>

        {optionsError && (
          <div className="notice error">
            {optionsError}
          </div>
        )}

        {error && (
          <div className="notice error">
            {error}
          </div>
        )}

        {loadingOptions && (
          <div className="notice">
            Loading categories and technicians...
          </div>
        )}

        <div className="form-grid">

          <Field label="Aircraft serial number" required>

            <input
              name="aircraft_serial_no"
              value={form.aircraft_serial_no}
              onChange={change}
              required
            />

          </Field>

          {/* Allow OPEN records to select IN_PROGRESS.
              Backend permissions validate the logged-in user. */}
          <Field label="Maintenance status">

            {record && record.status === "OPEN" ? (

              <select
                name="status"
                value={form.status}
                onChange={change}
              >

                <option value="OPEN">
                  OPEN
                </option>

                <option value="IN_PROGRESS">
                  IN PROGRESS
                </option>

              </select>

            ) : (

              <input
                value={form.status}
                disabled
                readOnly
              />

            )}

          </Field>

          <Field label="Maintenance category" required>

            <select
              name="category"
              value={form.category}
              onChange={change}
              required
              disabled={loadingOptions || !!optionsError}
            >

              <option value="">
                Select category
              </option>

              {categories.map((category) => (

                <option
                  key={category.id}
                  value={category.id}
                >
                  {category.name}
                </option>

              ))}

            </select>

          </Field>

          <Field label="Responsible technician" required>

            <select
              name="responsible_technician"
              value={form.responsible_technician}
              onChange={change}
              required
              disabled={loadingOptions || !!optionsError}
            >

              <option value="">
                Select responsible technician
              </option>

              {technicians.map((technician) => (

                <option
                  key={technician.id}
                  value={technician.id}
                >
                  {getTechnicianName(technician)}
                </option>

              ))}

            </select>

          </Field>

          <div className="field full-span">

            <span>
              Defect description <i>*</i>
            </span>

            <textarea
              name="defect_description"
              minLength="20"
              rows="4"
              value={form.defect_description}
              onChange={change}
              required
            />

          </div>

        </div>

        <div className="modal-actions">

          <button
            type="button"
            className="secondary-button"
            onClick={onClose}
          >
            Cancel
          </button>

          <button
            type="submit"
            className="primary-button"
            disabled={
              busy ||
              loadingOptions ||
              !!optionsError ||
              !form.category ||
              !form.responsible_technician
            }
          >

            {busy
              ? "Saving..."
              : record
                ? "Save changes"
                : "Create record"}

          </button>

        </div>

      </form>

    </div>

  );

}
