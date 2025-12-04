-- RLS policies for fashion store app
-- Safe to re-run: drops existing policies if they exist

-- PRODUCTS: public read
drop policy if exists products_select_public on public.products;
create policy products_select_public
  on public.products
  for select
  to anon, authenticated
  using (is_active is true);

-- CATEGORIES: public read
drop policy if exists categories_select_public on public.categories;
create policy categories_select_public
  on public.categories
  for select
  to anon, authenticated
  using (true);

-- PRODUCT_VARIANTS: public read
drop policy if exists product_variants_select_public on public.product_variants;
create policy product_variants_select_public
  on public.product_variants
  for select
  to anon, authenticated
  using (true);

-- PROFILES: user can read/update their own; upsert own id
drop policy if exists profiles_select_own on public.profiles;
create policy profiles_select_own
  on public.profiles
  for select
  to authenticated
  using (id = auth.uid());

drop policy if exists profiles_upsert_own on public.profiles;
create policy profiles_upsert_own
  on public.profiles
  for insert
  to authenticated
  with check (id = auth.uid());

drop policy if exists profiles_update_own on public.profiles;
create policy profiles_update_own
  on public.profiles
  for update
  to authenticated
  using (id = auth.uid())
  with check (id = auth.uid());

-- CART_ITEMS: user CRUD only their own rows
drop policy if exists cart_items_select_own on public.cart_items;
create policy cart_items_select_own
  on public.cart_items
  for select
  to authenticated
  using (user_id = auth.uid());

drop policy if exists cart_items_insert_own on public.cart_items;
create policy cart_items_insert_own
  on public.cart_items
  for insert
  to authenticated
  with check (user_id = auth.uid());

drop policy if exists cart_items_update_own on public.cart_items;
create policy cart_items_update_own
  on public.cart_items
  for update
  to authenticated
  using (user_id = auth.uid())
  with check (user_id = auth.uid());

drop policy if exists cart_items_delete_own on public.cart_items;
create policy cart_items_delete_own
  on public.cart_items
  for delete
  to authenticated
  using (user_id = auth.uid());

-- Unique index to prevent duplicate cart lines (handles null variant_id)
do $$ begin
  create unique index if not exists cart_items_unique_line
    on public.cart_items (user_id, product_id, coalesce(variant_id, '00000000-0000-0000-0000-000000000000'::uuid));
exception when others then null; end $$;

-- WISHLIST_ITEMS: user CRUD only their own rows
drop policy if exists wishlist_items_select_own on public.wishlist_items;
create policy wishlist_items_select_own
  on public.wishlist_items
  for select
  to authenticated
  using (user_id = auth.uid());

drop policy if exists wishlist_items_insert_own on public.wishlist_items;
create policy wishlist_items_insert_own
  on public.wishlist_items
  for insert
  to authenticated
  with check (user_id = auth.uid());

drop policy if exists wishlist_items_delete_own on public.wishlist_items;
create policy wishlist_items_delete_own
  on public.wishlist_items
  for delete
  to authenticated
  using (user_id = auth.uid());

-- Unique constraint per user/product in wishlist
do $$ begin
  create unique index if not exists wishlist_unique_per_user_product
    on public.wishlist_items (user_id, product_id);
exception when others then null; end $$;

-- ORDERS: user CRUD only their own orders
drop policy if exists orders_select_own on public.orders;
create policy orders_select_own
  on public.orders
  for select
  to authenticated
  using (user_id = auth.uid());

drop policy if exists orders_insert_own on public.orders;
create policy orders_insert_own
  on public.orders
  for insert
  to authenticated
  with check (user_id = auth.uid());

drop policy if exists orders_update_own on public.orders;
create policy orders_update_own
  on public.orders
  for update
  to authenticated
  using (user_id = auth.uid())
  with check (user_id = auth.uid());

-- ORDER_ITEMS: allowed if the parent order belongs to the user
drop policy if exists order_items_select_own on public.order_items;
create policy order_items_select_own
  on public.order_items
  for select
  to authenticated
  using (exists (
    select 1 from public.orders o
    where o.id = order_id and o.user_id = auth.uid()
  ));

drop policy if exists order_items_insert_own on public.order_items;
create policy order_items_insert_own
  on public.order_items
  for insert
  to authenticated
  with check (exists (
    select 1 from public.orders o
    where o.id = order_id and o.user_id = auth.uid()
  ));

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

-- PRODUCT_INTERACTIONS: allow insert for authenticated users; allow anon via session_id; read back own by user or session
drop policy if exists product_interactions_insert_any on public.product_interactions;
create policy product_interactions_insert_any
  on public.product_interactions
  for insert
  to anon, authenticated
  with check (
    (user_id is null and session_id is not null) or
    (user_id = auth.uid())
  );

drop policy if exists product_interactions_select_own_or_session on public.product_interactions;
create policy product_interactions_select_own_or_session
  on public.product_interactions
  for select
  to anon, authenticated
  using (
    (user_id = auth.uid()) or (session_id is not null)
  );


