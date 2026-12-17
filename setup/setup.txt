-- Culture Connects · Teachers' Lounge setup
-- Paste this whole file into Supabase → SQL Editor → New query, then press Run.
-- Safe to run more than once.

-- 1) Tables -------------------------------------------------------------

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  name text not null check (char_length(name) between 1 and 60),
  created_at timestamptz not null default now()
);

create table if not exists public.lessons (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  author uuid not null default auth.uid() references auth.users(id) on delete cascade,
  country text not null check (char_length(country) <= 60),
  grade text check (char_length(grade) <= 20),
  title text not null check (char_length(title) between 1 and 120),
  summary text check (char_length(summary) <= 1200),
  link text check (link is null or link = '' or link ~* '^https?://'),
  asset_path text check (char_length(asset_path) <= 300),
  asset_name text check (char_length(asset_name) <= 120)
);

create table if not exists public.posts (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  author uuid not null default auth.uid() references auth.users(id) on delete cascade,
  channel text not null default 'general' check (char_length(channel) <= 60),
  text text not null check (char_length(text) between 1 and 1500),
  parent uuid references public.posts(id) on delete cascade
);

create table if not exists public.admins (
  user_id uuid primary key references auth.users(id) on delete cascade
);

create index if not exists lessons_created_idx on public.lessons (created_at desc);
create index if not exists posts_created_idx on public.posts (created_at desc);
create index if not exists posts_parent_idx on public.posts (parent);

-- 2) Who is a moderator? -----------------------------------------------

create or replace function public.is_admin() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.admins where user_id = auth.uid());
$$;
grant execute on function public.is_admin() to anon, authenticated;

-- 3) Security rules: anyone can read, signed-in teachers can post,
--    people can delete their own posts, moderators can delete anything.

alter table public.profiles enable row level security;
alter table public.lessons  enable row level security;
alter table public.posts    enable row level security;
alter table public.admins   enable row level security;

drop policy if exists "profiles read"   on public.profiles;
drop policy if exists "profiles insert" on public.profiles;
drop policy if exists "profiles update" on public.profiles;
create policy "profiles read"   on public.profiles for select using (true);
create policy "profiles insert" on public.profiles for insert to authenticated with check (id = auth.uid());
create policy "profiles update" on public.profiles for update to authenticated using (id = auth.uid()) with check (id = auth.uid());

drop policy if exists "lessons read"   on public.lessons;
drop policy if exists "lessons insert" on public.lessons;
drop policy if exists "lessons delete" on public.lessons;
create policy "lessons read"   on public.lessons for select using (true);
create policy "lessons insert" on public.lessons for insert to authenticated with check (author = auth.uid());
create policy "lessons delete" on public.lessons for delete to authenticated using (author = auth.uid() or public.is_admin());

drop policy if exists "posts read"   on public.posts;
drop policy if exists "posts insert" on public.posts;
drop policy if exists "posts delete" on public.posts;
create policy "posts read"   on public.posts for select using (true);
create policy "posts insert" on public.posts for insert to authenticated with check (author = auth.uid());
create policy "posts delete" on public.posts for delete to authenticated using (author = auth.uid() or public.is_admin());

drop policy if exists "admins read own" on public.admins;
create policy "admins read own" on public.admins for select to authenticated using (user_id = auth.uid());

-- 4) File uploads (PDFs, images, text up to 20 MB) ----------------------

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('lesson-files', 'lesson-files', true, 20971520,
        array['application/pdf','image/png','image/jpeg','image/gif','image/webp','text/plain','text/markdown','text/csv'])
on conflict (id) do update set public = true, file_size_limit = excluded.file_size_limit, allowed_mime_types = excluded.allowed_mime_types;

drop policy if exists "lesson files upload" on storage.objects;
drop policy if exists "lesson files delete" on storage.objects;
create policy "lesson files upload" on storage.objects for insert to authenticated
  with check (bucket_id = 'lesson-files' and (storage.foldername(name))[1] = auth.uid()::text);
create policy "lesson files delete" on storage.objects for delete to authenticated
  using (bucket_id = 'lesson-files' and ((storage.foldername(name))[1] = auth.uid()::text or public.is_admin()));

-- 5) Live updates, so new lessons and posts appear without refreshing ----

do $$ begin
  begin alter publication supabase_realtime add table public.lessons; exception when duplicate_object then null; end;
  begin alter publication supabase_realtime add table public.posts;   exception when duplicate_object then null; end;
end $$;

-- 6) Make yourself a moderator -----------------------------------------
-- After you've signed in on your site once, replace the email below with yours,
-- then run just these two lines:
--
-- insert into public.admins (user_id)
-- select id from auth.users where email = 'YOUR-EMAIL@example.com' on conflict do nothing;

-- 7) Let a teacher delete their own account (required for app stores) ----
-- The site removes the teacher's uploaded files first, through Supabase Storage.
-- (Supabase blocks deleting files straight from SQL, so that can't happen here.)
-- Their lessons, posts, reports and blocks are removed automatically with the account.

create or replace function public.delete_my_account() returns void
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then
    raise exception 'Not signed in';
  end if;
  delete from auth.users where id = auth.uid();
end;
$$;
revoke execute on function public.delete_my_account() from public, anon;
grant execute on function public.delete_my_account() to authenticated;

-- 8) Keeping the Lounge safe (required for app stores) -------------------
-- Report, block, automatic language filter, and moderator tools.

alter table public.lessons add column if not exists hidden boolean not null default false;
alter table public.posts   add column if not exists hidden boolean not null default false;

create table if not exists public.reports (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  reporter uuid not null default auth.uid() references auth.users(id) on delete cascade,
  kind text not null check (kind in ('lesson','post')),
  target uuid not null,
  reason text not null check (char_length(reason) between 1 and 300),
  unique (reporter, kind, target)
);
create table if not exists public.blocks (
  blocker uuid not null default auth.uid() references auth.users(id) on delete cascade,
  blocked uuid not null references auth.users(id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (blocker, blocked)
);
create table if not exists public.suspended (
  user_id uuid primary key references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);
create table if not exists public.blocked_words (hash text primary key);

alter table public.reports       enable row level security;
alter table public.blocks        enable row level security;
alter table public.suspended     enable row level security;
alter table public.blocked_words enable row level security;

create or replace function public.is_suspended() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.suspended where user_id = auth.uid());
$$;
grant execute on function public.is_suspended() to anon, authenticated;

drop policy if exists "reports insert" on public.reports;
drop policy if exists "reports read"   on public.reports;
drop policy if exists "reports delete" on public.reports;
create policy "reports insert" on public.reports for insert to authenticated with check (reporter = auth.uid());
create policy "reports read"   on public.reports for select to authenticated using (public.is_admin());
create policy "reports delete" on public.reports for delete to authenticated using (public.is_admin());

drop policy if exists "blocks own" on public.blocks;
create policy "blocks own" on public.blocks for all to authenticated using (blocker = auth.uid()) with check (blocker = auth.uid());

-- Hidden items can be seen only by their author and moderators. Suspended accounts can't post.
drop policy if exists "lessons read"   on public.lessons;
drop policy if exists "lessons insert" on public.lessons;
drop policy if exists "posts read"     on public.posts;
drop policy if exists "posts insert"   on public.posts;
create policy "lessons read"   on public.lessons for select using (not hidden or author = auth.uid() or public.is_admin());
create policy "lessons insert" on public.lessons for insert to authenticated with check (author = auth.uid() and not hidden and not public.is_suspended());
create policy "posts read"     on public.posts for select using (not hidden or author = auth.uid() or public.is_admin());
create policy "posts insert"   on public.posts for insert to authenticated with check (author = auth.uid() and not hidden and not public.is_suspended());
drop policy if exists "lesson files upload" on storage.objects;
create policy "lesson files upload" on storage.objects for insert to authenticated
  with check (bucket_id = 'lesson-files' and (storage.foldername(name))[1] = auth.uid()::text and not public.is_suspended());
-- Needed so a teacher's own files can be listed and deleted with their account.
drop policy if exists "lesson files list own" on storage.objects;
create policy "lesson files list own" on storage.objects for select to authenticated
  using (bucket_id = 'lesson-files' and ((storage.foldername(name))[1] = auth.uid()::text or public.is_admin()));

-- Two different teachers reporting the same thing hides it until a moderator looks.
create or replace function public.on_report() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if (select count(*) from public.reports where kind = new.kind and target = new.target) >= 2 then
    if new.kind = 'lesson' then update public.lessons set hidden = true where id = new.target;
    else update public.posts set hidden = true where id = new.target; end if;
  end if;
  return null;
end;
$$;
drop trigger if exists reports_hide on public.reports;
create trigger reports_hide after insert on public.reports for each row execute function public.on_report();

-- Moderators: put a reported item back, or suspend an account and hide what it posted.
create or replace function public.mod_restore(k text, t uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_admin() then raise exception 'Moderators only'; end if;
  if k = 'lesson' then update public.lessons set hidden = false where id = t;
  else update public.posts set hidden = false where id = t; end if;
  delete from public.reports where kind = k and target = t;
end;
$$;
create or replace function public.mod_suspend(u uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_admin() then raise exception 'Moderators only'; end if;
  if u = auth.uid() then raise exception 'You can''t suspend yourself'; end if;
  insert into public.suspended (user_id) values (u) on conflict do nothing;
  update public.lessons set hidden = true where author = u;
  update public.posts   set hidden = true where author = u;
end;
$$;
revoke execute on function public.mod_restore(text, uuid), public.mod_suspend(uuid) from public, anon;
grant execute on function public.mod_restore(text, uuid), public.mod_suspend(uuid) to authenticated;

-- Language filter. Words are stored scrambled, so no offensive words appear in this file.
-- To block another word, run:  insert into public.blocked_words values (md5('theword'));
-- To allow one again, run:     delete from public.blocked_words where hash = md5('theword');
create or replace function public.has_blocked_word(t text) returns boolean
language sql stable security definer set search_path = '' as $$
  with f as (
    select lower(regexp_replace(normalize(coalesce(t,''), NFD), '[\u0300-\u036f]', '', 'g')) as x
  ), words as (
    select regexp_split_to_table(x, '[^a-z0-9]+') as w from f
    union
    select regexp_split_to_table(translate(x, '013457@$!', 'oieastasi'), '[^a-z]+') from f
  )
  select exists (select 1 from words join public.blocked_words b on b.hash = md5(w) where w <> '');
$$;
revoke execute on function public.has_blocked_word(text) from public, anon, authenticated;

create or replace function public.check_language() returns trigger
language plpgsql security definer set search_path = '' as $$
declare r jsonb := to_jsonb(new);
begin
  if public.has_blocked_word(concat_ws(' ', r->>'title', r->>'summary', r->>'text', r->>'name', r->>'asset_name')) then
    raise exception 'Please check the wording. Something in it isn''t allowed in the Lounge.' using errcode = 'P0001';
  end if;
  return new;
end;
$$;
drop trigger if exists lessons_language  on public.lessons;
drop trigger if exists posts_language    on public.posts;
drop trigger if exists profiles_language on public.profiles;
create trigger lessons_language  before insert on public.lessons  for each row execute function public.check_language();
create trigger posts_language    before insert on public.posts    for each row execute function public.check_language();
create trigger profiles_language before insert or update on public.profiles for each row execute function public.check_language();

-- Starter list, adapted from the LDNOOBW word list (CC BY 4.0).
insert into public.blocked_words (hash) values
  ('002cb3f32f52e20b3b34ea45b3df4c38'), ('00dfb45908e3e0370cf94081d7846dc1'), ('01925ab27a5f2a99ad64a687d09ffe30'),
  ('032e5aeaf28a22854229a697f68ff818'), ('038e807e75bb90bf7c8f2cc3ee754a7b'), ('057c4bf8701813d4113230f58faa0f8b'),
  ('05e5d5e6796d3c788ea589fd73530246'), ('066fc7b468bbf62055fe69a4f097de90'), ('06e9b41fe9cdb5d15606bca09fbb7c81'),
  ('07687b4b4f2ad9568bb2a58a7b4190fe'), ('077b9702050da491a9b079da5c87b87b'), ('08383777c9a1fd68402e270b0c47b14a'),
  ('0878a97c6a3186e604e9f461285c1a48'), ('08fb77c450b002eb997f326f41ff88bc'), ('0aea1865748bb3f6a87426a2d6dac383'),
  ('0b6c9d354044801d21d21042e0324e37'), ('0b747186a6f185f2840c76badf5182b9'), ('0b9a54438fba2dc0d39be8f7c6c71a58'),
  ('0f84d01be2319a29cf04640f40e3923e'), ('0fa9d94de8921144b76e47749b4a168b'), ('1223b8c30a347321299611f873b449ad'),
  ('1274f120af3ba7021e483ea27415bb95'), ('1332dc52cfcc115ff06b5a7c67f8d5d8'), ('1486153f83ceccbe28b214bb98bad4ea'),
  ('14bac51811c0ad286079d5b375bf3e09'), ('1515c90386bf4bd01c90b766b67d53df'), ('1a2fb0dd2ea6cc1376a93fda043360c4'),
  ('1dea8427d5f6f77f13a6b4019b8ae6c1'), ('1edce1fd34d42a36402ad97089688c7b'), ('1f0daa69b73e40fae1a103406da1669e'),
  ('1f2824f8a7786e80327651246d4bf05b'), ('1f3123bd8a8cd19e9e8a9d2772dd2e07'), ('1f9ce98ea4df10c29981dedc7dd1412c'),
  ('1fecd17f472617f29221ab5dba35e468'), ('213028e66904c42d4f09b7b589378dfb'), ('2467780ae707d0bec86df6ae31e4bd40'),
  ('24c915063a1678e820f61648b43f8a70'), ('264ac3608ac18689cf1b197cd2cbb237'), ('26c634e0f756969fd0c91c738971f688'),
  ('26da6a692505a764694a548f3ab62493'), ('2828e5916d1c65c6a1b9f77a7ba39459'), ('2b5a15d9f8f1dcf9a890692de7d44477'),
  ('2bd1d5c75300ff4ea858d651f84b1ee1'), ('2c107fd444d6fd3f4ab359442548bf4e'), ('2c6b23086f3bd1c06a1be719f4ae2f13'),
  ('2d2b0783a2ca0e0df1e60fd7dd24d526'), ('2d3a0a2f1770a0a3ca5a4add72bb6d29'), ('2ea6a4feeda936f1acd413c20c3a3e41'),
  ('2fdaed489beacc5ad0bc94569a295264'), ('307b15a020450a5dccb8b66fb58ab6d5'), ('30d6d67439abc85fe0f9c0efabda624b'),
  ('316928e0d260556eaccb6627f2ed657b'), ('32b1b6b90608cc6ebcdef12e2bec9282'), ('32e09232d75641f6dbdf2552b3e3319b'),
  ('3341593fadf6458cf21a6488d6b9c1e0'), ('34027e55a6b1615c4e3e60d95f6f0b1e'), ('3419d4750b91704638f55a583bdca5e6'),
  ('36900e28f00d7388716a915f5b6116c1'), ('36b2258efb3d02b201cdf930bc66ebb6'), ('37eee4e91ccb5208a77c59a84770e13f'),
  ('38fefd6b24ac5edc2f38d9fa7280cf74'), ('39a2f4db72ef0141f743e29eca9a4629'), ('3a16089686489d2002bf3aad5b7e76ab'),
  ('3a7c8945ffbe3cbb3b6fdc7f9a12f903'), ('3baa50c5f7a6281d0b498eac8bec2a86'), ('3bf618f84a48244b9163135b74fe8471'),
  ('3c84952150ff5ee075efdc3ef71784f9'), ('3d3817de53ed48d3339093ac676bf54e'), ('3e3a2166cd74b9d079ad0c74da8b4645'),
  ('3f54e8369faf343db3883caaf34c1836'), ('402d9926b76004945868cf75023951ec'), ('425cdd73ff34a691da14652e2db60950'),
  ('4309ba2648fba16e2f1390126bdbf131'), ('4473e7c17025179640a9c3914f0ff424'), ('458abf04ae0b9d997075269f049052a4'),
  ('45ceee5caf219738dd5d35b5d926e533'), ('46d0cb1bff872c6b47284a3de08cf04f'), ('47022246f07cd8191bc0c131a4b6a64a'),
  ('4725fdefc7c042e7adc1e450eaedcfc5'), ('4817b427887ac9f198addb0fc617bf62'), ('48b70b9a717a15b8a1d868eb5f731b8a'),
  ('4af8c135afd1cc4ed97e91221750741d'), ('4afa5c8493b7b0f6f95c587833323911'), ('4ba9c7ee930010cf33bf7cc5d3a9c218'),
  ('4bd162b47a96dc45b528aee95a1650b2'), ('4f64c8d778777f6bcd69693fdece6dd1'), ('54534842859ac15744b813ab0b2437ed'),
  ('55d90a28286d7a9c2d330e7c264888f2'), ('5715a26633165ef4165ea7e6ffcf8198'), ('59baedf54074823c8feb861501071e89'),
  ('5a93f0e9b1076d4cba400858263bff5c'), ('5b375dde11a863a27294c35ba5393cf7'), ('5b99a89c7ea6ee4787eb53b4fc5ed47f'),
  ('5c157ce616cf05a467e7af785d434809'), ('5da4693c77f55f699d6062980344f5f0'), ('5f3e89efb2c3572bcba4209012f5c9a1'),
  ('5f7588c3499cf7a8e318672f5e347f50'), ('5fc197898335b93c35012de2a538981d'), ('60bf80490b1b9c680ac81f7f3eb03ad1'),
  ('628db54eac80ceb0039b7c3acb8a6821'), ('631d309bccffb83f32ab27ca0e404831'), ('6702d823101178975d2c5eb5a08f3ef2'),
  ('6809c9b36ee2bcd21b92381a33077cf2'), ('68f27253b15ccbe5688844cb88f96df0'), ('6900fd1477e48f59c6c3b1e2ccfdac9f'),
  ('69b9d355d674c66858a6966367f012c2'), ('6a35d10190e6a4598caab2a11baa3334'), ('6b4730f4ef09d2de22242706c332ed4b'),
  ('6d892e8e395f9b010aad0598a086f8d7'), ('6db7413b9a0505f5641deee678cd805e'), ('6e9ee2a76dfff10416c54c5f582d3c8c'),
  ('6ed25f7e2199655f0060319bc1b98aac'), ('6f8648aaa0379f34b528c12a7ba31a8a'), ('708474fe65a018543c71c6a749cc48e3'),
  ('714ec33505398579513799e3730dcda1'), ('719d0efce35ab6b7901bd5ee3a3ac9c2'), ('721f93c57af4668f608a35f50a1088da'),
  ('7283d830b4e02f86adcf490c3d8f5d06'), ('7389917ee19a9963495a1dc6ec24b26d'), ('73f0573cdf8c73bbb172c02401c1152f'),
  ('747fa30e21a181424149de2e174140b0'), ('748120a370bef44e29547488d3033750'), ('777393cf8922b5b9cfbb399c8779250f'),
  ('77bab07014fc7f515066f36c4cff3ea4'), ('78545ecf2dc9bd313ab9ec1fa6d1d08d'), ('785b86fdd4104723b2b72a268314612a'),
  ('788da20fc6ffb6e232511322ee663555'), ('78f33f60d5e452ac063ccaadf17d0909'), ('7a4da5e0170fe8465f127bf658852b0c'),
  ('7a9887afde7d44dfed156deb733a501c'), ('7b0d4494af2acf06a4a56184814df957'), ('7bc66d4625c71a3bd3dd6e1505050616'),
  ('7c6ef011becfc666f8925a08302639b2'), ('81b4edad08bd4c2bf11dab70a3eb1b0d'), ('823ef2e6030957343803e071bc0e8f0d'),
  ('848908bf8a95da5c02067fbb8e714f86'), ('8561b0da13f41d736812e2f12b078a40'), ('8666b290cb2cd60f5b82a9a42cf62d30'),
  ('86aefa2bf29d6c3c0435aeea0e7cc2e2'), ('8733609e3ff2544e1ae396bdfbac140c'), ('8a9b9237322f5653fb34c07f2e14bd1a'),
  ('8ad0b92690681f01013aee515276c1be'), ('8d70e0d1acb06b4648c7aa8927509660'), ('8d92e8b555f3cf531deb2d740025a860'),
  ('8e0bd6b083764717dc34f4fc57563a49'), ('8eec5df1378a629d6a9f8e74457973a8'), ('8f6f290632b64ca9aa230e8655953dc7'),
  ('904cafa8ffce37bde36f2642dbc38e6e'), ('9271d6eecedd55fcfa6143a33029d496'), ('94029131947c2f92aa432edc4f7850a6'),
  ('945805e27bb44fcfae21901baeef6c47'), ('952fd11c8133125e92ae92fa3fc0b651'), ('95d9a8d21b2875741f2a85f519679593'),
  ('968fa2c257f8a1af19eb22bb4aa4defd'), ('983946e78bf478851c98a71ed2954ea3'), ('99754106633f94d350db34d548d6091a'),
  ('9ba4efd3a626aa3efeba1e236dd6fe92'), ('9cf5fe74d04d603d8294acace4818952'), ('9f15b0f8a910f3f4c6baaf508626cf5c'),
  ('a066ac9d2178452054bd0ba2c8daed9c'), ('a075c6dbd62cf7ffa30a7ac88ae50762'), ('a10f7ee01909f5a5603410216d31b430'),
  ('a11c1e7006223a2a80bd295e96566d6e'), ('a37620bc5641c271668c1cda396eeb6f'), ('a3cefa330ff926700a794cf41afd5256'),
  ('a453620c9c6fe7a65f812c1418352eff'), ('a6543b59ac788cc87789acd193f35a98'), ('a88ba7b90597f16849959458bdb22b9e'),
  ('a8db2487611e094bfdaa76d60c265434'), ('aabc6da1392b193bab01b0c7abe979ed'), ('ab07b6ad798831d04d21cfac8bfc9c06'),
  ('ac007125b9e7232e58998e4bdf3da074'), ('acc6f2779b808637d04c71e3d8360eeb'), ('ad0e9d5ed077db5266ff315985114a4f'),
  ('ae28406a98492748a0ab6fbaf5b2edfa'), ('af0d4e89d807481af13a67491a322861'), ('b187f5e6c83d64d9bd7c6fc602e9b132'),
  ('b52b073595ccb35eaebb87178227b779'), ('b587d15f7d94827e3298c3b4ca1e37f7'), ('b59f8f3854abf10b87093d912a936377'),
  ('b750a25313d3f3bb0ec2b500c1038660'), ('b759535b3015f4949c62ea904702251a'), ('b92a133b3862eeab27302c04930bdea5'),
  ('b9cc451cb9d7ae9b4e6937e4e2ff8369'), ('ba4058c009bb4dac53ba559640e202d6'), ('babbd6bc600a53df728c48ea0f685690'),
  ('bbf2a3791a121b30c7325a223e2357d0'), ('bbf4cf5c9c38f3b3c0ff13f0216cd275'), ('bd4191c6fefeab64f3c5bdd6b8302e31'),
  ('bdd7c9d7e04125e942ba377ae8476117'), ('bf4b3ba0692b4378406f3df1df1e326a'), ('bf4b7336538de8c86aa71732ab9db5ac'),
  ('c223a7d7ce39dd8dafa2ed20fc5a6366'), ('c2428b9cbd58f85ce65f7cb48004ceb3'), ('c30f8ee2ed675417f4520aaf01034f39'),
  ('c34fd2bbae2c55fbb73a23ea25e4769d'), ('c35312fb3a7e05b7a44db2326bd29040'), ('c3734505c7e4916559bb44b99847b089'),
  ('c3944b429ec573961c3255445901d1f6'), ('c50d45bd430f197338c131c9506dc79a'), ('c592eff5625d551b0c5be656377ff871'),
  ('c78ee688275e241f3fa61476f88cc597'), ('caa9176f29c3a460a5489d4be4d06e32'), ('cb205edee16b24366c871cf55e781346'),
  ('cbcd551c6725d4d05c93a2c4afa2ed64'), ('cc224dbba7ac3f97d4779949c4c181a4'), ('ce099c57a1985099b6ee1df616d31c5c'),
  ('cf600dd806c76074e8d2641c3b1eec5c'), ('cf9a879316551295f08c3b7a94d45598'), ('d091fccc62e2d24ab101dbe01ce844f6'),
  ('d12761d2356ddb5659c1bad9d46ebec0'), ('d15b0ff178b085c809d334f5c5850eab'), ('d2aefeac9dc661bc98eebd6cc12f0b82'),
  ('d350d59271951fc4a8cb0a121007fb7d'), ('d4cac7fc4934bdf998f97523a7066db5'), ('d4e391627a4bd2993284b7c122e124cd'),
  ('d658229b2239d4ac849e7af69fddd5fe'), ('d687bd7fa56ec923f926af550420373e'), ('d70e3e0a8307881f75e3e6c88b6091f6'),
  ('d72b7af885d0c0412d0cef674f6bfbab'), ('d8b522f25dab67a50441fd5c8a81035f'), ('da321c1f40d7d7310a69eb046f8793d1'),
  ('db66c91b49d39c444503e9c9b0829166'), ('de831e27ce2b2208bef97a6f6e56442c'), ('dfb81112ab5a73083bee3c7c00d7bbc7'),
  ('e1354fbda11fd90c7e381681d2a0594e'), ('e18792056a281f57f84c52c6be552ba3'), ('e20d0c88c2016a842b55200af53dccfc'),
  ('e341de977fbdf2e398f1d0c4b491b2b7'), ('e418209daeb31e8a6d4f96e740035492'), ('e435d0aef0baa0da27a782b28de243b8'),
  ('e49b02769f09e5b094727a6e7f54db3f'), ('e50b23182a9c543ba2543dae2629d326'), ('e5c0eb2975e30a0143167ddb851fa427'),
  ('e6f6ad11917fba6829bdfec47708d2ff'), ('e85336c322851f24e55b08ff11d00552'), ('e97b03344e086fb3e73a2864596d422b'),
  ('ec9d7d4954c57e8ca68ed57208603c4c'), ('ee2a23af409b352d8f1819405bc770b2'), ('ee7ae63dc7c1e4c92e3f4b51676a9389'),
  ('ee8147f3ad132c3495314bb77fefa274'), ('efde81f569ccb7211e56a522b8b55e5b'), ('f25598db3fdbdf5bd4d9db3dcc1e117b'),
  ('f3c4f5a9b652d1c853d23cb7330af6dd'), ('f4c83ee1444823434919bda3dc25b6a9'), ('f7c35a9cfd54951862e895bbebef145f'),
  ('f8d1e57447a2556bcb47ad5706d02882'), ('f9e06fb9d5ff2500fb76873475d7636d'), ('fa65fb2a57407c534ea0933a13191070'),
  ('fb571e9caf661840db68c66030aa16e8'), ('fcc9028397bd7e14219dae592dcd8234'), ('fe325cf304ee9155d513be1044bf064b'),
  ('fea321ba42e9f3c587f652f07c7f19d4')
on conflict do nothing;
