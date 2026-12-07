import { Navigate, Route, Routes } from "react-router-dom";
import ProtectedRoute from "./components/ProtectedRoute";
import SiteLayout from "./components/SiteLayout";
import Home from "./pages/Home";
import Privacy from "./pages/Privacy";
import Guides from "./pages/Guides";
import Guide from "./pages/Guide";
import Login from "./pages/Admin/Login";
import Dashboard from "./pages/Admin/Dashboard";
import MobileDashboard from "./pages/Admin/MobileDashboard";
import Articles from "./pages/Admin/Articles";
import Agent from "./pages/Admin/Agent";
import ProductScout from "./pages/Admin/ProductScout";
import PinReview from "./pages/Admin/PinReview";

function App() {
  return (
    <Routes>
      {/* Public site */}
      <Route element={<SiteLayout />}>
        <Route path="/" element={<Home />} />
        <Route path="/guides" element={<Guides />} />
        <Route path="/guides/:slug" element={<Guide />} />
        <Route path="/privacy" element={<Privacy />} />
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
        path="/admin/pins"
        element={
          <ProtectedRoute>
            <PinReview />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin/product-scout"
        element={
          <ProtectedRoute>
            <ProductScout />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin/articles"
        element={
          <ProtectedRoute>
            <Articles />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin/articles/:id"
        element={
          <ProtectedRoute>
            <Articles />
          </ProtectedRoute>
        }
      />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default App;
