# Culture Connects: working notes

## What this is
- One static site: `index.html` (everything in one file), `vendor/` (libraries and fonts saved locally), `sw.js` (offline cache), `setup/` (Teachers' Lounge database setup), `app/` (iPhone and Android build), `privacy.html`, `terms.html` and `facts.html`.
- Live at https://explorecultureconnects.com. Netlify deploys automatically when `main` changes.
- This repo is the only version of the site. Do not keep a separate Claude copy.

## How to make a change
1. Edit `index.html` (or the file you need).
2. Check the scripts: pull out each `<script>` block and run `node --check` on it.
3. Load the page locally and look at it (for example with Playwright, blocking outside requests to confirm it works offline).
4. Commit and push to `main`. The site updates within a couple of minutes.

## Look and feel
- Clear, engaging, professional but relatable. Keep the bright colors, icons and playful parts (the game, passport, map); tidy them rather than strip them out.
- Each section should be easy to tell apart and not overwhelming. Avoid repeated labels and stacked controls.

## Rules for the content
- Center the Palestinian experience. Show Israeli attacks on Palestinians since 1948 with UN documents cited. Do not add Israeli-perspective or October 7 material, and do not frame Israel as the victim.
- Check facts against current scholarly and cultural sources. Write in a progressive, compassionate way, and be careful with gender framing.
- Sources: one tappable "where we got this info" link per country. Use museums, UNESCO, national archives, libraries, EveryCulture, EBSCO or established travel and cultural organizations. Do not use Wikipedia, for sources or for images.
- Clothing photos come from open-access museum collections only (The Met, Art Institute of Chicago, Cleveland Museum of Art).
- Keep "These are common patterns, not rules" only at the bottom of each country page and in the Classroom list. Do not repeat it in the middle of the page.
- Lesson plans and "Say hello" greetings are simple starting points. Keep the wording that says the best guides are people from each culture.

## Teachers' Lounge (Supabase)
- Project: `flusaxcvjuuzdlnngyud` (free plan; pauses after about a week without activity, restore it from the Supabase dashboard).
- Setup lives in `setup/setup.sql`. Run it in Supabase → SQL Editor. It is safe to run more than once.
- The site has report, block, language filter and moderator review (setup.sql part 8). They work only after the owner runs the newest `setup.sql`.
- Supabase blocks deleting files with SQL. Delete files through the Storage API (see `removeMyFiles` in `index.html`), never in `setup.sql`.
- Never commit the service_role key or the database password. The anon key in `index.html` is public by design.

## Open work
- [ ] Fact-check every country against current scholarly and cultural sources. Palestine timeline and background paragraph checked against Amnesty, HRW, B'Tselem, PHRI, UNRWA and UN bodies (Dec 2026), and the learn-more links now use the Palestinian Museum and rights groups. Palestine customs, lessons, artists and music were reviewed but not searched item by item. All other countries are not yet checked.
- [x] Daily life notes now load from data/daily.js after the first paint (about 320 KB compressed, out of the first download). Opening a country or building My Classroom waits for them. Tested: all 213 countries match the previous version.
- [x] School notes, stories and holiday dates now load from data/extra.js with the daily notes. Checked: country pages and all three My Classroom tabs match the previous version for every country. First download is now about 446 KB compressed (was about 890 KB).
- [ ] Test the Teachers' Lounge after `setup.sql` is run: sign-in, post, delete a test account, delete my account button.
- [ ] Turn on custom email for sign-in (Resend on explorecultureconnects.com). Needed before the App Store: without it, Supabase emails only the project's own team. Then put `{{ .Token }}` in both the "Confirm signup" and "Magic Link" templates, because people sign in to the app with a code.
- [ ] Before the app store submission: run the newest `setup.sql`, confirm account deletion works on the live site, add a reviewer account with a password (Supabase → Authentication → Add user), confirm hello@explorecultureconnects.com receives mail, and list the app under Education (not the Kids category).
- [ ] iPhone release: the workflow's `ios-release` job sends the app to App Store Connect. Not yet tested, because it needs the owner's Apple account and four secrets: APPLE_TEAM_ID, ASC_KEY_ID, ASC_ISSUER_ID, ASC_KEY_P8.
- [ ] Android release: the "Build the app" workflow has a release job (run it by hand) that makes a signed .aab for Google Play. It needs four repository secrets: ANDROID_KEYSTORE_BASE64, ANDROID_KEYSTORE_PASSWORD, ANDROID_KEY_ALIAS, ANDROID_KEY_PASSWORD. The upload key is kept by the owner, not in the repo. Target API 36 is set by app/scripts/android-release.py.

## App build
- `app/scripts/copy-web.js` copies the site into the app and stops the build if a local file is missing. Add any new page or folder to its list.
- Website edits don't reach the installed app until a new build is sent to the stores.
- Test app-only behavior by setting a fake `window.Capacitor` (see `inApp()` and `ccPrint()` in `index.html`). `window.print()` does nothing in the iPhone app, so always print through `ccPrint()`.

## Done
- App readiness (Dec 17, 2026): full site packaged in the app, sign-in by code or password, printing in the app, Terms page, Privacy update, report and block, moderator review. Tested with a pretend database, and `setup.sql` on a local Postgres. All 213 country pages match the previous version.
- Teachers' Lounge library (vendor/supabase.js) now loads when a country page or the dashboard first opens, not on every visit. All 213 country pages and the Lounge text match the previous version.
- Accessibility pass (axe-core, home, country page, dashboard): main landmark, drawer dialog role, Go button label, contrast on Explore/Teach, section labels and country tile text. Zero automated violations on those pages.
- Offline libraries and fonts saved in `vendor/`, service worker cache v2.
- Delete my account button and `delete_my_account()` function (in `setup.sql`).
- All Wikipedia sources and photo code removed; every country has at least two other sources.
- Duplicate "not rules" line removed from the middle of the page.
