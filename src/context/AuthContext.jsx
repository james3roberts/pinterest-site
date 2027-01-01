import { createContext, useContext, useEffect, useRef, useState } from "react";
import { supabase } from "../lib/supabaseClient";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  const [adminRole, setAdminRole] = useState(null);
  const [loading, setLoading] = useState(true);
  // The user whose role is already known or being checked.
  const checkedUser = useRef(null);

  async function loadAdminRole(userId) {
    const { data, error } = await supabase
      .from("admin_users")
      .select("role")
      .eq("user_id", userId)
      .maybeSingle();

    if (error) {
      console.error("Could not verify admin access:", error.message);
      checkedUser.current = null;
      setAdminRole(null);
      return;
    }

    setAdminRole(data?.role ?? null);
  }

  useEffect(() => {
    let active = true;

    async function initialize() {
      const { data, error } = await supabase.auth.getSession();

      if (!active) return;

      if (error) {
        console.error("Session check failed:", error.message);
      }

      const currentSession = data?.session ?? null;
      setSession(currentSession);

      if (currentSession?.user && checkedUser.current !== currentSession.user.id) {
        checkedUser.current = currentSession.user.id;
        await loadAdminRole(currentSession.user.id);
      }

      if (active) setLoading(false);
    }

    initialize();

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, newSession) => {
      setSession(newSession);
      const userId = newSession?.user?.id ?? null;

      if (!userId) {
        checkedUser.current = null;
        setAdminRole(null);
        setLoading(false);
        return;
      }

      // Supabase repeats this event on every return to the tab. Keep the
      // known role so the page is not torn down and rebuilt.
      if (checkedUser.current === userId) return;

      checkedUser.current = userId;
      setAdminRole(null);
      setLoading(true);
      // Defer the database request until after the auth callback.
      Promise.resolve()
        .then(() => loadAdminRole(userId))
        .finally(() => setLoading(false));
    });

    return () => {
      active = false;
      subscription.unsubscribe();
    };
  }, []);

  async function signIn(email, password) {
    return supabase.auth.signInWithPassword({ email, password });
  }

  async function signOut() {
    return supabase.auth.signOut();
  }

  return (
    <AuthContext.Provider
      value={{
        session,
        user: session?.user ?? null,
        adminRole,
        loading,
        signIn,
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider.");
  }

  return context;
}
