-- OPTIONAL, irreversible: removes the leftover R-Extraction server tables and functions (the client no longer uses them).
do $$
declare r record;
begin
    for r in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace
             where n.nspname = 'public' and p.proname like 'rb\_ext\_%' loop
        execute 'drop function if exists ' || r.sig || ' cascade';
    end loop;
    for r in select tablename from pg_tables where schemaname = 'public' and tablename like 'rb\_ext\_%' loop
        execute format('drop table if exists public.%I cascade', r.tablename);
    end loop;
end $$;
