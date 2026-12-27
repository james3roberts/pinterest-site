import { Navigate, Route, Routes } from "react-router-dom";
import ProtectedRoute from "./components/ProtectedRoute";
import SiteLayout from "./components/SiteLayout";
import Home from "./pages/Home";
import Boards from "./pages/Boards";
import Privacy from "./pages/Privacy";
import Login from "./pages/Admin/Login";
import Dashboard from "./pages/Admin/Dashboard";
import MobileDashboard from "./pages/Admin/MobileDashboard";
import Agent from "./pages/Admin/Agent";
import PinReview from "./pages/Admin/PinReview";
import About from "./pages/About";
import PostingKit from "./pages/Admin/PostingKit";
import Today from "./pages/Admin/Today";
import AdminBoards from "./pages/Admin/Boards";
import Articles from "./pages/Admin/Articles";
import Guides from "./pages/Guides";
import Guide from "./pages/Guide";

function App() {
  return (
    <Routes>
      {/* Public site */}
      <Route element={<SiteLayout />}>
        <Route path="/" element={<Home />} />
        <Route path="/boards" element={<Boards />} />
        <Route path="/boards/:slug" element={<Boards />} />
        <Route path="/guides" element={<Guides />} />
        <Route path="/guides/:slug" element={<Guide />} />
        <Route path="/privacy" element={<Privacy />} />
        <Route path="/about" element={<About />} />
      </Route>

      {/* Private admin area */}
      <Route path="/admin/login" element={<Login />} />
      <Route
        path="/admin"
        element={
          <ProtectedRoute>
            <Dashboard />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin/mobile"
        element={
          <ProtectedRoute>
            <MobileDashboard />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin/agent"
        element={
          <ProtectedRoute>
            <Agent />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin/boards"
        element={
          <ProtectedRoute>
            <AdminBoards />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin/articles"
        element={<ProtectedRoute><Articles /></ProtectedRoute>}
      />
      <Route
        path="/admin/articles/:id"
        element={<ProtectedRoute><Articles /></ProtectedRoute>}
      />
      <Route
        path="/admin/today"
        element={
          <ProtectedRoute>
            <Today />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin/post"
        element={
          <ProtectedRoute>
            <PostingKit />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin/pins"
        element={
          <ProtectedRoute>
            <PinReview />
          </ProtectedRoute>
        }
      />
      {/* Product scouting is intentionally paused until the affiliate stage. */}
      <Route path="/admin/product-scout" element={<Navigate to="/admin/agent" replace />} />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default App;
