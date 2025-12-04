-- Create storage bucket `product-images` if it does not exist and add public-read, authenticated write/update/delete policies

-- Create bucket (id and name must match). Public allows unauthenticated read via public URL.
insert into storage.buckets (id, name, public)
select 'product-images', 'product-images', true
where not exists (
  select 1 from storage.buckets where id = 'product-images'
);

-- Policies on storage.objects scoped to this bucket
drop policy if exists "Public read for product-images" on storage.objects;
create policy "Public read for product-images"
  on storage.objects for select
  to anon, authenticated
  using (bucket_id = 'product-images');

drop policy if exists "Authenticated insert for product-images" on storage.objects;
create policy "Authenticated insert for product-images"
  on storage.objects for insert
  to authenticated
  with check (bucket_id = 'product-images');

drop policy if exists "Authenticated update for product-images" on storage.objects;
create policy "Authenticated update for product-images"
  on storage.objects for update
  to authenticated
  using (bucket_id = 'product-images')
  with check (bucket_id = 'product-images');

drop policy if exists "Authenticated delete for product-images" on storage.objects;
create policy "Authenticated delete for product-images"
  on storage.objects for delete
  to authenticated
  using (bucket_id = 'product-images');



