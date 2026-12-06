import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { supabase } from "../lib/supabaseClient";
import { formatDate } from "../lib/format";
import ArticleContent from "../components/ArticleContent";

export default function Guide() {
  const { slug } = useParams();

  const [article, setArticle] = useState(null);
  const [category, setCategory] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    async function load() {
      setLoading(true);
      setError("");
      setArticle(null);
      setCategory(null);

      const { data, error: articleError } = await supabase
        .from("articles")
        .select("*")
        .eq("slug", slug)
        .eq("status", "published")
        .maybeSingle();

      if (!active) return;

      if (articleError) {
        console.error("Could not load guide:", articleError.message);
        setError("This guide could not be loaded. Please try again later.");
        setLoading(false);
        return;
      }

      setArticle(data);

      if (data?.category_id) {
        const { data: categoryData } = await supabase
          .from("categories")
          .select("name, slug")
          .eq("id", data.category_id)
          .maybeSingle();

        if (active) setCategory(categoryData);
      }

      if (active) setLoading(false);
    }

    load();

    return () => {
      active = false;
    };
  }, [slug]);

  // Set the browser tab title and meta description for this article.
  useEffect(() => {
    if (!article) return undefined;

    const previousTitle = document.title;
    const meta = document.querySelector('meta[name="description"]');
    const previousDescription = meta ? meta.getAttribute("content") : null;
    const description = article.seo_description || article.excerpt;

    document.title = `${article.seo_title || article.title} | JRC Gear Guide`;
    if (meta && description) meta.setAttribute("content", description);

    return () => {
      document.title = previousTitle;
      if (meta && previousDescription !== null) {
        meta.setAttribute("content", previousDescription);
      }
    };
  }, [article]);

  if (loading) {
    return (
      <p className="mx-auto max-w-3xl px-6 py-20 text-stone-500">
        Loading guide...
      </p>
    );
  }

  if (error) {
    return (
      <div className="mx-auto max-w-3xl px-6 py-20">
        <p role="alert" className="text-red-700">
          {error}
        </p>
        <Link
          to="/guides"
          className="mt-4 inline-block font-semibold text-orange-600"
        >
          ← All guides
        </Link>
      </div>
    );
  }

  if (!article) {
    return (
      <div className="mx-auto max-w-3xl px-6 py-20">
        <h1 className="text-3xl font-bold">Guide not found</h1>
        <p className="mt-3 text-stone-600">
          That guide does not exist or has not been published yet.
        </p>
        <Link
          to="/guides"
          className="mt-4 inline-block font-semibold text-orange-600"
        >
          Browse all guides →
        </Link>
      </div>
    );
  }

  return (
    <article className="mx-auto max-w-3xl px-6 py-16">
      <Link
        to="/guides"
        className="text-sm font-semibold text-orange-600 hover:text-orange-700"
      >
        ← All guides
      </Link>

      {category && (
        <p className="mt-8 text-xs font-bold uppercase tracking-wider">
          <Link
            to={`/guides?category=${category.slug}`}
            className="text-orange-600 hover:text-orange-700"
          >
            {category.name}
          </Link>
        </p>
      )}

      <h1 className="mt-3 text-4xl font-bold leading-tight text-stone-900">
        {article.title}
      </h1>

      {article.excerpt && (
        <p className="mt-4 text-lg leading-relaxed text-stone-600">
          {article.excerpt}
        </p>
      )}

      {article.published_at && (
        <p className="mt-4 text-sm text-stone-500">
          Published {formatDate(article.published_at)}
        </p>
      )}

      <p className="mt-6 rounded-lg border border-stone-200 bg-white p-4 text-xs leading-relaxed text-stone-500">
        Affiliate disclosure: Some links in this guide may be affiliate links.
        If you buy through them, we may earn a commission at no additional cost
        to you.
      </p>

      <div className="mt-8">
        <ArticleContent key={article.id} content={article.content} />
      </div>
    </article>
  );
}
