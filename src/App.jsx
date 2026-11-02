import React from "react";
function HomePage() {
  const categories = [
    {
      title: "Workwear",
      description: "Vests, boots, gloves, and everyday jobsite clothing.",
      icon: "🥾",
    },
    {
      title: "Hand Tools",
      description: "Practical tools that earn their place in the toolbox.",
      icon: "🔨",
    },
    {
      title: "Jobsite Gear",
      description: "Safety equipment, accessories, and useful upgrades.",
      icon: "🦺",
    },
    {
      title: "Home & Garage",
      description: "Useful equipment for projects outside the jobsite.",
      icon: "🛠️",
    },
  ];

  const comparisons = [
    {
      title: "Surveyor Vest vs. Standard Safety Vest",
      description:
        "Comfort, storage, weather protection, and which one makes more sense for a long workday.",
      category: "Workwear",
    },
    {
      title: "Knitted Work Gloves vs. Traditional Work Gloves",
      description:
        "When inexpensive multipacks make sense and when it's worth spending more.",
      category: "Gloves",
    },
    {
      title: "Finding Work Gear That Is Worth the Money",
      description:
        "Practical equipment recommendations without paying premium prices just for a brand name.",
      category: "Buying Guide",
    },
  ];

  return (
    <div className="min-h-screen bg-stone-50 text-stone-900">
      {/* Header */}
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-5">
          <a href="#" className="text-2xl font-bold tracking-tight">
            JRC <span className="text-orange-600">Gear Guide</span>
          </a>

          <nav className="hidden gap-8 text-sm font-medium md:flex">
            <a href="#categories" className="hover:text-orange-600">
              Categories
            </a>
            <a href="#comparisons" className="hover:text-orange-600">
              Comparisons
            </a>
            <a href="#about" className="hover:text-orange-600">
              About
            </a>
          </nav>
        </div>
      </header>

      {/* Hero */}
      <section className="bg-stone-900 px-6 py-24 text-white">
        <div className="mx-auto max-w-5xl">
          <p className="mb-4 font-semibold uppercase tracking-widest text-orange-400">
            Practical gear. Honest opinions.
          </p>

          <h1 className="max-w-3xl text-4xl font-bold leading-tight md:text-6xl">
            Find gear that works without wasting your money.
          </h1>

          <p className="mt-6 max-w-2xl text-lg leading-relaxed text-stone-300">
            Straightforward comparisons, useful equipment recommendations, and
            buying guides focused on getting the job done.
          </p>

          <a
            href="#comparisons"
            className="mt-8 inline-block rounded-lg bg-orange-600 px-7 py-3 font-semibold text-white transition hover:bg-orange-700"
          >
            Explore Gear Guides
          </a>
        </div>
      </section>

      {/* Categories */}
      <section id="categories" className="mx-auto max-w-7xl px-6 py-20">
        <div className="mb-10">
          <p className="font-semibold uppercase tracking-widest text-orange-600">
            Explore
          </p>
          <h2 className="mt-2 text-3xl font-bold">Browse Categories</h2>
          <p className="mt-3 max-w-2xl text-stone-600">
            Find useful equipment and recommendations organized by what you're
            looking for.
          </p>
        </div>

        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {categories.map((category) => (
            <a
              key={category.title}
              href="#comparisons"
              className="rounded-xl border border-stone-200 bg-white p-7 transition hover:-translate-y-1 hover:shadow-lg"
            >
              <span className="text-4xl">{category.icon}</span>
              <h3 className="mt-5 text-xl font-bold">{category.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">
                {category.description}
              </p>
            </a>
          ))}
        </div>
      </section>

      {/* Comparisons */}
      <section id="comparisons" className="bg-white px-6 py-20">
        <div className="mx-auto max-w-7xl">
          <p className="font-semibold uppercase tracking-widest text-orange-600">
            Make a better choice
          </p>
          <h2 className="mt-2 text-3xl font-bold">
            Comparisons & Buying Guides
          </h2>
          <p className="mt-3 max-w-2xl text-stone-600">
            Real-world considerations, useful comparisons, and recommendations
            that put value ahead of hype.
          </p>

          <div className="mt-10 grid gap-7 md:grid-cols-3">
            {comparisons.map((item) => (
              <article
                key={item.title}
                className="overflow-hidden rounded-xl border border-stone-200"
              >
                <div className="flex aspect-[16/9] items-center justify-center bg-stone-100 text-5xl">
                  🧰
                </div>

                <div className="p-6">
                  <p className="text-xs font-bold uppercase tracking-wider text-orange-600">
                    {item.category}
                  </p>
                  <h3 className="mt-3 text-xl font-bold">{item.title}</h3>
                  <p className="mt-3 text-sm leading-relaxed text-stone-600">
                    {item.description}
                  </p>
                  <span className="mt-5 inline-block text-sm font-semibold text-stone-400">
                    Article coming soon
                  </span>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* About */}
      <section id="about" className="mx-auto max-w-5xl px-6 py-20">
        <h2 className="text-3xl font-bold">
          Built Around Practical Experience
        </h2>
        <p className="mt-5 max-w-3xl text-lg leading-relaxed text-stone-600">
          Good equipment doesn't have to be expensive. Our goal is to help
          people find useful gear, understand the tradeoffs, and spend their
          money where it actually makes a difference.
        </p>
      </section>

      {/* Footer */}
      <footer className="bg-stone-900 px-6 py-10 text-stone-300">
        <div className="mx-auto max-w-7xl">
          <p className="text-lg font-bold text-white">JRC Gear Guide</p>
          <p className="mt-3 text-sm">
            Practical recommendations. No unnecessary hype.
          </p>

          <p className="mt-6 max-w-3xl text-xs leading-relaxed text-stone-400">
            Affiliate Disclosure: Some links on this website may be affiliate
            links. If you purchase through those links, we may earn a commission
            at no additional cost to you.
          </p>

          <p className="mt-8 text-xs text-stone-500">
            © {new Date().getFullYear()} JRC. All rights reserved.
          </p>
        </div>
      </footer>
    </div>
  );
}


import { Navigate, Route, Routes } from "react-router-dom";
import ProtectedRoute from "./components/ProtectedRoute";
import Login from "./pages/Admin/Login";
import Dashboard from "./pages/Admin/Dashboard";
import Articles from "./pages/Admin/Articles";

function App() {
  return (
    <Routes>
      <Route path="/" element={<HomePage />} />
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

