-- LOCAL TEST ONLY: runs a statement and checks it fails with the expected message.
create or replace function public.rb_test_expect(q text, want text) returns void language plpgsql as $$
declare ok boolean := false;
begin
    begin
        execute q;
    exception when others then
        if sqlerrm like '%' || want || '%' then ok := true;
        else raise exception 'wrong error for [%]: got "%", wanted "%"', left(q, 60), sqlerrm, want; end if;
    end;
    if not ok then raise exception 'no error for [%] (wanted %)', left(q, 60), want; end if;
end $$;

create or replace function public.rb_test_check(cond boolean, msg text) returns void language plpgsql as $$
begin
    if cond is not true then raise exception 'FAILED: %', msg; end if;
    raise notice 'ok: %', msg;
end $$;
