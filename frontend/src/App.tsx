import { BrowserRouter, Routes, Route } from "react-router-dom";
import Layout from "./components/Layout";
import Dashboard from "./pages/Dashboard";
import TaskCreate from "./pages/TaskCreate";
import TaskDetail from "./pages/TaskDetail";
import DeviceManager from "./pages/DeviceManager";
import ContentTaskCreate from "./pages/ContentTaskCreate";
import ContentTaskDetailPage from "./pages/ContentTaskDetail";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/tasks/new" element={<TaskCreate />} />
          <Route path="/tasks/:id" element={<TaskDetail />} />
          <Route path="/content-tasks/new" element={<ContentTaskCreate />} />
          <Route path="/content-tasks/:id" element={<ContentTaskDetailPage />} />
          <Route path="/devices" element={<DeviceManager />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
