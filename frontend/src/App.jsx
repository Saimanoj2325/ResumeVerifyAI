import React, { Suspense, lazy } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";

const UploadPage = lazy(() => import("./pages/UploadPage"));
const LiveAnalysisPage = lazy(() => import("./pages/LiveAnalysisPage"));
const ReportPage = lazy(() => import("./pages/ReportPage"));

function PageFallback() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-bg-primary text-text-secondary text-sm">
      Loading workspace…
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={<PageFallback />}>
        <Routes>
          <Route path="/" element={<UploadPage />} />
          <Route path="/analyze/:sessionId" element={<LiveAnalysisPage />} />
          <Route path="/report/:sessionId" element={<ReportPage />} />
          <Route path="/shared/:shareToken" element={<ReportPage />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}

export default App;
