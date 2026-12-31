
import React, { useEffect, useState } from "react";
import { Download, RefreshCw } from "lucide-react";

import {
  api,
  endpoints,
  downloadReport,
  errorMessage
} from "../api";

import {
  PageHeading,
  Panel,
  Loading,
  ErrorNotice,
  Table
} from "../components/UI";

export default function Reports() {
  const today = new Date();

  const [month, setMonth] = useState(String(today.getMonth() + 1));
  const [year, setYear] = useState(String(today.getFullYear()));

  const [data, setData] = useState([]);
  const [busy, setBusy] = useState(true);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState("");

  // Load monthly statistics.
  const load = async () => {
    setBusy(true);
    setError("");

    try {
      const response = await api.get(endpoints.monthlyStatistics, {
        params: {
          month: Number(month),
          year: Number(year)
        }
      });

      const result = response.data;

      setData(
        Array.isArray(result)
          ? result
          : result?.results || []
      );
    } catch (e) {
      setError(errorMessage(e));
      setData([]);
    } finally {
      setBusy(false);
    }
  };

  // Load statistics whenever the selected month or year changes.
  useEffect(() => {
    load();
  }, [month, year]);

  // Download CSV or PDF for the selected month and year.
  const download = async (type) => {
    setDownloading(true);
    setError("");

    try {
      const endpoint =
        type === "pdf"
          ? endpoints.monthlyPdf
          : endpoints.monthlyCsv;

      await downloadReport(
        `${endpoint}?month=${Number(month)}&year=${Number(year)}`,
        `monthly-maintenance-report-${year}-${month}.${type}`
      );
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setDownloading(false);
    }
  };

  return (
    <>
      <PageHeading
        title="Reports & Analytics"
        subtitle="Monthly maintenance statistics and downloadable reports."
        action={
          <div className="button-row">
            <button
              className="secondary-button"
              onClick={() => download("csv")}
              disabled={busy || downloading}
            >
              <Download size={16} />
              CSV
            </button>

            <button
              className="primary-button"
              onClick={() => download("pdf")}
              disabled={busy || downloading}
            >
              <Download size={16} />
              PDF
            </button>
          </div>
        }
      />

      {error && (
        <ErrorNotice
          message={error}
          retry={load}
        />
      )}

      <Panel
        title="Report period"
        subtitle="Select the month and year for your maintenance report."
      >
        <div className="form-grid">
          <div className="form-group">
            <label>Month</label>

            <select
              value={month}
              onChange={(e) => setMonth(e.target.value)}
            >
              {[
                ["1", "January"],
                ["2", "February"],
                ["3", "March"],
                ["4", "April"],
                ["5", "May"],
                ["6", "June"],
                ["7", "July"],
                ["8", "August"],
                ["9", "September"],
                ["10", "October"],
                ["11", "November"],
                ["12", "December"]
              ].map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </div>

          <div className="form-group">
            <label>Year</label>

            <select
              value={year}
              onChange={(e) => setYear(e.target.value)}
            >
              {Array.from(
                { length: 5 },
                (_, i) => today.getFullYear() - i
              ).map((value) => (
                <option key={value} value={String(value)}>
                  {value}
                </option>
              ))}
            </select>
          </div>
        </div>
      </Panel>

      <Panel
        title="Monthly statistics"
        subtitle={`Maintenance statistics for ${month}/${year}`}
        action={
          <button
            className="icon-button"
            onClick={load}
            disabled={busy}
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
              { key: "month", label: "Month" },
              { key: "total_records", label: "Total" },
              { key: "open_records", label: "Open" },
              { key: "in_progress_records", label: "In progress" },
              { key: "closed_records", label: "Closed" }
            ]}
            rows={data}
          />
        )}
      </Panel>
    </>
  );
}
