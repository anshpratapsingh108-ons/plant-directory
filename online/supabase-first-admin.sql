-- Run this ONCE, after supabase-setup.sql, to create the first admin.
-- Change the three values inside the quotes, then press Run.
--   1st: the admin's User ID  (small letters and numbers, 3 to 30 characters, no spaces)
--   2nd: the admin's full name
--   3rd: a strong password (at least 8 characters, with letters and numbers)
-- After running it, change the password to a new one from inside the directory
-- (your name at the top right -> Change my password), so it is not left in this editor's history.
select public.bootstrap_admin('ons', 'Your Name', 'ChangeThisPassword123');
