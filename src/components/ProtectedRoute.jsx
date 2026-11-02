import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function ProtectedRoute({ children }) {
  const { user, adminRole, loading } = useAuth();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-stone-100">
        <p className="text-stone-600">Checking access...</p>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/admin/login" replace />;
  }

  if (!["owner", "editor"].includes(adminRole)) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-stone-100 px-6">
        <div className="max-w-md rounded-xl border border-stone-200 bg-white p-8 text-center shadow-sm">
          <h1 className="text-2xl font-bold text-stone-900">
            Access not authorized
          </h1>
          <p className="mt-3 text-stone-600">
            Your account is signed in, but it does not have an administrator
            role for this site.
          </p>
          <p className="mt-4 text-sm text-stone-500">
            Contact the site owner if you believe this is a mistake.
          </p>
        </div>
      </div>
    );
  }

  return children;
}
