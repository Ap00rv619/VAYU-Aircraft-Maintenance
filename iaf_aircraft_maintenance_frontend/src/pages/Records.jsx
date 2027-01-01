
import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Plus, Search, RefreshCw, Eye, Pencil, X } from "lucide-react";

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
  Status,
  Table,
} from "../components/UI";

import RecordForm from "./RecordForm";

export default function Records() {

  const { user } = useAuth();

  // Identify the logged-in user's role.
  const role = user?.role || user?.user_role?.name;

  // Only Admin and Superuser can create records.
  const canCreateRecord = ["ADMIN", "SUPERUSER"].includes(role);

  const [rows, setRows] = useState([]);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");

  const [search, setSearch] = useState("");

  const [searchParams, setSearchParams] = useSearchParams();

  const status = searchParams.get("status") || "";
  const overdueOnly = searchParams.get("overdue") === "true";
  const aircraftFilter = searchParams.get("aircraft") || "";

  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState(null);

  // Load normal records or overdue records.
  const load = useCallback(async () => {
    setBusy(true);
    setError("");

    try {
      const endpoint = overdueOnly
        ? "maintenance-records/overdue/"
        : endpoints.maintenanceRecords;

      const response = await api.get(endpoint);

      setRows(unwrapList(response.data));

    } catch (e) {
      setError(errorMessage(e));

    } finally {
      setBusy(false);
    }
  }, [overdueOnly]);

  useEffect(() => {
    load();
  }, [load]);

  // Update URL when status dropdown changes.
  const handleStatusChange = (value) => {
    setSearchParams((currentParams) => {
      const nextParams = new URLSearchParams(currentParams);

      if (value) {
        nextParams.set("status", value);
      } else {
        nextParams.delete("status");
      }

      nextParams.delete("overdue");

      return nextParams;
    });
  };

  // Remove aircraft filter.
  const clearAircraftFilter = () => {
    setSearchParams((currentParams) => {
      const nextParams = new URLSearchParams(currentParams);
      nextParams.delete("aircraft");
      return nextParams;
    });
  };

  // Apply search, status and aircraft filters.
  const filtered = useMemo(() => {
    return rows.filter((record) => {
      const query = search.toLowerCase();

      const matchesSearch =
        !query ||
        [
          record.aircraft_serial_no,
          record.defect_description,
          record.category_name,
          record.responsible_technician_name,
        ].some((value) =>
          String(value || "").toLowerCase().includes(query)
        );

      const matchesStatus =
        !status || record.status === status;

      const matchesAircraft =
        !aircraftFilter ||
        record.aircraft_serial_no === aircraftFilter;

      return (
        matchesSearch &&
        matchesStatus &&
        matchesAircraft
      );
    });
  }, [rows, search, status, aircraftFilter]);

  // Close form and refresh records after saving.
  const save = async () => {
    setShowForm(false);
    setEditing(null);
    await load();
  };

  return (
    <>
      <PageHeading
        title="Maintenance records"
        subtitle="Register, review and manage aircraft defects."
        action={
          canCreateRecord ? (
            <button
              className="primary-button"
              onClick={() => {
                setEditing(null);
                setShowForm(true);
              }}
            >
              <Plus size={17} />
              New record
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
        title={
          overdueOnly
            ? "Overdue maintenance records"
            : status === "PENDING_APPROVAL"
              ? "Pending approval records"
              : aircraftFilter
                ? `${aircraftFilter} - Maintenance records`
                : "Maintenance register"
        }
        subtitle={`${filtered.length} records displayed`}
        action={
          <button
            className="icon-button"
            onClick={load}
            title="Refresh"
          >
            <RefreshCw size={16} />
          </button>
        }
      >

        {aircraftFilter && (
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              padding: "10px 14px",
              marginBottom: "14px",
              borderRadius: "6px",
              background: "#eaf3fb",
              color: "#215d8b",
            }}
          >
            <span>
              Showing all records for <strong>{aircraftFilter}</strong>
            </span>

            <button
              type="button"
              onClick={clearAircraftFilter}
              style={{
                display: "flex",
                alignItems: "center",
                gap: "5px",
                border: "none",
                background: "transparent",
                color: "inherit",
                cursor: "pointer",
                fontWeight: 600,
              }}
            >
              <X size={15} />
              Clear filter
            </button>
          </div>
        )}

        <div className="filter-row">
          <div className="search-box">
            <Search size={17} />

            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search aircraft, defect or technician..."
            />
          </div>

          <select
            value={status}
            onChange={(e) => handleStatusChange(e.target.value)}
          >
            <option value="">All statuses</option>
            <option value="OPEN">OPEN</option>
            <option value="IN_PROGRESS">IN_PROGRESS</option>
            <option value="PENDING_APPROVAL">PENDING_APPROVAL</option>
            <option value="CLOSED">CLOSED</option>
          </select>
        </div>

        {busy ? (
          <Loading />
        ) : (
          <Table
            columns={[
              {
                key: "aircraft_serial_no",
                label: "Aircraft serial",
              },
              {
                key: "defect_description",
                label: "Defect",
                render: (value) => (
                  <span className="truncate-cell">
                    {value}
                  </span>
                ),
              },
              {
                key: "status",
                label: "Status",
                render: (value) => (
                  <Status value={value} />
                ),
              },
              {
                key: "category",
                label: "Category",
                render: (value) =>
                  typeof value === "object"
                    ? value?.name
                    : value,
              },
              {
                key: "date_logged",
                label: "Reported",
                render: (value) =>
                  value
                    ? new Date(value).toLocaleDateString("en-IN")
                    : "—",
              },
              {
                key: "id",
                label: "Actions",
                render: (value, record) => (
                  <div className="table-actions">

                    <Link
                      to={`/records/${value}`}
                      className="icon-button"
                      title="View record"
                    >
                      <Eye size={16} />
                    </Link>

                    {record.status !== "PENDING_APPROVAL" && (
                      <button
                        className="icon-button"
                        title="Edit record"
                        onClick={() => {
                          setEditing(record);
                          setShowForm(true);
                        }}
                      >
                        <Pencil size={16} />
                      </button>
                    )}

                  </div>
                ),
              },
            ]}
            rows={filtered}
            empty="No maintenance records match this filter."
          />
        )}
      </Panel>

      {showForm && canCreateRecord && (
        <RecordForm
          record={editing}
          onClose={() => {
            setShowForm(false);
            setEditing(null);
          }}
          onSaved={save}
        />
      )}
    </>
  );
}
