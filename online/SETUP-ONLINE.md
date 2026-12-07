# Contacts Directory – online version (many people, many computers)

This version keeps all data on an online database (Supabase). Every person has their own User ID and
password. When anyone adds or changes something, everyone else sees it on their screen within a second
or two, without refreshing. The admin can always see who changed what, and when.

## What each role can do

| Role   | See & search | Add | Edit | Delete | Members, history, import, export, backup |
|--------|:-:|:-:|:-:|:-:|:-:|
| Admin  | yes | yes | yes | yes | yes |
| Editor | yes | yes | yes | – | – |
| Staff  | yes | yes | – | – | – |
| Viewer | yes | – | – | – | – |

There can be more than one Admin. The admin can add any number of members, reset anyone's password,
disable someone who has left (they are logged out and cannot come back until enabled), change a
member's role, or remove a member.

## One-time setup (about 15 minutes, free plan is enough)

1. **Create the project.** Go to supabase.com, sign up, press *New project*. Name: `ons-directory`.
   Choose a database password (write it somewhere safe; you will not need it again and nobody else
   needs it). Region: *South Asia (Mumbai)* if shown. Plan: Free. Wait until the project is ready.
2. **Create the tables.** Left menu → *SQL Editor* → *New query*. Open `supabase-setup.sql`, copy
   everything, paste, press *Run*. It should say "Success". (It is safe to run again later.)
3. **Create the first admin.** New query. Open `supabase-first-admin.sql`, change the three values
   (User ID, your name, a password), press *Run*.
4. **Stop strangers from signing up.** Left menu → *Authentication* → *Sign In / Providers* (or
   *Providers* → *Email*) → turn **off** "Allow new users to sign up". Members are created only by
   the admin inside the directory.
5. **Copy two values.** Left menu → *Project Settings* → *API* (or *API Keys*). Copy
   - **Project URL** (looks like `https://abcdxyz.supabase.co`)
   - the **anon / public / publishable** key (a long text)

   Never copy or share the *service_role* / *secret* key or the database password.
6. **Put them in the file.** Open `plant-directory-online.html` in Notepad (or any text editor), find
   the line that starts with `<script>window.ONS_CONFIG=` near the top, and put the URL and key
   between the quotes. Save. (Or send the two values to the person who is helping you and they will
   do it.)
7. **Open the file** in Chrome, log in with the admin ID, change the password
   (your name at the top right → *Change my password*), then open *Members & sign-in* and add
   your people.

### If you already have data in the offline version
Open the online file in the **same browser** where the old directory was used (both opened as files from
the same computer). As admin, the menu will
show *Move old data online*. Or use *Backup* in the old version and *Upload backup file* here. Anything
already online is kept; nothing is duplicated.

### Giving it to your staff
Send them the same HTML file (WhatsApp, email, pen drive) or put it on a web link (for example
Netlify Drop or Cloudflare Pages, both free). The Project URL and anon key inside the file are meant to
be public; the data is protected by the login and by rules inside the database, so a person
without a User ID and password sees nothing. Each person needs an internet connection.

## Good to know

- **Two people editing the same entry at the same moment:** the last one to save wins.
- **History** is written by the database itself, so no member can hide or change it. Only the admin can
  see it or clear it.
- **Backups:** the free plan does not include automatic backups you can restore yourself. The admin
  should press *Backup* (user menu) every week and keep the file.
- **Free projects pause** after about a week with nobody using them. Your data is kept; open the Supabase
  dashboard and press *Restore* if it ever happens (not an issue when staff use it daily).
- **Forgotten passwords:** the admin uses *Reset password* in *Members & sign-in*. If every admin has
  forgotten the password, run `supabase-recover-admin.sql` in the Supabase SQL Editor (it can only be
  run from there, never from inside the directory).
- **If the first login says the ID or password is wrong** although it is right, check step 3 ran
  without an error and that the User ID is in small letters.

## Files

| File | What it is |
|------|------------|
| `plant-directory-online.html` | The directory (the only file staff need) |
| `supabase-setup.sql` | Creates tables, rules, history and member functions (run once) |
| `supabase-first-admin.sql` | Creates the first admin (run once) |
| `supabase-recover-admin.sql` | Emergency: sets a new password when every admin has forgotten theirs |
| `tests/` | Automatic checks used while building (not needed for daily use) |
