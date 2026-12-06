-- Allow the automated content pipeline to mark candidates after draft creation.
-- This is a workflow state only; it does not mean the product listing or affiliate route is verified.
ALTER TABLE public.agent_product_candidates
  DROP CONSTRAINT IF EXISTS agent_product_candidates_status_check;

ALTER TABLE public.agent_product_candidates
  ADD CONSTRAINT agent_product_candidates_status_check
  CHECK (status IN (
    'needs_listing_review',
    'researching',
    'verified',
    'rejected',
    'pin_drafts_created'
  ));
