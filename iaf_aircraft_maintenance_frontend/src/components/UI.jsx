import React from "react";
import { AlertCircle, CheckCircle2, LoaderCircle, RefreshCw } from "lucide-react";

export function PageHeading({ eyebrow = "AIRCRAFT ENGINEERING", title, subtitle, action }) {
  return <div className="page-heading"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1>{subtitle && <p>{subtitle}</p>}</div>{action}</div>;
}
export function Panel({ title, subtitle, action, children, className = "" }) {
  return <section className={`panel ${className}`}><div className="panel-heading"><div>{title && <h3>{title}</h3>}{subtitle && <small>{subtitle}</small>}</div>{action}</div>{children}</section>;
}
export function Loading({ label = "Loading operational data..." }) {
  return <div className="loading"><LoaderCircle className="spin" size={22}/>{label}</div>;
}
export function ErrorNotice({ message, retry }) {
  return <div className="notice error"><AlertCircle size={18}/><span>{message}</span>{retry && <button onClick={retry}><RefreshCw size={15}/> Retry</button>}</div>;
}
export function SuccessNotice({ message }) {
  return message ? <div className="notice success"><CheckCircle2 size={17}/>{message}</div> : null;
}
export function Status({ value }) {
  const normalized = String(value || "UNKNOWN").toUpperCase();
  return <span className={`status status-${normalized.toLowerCase().replace(/[^a-z_]/g,"")}`}>{normalized.replace("_"," ")}</span>;
}
export function Empty({ children = "No records found." }) { return <div className="empty">{children}</div>; }
export function Field({ label, children, required }) {
  return <label className="field"><span>{label}{required && <i> *</i>}</span>{children}</label>;
}
export function Table({ columns, rows, rowKey = "id", empty = "No data available." }) {
  if (!rows?.length) return <Empty>{empty}</Empty>;
  return <div className="table-wrap"><table><thead><tr>{columns.map(c => <th key={c.key}>{c.label}</th>)}</tr></thead>
    <tbody>{rows.map((row, i) => <tr key={row[rowKey] ?? i}>{columns.map(c =>
      <td key={c.key}>{c.render ? c.render(row[c.key], row) : (row[c.key] ?? "—")}</td>)}</tr>)}</tbody></table></div>;
}
