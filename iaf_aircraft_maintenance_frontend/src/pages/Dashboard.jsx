
import React, { useEffect, useState } from "react";

import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  RefreshCw,
  Wrench,
  Clock,
} from "lucide-react";

import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  api,
  endpoints,
  errorMessage,
} from "../api";

import {
  PageHeading,
  Panel,
  Loading,
  ErrorNotice,
  Table,
} from "../components/UI";

import { useNavigate } from "react-router-dom";

// Returns the first available value from an API response.
const pick = (obj, keys, fallback = 0) => {
  for (const key of keys) {
    if (obj?.[key] !== undefined && obj?.[key] !== null) {
      return obj[key];
    }
  }

  return fallback;
};

// Handles normal and paginated API responses.
const getList = (data) => {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.results)) return data.results;
  return [];
};

export default function Dashboard() {
  const [summary, setSummary] = useState(null);
  const [aircraft, setAircraft] = useState([]);
  const [overdue, setOverdue] = useState([]);
  const [pendingApproval, setPendingApproval] = useState([]);

  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);

  const navigate = useNavigate();

  // Load dashboard information from backend APIs.
  const load = async () => {
    setBusy(true);
    setError("");

    const jobs = await Promise.allSettled([
      api.get(endpoints.dashboardSummary),
      api.get(endpoints.aircraftStatistics),
      api.get("maintenance-records/overdue/"),
      api.get("maintenance-records/"),
    ]);

    // Dashboard summary.
    if (jobs[0].status === "fulfilled") {
      setSummary(jobs[0].value.data);
    } else {
      setError(errorMessage(jobs[0].reason));
    }

    // Aircraft activity statistics.
    if (jobs[1].status === "fulfilled") {
      setAircraft(getList(jobs[1].value.data));
    }

    // Overdue records.
    if (jobs[2].status === "fulfilled") {
      setOverdue(getList(jobs[2].value.data));
    }

    // Pending approval records.
    if (jobs[3].status === "fulfilled") {
      const records = getList(jobs[3].value.data);

      setPendingApproval(
        records.filter(
          (record) => record.status === "PENDING_APPROVAL"
        )
      );
    }

    setBusy(false);
  };

  // Load data when dashboard opens.
  useEffect(() => {
    load();
  }, []);

  // Extract dashboard counts.
  const total = pick(summary, [
    "total_records",
    "total_maintenance_records",
    "total",
  ]);

  const open = pick(summary, [
    "open_records",
    "open",
  ]);

  const progress = pick(summary, [
    "in_progress_records",
    "in_progress",
  ]);

  const closed = pick(summary, [
    "closed_records",
    "closed",
  ]);

  // Prepare data for maintenance status graph.
  const chartData = [
    { name: "Open", value: Number(open) },
    { name: "In progress", value: Number(progress) },
    {
      name: "Pending approval",
      value: pendingApproval.length,
    },
    { name: "Closed", value: Number(closed) },
  ];

  return (
    <>
      <PageHeading
        title="Operations overview"
        subtitle="Live maintenance position and aircraft serviceability."
        action={
          <button
            className="secondary-button"
            onClick={load}
          >
            <RefreshCw size={16} />
            Refresh data
          </button>
        }
      />

      {error && (
        <ErrorNotice
          message={`Dashboard summary: ${error}`}
          retry={load}
        />
      )}

      {busy ? (
        <Loading />
      ) : (
        <>
          {/* Dashboard metric cards */}
          <div className="metric-grid">

            <Metric
              icon={ClipboardList}
              label="Total maintenance records"
              value={total}
              tone="blue"
              onClick={() => navigate("/records")}
            />

            <Metric
              icon={AlertTriangle}
              label="Open defects"
              value={open}
              tone="amber"
              onClick={() => navigate("/records?status=OPEN")}
            />

            <Metric
              icon={Wrench}
              label="In progress"
              value={progress}
              tone="teal"
              onClick={() =>
                navigate("/records?status=IN_PROGRESS")
              }
            />

            {/* Visible to all authorised roles. */}
            <Metric
              icon={Clock}
              label="Pending approval"
              value={pendingApproval.length}
              tone="amber"
              onClick={() =>
                navigate("/records?status=PENDING_APPROVAL")
              }
            />

            <Metric
              icon={CheckCircle2}
              label="Closed records"
              value={closed}
              tone="green"
              onClick={() => navigate("/records?status=CLOSED")}
            />

            <Metric
              icon={Activity}
              label="Overdue records"
              value={overdue.length}
              tone="red"
              onClick={() => navigate("/records?overdue=true")}
            />

          </div>

          {/* Maintenance graph and aircraft activity */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: "20px",
              alignItems: "stretch",
              marginTop: "20px",
            }}
          >

            {/* Maintenance status graph */}
            <Panel
              title="Maintenance status"
              subtitle="Distribution of maintenance records by status"
            >
              <div style={{ width: "100%", height: 300 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={chartData}
                    margin={{
                      top: 15,
                      right: 20,
                      left: 5,
                      bottom: 5,
                    }}
                  >
                    <CartesianGrid
                      strokeDasharray="3 3"
                      vertical={false}
                    />

                    <XAxis dataKey="name" />

                    <YAxis allowDecimals={false} />

                    <Tooltip />

                    <Bar
                      dataKey="value"
                      name="Records"
                      fill="#2784c7"
                      radius={[5, 5, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Panel>

            {/* Aircraft activity table */}
            <Panel
              title="Aircraft activity"
              subtitle="Maintenance records grouped by aircraft"
            >
              <Table
                columns={[
                  {
                    key: "aircraft_serial_no",
                    label: "Aircraft",
                    render: (value) => (
                      <button
                        type="button"
                        onClick={() =>
                          navigate(
                            `/records?aircraft=${encodeURIComponent(value)}`
                          )
                        }
                        title={`View all records for ${value}`}
                        style={{
                          border: "none",
                          background: "none",
                          color: "#2784c7",
                          cursor: "pointer",
                          fontWeight: 600,
                          padding: 0,
                          font: "inherit",
                        }}
                      >
                        {value}
                      </button>
                    ),
                  },
                  {
                    key: "total_records",
                    label: "Total",
                  },
                  {
                    key: "open_records",
                    label: "Open",
                  },
                  {
                    key: "in_progress_records",
                    label: "In progress",
                  },
                  {
                    key: "closed_records",
                    label: "Closed",
                  },
                ]}
                rows={aircraft}
                empty="No aircraft activity statistics available."
              />
            </Panel>

          </div>
        </>
      )}
    </>
  );
}

// Reusable clickable dashboard metric card.
function Metric({
  icon: Icon,
  label,
  value,
  tone,
  onClick,
}) {
  return (
    <button
      type="button"
      className="metric-card"
      onClick={onClick}
      title={`View ${label}`}
      style={{
        cursor: "pointer",
        textAlign: "left",
        width: "100%",
        font: "inherit",
        color: "inherit",
        border: "none",
        background: "transparent",
      }}
    >
      <div className={`metric-icon ${tone}`}>
        <Icon size={19} />
      </div>

      <div>
        <small>{label}</small>
        <strong>{value ?? "—"}</strong>
      </div>
    </button>
  );
}
