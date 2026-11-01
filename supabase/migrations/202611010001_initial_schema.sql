
-- ============================================================
-- JRC PINTEREST PLATFORM
-- Initial database schema
-- ============================================================

-- 1. Admin access
-- Users must be explicitly added to this table by the owner.
CREATE TABLE public.admin_users (
    user_id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    role TEXT NOT NULL DEFAULT 'owner'
        CHECK (role IN ('owner', 'editor')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Security helper: checks whether the current user is an admin.
CREATE OR REPLACE FUNCTION public.is_admin()
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.admin_users
        WHERE user_id = (SELECT auth.uid())
    );
$$;

REVOKE ALL ON FUNCTION public.is_admin() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.is_admin() TO authenticated;


-- 2. Categories
CREATE TABLE public.categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    description TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- 3. Articles
CREATE TABLE public.articles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    category_id UUID REFERENCES public.categories(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    excerpt TEXT,
    content JSONB NOT NULL DEFAULT '{"type":"doc","content":[]}'::JSONB,
    status TEXT NOT NULL DEFAULT 'draft'
        CHECK (status IN (
            'draft', 'review', 'scheduled', 'published', 'archived'
        )),
    featured_image_url TEXT,
    seo_title TEXT,
    seo_description TEXT,
    canonical_url TEXT,
    scheduled_at TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    created_by UUID REFERENCES auth.users(id) ON DELETE SET NULL,
    updated_by UUID REFERENCES auth.users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- 4. Products
CREATE TABLE public.products (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    category_id UUID REFERENCES public.categories(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    brand TEXT,
    description TEXT,
    image_url TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- 5. Retailers
CREATE TABLE public.retailers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    website_url TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- 6. Affiliate links
CREATE TABLE public.affiliate_links (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id UUID NOT NULL REFERENCES public.products(id) ON DELETE CASCADE,
    retailer_id UUID NOT NULL REFERENCES public.retailers(id),
    label TEXT,
    destination_url TEXT NOT NULL,
    tracking_code TEXT,
    disclosure_text TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- 7. Products associated with articles
CREATE TABLE public.article_products (
    article_id UUID NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
    product_id UUID NOT NULL REFERENCES public.products(id) ON DELETE CASCADE,
    sort_order INTEGER NOT NULL DEFAULT 0,
    notes TEXT,
    PRIMARY KEY (article_id, product_id)
);


-- 8. Pinterest pins
CREATE TABLE public.pinterest_pins (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    article_id UUID REFERENCES public.articles(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    description TEXT,
    image_url TEXT,
    pinterest_url TEXT,
    status TEXT NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'ready', 'scheduled', 'published', 'archived')),
    scheduled_at TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    utm_campaign TEXT,
    utm_content TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- 9. Media assets
CREATE TABLE public.media_assets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    bucket TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    public_url TEXT,
    alt_text TEXT,
    mime_type TEXT,
    file_size BIGINT,
    created_by UUID REFERENCES auth.users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (bucket, storage_path)
);


-- 10. Affiliate click events
-- No IP addresses or personally identifying information stored.
CREATE TABLE public.click_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    affiliate_link_id UUID NOT NULL REFERENCES public.affiliate_links(id),
    article_id UUID REFERENCES public.articles(id) ON DELETE SET NULL,
    product_id UUID REFERENCES public.products(id) ON DELETE SET NULL,
    pin_id UUID REFERENCES public.pinterest_pins(id) ON DELETE SET NULL,
    anonymous_id UUID,
    source TEXT,
    utm_source TEXT,
    utm_medium TEXT,
    utm_campaign TEXT,
    utm_content TEXT,
    clicked_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- 11. AI assistant task queue
CREATE TABLE public.agent_tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN (
            'pending', 'in_progress', 'awaiting_approval',
            'completed', 'failed', 'cancelled'
        )),
    input JSONB NOT NULL DEFAULT '{}'::JSONB,
    result JSONB,
    error_message TEXT,
    requested_by UUID REFERENCES auth.users(id) ON DELETE SET NULL,
    approved_by UUID REFERENCES auth.users(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- 12. AI activity history
CREATE TABLE public.agent_activity_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_id UUID REFERENCES public.agent_tasks(id) ON DELETE SET NULL,
    actor_type TEXT NOT NULL
        CHECK (actor_type IN ('user', 'agent', 'system')),
    actor_user_id UUID REFERENCES auth.users(id) ON DELETE SET NULL,
    action TEXT NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- 13. Approval queue
CREATE TABLE public.approval_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_id UUID REFERENCES public.agent_tasks(id) ON DELETE SET NULL,
    action TEXT NOT NULL,
    description TEXT,
    payload JSONB NOT NULL DEFAULT '{}'::JSONB,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected', 'executed')),
    requested_by UUID REFERENCES auth.users(id) ON DELETE SET NULL,
    reviewed_by UUID REFERENCES auth.users(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- 14. Updated-at timestamp helper
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

CREATE TRIGGER categories_updated_at
    BEFORE UPDATE ON public.categories
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER articles_updated_at
    BEFORE UPDATE ON public.articles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER products_updated_at
    BEFORE UPDATE ON public.products
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER retailers_updated_at
    BEFORE UPDATE ON public.retailers
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER affiliate_links_updated_at
    BEFORE UPDATE ON public.affiliate_links
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER pinterest_pins_updated_at
    BEFORE UPDATE ON public.pinterest_pins
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER agent_tasks_updated_at
    BEFORE UPDATE ON public.agent_tasks
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


-- 15. Indexes
CREATE INDEX idx_articles_status ON public.articles(status);
CREATE INDEX idx_articles_category ON public.articles(category_id);
CREATE INDEX idx_articles_published ON public.articles(published_at);
CREATE INDEX idx_products_category ON public.products(category_id);
CREATE INDEX idx_affiliate_links_product ON public.affiliate_links(product_id);
CREATE INDEX idx_article_products_product ON public.article_products(product_id);
CREATE INDEX idx_pinterest_pins_article ON public.pinterest_pins(article_id);
CREATE INDEX idx_pinterest_pins_status ON public.pinterest_pins(status);
CREATE INDEX idx_click_events_date ON public.click_events(clicked_at);
CREATE INDEX idx_click_events_article ON public.click_events(article_id);
CREATE INDEX idx_click_events_product ON public.click_events(product_id);
CREATE INDEX idx_click_events_affiliate ON public.click_events(affiliate_link_id);
CREATE INDEX idx_agent_tasks_status ON public.agent_tasks(status);
CREATE INDEX idx_agent_activity_task ON public.agent_activity_logs(task_id);


-- 16. Enable Row Level Security on every table
ALTER TABLE public.admin_users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.articles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.retailers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.affiliate_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.article_products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pinterest_pins ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.media_assets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.click_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_activity_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.approval_requests ENABLE ROW LEVEL SECURITY;


-- 17. Admin account policies
CREATE POLICY "Users can view their own admin record"
ON public.admin_users FOR SELECT TO authenticated
USING (user_id = (SELECT auth.uid()));


-- 18. Public read policies
CREATE POLICY "Public can read active categories"
ON public.categories FOR SELECT TO anon, authenticated
USING (is_active = TRUE);

CREATE POLICY "Public can read published articles"
ON public.articles FOR SELECT TO anon, authenticated
USING (status = 'published');

CREATE POLICY "Public can read active products"
ON public.products FOR SELECT TO anon, authenticated
USING (is_active = TRUE);

CREATE POLICY "Public can read active retailers"
ON public.retailers FOR SELECT TO anon, authenticated
USING (is_active = TRUE);

CREATE POLICY "Public can read active affiliate links"
ON public.affiliate_links FOR SELECT TO anon, authenticated
USING (is_active = TRUE);

CREATE POLICY "Public can read products on published articles"
ON public.article_products FOR SELECT TO anon, authenticated
USING (
    EXISTS (
        SELECT 1 FROM public.articles
        WHERE articles.id = article_products.article_id
        AND articles.status = 'published'
    )
);


-- 19. Admin management policies
CREATE POLICY "Admins manage categories"
ON public.categories FOR ALL TO authenticated
USING (public.is_admin())
WITH CHECK (public.is_admin());

CREATE POLICY "Admins manage articles"
ON public.articles FOR ALL TO authenticated
USING (public.is_admin())
WITH CHECK (public.is_admin());

CREATE POLICY "Admins manage products"
ON public.products FOR ALL TO authenticated
USING (public.is_admin())
WITH CHECK (public.is_admin());

CREATE POLICY "Admins manage retailers"
ON public.retailers FOR ALL TO authenticated
USING (public.is_admin())
WITH CHECK (public.is_admin());

CREATE POLICY "Admins manage affiliate links"
ON public.affiliate_links FOR ALL TO authenticated
USING (public.is_admin())
WITH CHECK (public.is_admin());

CREATE POLICY "Admins manage article products"
ON public.article_products FOR ALL TO authenticated
USING (public.is_admin())
WITH CHECK (public.is_admin());

CREATE POLICY "Admins manage Pinterest pins"
ON public.pinterest_pins FOR ALL TO authenticated
USING (public.is_admin())
WITH CHECK (public.is_admin());

CREATE POLICY "Admins manage media assets"
ON public.media_assets FOR ALL TO authenticated
USING (public.is_admin())
WITH CHECK (public.is_admin());

CREATE POLICY "Admins manage agent tasks"
ON public.agent_tasks FOR ALL TO authenticated
USING (public.is_admin())
WITH CHECK (public.is_admin());

CREATE POLICY "Admins manage agent activity"
ON public.agent_activity_logs FOR ALL TO authenticated
USING (public.is_admin())
WITH CHECK (public.is_admin());

CREATE POLICY "Admins manage approval requests"
ON public.approval_requests FOR ALL TO authenticated
USING (public.is_admin())
WITH CHECK (public.is_admin());


-- 20. Click tracking policies
CREATE POLICY "Visitors can record affiliate clicks"
ON public.click_events FOR INSERT TO anon, authenticated
WITH CHECK (
    EXISTS (
        SELECT 1 FROM public.affiliate_links
        WHERE affiliate_links.id = click_events.affiliate_link_id
        AND affiliate_links.is_active = TRUE
    )
);

CREATE POLICY "Admins can view affiliate clicks"
ON public.click_events FOR SELECT TO authenticated
USING (public.is_admin());


-- 21. Explicit API permissions
GRANT USAGE ON SCHEMA public TO anon, authenticated;

GRANT SELECT ON
    public.categories,
    public.articles,
    public.products,
    public.retailers,
    public.affiliate_links,
    public.article_products
TO anon, authenticated;

GRANT INSERT ON public.click_events TO anon, authenticated;
GRANT SELECT ON public.click_events TO authenticated;

GRANT SELECT ON public.admin_users TO authenticated;

GRANT ALL ON
    public.categories,
    public.articles,
    public.products,
    public.retailers,
    public.affiliate_links,
    public.article_products,
    public.pinterest_pins,
    public.media_assets,
    public.agent_tasks,
    public.agent_activity_logs,
    public.approval_requests
TO authenticated;

-- ============================================================
-- END INITIAL SCHEMA
-- ============================================================
