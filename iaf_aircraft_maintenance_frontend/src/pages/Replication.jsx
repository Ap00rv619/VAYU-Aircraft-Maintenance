import React, { useEffect, useState } from "react";
import { RadioTower, RefreshCw } from "lucide-react";
import { api, endpoints, errorMessage } from "../api";
import { PageHeading, Panel, Loading, ErrorNotice } from "../components/UI";

export default function Replication(){
  const [data,setData]=useState(null),[busy,setBusy]=useState(true),[error,setError]=useState("");
  const load=async()=>{setBusy(true);setError("");try{setData((await api.get(endpoints.replicationStatus)).data);}catch(e){setError(errorMessage(e));}finally{setBusy(false);}};
  useEffect(()=>{load();},[]);
  return <>
    <PageHeading title="Database replication" subtitle="Read-only view of PostgreSQL replica connectivity and lag."
      action={<button className="secondary-button" onClick={load}><RefreshCw size={16}/> Refresh status</button>}/>
    {error&&<ErrorNotice message={error} retry={load}/>}
    <Panel title="Replication status" subtitle="Admin / SUPERUSER endpoint">
      {busy?<Loading/>:data?.connected?<div className="replica-grid">
        <div className="replica-status connected"><RadioTower size={22}/><b>Replica connected</b><small>{data.state||"State not provided"}</small></div>
        {Object.entries(data).filter(([k])=>k!=="connected").map(([k,v])=><div className="replica-value" key={k}><small>{k.replaceAll("_"," ")}</small><b>{v??"—"}</b></div>)}
      </div>:<div className="notice error">{data?.message||"No replica is currently connected."}</div>}
    </Panel>
  </>;
}
