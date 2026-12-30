-- Crawlit reader features: ratings, comments, likes.
-- Already applied to the Supabase project "The Hearth App" (schema "crawlit").
-- Kept here so it can be rebuilt on a fresh project. Safe to re-run.
--
-- Design: tables live in a private schema (no direct access for the public).
-- The website only calls the crawlit_* functions in the public schema.
-- Those functions are SECURITY DEFINER on purpose: they are the public API.

create schema if not exists crawlit;

create table if not exists crawlit.books (
  slug text primary key,
  title text not null,
  created_at timestamptz not null default now()
);

create table if not exists crawlit.ratings (
  id bigint generated always as identity primary key,
  book_slug text not null references crawlit.books(slug),
  device_id uuid not null,
  reader_name text not null check (char_length(reader_name) between 1 and 40),
  stars smallint not null check (stars between 1 and 5),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (book_slug, device_id)
);

create table if not exists crawlit.comments (
  id bigint generated always as identity primary key,
  book_slug text not null references crawlit.books(slug),
  episode integer,                       -- null = comment on the whole book
  device_id uuid not null,
  reader_name text not null check (char_length(reader_name) between 1 and 40),
  body text not null check (char_length(body) between 1 and 1000),
  hidden boolean not null default false, -- set true to moderate a comment away
  created_at timestamptz not null default now()
);
create index if not exists comments_lookup on crawlit.comments (book_slug, episode, created_at desc);
create index if not exists comments_device on crawlit.comments (device_id, created_at desc);

create table if not exists crawlit.episode_likes (
  book_slug text not null references crawlit.books(slug),
  episode integer not null,
  device_id uuid not null,
  created_at timestamptz not null default now(),
  primary key (book_slug, episode, device_id)
);

alter table crawlit.books enable row level security;
alter table crawlit.ratings enable row level security;
alter table crawlit.comments enable row level security;
alter table crawlit.episode_likes enable row level security;
revoke all on schema crawlit from public, anon, authenticated;
revoke all on all tables in schema crawlit from public, anon, authenticated;

-- Register each new book here (tools/new_book.py prints this line for you):
-- insert into crawlit.books (slug, title) values ('the-right-application-of-god', 'The Right Application of God')
--   on conflict (slug) do update set title = excluded.title;

create or replace function public.crawlit_library_stats() returns jsonb
language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
           'book_slug', b.slug, 'rating_avg', r.avg, 'rating_count', coalesce(r.cnt, 0)
         ) order by b.slug), '[]'::jsonb)
  from crawlit.books b
  left join (
    select book_slug, round(avg(stars)::numeric, 1) as avg, count(*) as cnt
    from crawlit.ratings group by book_slug
  ) r on r.book_slug = b.slug;
$$;

create or replace function public.crawlit_book_stats(p_book text) returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object(
    'rating_avg', (select round(avg(stars)::numeric, 1) from crawlit.ratings where book_slug = p_book),
    'rating_count', (select count(*) from crawlit.ratings where book_slug = p_book),
    'episodes', coalesce((
      select jsonb_agg(jsonb_build_object('episode', e.episode, 'comments', e.comments, 'likes', e.likes) order by e.episode)
      from (
        select ep as episode,
               (select count(*) from crawlit.comments c
                 where c.book_slug = p_book and c.episode = ep and not c.hidden) as comments,
               (select count(*) from crawlit.episode_likes l
                 where l.book_slug = p_book and l.episode = ep) as likes
        from (
          select episode as ep from crawlit.comments where book_slug = p_book and episode is not null and not hidden
          union
          select episode as ep from crawlit.episode_likes where book_slug = p_book
        ) eps
      ) e
    ), '[]'::jsonb)
  );
$$;

create or replace function public.crawlit_get_comments(p_book text, p_episode integer default null, p_limit integer default 50, p_offset integer default 0)
returns table(id bigint, reader_name text, body text, created_at timestamptz)
language sql stable security definer set search_path = '' as $$
  select c.id, c.reader_name, c.body, c.created_at
  from crawlit.comments c
  where c.book_slug = p_book
    and c.episode is not distinct from p_episode
    and not c.hidden
  order by c.created_at desc
  limit least(greatest(p_limit, 1), 100)
  offset greatest(p_offset, 0);
$$;

create or replace function public.crawlit_my_state(p_book text, p_device uuid) returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object(
    'stars', (select stars from crawlit.ratings where book_slug = p_book and device_id = p_device),
    'name', coalesce(
      (select reader_name from crawlit.ratings where book_slug = p_book and device_id = p_device),
      (select reader_name from crawlit.comments where device_id = p_device order by created_at desc limit 1)),
    'liked_episodes', coalesce((select jsonb_agg(episode order by episode)
                                from crawlit.episode_likes
                                where book_slug = p_book and device_id = p_device), '[]'::jsonb)
  );
$$;

create or replace function public.crawlit_post_comment(p_book text, p_episode integer, p_name text, p_body text, p_device uuid, p_website text default '')
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  v_name text := btrim(coalesce(p_name, ''));
  v_body text := btrim(coalesce(p_body, ''));
  v_row crawlit.comments;
begin
  -- honeypot: real readers leave it empty; bots fill it. Pretend it worked.
  if coalesce(p_website, '') <> '' then return jsonb_build_object('ok', true); end if;
  if p_device is null then return jsonb_build_object('ok', false, 'error', 'bad_request'); end if;
  if char_length(v_name) < 1 or char_length(v_name) > 40 then
    return jsonb_build_object('ok', false, 'error', 'name_required');
  end if;
  if char_length(v_body) < 1 or char_length(v_body) > 1000 then
    return jsonb_build_object('ok', false, 'error', 'comment_length');
  end if;
  if p_episode is not null and (p_episode < 1 or p_episode > 9999) then
    return jsonb_build_object('ok', false, 'error', 'bad_request');
  end if;
  if not exists (select 1 from crawlit.books where slug = p_book) then
    return jsonb_build_object('ok', false, 'error', 'unknown_book');
  end if;
  -- rate limits: 5 per device and 200 per site, per 10 minutes
  if (select count(*) from crawlit.comments
       where device_id = p_device and created_at > now() - interval '10 minutes') >= 5 then
    return jsonb_build_object('ok', false, 'error', 'slow_down');
  end if;
  if (select count(*) from crawlit.comments
       where created_at > now() - interval '10 minutes') >= 200 then
    return jsonb_build_object('ok', false, 'error', 'busy');
  end if;
  insert into crawlit.comments (book_slug, episode, device_id, reader_name, body)
  values (p_book, p_episode, p_device, v_name, v_body)
  returning * into v_row;
  return jsonb_build_object('ok', true, 'comment', jsonb_build_object(
    'id', v_row.id, 'reader_name', v_row.reader_name, 'body', v_row.body, 'created_at', v_row.created_at));
end;
$$;

create or replace function public.crawlit_rate_book(p_book text, p_name text, p_stars integer, p_device uuid)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  v_name text := btrim(coalesce(p_name, ''));
begin
  if p_device is null then return jsonb_build_object('ok', false, 'error', 'bad_request'); end if;
  if char_length(v_name) < 1 or char_length(v_name) > 40 then
    return jsonb_build_object('ok', false, 'error', 'name_required');
  end if;
  if p_stars is null or p_stars < 1 or p_stars > 5 then
    return jsonb_build_object('ok', false, 'error', 'bad_request');
  end if;
  if not exists (select 1 from crawlit.books where slug = p_book) then
    return jsonb_build_object('ok', false, 'error', 'unknown_book');
  end if;
  insert into crawlit.ratings (book_slug, device_id, reader_name, stars)
  values (p_book, p_device, v_name, p_stars)
  on conflict (book_slug, device_id)
  do update set stars = excluded.stars, reader_name = excluded.reader_name, updated_at = now();
  return jsonb_build_object('ok', true,
    'rating_avg', (select round(avg(stars)::numeric, 1) from crawlit.ratings where book_slug = p_book),
    'rating_count', (select count(*) from crawlit.ratings where book_slug = p_book));
end;
$$;

create or replace function public.crawlit_toggle_like(p_book text, p_episode integer, p_device uuid)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  v_liked boolean;
begin
  if p_device is null or p_episode is null or p_episode < 1 or p_episode > 9999 then
    return jsonb_build_object('ok', false, 'error', 'bad_request');
  end if;
  if not exists (select 1 from crawlit.books where slug = p_book) then
    return jsonb_build_object('ok', false, 'error', 'unknown_book');
  end if;
  delete from crawlit.episode_likes
   where book_slug = p_book and episode = p_episode and device_id = p_device;
  if found then
    v_liked := false;
  else
    insert into crawlit.episode_likes (book_slug, episode, device_id) values (p_book, p_episode, p_device);
    v_liked := true;
  end if;
  return jsonb_build_object('ok', true, 'liked', v_liked,
    'likes', (select count(*) from crawlit.episode_likes where book_slug = p_book and episode = p_episode));
end;
$$;

do $$
declare f text;
begin
  for f in select p.oid::regprocedure::text from pg_proc p join pg_namespace n on n.oid = p.pronamespace
           where n.nspname = 'public' and p.proname like 'crawlit\_%' loop
    execute format('revoke execute on function %s from public', f);
    execute format('grant execute on function %s to anon, authenticated', f);
  end loop;
end $$;
