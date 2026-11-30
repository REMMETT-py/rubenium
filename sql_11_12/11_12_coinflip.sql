-- 11.12: no more bot Coinflip lobbies. The bots no longer open games of their own (and the ones open now, that
-- nobody joined, close). Calling a bot into YOUR game still works (rb_flip_vs_bot is unchanged). Safe to run twice.
insert into public.rb_config (key, value) values ('bot_flips_min', 0), ('bot_flips_max', 0)
on conflict (key) do update set value = excluded.value;

do $$
declare f public.rb_flips%rowtype;
begin
    for f in select * from public.rb_flips where bot_side = 'a' and not admin_offer and state = 'open' and b is null for update loop
        perform public.rb_flip_free(f, 'admin');
    end loop;
end $$;
