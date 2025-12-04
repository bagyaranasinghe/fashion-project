import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Separator } from "@/components/ui/separator";
import { ShoppingBag, Plus, Minus, X } from "lucide-react";
import { useCart } from "@/hooks/useCart";
import { logInteraction } from "@/lib/interactions";
import { useNavigate } from "react-router-dom";

const CartSidebar = () => {
  const [isOpen, setIsOpen] = useState(false);
  const { cartItems, loading, updateCartItemQuantity, removeFromCart, getCartTotal, getCartItemCount, fetchCartItems } = useCart({ autoFetch: false });

  // Lazy-load cart when the sidebar opens
  useEffect(() => {
    if (isOpen) {
      fetchCartItems();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen]);
  const navigate = useNavigate();

  return (
    <Sheet open={isOpen} onOpenChange={setIsOpen}>
      <SheetTrigger asChild>
        <Button variant="ghost" size="icon" className="relative">
          <ShoppingBag className="h-5 w-5" />
          <span className="absolute -top-1 -right-1 h-4 w-4 rounded-full bg-gold text-xs font-medium text-gold-foreground flex items-center justify-center">
            {getCartItemCount()}
          </span>
        </Button>
      </SheetTrigger>
      <SheetContent className="flex flex-col w-full sm:max-w-lg">
        <SheetHeader>
          <SheetTitle className="text-luxury">Shopping Cart ({getCartItemCount()})</SheetTitle>
        </SheetHeader>
        
        <div className="flex-1 overflow-y-auto py-4">
          {loading ? (
            <div className="flex items-center justify-center h-32">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-luxury"></div>
            </div>
          ) : cartItems.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-32 text-center">
              <ShoppingBag className="h-12 w-12 text-muted-foreground mb-4" />
              <p className="text-muted-foreground">Your cart is empty</p>
              <p className="text-sm text-muted-foreground">Start shopping to add items</p>
            </div>
          ) : (
            <div className="space-y-4">
              {cartItems.map((item) => (
                <div key={item.id} className="flex items-center space-x-4 p-4 border rounded-lg">
                  <img
                    src={item.product?.images?.[0] || '/placeholder.svg'}
                    alt={item.product?.name}
                    className="w-16 h-16 object-cover rounded"
                  />
                  <div className="flex-1 min-w-0">
                    <h4 className="font-medium text-sm truncate">{item.product?.name}</h4>
                    {item.variant && (
                      <p className="text-xs text-muted-foreground">
                        {item.variant.name}: {item.variant.value}
                      </p>
                    )}
                    <p className="text-sm font-medium text-luxury">
                      ${((item.product?.price || 0) + (item.variant?.price_adjustment || 0)).toFixed(2)}
                    </p>
                  </div>
                  <div className="flex items-center space-x-2">
                    <Button
                      variant="outline"
                      size="icon"
                      className="h-6 w-6"
                      onClick={() => updateCartItemQuantity(item.id, item.quantity - 1)}
                    >
                      <Minus className="h-3 w-3" />
                    </Button>
                    <span className="text-sm font-medium w-8 text-center">{item.quantity}</span>
                    <Button
                      variant="outline"
                      size="icon"
                      className="h-6 w-6"
                      onClick={() => updateCartItemQuantity(item.id, item.quantity + 1)}
                    >
                      <Plus className="h-3 w-3" />
                    </Button>
                  </div>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-6 w-6 text-muted-foreground hover:text-destructive"
                    onClick={() => removeFromCart(item.id)}
                  >
                    <X className="h-3 w-3" />
                  </Button>
                </div>
              ))}
            </div>
          )}
        </div>

        {cartItems.length > 0 && (
          <div className="border-t pt-4">
            <div className="flex justify-between items-center mb-4">
              <span className="text-lg font-medium">Total:</span>
              <span className="text-lg font-bold text-luxury">${getCartTotal().toFixed(2)}</span>
            </div>
            <Separator className="my-4" />
            <div className="space-y-2">
              <Button
                className="w-full bg-luxury hover:bg-luxury/90 text-luxury-foreground"
                onClick={() => {
                  if (cartItems.length) {
                    void Promise.all(
                      cartItems.map((item) =>
                        logInteraction({
                          productId: item.product_id,
                          interactionType: 'checkout_start',
                          metadata: { source: 'CartSidebar', quantity: item.quantity }
                        })
                      )
                    );
                  }
                  setIsOpen(false);
                  navigate('/checkout');
                }}
              >
                Checkout
              </Button>
              <Button variant="outline" className="w-full" onClick={() => setIsOpen(false)}>
                Continue Shopping
              </Button>
            </div>
          </div>
        )}
      </SheetContent>
    </Sheet>
  );
};

export default CartSidebar;