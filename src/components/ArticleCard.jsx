import { Link } from "react-router-dom";
import { formatDate } from "../lib/format";

export default function ArticleCard({ article, categoryName }) {
  return (
    <article className="overflow-hidden rounded-xl border border-stone-200 bg-white transition hover:-translate-y-1 hover:shadow-lg">
      <Link to={`/guides/${article.slug}`} className="block p-6">
        {categoryName && (
          <p className="text-xs font-bold uppercase tracking-wider text-orange-600">
            {categoryName}
          </p>
        )}

        <h3 className="mt-3 text-xl font-bold text-stone-900">
          {article.title}
        </h3>

        {article.excerpt && (
          <p className="mt-3 text-sm leading-relaxed text-stone-600">
            {article.excerpt}
          </p>
        )}

        <p className="mt-5 text-xs font-semibold text-stone-400">
          {formatDate(article.published_at)}
        </p>
      </Link>
    </article>
  );
}
