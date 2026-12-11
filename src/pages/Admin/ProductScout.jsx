import { Navigate } from "react-router-dom";

// Marketplace product scouting is intentionally deferred until JRC's Amazon
// affiliate phase. Pinterest discovery and topic research live in Market Hunter.
export default function ProductScout() {
  return <Navigate to="/admin/agent" replace />;
}
