-- Ensure proper RLS policies exist for inserting/updating order_items

-- Allow selecting order_items when the parent order belongs to the user
drop policy if exists order_items_select_own on public.order_items;
create policy order_items_select_own
  on public.order_items
  for select
  to authenticated
  using (exists (
    select 1 from public.orders o
    where o.id = order_id and o.user_id = auth.uid()
  ));

-- Allow inserting order_items when the parent order belongs to the user
drop policy if exists order_items_insert_own on public.order_items;
create policy order_items_insert_own
  on public.order_items
  for insert
  to authenticated
  with check (exists (
    select 1 from public.orders o
    where o.id = order_id and o.user_id = auth.uid()
  ));

-- Allow updating order_items when the parent order belongs to the user
drop policy if exists order_items_update_own on public.order_items;
create policy order_items_update_own
  on public.order_items
  for update
  to authenticated
  using (exists (
    select 1 from public.orders o
    where o.id = order_id and o.user_id = auth.uid()
  ))
  with check (exists (
    select 1 from public.orders o
    where o.id = order_id and o.user_id = auth.uid()
  ));




