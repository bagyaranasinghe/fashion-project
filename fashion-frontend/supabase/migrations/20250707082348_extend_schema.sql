-- Insert sample categories
INSERT INTO public.categories (name, slug, description) VALUES
('Women''s Clothing', 'womens-clothing', 'Premium women''s fashion and accessories'),
('Men''s Clothing', 'mens-clothing', 'Luxury men''s apparel and accessories'),
('Accessories', 'accessories', 'High-end fashion accessories'),
('Shoes', 'shoes', 'Designer footwear collection');

-- Insert sample products
INSERT INTO public.products (name, slug, description, short_description, price, compare_at_price, category_id, images, is_featured, inventory_quantity, sku, tags, search_keywords) VALUES
('Silk Evening Dress', 'silk-evening-dress', 'Luxurious silk evening dress crafted from the finest Italian silk. Features elegant draping and a timeless silhouette perfect for formal occasions.', 'Elegant silk evening dress with timeless design', 599.00, 799.00, (SELECT id FROM public.categories WHERE slug = 'womens-clothing' LIMIT 1), ARRAY['/src/assets/product-1.jpg', '/src/assets/product-detail-1.jpg', '/src/assets/product-detail-2.jpg'], true, 25, 'LUXE-WD-001', ARRAY['silk', 'evening', 'formal', 'luxury'], ARRAY['silk dress', 'evening gown', 'formal wear', 'luxury dress']),

('Cashmere Blazer', 'cashmere-blazer', 'Premium cashmere blazer with impeccable tailoring. Perfect for business or casual elegance with its refined cut and luxurious texture.', 'Premium cashmere blazer with refined tailoring', 899.00, 1199.00, (SELECT id FROM public.categories WHERE slug = 'womens-clothing' LIMIT 1), ARRAY['/src/assets/product-2.jpg', '/src/assets/product-detail-2.jpg', '/src/assets/product-detail-3.jpg'], true, 15, 'LUXE-CB-001', ARRAY['cashmere', 'blazer', 'business', 'luxury'], ARRAY['cashmere blazer', 'luxury blazer', 'business wear', 'premium jacket']),

('Designer Handbag', 'designer-handbag', 'Handcrafted designer handbag made from premium Italian leather. Features gold-plated hardware and signature design elements.', 'Handcrafted Italian leather designer handbag', 1299.00, 1599.00, (SELECT id FROM public.categories WHERE slug = 'accessories' LIMIT 1), ARRAY['/src/assets/product-3.jpg', '/src/assets/product-detail-1.jpg', '/src/assets/product-detail-3.jpg'], true, 8, 'LUXE-HB-001', ARRAY['handbag', 'leather', 'designer', 'luxury'], ARRAY['designer handbag', 'luxury bag', 'italian leather', 'premium handbag']),

('Merino Wool Sweater', 'merino-wool-sweater', 'Ultra-soft merino wool sweater with contemporary design. Perfect layering piece that combines comfort with sophisticated style.', 'Ultra-soft merino wool sweater', 299.00, 399.00, (SELECT id FROM public.categories WHERE slug = 'mens-clothing' LIMIT 1), ARRAY['/src/assets/product-1.jpg'], false, 30, 'LUXE-MS-001', ARRAY['merino', 'wool', 'sweater', 'men'], ARRAY['merino wool', 'luxury sweater', 'mens knitwear', 'wool pullover']),

('Leather Oxford Shoes', 'leather-oxford-shoes', 'Handcrafted Oxford shoes made from premium full-grain leather. Classic design with modern comfort features.', 'Premium leather Oxford shoes', 449.00, 599.00, (SELECT id FROM public.categories WHERE slug = 'shoes' LIMIT 1), ARRAY['/src/assets/product-2.jpg'], false, 20, 'LUXE-OS-001', ARRAY['oxford', 'leather', 'shoes', 'formal'], ARRAY['oxford shoes', 'leather shoes', 'formal footwear', 'dress shoes']),

('Silk Scarf Collection', 'silk-scarf-collection', 'Luxury silk scarf featuring exclusive hand-painted designs. Made from 100% pure mulberry silk with hand-rolled edges.', 'Hand-painted luxury silk scarf', 189.00, 249.00, (SELECT id FROM public.categories WHERE slug = 'accessories' LIMIT 1), ARRAY['/src/assets/product-3.jpg'], false, 50, 'LUXE-SC-001', ARRAY['silk', 'scarf', 'hand-painted', 'luxury'], ARRAY['silk scarf', 'luxury scarf', 'designer scarf', 'hand painted']);

-- Insert product variants (sizes and colors)
INSERT INTO public.product_variants (product_id, name, value, inventory_quantity) VALUES
-- Silk Evening Dress variants
((SELECT id FROM public.products WHERE slug = 'silk-evening-dress' LIMIT 1), 'Size', 'XS', 5),
((SELECT id FROM public.products WHERE slug = 'silk-evening-dress' LIMIT 1), 'Size', 'S', 8),
((SELECT id FROM public.products WHERE slug = 'silk-evening-dress' LIMIT 1), 'Size', 'M', 7),
((SELECT id FROM public.products WHERE slug = 'silk-evening-dress' LIMIT 1), 'Size', 'L', 3),
((SELECT id FROM public.products WHERE slug = 'silk-evening-dress' LIMIT 1), 'Size', 'XL', 2),

-- Cashmere Blazer variants
((SELECT id FROM public.products WHERE slug = 'cashmere-blazer' LIMIT 1), 'Size', 'XS', 3),
((SELECT id FROM public.products WHERE slug = 'cashmere-blazer' LIMIT 1), 'Size', 'S', 4),
((SELECT id FROM public.products WHERE slug = 'cashmere-blazer' LIMIT 1), 'Size', 'M', 5),
((SELECT id FROM public.products WHERE slug = 'cashmere-blazer' LIMIT 1), 'Size', 'L', 2),
((SELECT id FROM public.products WHERE slug = 'cashmere-blazer' LIMIT 1), 'Size', 'XL', 1),

-- Designer Handbag variants (colors)
((SELECT id FROM public.products WHERE slug = 'designer-handbag' LIMIT 1), 'Color', 'Black', 3),
((SELECT id FROM public.products WHERE slug = 'designer-handbag' LIMIT 1), 'Color', 'Brown', 2),
((SELECT id FROM public.products WHERE slug = 'designer-handbag' LIMIT 1), 'Color', 'Navy', 2),
((SELECT id FROM public.products WHERE slug = 'designer-handbag' LIMIT 1), 'Color', 'Burgundy', 1),

-- Merino Wool Sweater variants
((SELECT id FROM public.products WHERE slug = 'merino-wool-sweater' LIMIT 1), 'Size', 'S', 8),
((SELECT id FROM public.products WHERE slug = 'merino-wool-sweater' LIMIT 1), 'Size', 'M', 10),
((SELECT id FROM public.products WHERE slug = 'merino-wool-sweater' LIMIT 1), 'Size', 'L', 7),
((SELECT id FROM public.products WHERE slug = 'merino-wool-sweater' LIMIT 1), 'Size', 'XL', 5),

-- Oxford Shoes variants (sizes)
((SELECT id FROM public.products WHERE slug = 'leather-oxford-shoes' LIMIT 1), 'Size', '8', 3),
((SELECT id FROM public.products WHERE slug = 'leather-oxford-shoes' LIMIT 1), 'Size', '9', 5),
((SELECT id FROM public.products WHERE slug = 'leather-oxford-shoes' LIMIT 1), 'Size', '10', 6),
((SELECT id FROM public.products WHERE slug = 'leather-oxford-shoes' LIMIT 1), 'Size', '11', 4),
((SELECT id FROM public.products WHERE slug = 'leather-oxford-shoes' LIMIT 1), 'Size', '12', 2),

-- Silk Scarf variants (colors)
((SELECT id FROM public.products WHERE slug = 'silk-scarf-collection' LIMIT 1), 'Color', 'Rose Gold', 15),
((SELECT id FROM public.products WHERE slug = 'silk-scarf-collection' LIMIT 1), 'Color', 'Midnight Blue', 12),
((SELECT id FROM public.products WHERE slug = 'silk-scarf-collection' LIMIT 1), 'Color', 'Emerald', 10),
((SELECT id FROM public.products WHERE slug = 'silk-scarf-collection' LIMIT 1), 'Color', 'Ivory', 13);