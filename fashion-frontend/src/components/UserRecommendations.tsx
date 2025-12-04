import ProductCard from "@/components/ProductCard";
import { useUserRecommendations } from "@/hooks/useRecommendations";
import { useAuth } from "@/hooks/useAuth";
import { useWishlist } from "@/hooks/useWishlist";
import { useCart } from "@/hooks/useCart";

const SKELETON_ITEMS = Array.from({ length: 3 }, (_, i) => i);

const formatPrice = (value?: number | null) => {
  if (value == null || Number.isNaN(value)) return "$0.00";
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(value);
};

const UserRecommendations = () => {
  const { user } = useAuth();
  const { data: recommendations, isLoading } = useUserRecommendations(user?.id);
  const { wishlistItems, addToWishlist, removeFromWishlist } = useWishlist();
  const { addToCart } = useCart({ autoFetch: false });

  const hasRecommendations = (recommendations?.length ?? 0) > 0;

  if (!isLoading && !hasRecommendations) {
    return null;
  }

  return (
    <section className="py-20 bg-cream/30">
      <div className="container mx-auto px-4">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-light text-luxury mb-4">
            Recommended For You
          </h2>
          <p className="text-lg text-muted-foreground max-w-2xl mx-auto">
            Discover pieces handpicked just for you based on what our style community loves.
          </p>
        </div>

        {isLoading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
            {SKELETON_ITEMS.map((i) => (
              <div key={i} className="animate-pulse">
                <div className="bg-muted rounded-lg h-80 mb-4"></div>
                <div className="bg-muted rounded h-4 mb-2"></div>
                <div className="bg-muted rounded h-4 w-2/3"></div>
              </div>
            ))}
          </div>
        ) : (
          hasRecommendations && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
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

export default UserRecommendations;


