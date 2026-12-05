-- 15.2: Gift Drop costs 4 Rubium (was 3). The server only uses the cost to order cards, but it should match the game.
update public.rb_rr_catalog set cost = 4 where cid = 'gift_drop';
