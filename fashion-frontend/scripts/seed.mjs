// Seed script to clean data, upload images to Storage, insert products and variants
// Requires environment variables: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { createClient } from '@supabase/supabase-js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const SUPABASE_URL = process.env.SUPABASE_URL || 'https://ewebogkmqavqoxloyefq.supabase.co';
let SUPABASE_SERVICE_ROLE_KEY = process.env.SUPABASE_SERVICE_ROLE_KEY || '';
// Fallback: try to read a local key.txt at repo root; supports either raw key or SUPABASE_SERVICE_ROLE_KEY=...
if (!SUPABASE_SERVICE_ROLE_KEY) {
  try {
    const keyPath = path.resolve(__dirname, '..', 'key.txt');
    if (fs.existsSync(keyPath)) {
      const raw = fs.readFileSync(keyPath, 'utf-8');
      const lines = raw
        .split(/\r?\n/)
        .map((l) => l.trim())
        .filter(Boolean);
      for (const line of lines) {
        if (line.startsWith('SUPABASE_SERVICE_ROLE_KEY=')) {
          SUPABASE_SERVICE_ROLE_KEY = line.split('=', 2)[1]?.trim() || '';
          break;
        }
        // If it's just the key on a single line
        if (!line.includes('=') && line.length > 40) {
          SUPABASE_SERVICE_ROLE_KEY = line;
          break;
        }
      }
    }
  } catch (_) {
    // ignore, will error below if still missing
  }
}
const BUCKET = 'product-images';

if (!SUPABASE_SERVICE_ROLE_KEY) {
  console.error('Missing SUPABASE_SERVICE_ROLE_KEY. Set it in your environment and rerun.');
  process.exit(1);
}

const supabase = createClient(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY);

function parseMarkdownTable(mdText) {
  const lines = mdText.split(/\r?\n/);
  const tableLines = lines.filter((l) => l.trim().startsWith('|'));
  if (tableLines.length < 3) return [];
  // header = tableLines[0], separator = tableLines[1]
  const dataLines = tableLines.slice(2);
  const rows = [];
  for (const line of dataLines) {
    const raw = line.trim();
    if (!raw || raw === '|') continue;
    const cols = raw
      .slice(1, raw.endsWith('|') ? -1 : undefined)
      .split('|')
      .map((c) => c.trim());
    if (cols.length < 11) continue;
    const [
      name,
      slug,
      categorySlug,
      shortDescription,
      priceStr,
      compareAtStr,
      featuredStr,
      inventoryStr,
      sku,
      tagsStr,
      imagePrompt,
    ] = cols;
    rows.push({
      name,
      slug,
      categorySlug,
      shortDescription,
      price: Number(priceStr || 0),
      compareAtPrice: Number(compareAtStr || 0) || null,
      featured: /true/i.test(featuredStr || ''),
      inventory: Number(inventoryStr || 0),
      sku,
      tags: (tagsStr || '')
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean),
      imagePrompt,
    });
  }
  return rows;
}

function parseCsvLine(line) {
  const result = [];
  let current = '';
  let inQuotes = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        current += '"';
        i++;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === ',' && !inQuotes) {
      result.push(current);
      current = '';
    } else {
      current += ch;
    }
  }
  result.push(current);
  return result.map((s) => s.trim());
}

function parseCsv(text) {
  const lines = text.split(/\r?\n/).filter(Boolean);
  if (lines.length === 0) return [];
  const header = parseCsvLine(lines[0]);
  const rows = [];
  for (let i = 1; i < lines.length; i++) {
    const cols = parseCsvLine(lines[i]);
    if (cols.length !== header.length) continue;
    const row = {};
    for (let j = 0; j < header.length; j++) {
      row[header[j]] = cols[j];
    }
    rows.push(row);
  }
  return rows;
}

async function deleteAllFromTable(table) {
  // Delete all rows by applying a trivial filter on id (ensures PostgREST requires filter)
  const { error } = await supabase.from(table).delete().neq('id', '00000000-0000-0000-0000-000000000000');
  if (error) throw error;
}

async function cleanDatabase() {
  // Child -> parent order
  const tables = [
    'cart_items',
    'wishlist_items',
    'order_items',
    'orders',
    'product_interactions',
    'product_variants',
    'products',
  ];
  for (const t of tables) {
    await deleteAllFromTable(t);
  }
}

async function listAllObjects(prefix = '') {
  const pageSize = 100;
  const objects = [];
  let offset = 0;
  while (true) {
    const { data, error } = await supabase.storage.from(BUCKET).list(prefix, {
      limit: pageSize,
      offset,
      sortBy: { column: 'name', order: 'asc' },
    });
    if (error) throw error;
    if (!data || data.length === 0) break;
    for (const item of data) {
      const fullPath = prefix ? `${prefix}/${item.name}` : item.name;
      if (item.id) {
        // file
        objects.push(fullPath);
      } else {
        // folder; recurse
        const nested = await listAllObjects(fullPath);
        objects.push(...nested);
      }
    }
    if (data.length < pageSize) break;
    offset += data.length;
  }
  return objects;
}

async function cleanBucket() {
  // Ensure bucket exists (migration should have created it)
  // Remove all objects if any
  const objects = await listAllObjects('');
  if (objects.length === 0) return;
  // Supabase remove accepts array of paths, remove in chunks
  const chunkSize = 100;
  for (let i = 0; i < objects.length; i += chunkSize) {
    const chunk = objects.slice(i, i + chunkSize);
    const { error } = await supabase.storage.from(BUCKET).remove(chunk);
    if (error) throw error;
  }
}

function mimeFromExt(p) {
  const ext = path.extname(p).toLowerCase();
  if (ext === '.png') return 'image/png';
  if (ext === '.jpg' || ext === '.jpeg') return 'image/jpeg';
  if (ext === '.webp') return 'image/webp';
  return 'application/octet-stream';
}

async function uploadIfPresent(localRelPath, destPath) {
  if (!localRelPath) return null;
  const abs = path.resolve(__dirname, '..', 'bundle', localRelPath);
  if (!fs.existsSync(abs)) return null;
  const file = fs.readFileSync(abs);
  const contentType = mimeFromExt(abs);
  const { error } = await supabase.storage.from(BUCKET).upload(destPath, file, {
    contentType,
    upsert: true,
  });
  if (error) throw error;
  const { data } = supabase.storage.from(BUCKET).getPublicUrl(destPath);
  return data.publicUrl;
}

function distributeInventory(total) {
  const sizes = ['XS', 'S', 'M', 'L', 'XL'];
  const weights = [0.15, 0.25, 0.3, 0.2, 0.1];
  const raw = weights.map((w) => Math.floor(total * w));
  let assigned = raw.reduce((a, b) => a + b, 0);
  let left = Math.max(0, total - assigned);
  let i = 1; // distribute to S, then M, then L, then XS, then XL
  const order = [1, 2, 3, 0, 4];
  while (left > 0) {
    const idx = order[(i - 1) % order.length];
    raw[idx] += 1;
    left -= 1;
    i += 1;
  }
  return sizes.map((size, idx) => ({ name: 'Size', value: size, inventory: raw[idx] }));
}

async function main() {
  const args = process.argv.slice(2);
  const cleanOnly = args.includes('--clean-only');

  console.log('Cleaning database tables...');
  await cleanDatabase();
  console.log('Cleaning storage bucket...');
  await cleanBucket();
  if (cleanOnly) {
    console.log('Clean completed (--clean-only).');
    return;
  }

  // Load sources
  const mdPath = path.resolve(__dirname, '..', 'PRODUCTS_SEED.md');
  const csvPath = path.resolve(__dirname, '..', 'bundle', 'products_images.csv');
  const mdText = fs.readFileSync(mdPath, 'utf-8');
  const csvText = fs.readFileSync(csvPath, 'utf-8');
  const productsSeed = parseMarkdownTable(mdText);
  const imagesRows = parseCsv(csvText);
  const slugToImages = new Map();
  for (const r of imagesRows) {
    slugToImages.set(r.slug, {
      original_path: r.original_path || null,
      on_figure_path: r.on_figure_path || null,
      variant_path: r.variant_path || null,
      prompt: r.prompt || null,
      category: r.category || null,
    });
  }

  // Categories map
  const { data: cats, error: catsErr } = await supabase.from('categories').select('id, slug');
  if (catsErr) throw catsErr;
  const catMap = new Map((cats || []).map((c) => [c.slug, c.id]));

  // Insert products sequentially for clarity
  for (const ps of productsSeed) {
    const imgRow = slugToImages.get(ps.slug) || {};
    const categoryId = catMap.get(ps.categorySlug);
    if (!categoryId) {
      console.warn(`Skipping ${ps.slug}: missing category ${ps.categorySlug}`);
      continue;
    }
    const folder = `products/${ps.slug}`;
    const origName = imgRow.original_path ? path.basename(imgRow.original_path) : null;
    const onFigName = imgRow.on_figure_path ? path.basename(imgRow.on_figure_path) : null;
    const varName = imgRow.variant_path ? path.basename(imgRow.variant_path) : null;

    const urls = [];
    if (origName) {
      const u = await uploadIfPresent(imgRow.original_path, `${folder}/${origName}`);
      if (u) urls.push(u);
    }
    if (onFigName) {
      const u = await uploadIfPresent(imgRow.on_figure_path, `${folder}/${onFigName}`);
      if (u) urls.push(u);
    }
    if (varName) {
      const u = await uploadIfPresent(imgRow.variant_path, `${folder}/${varName}`);
      if (u) urls.push(u);
    }

    const description = imgRow.prompt || ps.imagePrompt || ps.shortDescription;
    const compareAt = ps.compareAtPrice && ps.compareAtPrice > 0 ? ps.compareAtPrice : null;

    const { data: prod, error: insErr } = await supabase
      .from('products')
      .insert({
        name: ps.name,
        slug: ps.slug,
        description,
        short_description: ps.shortDescription,
        price: ps.price,
        compare_at_price: compareAt,
        cost_price: 0,
        category_id: categoryId,
        images: urls,
        is_featured: ps.featured,
        is_active: true,
        inventory_quantity: ps.inventory,
        sku: ps.sku,
        tags: ps.tags,
        search_keywords: [ps.name, ...ps.tags],
      })
      .select()
      .single();
    if (insErr) throw insErr;

    // Variants
    const isApparel = ps.categorySlug === 'womens-clothing' || ps.categorySlug === 'mens-clothing';
    if (isApparel) {
      const variants = distributeInventory(ps.inventory).map((v) => ({
        product_id: prod.id,
        name: v.name,
        value: v.value,
        price_adjustment: v.value === 'L' ? 10 : v.value === 'XL' ? 15 : 0,
        inventory_quantity: v.inventory,
        sku: `${ps.sku}-${v.value}`,
      }));
      for (const v of variants) {
        const { error: vErr } = await supabase.from('product_variants').insert({
          product_id: v.product_id,
          name: v.name,
          value: v.value,
          price_adjustment: v.price_adjustment,
          inventory_quantity: v.inventory_quantity,
          sku: v.sku,
        });
        if (vErr) throw vErr;
      }
    } else {
      // Accessories: single default or styled variant
      const hasVariantImage = Boolean(imgRow.variant_path);
      const { error: vErr } = await supabase.from('product_variants').insert({
        product_id: prod.id,
        name: hasVariantImage ? 'Style' : 'Default',
        value: hasVariantImage ? 'Variant' : 'Standard',
        price_adjustment: 0,
        inventory_quantity: ps.inventory,
        sku: `${ps.sku}-STD`,
      });
      if (vErr) throw vErr;
    }
    console.log(`Seeded product: ${ps.slug}`);
  }

  console.log('Seeding completed.');
}

main().catch((err) => {
  console.error('Seed failed:', err);
  process.exit(1);
});


