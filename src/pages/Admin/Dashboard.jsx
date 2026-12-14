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

  const sections = [
    {
      title: "Products & Links",
      description: "Manage products, retailers, and affiliate links.",
    },
    {
      title: "Media Library",
      description: "Upload and organize article and pin images.",
    },
    {
      title: "Pinterest Pins",
      description: "Prepare and manage pins for publication.",
    },
    {
      title: "Analytics",
      description: "Review visitors, referrals, and product clicks.",
    },
    {
      title: "AI Assistant",
      description: "Research, draft, and organize work for your approval.",
    },
  ];

  return (
    <main className="min-h-screen bg-stone-100">
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-5">
          <div>
            <p className="text-sm font-semibold text-orange-600">
              JRC GEAR GUIDE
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
          <h2 className="text-xl font-bold text-stone-900">
            Content management
          </h2>
          <p className="mt-2 max-w-2xl text-stone-600">
            Your private workspace for managing the JRC Gear Guide.
          </p>

          <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            <Link
              to="/admin/articles"
              className="rounded-xl border border-orange-200 bg-white p-6 transition hover:-translate-y-1 hover:shadow-md"
            >
              <h3 className="text-lg font-bold text-stone-900">Articles</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">
                Create, edit, save, and organize your gear guides.
              </p>
              <p className="mt-5 text-xs font-semibold uppercase tracking-wide text-orange-600">
                Open article manager →
              </p>
            </Link>

            <Link
              to="/admin/pins"
              className="rounded-xl border border-orange-200 bg-white p-6 transition hover:-translate-y-1 hover:shadow-md"
            >
              <h3 className="text-lg font-bold text-stone-900">Pin Review & Approval</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">
                Swipe through finished Pins and tap YES or NO. Approved Pins enter the publishing queue.
              </p>
              <p className="mt-5 text-xs font-semibold uppercase tracking-wide text-orange-600">
                Open Pin review →
              </p>
            </Link>



            <Link
              to="/admin/agent"
              className="rounded-xl border border-orange-200 bg-white p-6 transition hover:-translate-y-1 hover:shadow-md"
            >
              <h3 className="text-lg font-bold text-stone-900">JRC Market Hunter</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">
                Discover market opportunities, review research signals, and queue agent work.
              </p>
              <p className="mt-5 text-xs font-semibold uppercase tracking-wide text-orange-600">
                Open Market Hunter →
              </p>
            </Link>

            <Link
              to="/admin/product-scout"
              className="rounded-xl border border-orange-200 bg-white p-6 transition hover:-translate-y-1 hover:shadow-md"
            >
              <h3 className="text-lg font-bold text-stone-900">Product listing review</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">
                Check exact retailer listings, record observed product details, and queue commercial Pin drafts without affiliate tracking.
              </p>
              <p className="mt-5 text-xs font-semibold uppercase tracking-wide text-orange-600">
                Review product candidates →
              </p>
            </Link>

            {sections.map((section) => (
              <article
                key={section.title}
                className="rounded-xl border border-stone-200 bg-white p-6"
              >
                <h3 className="text-lg font-bold text-stone-900">
                  {section.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-stone-600">
                  {section.description}
                </p>
                <p className="mt-5 text-xs font-semibold uppercase tracking-wide text-stone-400">
                  Coming next
                </p>
              </article>
            ))}
          </div>
        </section>
      </div>
    </main>
  );
}
