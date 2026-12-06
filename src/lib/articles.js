import { supabase } from "./supabaseClient";

// Published articles for the public pages (newest first).
// The database only returns published rows to visitors anyway;
// the status filter keeps admins from seeing drafts here too.
export function fetchPublishedArticles({ limit } = {}) {
  let query = supabase
    .from("articles")
    .select("id, title, slug, excerpt, published_at, category_id")
    .eq("status", "published")
    .order("published_at", { ascending: false, nullsFirst: false });

  if (limit) query = query.limit(limit);

  return query;
}

export function fetchActiveCategories() {
  return supabase
    .from("categories")
    .select("id, name, slug")
    .eq("is_active", true)
    .order("name");
}
