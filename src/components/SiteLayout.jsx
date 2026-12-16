import { Link, NavLink, Outlet } from "react-router-dom";

const navLinkClass = ({ isActive }) =>
  `hover:text-orange-600 ${isActive ? "text-orange-600" : ""}`;

export default function SiteLayout() {
  return (
    <div className="flex min-h-screen flex-col bg-stone-50 text-stone-900">
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-5">
          <Link to="/" className="text-2xl font-bold tracking-tight">
            JRC <span className="text-orange-600">Gear Guide</span>
          </Link>

          <nav className="flex items-center gap-6 text-sm font-medium">
            <NavLink to="/guides" className={navLinkClass}>
              Guides
            </NavLink>
            <Link
              to="/admin/login"
              className="rounded-lg bg-orange-600 px-4 py-2 font-semibold text-white transition hover:bg-orange-700"
            >
              Admin Login
            </Link>
          </nav>
        </div>
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="bg-stone-900 px-6 py-10 text-stone-300">
        <div className="mx-auto max-w-7xl">
          <p className="text-lg font-bold text-white">JRC Gear Guide</p>
          <p className="mt-3 text-sm">
            Practical recommendations. No unnecessary hype.
          </p>

          <p className="mt-6 max-w-3xl text-xs leading-relaxed text-stone-400">
            Affiliate Disclosure: Some links on this website may be affiliate
            links. If you purchase through those links, we may earn a
            commission at no additional cost to you.
          </p>

          <div className="mt-6 flex gap-5 text-xs text-stone-400">
            <Link to="/privacy" className="hover:text-white">Privacy Policy</Link>
          </div>

          <p className="mt-8 text-xs text-stone-500">
            © {new Date().getFullYear()} JRC. All rights reserved.
          </p>
        </div>
      </footer>
    </div>
  );
}
