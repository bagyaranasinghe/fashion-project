import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import ProductCard from "@/components/ProductCard";
import { supabase } from "@/integrations/supabase/client";
import { Button } from "@/components/ui/button";
import { ArrowLeft } from "lucide-react";
import { useWishlist } from "@/hooks/useWishlist";
import { useCart } from "@/hooks/useCart";

interface Category {
  id: string;
  name: string;
  slug: string;
}

interface ProductRow {
  id: string;
  name: string;
  slug: string;
  price: number;
  compare_at_price?: number | null;
  images: string[];
}

const CategoryPage = () => {
  const { slug } = useParams();
  const [category, setCategory] = useState<Category | null>(null);
  const [products, setProducts] = useState<ProductRow[]>([]);
  const [loading, setLoading] = useState(true);
  const { wishlistItems, addToWishlist, removeFromWishlist } = useWishlist();
  const { addToCart } = useCart({ autoFetch: false });

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const { data: cat } = await supabase
          .from('categories')
          .select('id, name, slug')
          .eq('slug', slug)
          .single();
        if (!cat) {
          // Fallback: treat slug as a tag collection or special 'sale'
          setCategory({ id: 'fallback', name: slug!.charAt(0).toUpperCase() + slug!.slice(1), slug: slug! });
          let query = supabase
            .from('products')
            .select('id, name, slug, price, compare_at_price, images')
            .eq('is_active', true);

          if (slug === 'sale') {
            query = query.not('compare_at_price', 'is', null);
          } else {
            query = query.overlaps('tags', [slug]);
          }

          const { data: prodsFallback } = await query.order('created_at', { ascending: false });
          setProducts(prodsFallback || []);
        } else {
          setCategory(cat);
          const { data: prods } = await supabase
            .from('products')
            .select('id, name, slug, price, compare_at_price, images')
            .eq('is_active', true)
            .eq('category_id', cat.id)
            .order('created_at', { ascending: false });
          setProducts(prods || []);
        }
      } finally {
        setLoading(false);
      }
    };
    if (slug) load();
  }, [slug]);

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <div className="container mx-auto px-4 py-12">
        <div className="max-w-6xl mx-auto">
          <Link to="/">
            <Button variant="ghost" className="mb-6">
              <ArrowLeft className="w-4 h-4 mr-2" />
              Back to Home
            </Button>
          </Link>

          {loading ? (
            <div className="animate-pulse space-y-8">
              <div className="bg-muted rounded-lg h-8 w-64" />
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
                {[1,2,3].map(i => (
                  <div key={i} className="bg-muted rounded-lg h-80" />
                ))}
              </div>
            </div>
          ) : (
            <>
              <h1 className="text-3xl font-light text-luxury mb-8">
                {category?.name ?? 'Category'}
              </h1>
              {products.length === 0 ? (
                <p className="text-muted-foreground">No products in this category.</p>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
                  {products.map((p, index) => (
                    <div key={p.id} className="animate-scale-in" style={{ animationDelay: `${index * 0.08}s` }}>
                      <ProductCard
                        id={p.id}
                        image={p.images?.[0] || '/placeholder.svg'}
                        title={p.name}
                        price={`$${p.price.toFixed(2)}`}
                        originalPrice={p.compare_at_price ? `$${p.compare_at_price.toFixed(2)}` : undefined}
                        slug={p.slug}
                        isInWishlist={wishlistItems.some(w => w.product_id === p.id)}
                        onAddToCart={(id) => addToCart(id)}
                        onToggleWishlist={(id, inWl) => inWl ? removeFromWishlist(id) : addToWishlist(id)}
                      />
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>
      <Footer />
    </div>
  );
};

export default CategoryPage;


