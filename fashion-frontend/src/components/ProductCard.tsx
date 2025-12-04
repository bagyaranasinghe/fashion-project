import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Heart } from "lucide-react";
import { Link } from "react-router-dom";
import { cn } from "@/lib/utils";

interface ProductCardProps {
  id?: string;
  image: string;
  title: string;
  price: string;
  originalPrice?: string;
  isNew?: boolean;
  slug?: string;
  isInWishlist?: boolean;
  onAddToCart?: (productId: string) => void;
  onToggleWishlist?: (productId: string, currentlyInWishlist: boolean) => void;
  onProductClick?: (productId: string) => void;
}

const ProductCard = ({ id = "1", image, title, price, originalPrice, isNew, slug, isInWishlist, onAddToCart, onToggleWishlist, onProductClick }: ProductCardProps) => {
  const linkSlug = slug ?? title.toLowerCase().replace(/\s+/g, '-');

  const handleAddToCart = (e: React.MouseEvent) => {
    e.stopPropagation();
    onAddToCart?.(id);
  };

  const handleWishlistToggle = (e: React.MouseEvent) => {
    e.stopPropagation();
    onToggleWishlist?.(id, Boolean(isInWishlist));
  };

  const handleProductClick = () => {
    onProductClick?.(id);
  };

  return (
    <Card className="group overflow-hidden border-none shadow-card hover:shadow-luxury transition-all duration-500 bg-gradient-card">
      <div className="relative overflow-hidden">
        <img 
          src={image} 
          alt={title}
          className="w-full h-80 object-cover transition-transform duration-500 group-hover:scale-105"
        />
        {isNew && (
          <span className="absolute top-3 left-3 bg-gold text-gold-foreground text-xs font-medium px-2 py-1 rounded">
            NEW
          </span>
        )}
        <Button
          variant="ghost"
          size="icon"
          className={cn(
            "absolute top-3 right-3 opacity-0 group-hover:opacity-100 transition-opacity duration-300 bg-white/80 hover:bg-white",
            isInWishlist && "opacity-100 text-red-500 hover:text-red-600"
          )}
          onClick={handleWishlistToggle}
        >
          <Heart className={cn("h-4 w-4", isInWishlist && "fill-current")} />
        </Button>
        <div className="absolute inset-0 bg-luxury/0 group-hover:bg-luxury/10 transition-colors duration-300 pointer-events-none"></div>
      </div>
      
      <div className="p-6">
        <Link to={`/product/${linkSlug}`} onClick={handleProductClick}>
          <h3 className="font-medium text-lg mb-2 text-luxury group-hover:text-gold transition-colors cursor-pointer">
            {title}
          </h3>
        </Link>
        <div className="flex items-center gap-2 mb-4">
          <span className="text-2xl font-light text-luxury">{price}</span>
          {originalPrice && (
            <span className="text-sm text-muted-foreground line-through">{originalPrice}</span>
          )}
        </div>
        <Button 
          className="w-full bg-luxury hover:bg-luxury/90 text-luxury-foreground font-medium transition-all duration-300 hover:shadow-gold"
          onClick={handleAddToCart}
        >
          Add to Cart
        </Button>
      </div>
    </Card>
  );
};

export default ProductCard;