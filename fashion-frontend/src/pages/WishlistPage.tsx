import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Heart, ShoppingCart, Trash2, ArrowLeft } from "lucide-react";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { useAuth } from "@/hooks/useAuth";
import { useWishlist } from "@/hooks/useWishlist";
import { useCart } from "@/hooks/useCart";
import { Navigate, Link } from "react-router-dom";
import { logInteraction } from "@/lib/interactions";

const WishlistPage = () => {
  const { isAuthenticated, loading: authLoading } = useAuth();
  const { wishlistItems, loading, removeFromWishlist } = useWishlist();
  const { addToCart, cartItems } = useCart();

  if (authLoading || loading) {
    return (
      <div className="min-h-screen bg-background">
        <Header />
        <div className="container mx-auto px-4 py-20">
          <div className="animate-pulse space-y-8">
            <div className="bg-muted rounded-lg h-8 w-64"></div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {[1, 2, 3].map((i) => (
                <div key={i} className="bg-muted rounded-lg h-80"></div>
              ))}
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/auth" replace />;
  }

  const handleAddToCart = async (productId: string) => {
    await addToCart(productId);
  };

  const handleRemoveFromWishlist = async (productId: string) => {
    await removeFromWishlist(productId);
  };

  return (
    <div className="min-h-screen bg-background">
      <Header />
      
      <div className="container mx-auto px-4 py-12">
        <div className="max-w-6xl mx-auto">
          {/* Header */}
          <div className="mb-8">
            <Link to="/">
              <Button variant="ghost" className="mb-4">
                <ArrowLeft className="w-4 h-4 mr-2" />
                Continue Shopping
              </Button>
            </Link>
            <div className="flex items-center gap-3 mb-2">
              <Heart className="w-8 h-8 text-luxury" />
              <h1 className="text-3xl font-light text-luxury">Your Wishlist</h1>
            </div>
            <p className="text-muted-foreground">
              {wishlistItems.length} {wishlistItems.length === 1 ? 'item' : 'items'} saved for later
            </p>
          </div>

          {wishlistItems.length === 0 ? (
            <Card className="text-center py-16">
              <CardContent>
                <Heart className="w-16 h-16 text-muted-foreground mx-auto mb-4" />
                <h2 className="text-2xl font-light text-luxury mb-2">Your wishlist is empty</h2>
                <p className="text-muted-foreground mb-6">
                  Save items you love to your wishlist and shop them later
                </p>
                <Link to="/">
                  <Button className="bg-luxury hover:bg-luxury/90 text-luxury-foreground">
                    Start Shopping
                  </Button>
                </Link>
              </CardContent>
            </Card>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {wishlistItems.map((item) => (
                <Card key={item.id} className="group overflow-hidden border-none shadow-card hover:shadow-luxury transition-all duration-500">
                  <div className="relative overflow-hidden">
                    <Link to={`/product/${item.product?.slug ?? ''}`}>
                      <img
                        src={item.product?.images?.[0] || '/placeholder.svg'}
                        alt={item.product?.name}
                        className="w-full h-64 object-cover transition-transform duration-500 group-hover:scale-105"
                      />
                    </Link>
                    
                    {/* Action Buttons */}
                    <div className="absolute top-3 right-3 flex gap-2">
                      <Button
                        variant="ghost"
                        size="icon"
                        className="bg-white/80 hover:bg-white text-red-500 hover:text-red-600"
                        onClick={() => handleRemoveFromWishlist(item.product_id)}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                    
                    <div className="absolute inset-0 bg-luxury/0 group-hover:bg-luxury/10 transition-colors duration-300 pointer-events-none"></div>
                  </div>
                  
                  <CardContent className="p-6">
                    <Link to={`/product/${item.product?.slug ?? ''}`}>
                      <h3 className="font-medium text-lg mb-2 text-luxury hover:text-gold transition-colors cursor-pointer line-clamp-2">
                        {item.product?.name}
                      </h3>
                    </Link>
                    
                    <div className="flex items-center gap-2 mb-4">
                      <span className="text-2xl font-light text-luxury">
                        ${item.product?.price?.toFixed(2)}
                      </span>
                    </div>
                    
                    <div className="flex gap-2">
                      <Button 
                        className="flex-1 bg-luxury hover:bg-luxury/90 text-luxury-foreground font-medium"
                        onClick={() => handleAddToCart(item.product_id)}
                      >
                        <ShoppingCart className="w-4 h-4 mr-2" />
                        Add to Cart
                      </Button>
                    </div>
                    
                    <p className="text-xs text-muted-foreground mt-3 text-center">
                      Added {new Date(item.created_at).toLocaleDateString()}
                    </p>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}

          {/* Wishlist Actions */}
          {wishlistItems.length > 0 && (
            <div className="mt-12 text-center">
              <div className="bg-cream/30 rounded-lg p-8">
                <h3 className="text-xl font-light text-luxury mb-4">
                  Ready to complete your purchase?
                </h3>
                <p className="text-muted-foreground mb-6">
                  Move your favorite items to cart and enjoy free shipping on orders over $200
                </p>
                <div className="flex flex-col sm:flex-row gap-4 justify-center">
                  <Link
                    to="/checkout"
                    onClick={() => {
                      if (!cartItems.length) return;
                      void Promise.all(
                        cartItems.map((item) =>
                          logInteraction({
                            productId: item.product_id,
                        interactionType: 'checkout_start',
                            metadata: { source: 'WishlistPage', quantity: item.quantity }
                          })
                        )
                      );
                    }}
                  >
                    <Button variant="outline" size="lg">
                      View Cart & Checkout
                    </Button>
                  </Link>
                  <Link to="/">
                    <Button className="bg-luxury hover:bg-luxury/90 text-luxury-foreground" size="lg">
                      Continue Shopping
                    </Button>
                  </Link>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      <Footer />
    </div>
  );
};

export default WishlistPage;