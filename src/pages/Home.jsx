import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import ArticleCard from "../components/ArticleCard";
import {
  fetchActiveCategories,
  fetchPublishedArticles,
} from "../lib/articles";

const CATEGORY_CARDS = [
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

export default function Home() {
  const [articles, setArticles] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    async function load() {
      const [articleResult, categoryResult] = await Promise.all([
        fetchPublishedArticles({ limit: 3 }),
        fetchActiveCategories(),
      ]);

      if (!active) return;

      if (articleResult.error) {
        console.error("Could not load guides:", articleResult.error.message);
      }
      if (categoryResult.error) {
        console.error(
          "Could not load categories:",
          categoryResult.error.message
        );
      }

      setArticles(articleResult.data || []);
      setCategories(categoryResult.data || []);
      setLoading(false);
    }

    load();

    return () => {
      active = false;
    };
  }, []);

  const categoryName = (categoryId) =>
    categories.find((category) => category.id === categoryId)?.name;

  return (
    <>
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

          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              to="/admin/login"
              className="inline-flex items-center rounded-lg bg-orange-600 px-7 py-3 font-semibold text-white transition hover:bg-orange-700"
            >
              Admin Login
            </Link>
            <Link
              to="/admin/mobile"
              className="inline-flex items-center rounded-lg border border-stone-500 px-7 py-3 font-semibold text-white transition hover:bg-stone-800"
            >
              Open Market Hunter
            </Link>
          </div>
        </div>
      </section>

      {/* Categories */}
      <section className="mx-auto max-w-7xl px-6 py-20">
        <div className="mb-10">
          <p className="font-semibold uppercase tracking-widest text-orange-600">
            Explore
          </p>
          <h2 className="mt-2 text-3xl font-bold">Browse Categories</h2>
          <p className="mt-3 max-w-2xl text-stone-600">
            Find useful equipment and recommendations organized by what you are
            looking for.
          </p>
        </div>

        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {CATEGORY_CARDS.map((category) => (
            <Link
              key={category.title}
              to="/guides"
              className="rounded-xl border border-stone-200 bg-white p-7 transition hover:-translate-y-1 hover:shadow-lg"
            >
              <span className="text-4xl">{category.icon}</span>
              <h3 className="mt-5 text-xl font-bold">{category.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">
                {category.description}
              </p>
            </Link>
          ))}
        </div>
      </section>

      {/* Latest guides */}
      <section className="bg-white px-6 py-20">
        <div className="mx-auto max-w-7xl">
          <p className="font-semibold uppercase tracking-widest text-orange-600">
            Make a better choice
          </p>
          <h2 className="mt-2 text-3xl font-bold">Latest Guides</h2>
          <p className="mt-3 max-w-2xl text-stone-600">
            Real-world considerations, useful comparisons, and recommendations
            that put value ahead of hype.
          </p>

          {loading ? (
            <p className="mt-10 text-stone-500">Loading guides...</p>
          ) : articles.length === 0 ? (
            <p className="mt-10 text-stone-500">
              New guides are on the way. Check back soon.
            </p>
          ) : (
            <>
              <div className="mt-10 grid gap-7 md:grid-cols-3">
                {articles.map((article) => (
                  <ArticleCard
                    key={article.id}
                    article={article}
                    categoryName={categoryName(article.category_id)}
                  />
                ))}
              </div>

              <Link
                to="/guides"
                className="mt-8 inline-block font-semibold text-orange-600 hover:text-orange-700"
              >
                View all guides →
              </Link>
            </>
          )}
        </div>
      </section>

      {/* About */}
      <section className="mx-auto max-w-5xl px-6 py-20">
        <h2 className="text-3xl font-bold">Built Around Practical Experience</h2>
        <p className="mt-5 max-w-3xl text-lg leading-relaxed text-stone-600">
          Good equipment does not have to be expensive. Our goal is to help
          people find useful gear, understand the tradeoffs, and spend their
          money where it actually makes a difference.
        </p>
      </section>
    </>
  );
}
