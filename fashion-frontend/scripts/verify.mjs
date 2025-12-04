// Verification script: checks seeded data and smokes an order create using a test user
// Requires SUPABASE_SERVICE_ROLE_KEY in key.txt or env. Uses anon key for user auth.

import { createClient } from '@supabase/supabase-js';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const SUPABASE_URL = process.env.SUPABASE_URL || 'https://ewebogkmqavqoxloyefq.supabase.co';
let SERVICE_KEY = process.env.SUPABASE_SERVICE_ROLE_KEY || '';
if (!SERVICE_KEY) {
  try {
    const keyPath = path.resolve(__dirname, '..', 'key.txt');
    if (fs.existsSync(keyPath)) {
      const raw = fs.readFileSync(keyPath, 'utf-8');
      const line = raw.split(/\r?\n/).map((l) => l.trim()).find(Boolean) || '';
      SERVICE_KEY = line.includes('=') ? line.split('=', 2)[1] : line;
    }
  } catch {}
}
if (!SERVICE_KEY) {
  console.error('Missing SUPABASE_SERVICE_ROLE_KEY');
  process.exit(1);
}

// From src/integrations/supabase/client.ts
const ANON_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImV3ZWJvZ2ttcWF2cW94bG95ZWZxIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NTE4NzUyODUsImV4cCI6MjA2NzQ1MTI4NX0.9wLHroNoDCb1661wXntfIH6h3plNDrN5zLLdpyd3wV0';

const admin = createClient(SUPABASE_URL, SERVICE_KEY);
const userClient = createClient(SUPABASE_URL, ANON_KEY);

async function ensureTestUser() {
  const email = `seed_tester_${Date.now()}@seed.local`;
  const password = 'Test1234!';
  const { data, error } = await admin.auth.admin.createUser({
    email,
    password,
    email_confirm: true,
  });
  if (error) throw error;
  return { email, password, id: data.user.id };
}

async function signIn(email, password) {
  const { data, error } = await userClient.auth.signInWithPassword({ email, password });
  if (error) throw error;
  return data.session;
}

async function counts() {
  const { count: prodCount, error: e1 } = await userClient.from('products').select('*', { count: 'exact', head: true });
  if (e1) throw e1;
  const { count: varCount, error: e2 } = await userClient.from('product_variants').select('*', { count: 'exact', head: true });
  if (e2) throw e2;
  console.log(`Products: ${prodCount}, Variants: ${varCount}`);
}

async function smokeOrder(userId) {
  // Pick two products and variants
  const { data: products, error: pErr } = await userClient
    .from('products')
    .select('id, price')
    .limit(2);
  if (pErr) throw pErr;
  if (!products || products.length === 0) throw new Error('No products');

  const items = [];
  for (const p of products) {
    const { data: variants } = await userClient
      .from('product_variants')
      .select('id, price_adjustment')
      .eq('product_id', p.id)
      .limit(1);
    const variant = variants && variants[0];
    const unit = (p.price || 0) + (variant?.price_adjustment || 0);
    items.push({ product_id: p.id, variant_id: variant?.id || null, quantity: 1, unit_price: unit, total_price: unit });
  }
  const subtotal = items.reduce((a, b) => a + b.unit_price * b.quantity, 0);
  const shipping = subtotal > 200 ? 0 : 15;
  const tax = Math.round(subtotal * 0.08 * 100) / 100;
  const total = subtotal + shipping + tax;

  const { data: orderNo, error: onErr } = await userClient.rpc('generate_order_number');
  if (onErr) throw onErr;
  const { data: order, error: oErr } = await userClient
    .from('orders')
    .insert({
      user_id: userId,
      order_number: orderNo,
      status: 'pending',
      payment_status: 'pending',
      subtotal,
      shipping_amount: shipping,
      tax_amount: tax,
      total_amount: total,
      shipping_address: { firstName: 'Test', lastName: 'User', street: '123 Test St', city: 'Testville', state: 'TS', zip: '00000', country: 'US' },
      billing_address: { firstName: 'Test', lastName: 'User', street: '123 Test St', city: 'Testville', state: 'TS', zip: '00000', country: 'US' },
    })
    .select()
    .single();
  if (oErr) throw oErr;

  const { error: oiErr } = await userClient.from('order_items').insert(
    items.map((it) => ({
      order_id: order.id,
      product_id: it.product_id,
      variant_id: it.variant_id,
      quantity: it.quantity,
      unit_price: it.unit_price,
      total_price: it.total_price,
    }))
  );
  if (oiErr) throw oiErr;
  console.log(`Created order ${order.order_number} with ${items.length} items`);
}

async function main() {
  await counts();
  const u = await ensureTestUser();
  await signIn(u.email, u.password);
  await smokeOrder(u.id);
  console.log('Verification completed.');
}

main().catch((e) => {
  console.error('Verify failed:', e);
  process.exit(1);
});



