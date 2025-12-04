import { ReactNode } from "react";
import ProductCard from "@/components/ProductCard";
import { useProductRecommendations } from "@/hooks/useRecommendations";
import { useWishlist } from "@/hooks/useWishlist";
import { useCart } from "@/hooks/useCart";

const SKELETON_ITEMS = Array.from({ length: 3 }, (_, i) => i);

const formatPrice = (value?: number | null) => {
  if (value == null || Number.isNaN(value)) return "$0.00";
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(value);
};

interface ProductRecommendationsProps {
  productId?: string;
  title?: string;
  subtitle?: string;
  fallback?: ReactNode;
}

const ProductRecommendations = ({
  productId,
  title = "You May Also Like",
  subtitle = "Items other shoppers loved together with this product.",
  fallback,
}: ProductRecommendationsProps) => {
  const { data: recommendations, isLoading } = useProductRecommendations(productId, 12);
  const { wishlistItems, addToWishlist, removeFromWishlist } = useWishlist();
  const { addToCart } = useCart({ autoFetch: false });

  const hasRecommendations = (recommendations?.length ?? 0) > 0;

  if (!productId) {
    return null;
  }

  if (!isLoading && !hasRecommendations) {
    return fallback ? <>{fallback}</> : null;
  }

  return (
    <section className="py-16">
      <div className="container mx-auto px-4">
        <div className="text-center mb-12">
          <h2 className="text-3xl font-light text-luxury mb-2">{title}</h2>
          <p className="text-muted-foreground">{subtitle}</p>
        </div>

        {isLoading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {SKELETON_ITEMS.map((i) => (
              <div key={i} className="animate-pulse">
                <div className="bg-muted rounded-lg h-64 mb-4"></div>
                <div className="bg-muted rounded h-4 mb-2"></div>
                <div className="bg-muted rounded h-4 w-2/3"></div>
              </div>
            ))}
          </div>
        ) : (
          hasRecommendations && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
              {recommendations!.map((product, index) => {
                const image = product.imageUrl || product.images?.[0] || "/placeholder.svg";
                return (
                  <div
                    key={product.id}
                    className="animate-scale-in"
                    style={{ animationDelay: `${index * 0.1}s` }}
                  >
                    <ProductCard
                      id={product.id}
                      image={image}
                      title={product.name}
                      price={formatPrice(product.price)}
                      originalPrice={
                        product.compare_at_price ? formatPrice(product.compare_at_price) : undefined
                      }
                      slug={product.slug ?? undefined}
                      isInWishlist={wishlistItems.some((w) => w.product_id === product.id)}
                      onAddToCart={(id) => addToCart(id)}
                      onToggleWishlist={(id, inWishlist) =>
                        inWishlist ? removeFromWishlist(id) : addToWishlist(id)
                      }
                    />
                  </div>
                );
              })}
            </div>
          )
        )}
      </div>
    </section>
  );
};

export default ProductRecommendations;


