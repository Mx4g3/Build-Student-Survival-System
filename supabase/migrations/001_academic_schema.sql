-- User-scoped academic data. All relations are tenant-bound and enforced by RLS.
create extension if not exists pgcrypto;

create table if not exists public.profiles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  display_name text not null default '',
  created_at timestamptz not null default now()
);
create table if not exists public.subjects (
  id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users(id) on delete cascade,
  name text not null, code text not null, instructor text, units numeric(4,1) not null default 3 check(units > 0),
  created_at timestamptz not null default now(), unique(user_id, code), unique(id,user_id)
);
create table if not exists public.tasks (
  id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users(id) on delete cascade,
  subject_id uuid, title text not null, description text, due_date date,
  status text not null default 'pending' check(status in ('pending','in progress','completed')),
  priority text not null default 'normal' check(priority in ('low','normal','high')),
  category text, created_at timestamptz not null default now(),
  foreign key(subject_id,user_id) references public.subjects(id,user_id) on delete set null (subject_id), unique(id,user_id)
);
create table if not exists public.examinations (
  id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users(id) on delete cascade,
  subject_id uuid, title text not null, exam_type text not null default 'Exam', exam_date date not null, location text,
  created_at timestamptz not null default now(), foreign key(subject_id,user_id) references public.subjects(id,user_id) on delete set null (subject_id), unique(id,user_id)
);
create table if not exists public.assessments (
  id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users(id) on delete cascade,
  subject_id uuid, title text not null, assessment_type text not null default 'Quiz', score numeric(7,2) not null check(score>=0),
  max_score numeric(7,2) not null check(max_score>0), weight numeric(5,2) not null check(weight>=0 and weight<=100), assessed_on date,
  created_at timestamptz not null default now(), foreign key(subject_id,user_id) references public.subjects(id,user_id) on delete set null (subject_id), unique(id,user_id)
);
create table if not exists public.activity_history (
  id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users(id) on delete cascade,
  action text not null, details text, created_at timestamptz not null default now()
);
create table if not exists public.demo_reset_log (
  id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users(id) on delete cascade,
  reset_at timestamptz not null default now()
);

do $$ declare t text; begin
  foreach t in array array['profiles','subjects','tasks','examinations','assessments','activity_history','demo_reset_log'] loop
    execute format('alter table public.%I enable row level security',t);
    execute format('drop policy if exists owner_all on public.%I',t);
    execute format('create policy owner_all on public.%I for all to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id)',t);
  end loop;
end $$;

-- Reset is invoker scoped, bound to the configured UUID, and serialized per account.
create or replace function public.reset_demo_data() returns jsonb
language plpgsql security invoker set search_path = public, pg_temp as $$
declare demo_id uuid; lock_key bigint; subject_ids uuid[]; inserted integer := 0;
begin
  demo_id := nullif(current_setting('app.demo_account_user_id', true), '')::uuid;
  if demo_id is null or auth.uid() is null or auth.uid() <> demo_id
     or nullif(current_setting('request.headers', true)::jsonb ->> 'x-demo-account-user-id','') is distinct from demo_id::text then
    raise exception 'evaluator account required' using errcode='42501';
  end if;
  lock_key := hashtextextended(demo_id::text || ':demo-reset',0);
  if not pg_try_advisory_xact_lock(lock_key) then raise exception 'reset already in progress' using errcode='55P03'; end if;
  delete from public.activity_history where user_id=demo_id;
  delete from public.assessments where user_id=demo_id;
  delete from public.examinations where user_id=demo_id;
  delete from public.tasks where user_id=demo_id;
  delete from public.subjects where user_id=demo_id;
  insert into public.subjects(user_id,name,code,instructor,units) values
    (demo_id,'Foundations of Psychology','PSY 101','Dr. Elena Reyes',3),
    (demo_id,'Data and Society','SOC 214','Prof. Marcus Lim',3),
    (demo_id,'Academic Writing','ENG 102','Dr. Ana Santos',2),
    (demo_id,'Applied Statistics','MATH 208','Prof. J. Navarro',4);
  select array_agg(id order by code) into subject_ids from public.subjects where user_id=demo_id;
  insert into public.tasks(user_id,subject_id,title,description,due_date,status,priority,category) values
    (demo_id,subject_ids[1],'Literature review outline','Organize five peer-reviewed sources',current_date-3,'pending','high','Writing'),
    (demo_id,subject_ids[2],'Policy brief draft','Draft the evidence and recommendations',current_date-1,'in progress','high','Project'),
    (demo_id,subject_ids[3],'Peer review response','Respond to two classmates',current_date-5,'pending','normal','Participation'),
    (demo_id,subject_ids[4],'Problem set 4','Confidence intervals and sampling',current_date+1,'pending','high','Homework'),
    (demo_id,subject_ids[1],'Chapter 7 reading notes','Memory and cognition',current_date+2,'in progress','normal','Reading'),
    (demo_id,subject_ids[2],'Interview reflection','Summarize field interview',current_date+3,'pending','low','Reflection'),
    (demo_id,subject_ids[3],'Annotated bibliography','Finalize citation notes',current_date+5,'completed','normal','Writing'),
    (demo_id,subject_ids[4],'Statistics lab report','Report results with visualizations',current_date+6,'in progress','high','Lab'),
    (demo_id,subject_ids[1],'Research ethics quiz','Review consent and research ethics',current_date+8,'pending','normal','Quiz'),
    (demo_id,subject_ids[2],'Group presentation slides','Share draft with the group',current_date+10,'pending','low','Presentation'),
    (demo_id,subject_ids[3],'Essay revision','Apply instructor feedback',current_date+12,'completed','high','Writing'),
    (demo_id,subject_ids[4],'Exam formula sheet','Prepare one-page reference',current_date+14,'pending','normal','Exam prep');
  insert into public.examinations(user_id,subject_id,title,exam_type,exam_date,location) values
    (demo_id,subject_ids[1],'Psychology Midterm','Midterm',current_date+4,'Room B204'),
    (demo_id,subject_ids[2],'Society and Policy Quiz','Quiz',current_date+7,'Online'),
    (demo_id,subject_ids[3],'Writing Portfolio Review','Portfolio',current_date+11,'Writing Center'),
    (demo_id,subject_ids[4],'Statistics Practical','Practical exam',current_date+16,'Lab 3'),
    (demo_id,subject_ids[1],'Cumulative Final','Final exam',current_date+32,'Auditorium');
  insert into public.assessments(user_id,subject_id,title,assessment_type,score,max_score,weight,assessed_on) values
    (demo_id,subject_ids[1],'Research ethics check','Quiz',18,20,10,current_date-14),
    (demo_id,subject_ids[1],'Observation journal','Journal',43,50,15,current_date-10),
    (demo_id,subject_ids[1],'Concept application','Assignment',27,30,20,current_date-6),
    (demo_id,subject_ids[2],'Policy reading check','Quiz',16,20,10,current_date-13),
    (demo_id,subject_ids[2],'Field interview memo','Memo',38,45,15,current_date-8),
    (demo_id,subject_ids[2],'Evidence map','Project',44,50,20,current_date-4),
    (demo_id,subject_ids[3],'Thesis workshop','Workshop',19,20,10,current_date-15),
    (demo_id,subject_ids[3],'Source synthesis','Essay',41,50,20,current_date-9),
    (demo_id,subject_ids[4],'Sampling quiz','Quiz',17,20,10,current_date-12),
    (demo_id,subject_ids[4],'Data interpretation lab','Lab',36,40,20,current_date-7),
    (demo_id,subject_ids[4],'Modeling problem set','Homework',45,50,20,current_date-3),
    (demo_id,subject_ids[3],'Revision reflection','Reflection',9,10,10,current_date-1);
  insert into public.activity_history(user_id,action,details,created_at) values
    (demo_id,'Created task','Literature review outline',now()-interval '8 days'),
    (demo_id,'Completed task','Annotated bibliography',now()-interval '3 days'),
    (demo_id,'Created assessment','Modeling problem set',now()-interval '2 days'),
    (demo_id,'Completed task','Essay revision',now()-interval '1 day');
  insert into public.demo_reset_log(user_id) values(demo_id);
  return jsonb_build_object('ok',true,'account_id',demo_id,'subjects',4,'tasks',12,'examinations',5,'assessments',12);
end $$;
revoke all on function public.reset_demo_data() from public, anon;
grant execute on function public.reset_demo_data() to authenticated;
