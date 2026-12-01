-- Run once in the Supabase SQL editor after reviewing the matched rows.
-- This removes only the six public sample books observed on 2026-12-01.
-- The real MCA book and customer order history are preserved.
BEGIN;

CREATE TEMP TABLE demo_books_to_remove ON COMMIT DROP AS
SELECT id FROM public.books
WHERE (id, title) IN (
    (6, 'Advanced Quantitative Econometrics: Theory and Applications'),
    (7, 'Computational Fluid Dynamics and Aerospace Propulsion'),
    (8, 'Constitutional Law and Comparative Jurisprudence'),
    (9, 'Foundations of Computational Mathematics'),
    (10, 'Principles of Environmental Law & Policy'),
    (11, 'Clinical Psychology: Research & Practice')
)
AND (cover_image LIKE '/covers/%' OR cover_image LIKE 'https://images.unsplash.com/%');

-- Keep historic orders intact even if they refer to a sample title.
UPDATE public.order_items SET book_id = NULL
WHERE book_id IN (SELECT id FROM demo_books_to_remove);
DELETE FROM public.book_authors WHERE book_id IN (SELECT id FROM demo_books_to_remove);
DO $$
BEGIN
    IF to_regclass('public.reader_likes') IS NOT NULL THEN
        DELETE FROM public.reader_likes WHERE book_id IN (SELECT id FROM demo_books_to_remove);
    END IF;
END $$;
DELETE FROM public.books WHERE id IN (SELECT id FROM demo_books_to_remove);

DELETE FROM public.authors a
WHERE (a.id, a.name) IN (
    (8, 'Dr. Sarah Jenkins'), (9, 'Prof. Alok Mukherjee'),
    (10, 'Dr. Meera Nambiar'), (11, 'Dr. R. K. Sharma'),
    (12, 'Prof. Meenakshi Nair'), (13, 'Dr. Anjali Verma')
)
AND NOT EXISTS (SELECT 1 FROM public.book_authors ba WHERE ba.author_id = a.id);

DELETE FROM public.categories c
WHERE (c.id, c.name) IN (
    (3, 'Economics & Finance'), (4, 'Aerospace & Engineering'),
    (5, 'Law & Jurisprudence'), (6, 'Science & Technology'),
    (7, 'Law & Governance'), (8, 'Social Sciences')
)
AND NOT EXISTS (SELECT 1 FROM public.books b WHERE b.category_id = c.id OR b.subcategory_id = c.id)
AND NOT EXISTS (SELECT 1 FROM public.categories child WHERE child.parent_id = c.id);

DELETE FROM public.publishers p WHERE p.id = 4 AND p.name = 'Dotcom Academic Press'
AND NOT EXISTS (SELECT 1 FROM public.books b WHERE b.publisher_id = p.id);

-- Remove references to deleted catalogue records from the homepage CMS.
UPDATE public.landing_pages SET
    featured_book_ids = '[]', latest_publications = '[]', popular_categories = '[]',
    about_stats = '[]',
    hero_description = CASE WHEN hero_description = 'Dotcom Publications brings you peer-reviewed academic textbooks, research monographs, and educational resources trusted by leading institutions and scholars worldwide.' THEN '' ELSE hero_description END,
    about_description = CASE WHEN about_description = 'Established as a premier academic imprint, Dotcom Publications is dedicated to high-calibre pedagogical literature, cutting-edge scholarly research, and empowering students and researchers across disciplines.' THEN '' ELSE about_description END,
    contact_phone = CASE WHEN contact_phone = '+91 11 4567 8900' THEN '' ELSE contact_phone END,
    contact_address = CASE WHEN contact_address = 'Knowledge Park III, Institutional Area, Greater Noida, Delhi NCR, India' THEN '' ELSE contact_address END
WHERE id = 1;

UPDATE public.site_settings SET
    description = CASE WHEN description = 'Educational and Academic Book Publisher — High-calibre pedagogy, research monographs, and global university textbooks.' THEN '' ELSE description END,
    phone = CASE WHEN phone = '+91 11 4567 8900' THEN '' ELSE phone END,
    address = CASE WHEN address = 'Knowledge Park III, Institutional Area, Greater Noida, Delhi NCR, India' THEN '' ELSE address END,
    social_links = CASE WHEN social_links LIKE '%twitter.com/dotcombooks%' THEN '{}' ELSE social_links END
WHERE id = 1;

COMMIT;
