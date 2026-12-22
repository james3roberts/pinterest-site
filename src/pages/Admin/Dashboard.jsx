import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";

export default function Dashboard() {
  const { user, adminRole, signOut } = useAuth();

  async function handleSignOut() {
    const { error } = await signOut();

    if (error) {
      console.error("Sign-out failed:", error.message);
    }
  }



  return (
    <main className="min-h-screen bg-stone-100">
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-5">
          <div>
            <p className="text-sm font-semibold text-orange-600">
              JRC FINDS
            </p>
            <h1 className="text-2xl font-bold text-stone-900">
              Admin Dashboard
            </h1>
          </div>

          <div className="flex items-center gap-2">
            <Link to="/admin/mobile" className="rounded-lg bg-orange-600 px-3 py-2 text-sm font-semibold text-white">Phone view</Link>
            <button
            onClick={handleSignOut}
            className="rounded-lg border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700 hover:bg-stone-100"
          >
            Sign out
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto max-w-7xl px-5 py-10">
        <section className="rounded-xl border border-stone-200 bg-white p-6">
          <p className="text-stone-600">Signed in as</p>
          <p className="mt-1 break-all font-semibold text-stone-900">
            {user?.email}
          </p>
          <p className="mt-2 text-sm text-stone-500">
            Account role: <span className="font-semibold">{adminRole}</span>
          </p>
        </section>

        <section className="mt-8">
          <h2 className="text-xl font-bold text-stone-900">JRC Finds workspace</h2>
          <p className="mt-2 max-w-2xl text-stone-600">
            Discover product markets, review the evidence, and prepare original Pins. JRC buying guides are generated and published automatically for approved markets. Product photos and retailer or affiliate links remain deferred until the final authorized integration stage.
          </p>
          <div className="mt-6 grid gap-5 sm:grid-cols-2">
            <Link to="/admin/agent" className="rounded-xl border border-orange-200 bg-white p-6 transition hover:-translate-y-1 hover:shadow-md">
              <h3 className="text-lg font-bold text-stone-900">JRC Market Hunter</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">
                Find emerging and established consumer-product markets using broad research and Pinterest shopping signals.
              </p>
              <p className="mt-5 text-xs font-semibold uppercase tracking-wide text-orange-600">Open market research →</p>
            </Link>
            <Link to="/admin/boards" className="rounded-xl border border-orange-200 bg-white p-6 transition hover:-translate-y-1 hover:shadow-md">
              <h3 className="text-lg font-bold text-stone-900">Boards & Daily Targets</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">
                Manage market boards, public board pages, and daily Pin production targets.
              </p>
              <p className="mt-5 text-xs font-semibold uppercase tracking-wide text-orange-600">Manage boards →</p>
            </Link>
            <Link to="/admin/articles" className="rounded-xl border border-orange-200 bg-white p-6 transition hover:-translate-y-1 hover:shadow-md">
              <h3 className="text-lg font-bold text-stone-900">JRC Buying Guides</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">
                Browse and manage the automatically generated market guides that give published Pins a relevant JRC destination.
              </p>
              <p className="mt-5 text-xs font-semibold uppercase tracking-wide text-orange-600">Manage guides →</p>
            </Link>
            <Link to="/admin/pins" className="rounded-xl border border-orange-200 bg-white p-6 transition hover:-translate-y-1 hover:shadow-md">
              <h3 className="text-lg font-bold text-stone-900">Pin Review & Publishing</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">
                Review original market-specific Pins, reject or approve them, copy the manual upload package, and track publishing results.
              </p>
              <p className="mt-5 text-xs font-semibold uppercase tracking-wide text-orange-600">Open Pin review →</p>
            </Link>
          </div>
        </section>
      </div>
    </main>
  );
}
