import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import ArticleCard from "../components/ArticleCard";
import { fetchActiveCategories, fetchPublishedArticles } from "../lib/articles";

const chipClass = (active) =>
  `rounded-full border px-4 py-2 text-sm font-semibold transition ${
    active
      ? "border-orange-600 bg-orange-600 text-white"
      : "border-stone-300 bg-white text-stone-700 hover:border-orange-400"
  }`;

export default function Guides() {
  const [searchParams] = useSearchParams();
  const selectedSlug = searchParams.get("category");

  const [articles, setArticles] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    async function load() {
      const [articleResult, categoryResult] = await Promise.all([
        fetchPublishedArticles(),
        fetchActiveCategories(),
      ]);

      if (!active) return;

      if (articleResult.error) {
        console.error("Could not load guides:", articleResult.error.message);
        setError("Guides could not be loaded right now. Please try again.");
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

  const selectedCategory = categories.find(
    (category) => category.slug === selectedSlug,
  );

  const visibleArticles = selectedCategory
    ? articles.filter((article) => article.category_id === selectedCategory.id)
    : articles;

  const categoryName = (categoryId) =>
    categories.find((category) => category.id === categoryId)?.name;

  return (
    <div className="mx-auto max-w-7xl px-6 py-16">
      <p className="font-semibold uppercase tracking-widest text-orange-600">
        Buying guides
      </p>
      <h1 className="mt-2 text-4xl font-bold">
        {selectedCategory ? selectedCategory.name : "All Guides"}
      </h1>
      <p className="mt-3 max-w-2xl text-stone-600">
        Practical checklists for comparing everyday products, checking important details, and choosing what fits your needs.
      </p>

      {categories.length > 0 && (
        <div className="mt-6 flex flex-wrap gap-2">
          <Link to="/guides" className={chipClass(!selectedCategory)}>
            All
          </Link>
          {categories.map((category) => (
            <Link
              key={category.id}
              to={`/guides?category=${category.slug}`}
              className={chipClass(selectedCategory?.id === category.id)}
            >
              {category.name}
            </Link>
          ))}
        </div>
      )}

      {loading ? (
        <p className="mt-10 text-stone-500">Loading guides...</p>
      ) : error ? (
        <p role="alert" className="mt-10 text-red-700">
          {error}
        </p>
      ) : visibleArticles.length === 0 ? (
        <p className="mt-10 text-stone-500">
          No guides here yet. Check back soon.
        </p>
      ) : (
        <div className="mt-10 grid gap-7 sm:grid-cols-2 lg:grid-cols-3">
          {visibleArticles.map((article) => (
            <ArticleCard
              key={article.id}
              article={article}
              categoryName={categoryName(article.category_id)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
