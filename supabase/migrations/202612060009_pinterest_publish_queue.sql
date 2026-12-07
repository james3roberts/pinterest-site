-- Approval-controlled Pinterest publishing.
-- This migration is intentionally one-time and transactional at the database level.

ALTER TABLE public.pinterest_pins
  ADD COLUMN IF NOT EXISTS pinterest_board_id TEXT,
  ADD COLUMN IF NOT EXISTS pinterest_pin_id TEXT,
  ADD COLUMN IF NOT EXISTS publish_attempted_at TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS publish_error TEXT,
  ADD COLUMN IF NOT EXISTS publish_environment TEXT,
  ADD COLUMN IF NOT EXISTS publish_access_tier TEXT NOT NULL DEFAULT 'trial',
  ADD COLUMN IF NOT EXISTS pinterest_url TEXT,
  ADD COLUMN IF NOT EXISTS published_at TIMESTAMPTZ;

ALTER TABLE public.pinterest_pins
  DROP CONSTRAINT IF EXISTS pinterest_pins_status_check;

ALTER TABLE public.pinterest_pins
  ADD CONSTRAINT pinterest_pins_status_check
  CHECK (status IN (
    'draft', 'ready', 'queued', 'publishing', 'publish_failed',
    'publish_unknown', 'scheduled', 'published', 'archived', 'rejected'
  ));

CREATE INDEX IF NOT EXISTS idx_agent_tasks_pin_publish_queue
  ON public.agent_tasks(status, created_at)
  WHERE task_type = 'pin_publish';

CREATE INDEX IF NOT EXISTS idx_pinterest_pins_publish_status
  ON public.pinterest_pins(status, created_at DESC)
  WHERE status IN ('queued', 'publishing', 'publish_failed', 'publish_unknown');

CREATE OR REPLACE FUNCTION public.admin_queue_pin_publish(
  p_pin_id UUID,
  p_title TEXT,
  p_description TEXT,
  p_image_url TEXT,
  p_destination_url TEXT,
  p_board_name TEXT,
  p_public_base TEXT DEFAULT NULL
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
  v_pin public.pinterest_pins%ROWTYPE;
  v_article RECORD;
  v_task_id UUID;
  v_expected_destination TEXT;
  v_board_name TEXT;
BEGIN
  IF auth.uid() IS NULL OR NOT public.is_admin() THEN
    RAISE EXCEPTION 'Admin access is required to approve and publish Pins';
  END IF;

  v_board_name := btrim(regexp_replace(coalesce(p_board_name, ''), '[[:space:]]+', ' ', 'g'));
  IF v_board_name = '' OR length(v_board_name) > 50 THEN
    RAISE EXCEPTION 'A topic-matched Pinterest board name of 1–50 characters is required';
  END IF;
  IF p_title IS NULL OR btrim(p_title) = '' OR length(btrim(p_title)) > 100 THEN
    RAISE EXCEPTION 'Pin title must contain 1–100 characters';
  END IF;
  IF p_description IS NULL OR length(p_description) > 800 THEN
    RAISE EXCEPTION 'Pin description must be 800 characters or fewer';
  END IF;
  IF p_image_url IS NULL OR p_image_url !~* '^https://[^[:space:]]+$' THEN
    RAISE EXCEPTION 'Pin image must be an absolute HTTPS URL';
  END IF;
  SELECT * INTO v_pin
  FROM public.pinterest_pins
  WHERE id = p_pin_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Pin not found';
  END IF;

  IF v_pin.pin_type = 'informational' THEN
    IF NULLIF(btrim(p_destination_url), '') IS NOT NULL
       AND p_destination_url !~* '^https://[^[:space:]]+

  IF v_pin.status = 'queued' THEN
    SELECT id INTO v_task_id
    FROM public.agent_tasks
    WHERE task_type = 'pin_publish'
      AND input->>'pin_id' = p_pin_id::TEXT
      AND status IN ('pending', 'in_progress')
    ORDER BY created_at DESC
    LIMIT 1;
    IF v_task_id IS NOT NULL THEN
      RETURN jsonb_build_object(
        'status', 'queued',
        'task_id', v_task_id,
        'board_name', v_pin.board_name,
        'already_queued', TRUE
      );
    END IF;
    RAISE EXCEPTION 'Pin is queued but has no active publishing task; inspect the worker queue before retrying';
  END IF;

  IF v_pin.status NOT IN ('draft', 'ready', 'publish_failed') THEN
    RAISE EXCEPTION 'Pin cannot be queued from status %', v_pin.status;
  END IF;

  IF v_pin.article_id IS NOT NULL THEN
    SELECT status, slug INTO v_article
    FROM public.articles
    WHERE id = v_pin.article_id;
    IF NOT FOUND OR v_article.status <> 'published' THEN
      RAISE EXCEPTION 'The linked JRC guide must be published before its Pin can be queued';
    END IF;
    IF p_public_base IS NULL OR btrim(p_public_base) = '' THEN
      RAISE EXCEPTION 'The public JRC site URL is required for guide-linked Pins';
    END IF;
    v_expected_destination := rtrim(btrim(p_public_base), '/') || '/guides/' || v_article.slug;
    IF p_destination_url <> v_expected_destination THEN
      RAISE EXCEPTION 'Pin destination must exactly match the published JRC guide URL';
    END IF;
  END IF;

  UPDATE public.pinterest_pins
  SET title = btrim(p_title),
      description = btrim(p_description),
      image_url = btrim(p_image_url),
      destination_url = NULLIF(btrim(p_destination_url), ''),
      board_name = v_board_name,
      status = 'queued',
      publish_error = NULL,
      publish_attempted_at = NULL
  WHERE id = p_pin_id;

  INSERT INTO public.agent_tasks (
    task_type, status, input, requested_by, approved_by, approved_at
  ) VALUES (
    'pin_publish', 'pending',
    jsonb_build_object('pin_id', p_pin_id, 'requested_from', 'admin_pin_approval'),
    auth.uid(), auth.uid(), NOW()
  )
  RETURNING id INTO v_task_id;

  RETURN jsonb_build_object(
    'status', 'queued',
    'task_id', v_task_id,
    'board_name', v_board_name,
    'already_queued', FALSE
  );
END;
$$;

REVOKE ALL ON FUNCTION public.admin_queue_pin_publish(UUID, TEXT, TEXT, TEXT, TEXT, TEXT, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.admin_queue_pin_publish(UUID, TEXT, TEXT, TEXT, TEXT, TEXT, TEXT) TO authenticated;

CREATE OR REPLACE FUNCTION public.admin_resolve_pin_publish_unknown(
  p_pin_id UUID,
  p_pin_exists BOOLEAN,
  p_pinterest_pin_id TEXT DEFAULT NULL
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
  v_pin public.pinterest_pins%ROWTYPE;
BEGIN
  IF auth.uid() IS NULL OR NOT public.is_admin() THEN
    RAISE EXCEPTION 'Admin access is required to reconcile a Pinterest publishing result';
  END IF;

  SELECT * INTO v_pin
  FROM public.pinterest_pins
  WHERE id = p_pin_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Pin not found';
  END IF;
  IF v_pin.status <> 'publish_unknown' THEN
    RAISE EXCEPTION 'Only Pins with an unknown publishing result can be reconciled';
  END IF;
  IF p_pin_exists IS NULL THEN
    RAISE EXCEPTION 'Confirm whether the Pin exists in Pinterest before reconciling';
  END IF;

  IF p_pin_exists THEN
    IF p_pinterest_pin_id IS NULL OR p_pinterest_pin_id !~ '^[0-9]+$' THEN
      RAISE EXCEPTION 'Enter the numeric Pinterest Pin ID that you verified in your account';
    END IF;
    UPDATE public.pinterest_pins
    SET status = 'published',
        pinterest_pin_id = p_pinterest_pin_id,
        pinterest_url = 'https://www.pinterest.com/pin/' || p_pinterest_pin_id || '/',
        published_at = COALESCE(published_at, NOW()),
        publish_error = NULL
    WHERE id = p_pin_id;
    RETURN jsonb_build_object('status', 'published', 'pinterest_pin_id', p_pinterest_pin_id);
  END IF;

  UPDATE public.pinterest_pins
  SET status = 'publish_failed',
      publish_error = 'Admin checked Pinterest and confirmed no Pin exists. Manual retry is permitted.'
  WHERE id = p_pin_id;
  RETURN jsonb_build_object('status', 'publish_failed', 'retry_allowed', TRUE);
END;
$$;

REVOKE ALL ON FUNCTION public.admin_resolve_pin_publish_unknown(UUID, BOOLEAN, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.admin_resolve_pin_publish_unknown(UUID, BOOLEAN, TEXT) TO authenticated;
 THEN
      RAISE EXCEPTION 'Optional Pin destination must be an absolute HTTPS URL when supplied';
    END IF;
  ELSE
    IF p_destination_url IS NULL OR p_destination_url !~* '^https://[^[:space:]]+

  IF v_pin.status = 'queued' THEN
    SELECT id INTO v_task_id
    FROM public.agent_tasks
    WHERE task_type = 'pin_publish'
      AND input->>'pin_id' = p_pin_id::TEXT
      AND status IN ('pending', 'in_progress')
    ORDER BY created_at DESC
    LIMIT 1;
    IF v_task_id IS NOT NULL THEN
      RETURN jsonb_build_object(
        'status', 'queued',
        'task_id', v_task_id,
        'board_name', v_pin.board_name,
        'already_queued', TRUE
      );
    END IF;
    RAISE EXCEPTION 'Pin is queued but has no active publishing task; inspect the worker queue before retrying';
  END IF;

  IF v_pin.status NOT IN ('draft', 'ready', 'publish_failed') THEN
    RAISE EXCEPTION 'Pin cannot be queued from status %', v_pin.status;
  END IF;

  IF v_pin.article_id IS NOT NULL THEN
    SELECT status, slug INTO v_article
    FROM public.articles
    WHERE id = v_pin.article_id;
    IF NOT FOUND OR v_article.status <> 'published' THEN
      RAISE EXCEPTION 'The linked JRC guide must be published before its Pin can be queued';
    END IF;
    IF p_public_base IS NULL OR btrim(p_public_base) = '' THEN
      RAISE EXCEPTION 'The public JRC site URL is required for guide-linked Pins';
    END IF;
    v_expected_destination := rtrim(btrim(p_public_base), '/') || '/guides/' || v_article.slug;
    IF p_destination_url <> v_expected_destination THEN
      RAISE EXCEPTION 'Pin destination must exactly match the published JRC guide URL';
    END IF;
  END IF;

  UPDATE public.pinterest_pins
  SET title = btrim(p_title),
      description = btrim(p_description),
      image_url = btrim(p_image_url),
      destination_url = btrim(p_destination_url),
      board_name = v_board_name,
      status = 'queued',
      publish_error = NULL,
      publish_attempted_at = NULL
  WHERE id = p_pin_id;

  INSERT INTO public.agent_tasks (
    task_type, status, input, requested_by, approved_by, approved_at
  ) VALUES (
    'pin_publish', 'pending',
    jsonb_build_object('pin_id', p_pin_id, 'requested_from', 'admin_pin_approval'),
    auth.uid(), auth.uid(), NOW()
  )
  RETURNING id INTO v_task_id;

  RETURN jsonb_build_object(
    'status', 'queued',
    'task_id', v_task_id,
    'board_name', v_board_name,
    'already_queued', FALSE
  );
END;
$$;

REVOKE ALL ON FUNCTION public.admin_queue_pin_publish(UUID, TEXT, TEXT, TEXT, TEXT, TEXT, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.admin_queue_pin_publish(UUID, TEXT, TEXT, TEXT, TEXT, TEXT, TEXT) TO authenticated;

CREATE OR REPLACE FUNCTION public.admin_resolve_pin_publish_unknown(
  p_pin_id UUID,
  p_pin_exists BOOLEAN,
  p_pinterest_pin_id TEXT DEFAULT NULL
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
  v_pin public.pinterest_pins%ROWTYPE;
BEGIN
  IF auth.uid() IS NULL OR NOT public.is_admin() THEN
    RAISE EXCEPTION 'Admin access is required to reconcile a Pinterest publishing result';
  END IF;

  SELECT * INTO v_pin
  FROM public.pinterest_pins
  WHERE id = p_pin_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Pin not found';
  END IF;
  IF v_pin.status <> 'publish_unknown' THEN
    RAISE EXCEPTION 'Only Pins with an unknown publishing result can be reconciled';
  END IF;
  IF p_pin_exists IS NULL THEN
    RAISE EXCEPTION 'Confirm whether the Pin exists in Pinterest before reconciling';
  END IF;

  IF p_pin_exists THEN
    IF p_pinterest_pin_id IS NULL OR p_pinterest_pin_id !~ '^[0-9]+$' THEN
      RAISE EXCEPTION 'Enter the numeric Pinterest Pin ID that you verified in your account';
    END IF;
    UPDATE public.pinterest_pins
    SET status = 'published',
        pinterest_pin_id = p_pinterest_pin_id,
        pinterest_url = 'https://www.pinterest.com/pin/' || p_pinterest_pin_id || '/',
        published_at = COALESCE(published_at, NOW()),
        publish_error = NULL
    WHERE id = p_pin_id;
    RETURN jsonb_build_object('status', 'published', 'pinterest_pin_id', p_pinterest_pin_id);
  END IF;

  UPDATE public.pinterest_pins
  SET status = 'publish_failed',
      publish_error = 'Admin checked Pinterest and confirmed no Pin exists. Manual retry is permitted.'
  WHERE id = p_pin_id;
  RETURN jsonb_build_object('status', 'publish_failed', 'retry_allowed', TRUE);
END;
$$;

REVOKE ALL ON FUNCTION public.admin_resolve_pin_publish_unknown(UUID, BOOLEAN, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.admin_resolve_pin_publish_unknown(UUID, BOOLEAN, TEXT) TO authenticated;
 THEN
      RAISE EXCEPTION 'Commercial Pin destination must be an absolute HTTPS URL';
    END IF;
  END IF;

  IF v_pin.status = 'queued' THEN
    SELECT id INTO v_task_id
    FROM public.agent_tasks
    WHERE task_type = 'pin_publish'
      AND input->>'pin_id' = p_pin_id::TEXT
      AND status IN ('pending', 'in_progress')
    ORDER BY created_at DESC
    LIMIT 1;
    IF v_task_id IS NOT NULL THEN
      RETURN jsonb_build_object(
        'status', 'queued',
        'task_id', v_task_id,
        'board_name', v_pin.board_name,
        'already_queued', TRUE
      );
    END IF;
    RAISE EXCEPTION 'Pin is queued but has no active publishing task; inspect the worker queue before retrying';
  END IF;

  IF v_pin.status NOT IN ('draft', 'ready', 'publish_failed') THEN
    RAISE EXCEPTION 'Pin cannot be queued from status %', v_pin.status;
  END IF;

  IF v_pin.article_id IS NOT NULL THEN
    SELECT status, slug INTO v_article
    FROM public.articles
    WHERE id = v_pin.article_id;
    IF NOT FOUND OR v_article.status <> 'published' THEN
      RAISE EXCEPTION 'The linked JRC guide must be published before its Pin can be queued';
    END IF;
    IF p_public_base IS NULL OR btrim(p_public_base) = '' THEN
      RAISE EXCEPTION 'The public JRC site URL is required for guide-linked Pins';
    END IF;
    v_expected_destination := rtrim(btrim(p_public_base), '/') || '/guides/' || v_article.slug;
    IF p_destination_url <> v_expected_destination THEN
      RAISE EXCEPTION 'Pin destination must exactly match the published JRC guide URL';
    END IF;
  END IF;

  UPDATE public.pinterest_pins
  SET title = btrim(p_title),
      description = btrim(p_description),
      image_url = btrim(p_image_url),
      destination_url = btrim(p_destination_url),
      board_name = v_board_name,
      status = 'queued',
      publish_error = NULL,
      publish_attempted_at = NULL
  WHERE id = p_pin_id;

  INSERT INTO public.agent_tasks (
    task_type, status, input, requested_by, approved_by, approved_at
  ) VALUES (
    'pin_publish', 'pending',
    jsonb_build_object('pin_id', p_pin_id, 'requested_from', 'admin_pin_approval'),
    auth.uid(), auth.uid(), NOW()
  )
  RETURNING id INTO v_task_id;

  RETURN jsonb_build_object(
    'status', 'queued',
    'task_id', v_task_id,
    'board_name', v_board_name,
    'already_queued', FALSE
  );
END;
$$;

REVOKE ALL ON FUNCTION public.admin_queue_pin_publish(UUID, TEXT, TEXT, TEXT, TEXT, TEXT, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.admin_queue_pin_publish(UUID, TEXT, TEXT, TEXT, TEXT, TEXT, TEXT) TO authenticated;

CREATE OR REPLACE FUNCTION public.admin_resolve_pin_publish_unknown(
  p_pin_id UUID,
  p_pin_exists BOOLEAN,
  p_pinterest_pin_id TEXT DEFAULT NULL
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
  v_pin public.pinterest_pins%ROWTYPE;
BEGIN
  IF auth.uid() IS NULL OR NOT public.is_admin() THEN
    RAISE EXCEPTION 'Admin access is required to reconcile a Pinterest publishing result';
  END IF;

  SELECT * INTO v_pin
  FROM public.pinterest_pins
  WHERE id = p_pin_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Pin not found';
  END IF;
  IF v_pin.status <> 'publish_unknown' THEN
    RAISE EXCEPTION 'Only Pins with an unknown publishing result can be reconciled';
  END IF;
  IF p_pin_exists IS NULL THEN
    RAISE EXCEPTION 'Confirm whether the Pin exists in Pinterest before reconciling';
  END IF;

  IF p_pin_exists THEN
    IF p_pinterest_pin_id IS NULL OR p_pinterest_pin_id !~ '^[0-9]+$' THEN
      RAISE EXCEPTION 'Enter the numeric Pinterest Pin ID that you verified in your account';
    END IF;
    UPDATE public.pinterest_pins
    SET status = 'published',
        pinterest_pin_id = p_pinterest_pin_id,
        pinterest_url = 'https://www.pinterest.com/pin/' || p_pinterest_pin_id || '/',
        published_at = COALESCE(published_at, NOW()),
        publish_error = NULL
    WHERE id = p_pin_id;
    RETURN jsonb_build_object('status', 'published', 'pinterest_pin_id', p_pinterest_pin_id);
  END IF;

  UPDATE public.pinterest_pins
  SET status = 'publish_failed',
      publish_error = 'Admin checked Pinterest and confirmed no Pin exists. Manual retry is permitted.'
  WHERE id = p_pin_id;
  RETURN jsonb_build_object('status', 'publish_failed', 'retry_allowed', TRUE);
END;
$$;

REVOKE ALL ON FUNCTION public.admin_resolve_pin_publish_unknown(UUID, BOOLEAN, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.admin_resolve_pin_publish_unknown(UUID, BOOLEAN, TEXT) TO authenticated;
