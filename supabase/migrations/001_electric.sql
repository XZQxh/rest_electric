begin;
-- One private household per project. Only the SQL administrator assigns roles.
create table public.electric_accounts (
  uid uuid primary key references auth.users(id) on delete cascade,
  kind text not null check (kind in ('writer','viewer'))
);
create table public.electric_days (
  day date primary key,
  used integer not null check (used >= 0),
  recharge integer not null check (recharge >= 0),
  balance integer,
  flags text[] not null,
  samples jsonb not null check (jsonb_typeof(samples)='array'),
  revision text not null
);
create table public.electric_corrections (
  day date primary key references public.electric_days(day),
  amount integer not null check (amount >= 0)
);
alter table public.electric_accounts enable row level security;
alter table public.electric_days enable row level security;
alter table public.electric_corrections enable row level security;
revoke all on public.electric_accounts,public.electric_days,public.electric_corrections from public, anon, authenticated;
grant select on public.electric_accounts to authenticated;
grant select,insert,update on public.electric_days to authenticated;
grant select,insert,update,delete on public.electric_corrections to authenticated;
create policy own_role on public.electric_accounts for select to authenticated using (uid = (select auth.uid()));
create function public.electric_role() returns text language sql stable security invoker
set search_path = '' as $$
  select kind from public.electric_accounts where uid = auth.uid()
$$;
create policy read_days on public.electric_days for select to authenticated
  using ((select public.electric_role()) in ('viewer','writer'));
create policy insert_days on public.electric_days for insert to authenticated
  with check ((select public.electric_role()) = 'writer');
create policy update_days on public.electric_days for update to authenticated
  using ((select public.electric_role()) = 'writer')
  with check ((select public.electric_role()) = 'writer');
create policy edit_amount on public.electric_corrections for all to authenticated
  using ((select public.electric_role()) = 'viewer')
  with check ((select public.electric_role()) = 'viewer' and exists (
    select 1 from public.electric_days d where d.day=electric_corrections.day
      and d.used + electric_corrections.amount::bigint >= d.recharge
  ));

create function public.electric_report(first_day date, last_day date, clean boolean)
returns jsonb language sql stable security invoker set search_path = '' as $$
with days as (
  select d.day, d.balance, d.flags, d.samples, d.recharge as estimated,
         c.amount as correction, coalesce(c.amount,d.recharge) as recharge,
         d.used::bigint + coalesce(c.amount,d.recharge) - d.recharge as used,
         extract(isodow from d.day)>5 as weekend,
         not clean or cardinality(d.flags)=0 as included
  from public.electric_days d left join public.electric_corrections c using(day)
  where d.day between first_day and last_day
), points as (
  select day, included, (s->>0)::timestamptz as t, (s->>1)::integer as b
  from days cross join lateral jsonb_array_elements(samples) s
), spans as (
  select *, lag(t) over w as prev, lag(b) over w - b as drop_cents,
         lag(included) over w as prev_ok from points window w as (order by t)
), rates as (
  select extract(hour from prev at time zone 'Asia/Shanghai') as h,
         extract(hour from t at time zone 'Asia/Shanghai') as finish,
         extract(epoch from t-prev)/3600 as hours, drop_cents
  from spans where included and prev_ok and drop_cents>0
), profile as (
  select h, count(*) as n, percentile_cont(0.5) within group (order by drop_cents/hours/100) as rate
  from rates where (h in (8,10,12,14,16,18,20) and finish=h+2 and hours between 1.5 and 2.5)
    or (h=22 and finish=8 and hours between 9 and 11)
  group by h
)
select jsonb_build_object(
  'days',(select jsonb_agg(days order by day) from days),
  'profile',(select jsonb_agg(profile order by h) from profile),
  'used',sum(used), 'recharge',sum(recharge),
  'weekday',avg(used) filter(where included and not weekend),
  'weekend',avg(used) filter(where included and weekend),
  'nw',count(*) filter(where included and not weekend),
  'ne',count(*) filter(where included and weekend)
) from days
$$;
revoke execute on function public.electric_role(), public.electric_report(date,date,boolean) from public,anon;
grant execute on function public.electric_role(), public.electric_report(date,date,boolean) to authenticated;
commit;
