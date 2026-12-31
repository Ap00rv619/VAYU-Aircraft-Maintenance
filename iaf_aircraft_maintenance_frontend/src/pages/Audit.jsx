
import React, { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";

import { api, endpoints, errorMessage, unwrapList } from "../api";
import {
  PageHeading,
  Panel,
  Loading,
  ErrorNotice,
  Table
} from "../components/UI";

export default function Audit() {
  const [rows, setRows] = useState([]);
  const [parts, setParts] = useState([]);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");

  // Load audit logs and parts inventory.
  const load = async () => {
    setBusy(true);
    setError("");

    try {
      const [auditResponse, partsResponse] = await Promise.all([
        api.get(endpoints.auditLogs),
        api.get(endpoints.parts)
      ]);

      setRows(unwrapList(auditResponse.data));
      setParts(unwrapList(partsResponse.data));
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  // Find a part using its database ID.
  const getPartName = (partId) => {
    const part = parts.find(
      (item) => String(item.id) === String(partId)
    );

    if (!part) {
      return `Part ID: ${partId}`;
    }

    return `${part.part_number} - ${part.name}`;
  };

  // Convert audit details JSON into readable text.
  const formatDetails = (details) => {
    if (!details) return "—";

    if (typeof details === "string") {
      try {
        details = JSON.parse(details);
      } catch {
        return details;
      }
    }

    if (typeof details !== "object") {
      return String(details);
    }

    const messages = [];

    if (details.aircraft_serial_no) {
      messages.push(`Aircraft: ${details.aircraft_serial_no}`);
    }

    if (details.status) {
      messages.push(`Status: ${details.status}`);
    }

    if (details.part_id) {
      messages.push(`Part: ${getPartName(details.part_id)}`);
    }

    if (details.part_number && !details.part_id) {
      messages.push(`Part number: ${details.part_number}`);
    }

    if (details.name) {
      messages.push(`Name: ${details.name}`);
    }

    if (details.quantity !== undefined) {
      messages.push(`Quantity: ${details.quantity}`);
    }

    if (details.role) {
      messages.push(`Role: ${details.role}`);
    }

    if (details.username) {
      messages.push(`Username: ${details.username}`);
    }

    if (details.parts_used_id) {
      messages.push(`Parts usage ID: ${details.parts_used_id}`);
    }

    if (details.maintenance_record_id) {
      messages.push(
        `Maintenance record ID: ${details.maintenance_record_id}`
      );
    }

    // Include any additional fields not handled above.
    const knownFields = [
      "aircraft_serial_no",
      "status",
      "part_id",
      "part_number",
      "name",
      "quantity",
      "role",
      "username",
      "parts_used_id",
      "maintenance_record_id"
    ];

    Object.entries(details).forEach(([key, value]) => {
      if (!knownFields.includes(key) && value !== null && value !== "") {
        messages.push(
          `${key.replaceAll("_", " ")}: ${
            typeof value === "object"
              ? JSON.stringify(value)
              : value
          }`
        );
      }
    });

    return messages.length > 0 ? messages.join(" | ") : "—";
  };

  // Prepare rows for display.
  const displayRows = rows.map((item) => ({
    ...item,

    timestamp: item.timestamp
      ? new Date(item.timestamp).toLocaleString()
      : "—",

    user:
      item.username ||
      (
        item.user
          ? `User #${
              typeof item.user === "object"
                ? item.user.id
                : item.user
            }`
          : "System"
      ),

    entity: item.entity || "—",

    record_id:
      item.record_id !== null && item.record_id !== undefined
        ? item.record_id
        : "—",

    details: formatDetails(item.details)
  }));

  return (
    <>
      <PageHeading
        title="Audit Trail"
        subtitle="Traceability of maintenance and inventory operations."
        action={
          <button
            className="secondary-button"
            onClick={load}
            disabled={busy}
          >
            <RefreshCw size={16} />
            Refresh
          </button>
        }
      />

      {error && (
        <ErrorNotice
          message={error}
          retry={load}
        />
      )}

      <Panel
        title="System Activity"
        subtitle={`${rows.length} audit events returned by the API`}
      >
        {busy ? (
          <Loading />
        ) : (
          <Table
            columns={[
              {
                key: "timestamp",
                label: "Timestamp"
              },
              {
                key: "user",
                label: "User"
              },
              {
                key: "action",
                label: "Action"
              },
              {
                key: "entity",
                label: "Object Type"
              },
              {
                key: "record_id",
                label: "Object ID"
              },
              {
                key: "details",
                label: "Details"
              }
            ]}
            rows={displayRows}
          />
        )}
      </Panel>
    </>
  );
}
