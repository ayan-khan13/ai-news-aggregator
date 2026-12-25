create table if not exists sources(
 name text primary key, feed text, checked timestamptz, success timestamptz, error text
);
create table if not exists stories(id bigint generated always as identity primary key);
create table if not exists articles(
 id bigint generated always as identity primary key,
 source text references sources, guid text, url text unique, title text, body text,
 published timestamptz, collected timestamptz default now(), topic text,
 story bigint references stories, status text default 'new',
 unique(source,guid)
);
create table if not exists summaries(
 article bigint primary key references articles, content jsonb, basis text, model text
);
create table if not exists attempts(
 id bigint generated always as identity primary key, started timestamptz default now(),
 reserved int, actual int, blocked_until timestamptz
);
create table if not exists visits(client text, started timestamptz default now());
create table if not exists refresh(id int primary key, started timestamptz, success timestamptz, message text);
insert into refresh(id) values (1) on conflict do nothing;
create index if not exists attempts_time on attempts(started);
create index if not exists visits_time on visits(started);
create index if not exists article_date on articles(published);
do $$
declare t text;
begin
  foreach t in array array['articles','sources','stories','attempts','visits','summaries','refresh'] loop
    execute format('alter table %I enable row level security',t);
  end loop;
end $$;

