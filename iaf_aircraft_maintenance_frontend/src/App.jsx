import React from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Records from "./pages/Records";
import RecordDetail from "./pages/RecordDetail";
import Parts from "./pages/Parts";
import Reports from "./pages/Reports";
import Audit from "./pages/Audit";
import Admin from "./pages/Admin";
import Replication from "./pages/Replication";
import { Loading } from "./components/UI";

function Protected({children}) {
  const {user,loading}=useAuth();
  if(loading)return <Loading label="Checking access credentials..."/>;
  return user?children:<Navigate to="/login" replace/>;
}
function AdminOnly({children}) {
  const {user}=useAuth();
  if(!["ADMIN","SUPERUSER"].includes(user?.role)) return <div className="access-denied"><h2>Access controlled</h2><p>Your token does not expose an ADMIN or SUPERUSER role. The backend will enforce actual permissions.</p></div>;
  return children;
}
export default function App(){
  return <Routes>
    <Route path="/login" element={<Login/>}/>
    <Route element={<Protected><Layout/></Protected>}>
      <Route index element={<Dashboard/>}/>
      <Route path="records" element={<Records/>}/>
      <Route path="records/:id" element={<RecordDetail/>}/>
      <Route path="parts" element={<Parts/>}/>
      <Route path="reports" element={<Reports/>}/>
      <Route path="audit" element={<Audit/>}/>
      <Route path="admin" element={<AdminOnly><Admin/></AdminOnly>}/>
      <Route path="replication" element={<AdminOnly><Replication/></AdminOnly>}/>
    </Route>
    <Route path="*" element={<Navigate to="/" replace/>}/>
  </Routes>;
}
