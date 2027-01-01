
import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import {
  ArrowLeft,
  Plus,
  Trash2,
  Send,
  CheckCircle,
  XCircle,
  Save,
} from "lucide-react";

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
} from "../components/UI";

export default function RecordDetail() {
  const { id } = useParams();
  const { user } = useAuth();

  const role = String(user?.role || "").toUpperCase();

  const isTechnician = role === "TECHNICIAN";
  const isAdmin = ["ADMIN", "SUPERUSER"].includes(role);

  const [record, setRecord] = useState(null);
  const [parts, setParts] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [technicians, setTechnicians] = useState([]);
  const [categories, setCategories] = useState([]);

  const [partId, setPartId] = useState("");
  const [quantity, setQuantity] = useState(1);

  const [selectedStatus, setSelectedStatus] = useState("OPEN");

  const [signoffNotes, setSignoffNotes] = useState("");
  const [reviewComments, setReviewComments] = useState("");

  const [error, setError] = useState("");

  const [busy, setBusy] = useState(true);
  const [adding, setAdding] = useState(false);
  const [statusSaving, setStatusSaving] = useState(false);
  const [actionBusy, setActionBusy] = useState(false);

  // Load maintenance record and related information.
  const load = async () => {
    setBusy(true);
    setError("");

    try {
      const [r, p, i, t, c] = await Promise.all([
        api.get(`${endpoints.maintenanceRecords}${id}/`),
        api.get(`${endpoints.maintenanceRecords}${id}/parts/`),
        api.get(endpoints.parts),
        api.get("technicians/"),
        api.get("categories/"),
      ]);

      setRecord(r.data);
      setSelectedStatus(r.data.status);

      setParts(unwrapList(p.data));
      setInventory(unwrapList(i.data));
      setTechnicians(unwrapList(t.data));
      setCategories(unwrapList(c.data));
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    load();
  }, [id]);

  // Check whether fitted parts can be modified.
  const canEditParts =
    record &&
    ["OPEN", "IN_PROGRESS"].includes(record.status) &&
    ["SUPERUSER", "ADMIN", "TECHNICIAN"].includes(role);

  // Save status directly from the View Record page.
  const saveStatus = async () => {
    if (record?.status !== "OPEN") {
      setError("Only OPEN records can be moved to IN_PROGRESS here.");
      return;
    }

    if (selectedStatus !== "IN_PROGRESS") {
      setError("Please select IN_PROGRESS.");
      return;
    }

    setStatusSaving(true);
    setError("");

    try {
      await api.patch(
        `${endpoints.maintenanceRecords}${id}/`,
        {
          status: "IN_PROGRESS",
        }
      );

      await load();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setStatusSaving(false);
    }
  };

  // Save a fitted part.
  const add = async () => {
    if (!partId) {
      setError("Please select a spare part.");
      return;
    }

    if (
      !Number.isInteger(Number(quantity)) ||
      Number(quantity) < 1
    ) {
      setError("Please enter a valid quantity greater than zero.");
      return;
    }

    if (record?.status === "OPEN") {
      setError(
        "Please change the maintenance status to IN_PROGRESS before saving fitted parts."
      );
      return;
    }

    if (record?.status !== "IN_PROGRESS") {
      setError(
        "Parts can only be saved when the maintenance status is IN_PROGRESS."
      );
      return;
    }

    setAdding(true);
    setError("");

    try {
      await api.post(
        `${endpoints.maintenanceRecords}${id}/parts/`,
        {
          part: Number(partId),
          quantity: Number(quantity),
        }
      );

      setPartId("");
      setQuantity(1);

      await load();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setAdding(false);
    }
  };

  // Remove a fitted part.
  const remove = async (item) => {
    const confirmed = window.confirm(
      "Remove this part from the maintenance record?"
    );

    if (!confirmed) return;

    setError("");

    try {
      await api.delete(
        `${endpoints.maintenanceRecords}${id}/parts/${item.id}/`
      );

      await load();
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  // Technician submits repair sign-off.
  const submitSignoff = async () => {
    if (record?.status !== "IN_PROGRESS") {
      setError("Record must be IN_PROGRESS before sign-off.");
      return;
    }

    if (parts.length === 0) {
      setError(
        "At least one fitted part must be recorded before sign-off."
      );
      return;
    }

    const confirmed = window.confirm(
      "Submit this maintenance record for Administrator approval?"
    );

    if (!confirmed) return;

    setActionBusy(true);
    setError("");

    try {
      await api.post(
        `${endpoints.maintenanceRecords}${id}/technician-signoff/`,
        {
          notes: signoffNotes,
        }
      );

      setSignoffNotes("");
      await load();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setActionBusy(false);
    }
  };

  // Administrator approves the maintenance record.
  const approveClosure = async () => {
    const confirmed = window.confirm(
      "Approve this maintenance record and close it?"
    );

    if (!confirmed) return;

    setActionBusy(true);
    setError("");

    try {
      await api.post(
        `${endpoints.maintenanceRecords}${id}/approve-closure/`,
        {
          review_comments: reviewComments,
        }
      );

      setReviewComments("");
      await load();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setActionBusy(false);
    }
  };

  // Administrator rejects sign-off.
  const rejectClosure = async () => {
    if (!reviewComments.trim()) {
      setError(
        "Enter review comments before rejecting the sign-off."
      );
      return;
    }

    const confirmed = window.confirm(
      "Reject this sign-off and return the record to IN_PROGRESS?"
    );

    if (!confirmed) return;

    setActionBusy(true);
    setError("");

    try {
      await api.post(
        `${endpoints.maintenanceRecords}${id}/reject-closure/`,
        {
          review_comments: reviewComments,
        }
      );

      setReviewComments("");
      await load();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setActionBusy(false);
    }
  };

  if (busy) return <Loading />;

  if (!record) {
    return (
      <ErrorNotice
        message={error || "Maintenance record could not be loaded."}
        retry={load}
      />
    );
  }

  // Resolve responsible technician.
  const technicianId =
    typeof record.responsible_technician === "object"
      ? record.responsible_technician?.id
      : record.responsible_technician;

  const technician = technicians.find(
    (t) => Number(t.id) === Number(technicianId)
  );

  const technicianDisplay =
    technician?.employee_id ||
    record?.responsible_technician?.employee_id ||
    record?.responsible_technician_name ||
    "—";

  // Resolve category.
  const categoryId =
    typeof record.category === "object"
      ? record.category?.id
      : record.category;

  const category = categories.find(
    (c) => Number(c.id) === Number(categoryId)
  );

  const categoryDisplay =
    category?.name ||
    record?.category?.name ||
    record?.category_name ||
    "—";

  // Resolve part details.
  const getPartDetails = (usage) => {
    const usedPartId =
      typeof usage.part === "object"
        ? usage.part?.id
        : usage.part;

    const inventoryPart = inventory.find(
      (item) => Number(item.id) === Number(usedPartId)
    );

    return {
      partNumber:
        inventoryPart?.part_number ||
        usage.part?.part_number ||
        usage.part_number ||
        `Part ${usedPartId}`,

      partName:
        inventoryPart?.name ||
        usage.part?.name ||
        usage.part_name ||
        "",
    };
  };

  // Display a user's name from an API field.
  const getUserDisplay = (value) => {
    if (!value) return "—";

    if (typeof value === "object") {
      return (
        value.username ||
        value.employee_id ||
        value.first_name ||
        value.name ||
        "—"
      );
    }

    return value;
  };

  return (
    <>
      <PageHeading
        title={`Record ${record.aircraft_serial_no || id}`}
        subtitle="Defect record, assigned technician and parts consumption."
        action={
          <Link className="secondary-button" to="/records">
            <ArrowLeft size={16} />
            Back to register
          </Link>
        }
      />

      {error && (
        <ErrorNotice
          message={error}
          retry={load}
        />
      )}

      <div className="detail-grid">

        {/* DEFECT INFORMATION */}
        <Panel title="Defect information">
          <div className="detail-list">
            <Detail
              label="Aircraft serial"
              value={record.aircraft_serial_no}
            />

            <Detail
              label="Status"
              value={<Status value={record.status} />}
            />

            <Detail
              label="Category"
              value={categoryDisplay}
            />

            <Detail
              label="Responsible technician"
              value={technicianDisplay}
            />

            <Detail
              label="Created"
              value={
                record.created_at
                  ? new Date(record.created_at).toLocaleString()
                  : "—"
              }
            />

            <Detail
              label="Last updated"
              value={
                record.updated_at
                  ? new Date(record.updated_at).toLocaleString()
                  : "—"
              }
            />

            <Detail
              label="Resolution date"
              value={
                record.date_resolved
                  ? new Date(record.date_resolved).toLocaleDateString()
                  : "—"
              }
            />
          </div>

          {/* STATUS CHANGE */}
          {record.status === "OPEN" && (isAdmin || isTechnician) && (
            <div className="approval-section">
              <h3>Maintenance status</h3>

              <div
                style={{
                  display: "flex",
                  alignItems: "flex-end",
                  gap: "12px",
                  flexWrap: "wrap",
                }}
              >
                <div
                  className="field"
                  style={{
                    margin: 0,
                    flex: "1",
                    minWidth: "180px",
                  }}
                >
                  <span>Change status</span>

                  <select
                    value={selectedStatus}
                    onChange={(e) => {
                      setSelectedStatus(e.target.value);
                      setError("");
                    }}
                    style={{ width: "100%" }}
                  >
                    <option value="OPEN">OPEN</option>
                    <option value="IN_PROGRESS">IN_PROGRESS</option>
                  </select>
                </div>

                <button
                  type="button"
                  className="primary-button"
                  onClick={saveStatus}
                  disabled={
                    selectedStatus !== "IN_PROGRESS" ||
                    statusSaving
                  }
                  style={{
                    width: "auto",
                    minWidth: "125px",
                    height: "42px",
                    padding: "0 16px",
                    whiteSpace: "nowrap",
                    flexShrink: 0,
                  }}
                >
                  <Save size={15} />
                  {statusSaving ? "Saving..." : "Save Status"}
                </button>
              </div>
            </div>
          )}

          <div className="defect-box">
            <small>DEFECT DESCRIPTION</small>
            <p>{record.defect_description}</p>
          </div>
        </Panel>

        {/* PARTS USED */}
        <Panel
          title="Parts used"
          subtitle="Parts attached to this maintenance record."
        >
          {canEditParts && (
            <div className="inline-add">
              <select
                value={partId}
                onChange={(e) => {
                  setPartId(e.target.value);
                  setError("");
                }}
              >
                <option value="">Select part</option>

                {inventory.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.part_number} · {p.name}
                  </option>
                ))}
              </select>

              <input
                type="number"
                min="1"
                step="1"
                value={quantity}
                onChange={(e) => {
                  setQuantity(e.target.value);
                  setError("");
                }}
              />

              <button
                className="primary-button"
                type="button"
                onClick={add}
                disabled={
                  !partId ||
                  !Number.isInteger(Number(quantity)) ||
                  Number(quantity) < 1 ||
                  adding
                }
              >
                <Plus size={16} />
                {adding ? "Saving..." : "Save Part"}
              </button>
            </div>
          )}

          {!canEditParts && (
            <div className="notice">
              Parts modification is locked because this record
              is awaiting approval or has been closed.
            </div>
          )}

          {parts.length === 0 ? (
            <div className="empty">
              No parts usage is recorded.
            </div>
          ) : (
            <div className="usage-list">
              {parts.map((p) => {
                const details = getPartDetails(p);

                return (
                  <div className="usage-item" key={p.id}>
                    <div>
                      <b>{details.partNumber}</b>
                      <small>{details.partName}</small>
                    </div>

                    <span>Qty {p.quantity}</span>

                    {canEditParts && (
                      <button
                        type="button"
                        className="icon-button danger-text"
                        onClick={() => remove(p)}
                        title="Remove"
                      >
                        <Trash2 size={15} />
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </Panel>

        {/* TECHNICIAN SIGN-OFF */}
        {isTechnician && record.status === "IN_PROGRESS" && (
          <Panel
            title="Technician repair sign-off"
            subtitle="Submit the completed repair for Administrator review."
          >
            <div className="detail-list">
              <Detail
                label="Assigned technician"
                value={technicianDisplay}
              />

              <Detail
                label="Parts fitted"
                value={parts.length}
              />
            </div>

            <div className="field">
              <span>Technician sign-off notes</span>

              <textarea
                rows="4"
                placeholder="Describe the repair completed and inspection performed..."
                value={signoffNotes}
                onChange={(e) => setSignoffNotes(e.target.value)}
              />
            </div>

            {parts.length === 0 && (
              <div className="notice error">
                Add at least one part before submitting sign-off.
              </div>
            )}

            <button
              type="button"
              className="primary-button"
              onClick={submitSignoff}
              disabled={actionBusy || parts.length === 0}
            >
              <Send size={16} />
              {actionBusy ? "Submitting..." : "Submit for approval"}
            </button>
          </Panel>
        )}

        {/* PENDING APPROVAL INFORMATION */}
        {record.status === "PENDING_APPROVAL" && (
          <Panel
            title="Awaiting Administrator approval"
            subtitle="Technician has submitted the repair for review."
          >
            <div className="detail-list">
              <Detail
                label="Signed off by"
                value={getUserDisplay(record.technician_signed_off_by)}
              />

              <Detail
                label="Sign-off date"
                value={
                  record.technician_signed_off_at
                    ? new Date(record.technician_signed_off_at).toLocaleString()
                    : "—"
                }
              />
            </div>

            <div className="defect-box">
              <small>TECHNICIAN SIGN-OFF NOTES</small>
              <p>
                {record.technician_signoff_notes || "No notes provided."}
              </p>
            </div>

            {isAdmin && (
              <div className="approval-section">
                <h3>Administrator review</h3>

                <div className="field">
                  <span>Review comments</span>

                  <textarea
                    rows="4"
                    placeholder="Enter approval or rejection comments..."
                    value={reviewComments}
                    onChange={(e) => setReviewComments(e.target.value)}
                  />
                </div>

                <div className="modal-actions">
                  <button
                    type="button"
                    className="primary-button"
                    onClick={approveClosure}
                    disabled={actionBusy}
                  >
                    <CheckCircle size={16} />
                    {actionBusy ? "Processing..." : "Approve and close"}
                  </button>

                  <button
                    type="button"
                    className="secondary-button"
                    onClick={rejectClosure}
                    disabled={actionBusy || !reviewComments.trim()}
                  >
                    <XCircle size={16} />
                    Reject sign-off
                  </button>
                </div>
              </div>
            )}
          </Panel>
        )}

        {/* CLOSED RECORD REVIEW */}
        {record.status === "CLOSED" && (
          <Panel
            title="Maintenance closure"
            subtitle="This maintenance record has been approved and closed."
          >
            <div className="detail-list">
              <Detail
                label="Reviewed by"
                value={getUserDisplay(record.reviewed_by)}
              />

              <Detail
                label="Review date"
                value={
                  record.reviewed_at
                    ? new Date(record.reviewed_at).toLocaleString()
                    : "—"
                }
              />

              <Detail
                label="Resolution date"
                value={
                  record.date_resolved
                    ? new Date(record.date_resolved).toLocaleString()
                    : "—"
                }
              />
            </div>

            <div className="defect-box">
              <small>ADMINISTRATOR REVIEW COMMENTS</small>
              <p>
                {record.review_comments || "No review comments provided."}
              </p>
            </div>
          </Panel>
        )}

        {/* SIGN-OFF HISTORY FOR OTHER USERS */}
        {!isTechnician &&
          !isAdmin &&
          record.technician_signed_off_at && (
            <Panel title="Technician sign-off history">
              <div className="detail-list">
                <Detail
                  label="Signed off by"
                  value={getUserDisplay(record.technician_signed_off_by)}
                />

                <Detail
                  label="Sign-off date"
                  value={new Date(
                    record.technician_signed_off_at
                  ).toLocaleString()}
                />
              </div>
            </Panel>
          )}
      </div>
    </>
  );
}

// Reusable detail display component.
function Detail({ label, value }) {
  return (
    <div className="detail-item">
      <small>{label}</small>
      <b>{value || "—"}</b>
    </div>
  );
}
