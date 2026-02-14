import { Navigate, Route, Routes } from "react-router-dom";
import { Sidebar } from "./layout/Sidebar";
import { Topbar } from "./layout/Topbar";
import { DashboardPage } from "./pages/DashboardPage";
import { DatasetsPage } from "./pages/DatasetsPage";
import { JobsPage } from "./pages/JobsPage";
import { RunsPage } from "./pages/RunsPage";
import { LabPage } from "./pages/LabPage";
import { InferencePage } from "./pages/InferencePage";
import { EvaluationPage } from "./pages/EvaluationPage";
import { TrainingPage } from "./pages/TrainingPage";

export function App() {
  return (
    <div className="appShell">
      <Sidebar />
      <main className="main">
        <Routes>
          <Route
            path="/"
            element={
              <>
                <Topbar title="Dashboard" />
                <DashboardPage />
              </>
            }
          />
          <Route
            path="/datasets"
            element={
              <>
                <Topbar title="Datasets" />
                <DatasetsPage />
              </>
            }
          />
          <Route
            path="/inference"
            element={
              <>
                <Topbar title="Inference" />
                <InferencePage />
              </>
            }
          />
          <Route
            path="/evaluation"
            element={
              <>
                <Topbar title="Evaluation" />
                <EvaluationPage />
              </>
            }
          />
          <Route
            path="/jobs"
            element={
              <>
                <Topbar title="Jobs" />
                <JobsPage />
              </>
            }
          />
          <Route
            path="/training"
            element={
              <>
                <Topbar title="Training" />
                <TrainingPage />
              </>
            }
          />
          <Route
            path="/lab"
            element={
              <>
                <Topbar title="Lab" />
                <LabPage />
              </>
            }
          />
          <Route
            path="/history"
            element={
              <>
                <Topbar title="Runs" />
                <RunsPage />
              </>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
