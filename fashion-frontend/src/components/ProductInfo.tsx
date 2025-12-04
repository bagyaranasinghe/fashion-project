import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Heart, ShoppingCart } from "lucide-react";
import { cn } from "@/lib/utils";
import { Product, ProductVariant } from "@/hooks/useProducts";
import { useWishlist } from "@/hooks/useWishlist";

interface ProductInfoProps {
  product: Product;
  onAddToCart: (variantId?: string) => void;
}

const ProductInfo = ({ product, onAddToCart }: ProductInfoProps) => {
  const [selectedVariant, setSelectedVariant] = useState("");
  const { addToWishlist, removeFromWishlist, isInWishlist } = useWishlist();
  
  const inWishlist = isInWishlist(product.id);
  const variants: ProductVariant[] = product.variants ?? [];
  
  const handleWishlistToggle = () => {
    if (inWishlist) {
      removeFromWishlist(product.id);
    } else {
      addToWishlist(product.id);
    }
  };
  
  const handleAddToCart = () => {
    onAddToCart(selectedVariant || undefined);
  };

  return (
    <div className="space-y-6">
      {/* Product Title & Price */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-3xl md:text-4xl font-light text-luxury mb-2">
            {product.name}
          </h1>
          <div className="flex items-center gap-3">
            <span className="text-2xl font-light text-luxury">
              ${product.price.toFixed(2)}
            </span>
            {product.compare_at_price && (
              <span className="text-lg text-muted-foreground line-through">
                ${product.compare_at_price.toFixed(2)}
              </span>
            )}
          </div>
        </div>
        
        <div className="flex items-center gap-2">
          {product.is_featured && <Badge variant="secondary">Featured</Badge>}
          <Button 
            variant="ghost" 
            size="icon" 
            className={cn(
              "text-muted-foreground hover:text-luxury",
              inWishlist && "text-red-500 hover:text-red-600"
            )}
            onClick={handleWishlistToggle}
          >
            <Heart className={cn("h-5 w-5", inWishlist && "fill-current")} />
          </Button>
        </div>
      </div>

      {/* Description */}
      <div className="mb-8">
        <p className="text-muted-foreground leading-relaxed text-lg">
          {product.description || product.short_description}
        </p>
      </div>

      {/* Variants Selection */}
      {variants.length > 0 && (
        <div className="mb-6">
          <h3 className="text-lg font-medium text-luxury mb-3">Options</h3>
          <div className="space-y-2">
            {variants.map((variant: ProductVariant) => (
              <label
                key={variant.id}
                className="flex items-center space-x-3 cursor-pointer p-3 rounded-lg border hover:bg-muted/50 transition-colors"
              >
                <input
                  type="radio"
                  name="variant"
                  value={variant.id}
                  checked={selectedVariant === variant.id}
                  onChange={(e) => setSelectedVariant(e.target.value)}
                  className="text-luxury focus:ring-luxury"
                />
                <div className="flex-1">
                  <div className="font-medium">{variant.name}: {variant.value}</div>
                  {variant.price_adjustment !== 0 && (
                    <div className="text-sm text-muted-foreground">
                      {variant.price_adjustment > 0 ? '+' : ''}${variant.price_adjustment.toFixed(2)}
                    </div>
                  )}
                </div>
              </label>
            ))}
          </div>
        </div>
      )}

      {/* Add to Cart */}
      <div className="space-y-4">
        <Button 
          size="lg" 
          className="w-full bg-luxury hover:bg-luxury/90 text-luxury-foreground font-medium py-6 text-lg"
          disabled={product.inventory_quantity <= 0}
          onClick={handleAddToCart}
        >
          <ShoppingCart className="w-5 h-5 mr-2" />
          {product.inventory_quantity > 0 ? "Add to Cart" : "Out of Stock"}
        </Button>
        
        <p className="text-sm text-muted-foreground text-center">
          Free shipping on orders over $200
        </p>
      </div>

      {/* Product Details */}
      <div className="mt-12 pt-8 border-t">
        <h3 className="text-lg font-medium text-luxury mb-4">Product Details</h3>
        <div className="space-y-2 text-muted-foreground">
          {product.sku && <p>SKU: {product.sku}</p>}
          {product.tags && product.tags.length > 0 && (
            <div className="flex flex-wrap gap-2 mt-4">
              {product.tags.map((tag, index) => (
                <Badge key={index} variant="outline">{tag}</Badge>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default ProductInfo;