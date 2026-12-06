import { useEffect, useState } from "react";
import {
  Link,
  useNavigate,
  useParams,
} from "react-router-dom";
import { supabase } from "../../lib/supabaseClient";
import RichTextEditor from "../../components/Admin/RichTextEditor";
import { useAuth } from "../../context/AuthContext";

const STATUSES = ["draft", "review", "published", "archived"];

function makeSlug(value) {
  return value
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}

function formatDate(value) {
  if (!value) return "Not available";

  return new Date(value).toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

const inputClass =
  "w-full rounded-lg border border-stone-300 bg-white px-4 py-3 text-stone-900 outline-none focus:border-orange-500 focus:ring-2 focus:ring-orange-100";

const labelClass =
  "mb-2 block text-sm font-semibold text-stone-700";

export default function Articles() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();

  const isNew = id === "new";
  const isEditor = Boolean(id);

  const [articles, setArticles] = useState([]);
  const [categories, setCategories] = useState([]);
  const [article, setArticle] = useState({
    title: "",
    slug: "",
    excerpt: "",
    content: { type: "doc", content: [{ type: "paragraph" }] },
    category_id: "",
    status: "draft",
    seo_title: "",
    seo_description: "",
    published_at: null,
    agent_generated: false,
  });

  const [slugEdited, setSlugEdited] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    async function loadData() {
      setLoading(true);
      setError("");

      const categoryRequest = supabase
        .from("categories")
        .select("id, name")
        .eq("is_active", true)
        .order("name");

      if (!isEditor) {
        const [categoryResult, articleResult] = await Promise.all([
          categoryRequest,
          supabase
            .from("articles")
            .select("id, title, slug, status, updated_at, category_id, agent_generated")
            .order("updated_at", { ascending: false }),
        ]);

        if (categoryResult.error || articleResult.error) {
          setError(
            categoryResult.error?.message ||
              articleResult.error?.message
          );
        } else {
          setCategories(categoryResult.data || []);
          setArticles(articleResult.data || []);
        }

        setLoading(false);
        return;
      }

      const categoryResult = await categoryRequest;

      if (categoryResult.error) {
        setError(categoryResult.error.message);
        setLoading(false);
        return;
      }

      setCategories(categoryResult.data || []);

      if (isNew) {
        setLoading(false);
        return;
      }

      const { data, error: articleError } = await supabase
        .from("articles")
        .select("*")
        .eq("id", id)
        .maybeSingle();

      if (articleError) {
        setError(articleError.message);
      } else if (!data) {
        setError("Article not found.");
      } else {
        setArticle({
          title: data.title || "",
          slug: data.slug || "",
          excerpt: data.excerpt || "",
          content: data.content || { type: "doc", content: [{ type: "paragraph" }] },
          category_id: data.category_id || "",
          status: data.status || "draft",
          seo_title: data.seo_title || "",
          seo_description: data.seo_description || "",
          published_at: data.published_at || null,
          agent_generated: data.agent_generated || false,
        });
        setSlugEdited(true);
      }

      setLoading(false);
    }

    loadData();
  }, [id, isEditor, isNew]);

  function updateField(field, value) {
    setArticle((current) => ({
      ...current,
      [field]: value,
    }));
  }

  function handleTitleChange(value) {
    setArticle((current) => ({
      ...current,
      title: value,
      slug: slugEdited ? current.slug : makeSlug(value),
    }));
  }

  async function handleSave(event) {
    event.preventDefault();
    setError("");
    setNotice("");

    const title = article.title.trim();
    const slug = makeSlug(article.slug);

    if (!title || !slug) {
      setError("An article title and URL slug are required.");
      return;
    }

    setSaving(true);

    const payload = {
      title,
      slug,
      excerpt: article.excerpt.trim() || null,
      content: article.content,
      category_id: article.category_id || null,
      status: article.status,
      // Stamp the first publish date and keep it on later saves.
      published_at:
        article.status === "published"
          ? article.published_at || new Date().toISOString()
          : article.published_at,
      seo_title: article.seo_title.trim() || null,
      seo_description: article.seo_description.trim() || null,
      updated_by: user.id,
    };

    let result;

    if (isNew) {
      result = await supabase
        .from("articles")
        .insert({
          ...payload,
          created_by: user.id,
        })
        .select("id")
        .single();
    } else {
      result = await supabase
        .from("articles")
        .update(payload)
        .eq("id", id)
        .select("id")
        .single();
    }

    if (result.error) {
      setError(
        result.error.code === "23505"
          ? "That URL slug is already being used by another article."
          : result.error.message
      );
      setSaving(false);
      return;
    }

    let saveNotice = isNew ? "Draft created." : "Article saved.";
    if (article.status === "published") {
      const publicBase = import.meta.env.VITE_PUBLIC_SITE_URL?.trim().replace(/\/+$/, "");
      if (!publicBase) {
        saveNotice = "Article published. Set VITE_PUBLIC_SITE_URL to the final public site address before linking Pins to this guide.";
      } else {
        const savedArticleId = result.data?.id || id;
        const guideUrl = `${publicBase}/guides/${slug}`;
        const { error: pinSyncError } = await supabase
          .from("pinterest_pins")
          .update({ destination_url: guideUrl })
          .eq("article_id", savedArticleId)
          .is("destination_url", null);
        if (pinSyncError) {
          console.error("Guide published but linked Pin destination sync failed:", pinSyncError.message);
          saveNotice = "Article published. Some linked Pin destinations still need attention in Pin Review.";
        } else {
          saveNotice = "Article published. Linked Pins with no destination now point to this JRC guide; review each Pin before approval.";
        }
      }
    }

    setSaving(false);
    navigate("/admin/articles", {
      replace: true,
      state: { notice: saveNotice },
    });
  }

  async function handleDelete() {
    if (isNew || !id) return;

    const confirmed = window.confirm(
      "Delete this article permanently? This cannot be undone."
    );

    if (!confirmed) return;

    setDeleting(true);
    setError("");

    const { error: deleteError } = await supabase
      .from("articles")
      .delete()
      .eq("id", id);

    if (deleteError) {
      setError(deleteError.message);
      setDeleting(false);
      return;
    }

    navigate("/admin/articles", {
      replace: true,
      state: { notice: "Article deleted." },
    });
  }

  const categoryName = (categoryId) =>
    categories.find((category) => category.id === categoryId)?.name ||
    "Uncategorized";

  if (loading) {
    return (
      <div className="p-8 text-stone-600">Loading articles...</div>
    );
  }

  if (isEditor) {
    return (
      <main className="min-h-screen bg-stone-100 px-4 py-6 sm:px-6 sm:py-10">
        <div className="mx-auto max-w-4xl">
          <Link
            to="/admin/articles"
            className="text-sm font-semibold text-orange-600 hover:text-orange-700"
          >
            ← Back to articles
          </Link>

          <div className="mb-7 mt-5">
            <h1 className="text-3xl font-bold text-stone-900">
              {isNew ? "Create article" : "Edit article"}
            </h1>
            <p className="mt-2 text-stone-600">
              Write and save your gear guide. Drafts remain private until you deliberately publish them.
            </p>
            {article.agent_generated && (
              <p className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
                Market Hunter generated this starting draft. Verify every claim, add reliable sources and any approved product links, then publish only when the guide is genuinely useful to readers.
              </p>
            )}
          </div>

          {error && (
            <div
              role="alert"
              className="mb-5 rounded-lg bg-red-50 p-4 text-sm text-red-700"
            >
              {error}
            </div>
          )}

          <form
            onSubmit={handleSave}
            className="space-y-6 rounded-xl border border-stone-200 bg-white p-5 shadow-sm sm:p-8"
          >
            <div>
              <label htmlFor="title" className={labelClass}>
                Article title *
              </label>
              <input
                id="title"
                className={inputClass}
                value={article.title}
                onChange={(event) => handleTitleChange(event.target.value)}
                placeholder="Example: Surveyor Vest vs. Standard Safety Vest"
                required
              />
            </div>

            <div>
              <label htmlFor="slug" className={labelClass}>
                URL slug *
              </label>
              <input
                id="slug"
                className={inputClass}
                value={article.slug}
                onChange={(event) => {
                  setSlugEdited(true);
                  updateField("slug", makeSlug(event.target.value));
                }}
                placeholder="surveyor-vest-vs-standard-safety-vest"
                required
              />
              <p className="mt-2 break-all text-xs text-stone-500">
                Your article URL will use: /articles/{makeSlug(article.slug)}
              </p>
            </div>

            <div>
              <label htmlFor="excerpt" className={labelClass}>
                Short description
              </label>
              <textarea
                id="excerpt"
                className={inputClass}
                rows={3}
                value={article.excerpt}
                onChange={(event) =>
                  updateField("excerpt", event.target.value)
                }
                placeholder="A short introduction that helps readers understand what this guide covers."
              />
            </div>

            <div className="grid gap-5 sm:grid-cols-2">
              <div>
                <label htmlFor="category" className={labelClass}>
                  Category
                </label>
                <select
                  id="category"
                  className={inputClass}
                  value={article.category_id}
                  onChange={(event) =>
                    updateField("category_id", event.target.value)
                  }
                >
                  <option value="">Uncategorized</option>
                  {categories.map((category) => (
                    <option key={category.id} value={category.id}>
                      {category.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="status" className={labelClass}>
                  Status
                </label>
                <select
                  id="status"
                  className={inputClass}
                  value={article.status}
                  onChange={(event) =>
                    updateField("status", event.target.value)
                  }
                >
                  {STATUSES.map((status) => (
                    <option key={status} value={status}>
                      {status.charAt(0).toUpperCase() + status.slice(1)}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label className={labelClass}>
                Article content
              </label>

              <RichTextEditor
                content={article.content}
                onChange={(value) => updateField("content", value)}
              />

              <p className="mt-2 text-xs text-stone-500">
                Formatting is saved with your article. You can edit it again
                whenever you return.
              </p>
            </div>

            <div className="border-t border-stone-200 pt-6">
              <h2 className="mb-4 text-lg font-bold text-stone-900">
                Search engine information
              </h2>

              <div className="space-y-5">
                <div>
                  <label htmlFor="seo-title" className={labelClass}>
                    SEO title
                  </label>
                  <input
                    id="seo-title"
                    className={inputClass}
                    value={article.seo_title}
                    onChange={(event) =>
                      updateField("seo_title", event.target.value)
                    }
                    placeholder="Optional search result title"
                  />
                </div>

                <div>
                  <label htmlFor="seo-description" className={labelClass}>
                    SEO description
                  </label>
                  <textarea
                    id="seo-description"
                    className={inputClass}
                    rows={3}
                    value={article.seo_description}
                    onChange={(event) =>
                      updateField("seo_description", event.target.value)
                    }
                    placeholder="Optional description for search engines"
                  />
                </div>
              </div>
            </div>

            <div className="flex flex-col-reverse gap-3 border-t border-stone-200 pt-6 sm:flex-row sm:items-center sm:justify-between">
              {!isNew ? (
                <button
                  type="button"
                  onClick={handleDelete}
                  disabled={deleting || saving}
                  className="rounded-lg px-4 py-3 text-sm font-semibold text-red-600 hover:bg-red-50 disabled:opacity-50"
                >
                  {deleting ? "Deleting..." : "Delete article"}
                </button>
              ) : (
                <span />
              )}

              <div className="flex flex-col-reverse gap-3 sm:flex-row">
                <Link
                  to="/admin/articles"
                  className="rounded-lg border border-stone-300 px-5 py-3 text-center text-sm font-semibold text-stone-700 hover:bg-stone-50"
                >
                  Cancel
                </Link>

                <button
                  type="submit"
                  disabled={saving || deleting}
                  className="rounded-lg bg-orange-600 px-6 py-3 text-sm font-semibold text-white hover:bg-orange-700 disabled:opacity-50"
                >
                  {saving ? "Saving..." : "Save draft"}
                </button>
              </div>
            </div>
          </form>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-stone-100 px-4 py-6 sm:px-6 sm:py-10">
      <div className="mx-auto max-w-6xl">
        <Link
          to="/admin"
          className="text-sm font-semibold text-orange-600 hover:text-orange-700"
        >
          ← Admin dashboard
        </Link>

        <div className="mt-5 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-3xl font-bold text-stone-900">
              Articles
            </h1>
            <p className="mt-2 text-stone-600">
              Manage your gear guides and buying articles, including Market Hunter drafts.
            </p>
          </div>

          <Link
            to="/admin/articles/new"
            className="rounded-lg bg-orange-600 px-5 py-3 text-center text-sm font-semibold text-white hover:bg-orange-700"
          >
            + New article
          </Link>
        </div>

        {error && (
          <div role="alert" className="mt-6 rounded-lg bg-red-50 p-4 text-sm text-red-700">
            {error}
          </div>
        )}

        {notice && (
          <div className="mt-6 rounded-lg bg-green-50 p-4 text-sm text-green-800">
            {notice}
          </div>
        )}

        <section className="mt-8 overflow-hidden rounded-xl border border-stone-200 bg-white shadow-sm">
          {articles.length === 0 ? (
            <div className="px-6 py-16 text-center">
              <h2 className="text-xl font-bold text-stone-900">
                No articles yet
              </h2>
              <p className="mt-2 text-stone-600">
                Your first gear guide can start here.
              </p>
              <Link
                to="/admin/articles/new"
                className="mt-6 inline-block rounded-lg bg-orange-600 px-5 py-3 text-sm font-semibold text-white hover:bg-orange-700"
              >
                Create your first article
              </Link>
            </div>
          ) : (
            <div className="divide-y divide-stone-200">
              {articles.map((item) => (
                <Link
                  key={item.id}
                  to={`/admin/articles/${item.id}`}
                  className="flex flex-col gap-3 p-5 transition hover:bg-stone-50 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0">
                    <h2 className="break-words font-bold text-stone-900">
                      {item.title}
                    </h2>
                    <p className="mt-1 break-all text-sm text-stone-500">
                      /articles/{item.slug}
                    </p>
                    <p className="mt-2 text-xs text-stone-500">
                      {categoryName(item.category_id)} · Updated{" "}
                      {formatDate(item.updated_at)}
                    </p>
                  </div>

                  <span className="w-fit shrink-0 rounded-full bg-stone-100 px-3 py-1 text-xs font-semibold text-stone-700">
                    {item.agent_generated ? "Market Hunter draft · " : ""}{item.status}
                  </span>
                </Link>
              ))}
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
