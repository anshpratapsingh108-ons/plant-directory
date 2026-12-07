-- Use this ONLY if an admin has forgotten the password and no other admin can reset it.
-- Run it in the Supabase SQL Editor (nobody can run it from inside the directory).
-- Change the two values inside the quotes: the member's User ID and a new password
-- (at least 8 characters, with letters and numbers). It also enables the member if disabled.
-- Then log in and change the password again from inside the directory.
select public.recover_member('ons', 'NewPassword123');
