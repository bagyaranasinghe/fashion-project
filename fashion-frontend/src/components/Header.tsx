import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet";
import { Menu, Search, ShoppingBag, User, LogOut, Heart } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import CartSidebar from "./CartSidebar";
import { useAuth } from "@/hooks/useAuth";
import { logInteraction } from "@/lib/interactions";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useCart } from "@/hooks/useCart";

const Header = () => {
  const [searchQuery, setSearchQuery] = useState("");
  const { user, signOut, isAuthenticated } = useAuth();
  const { cartItems } = useCart();
  const navigate = useNavigate();

  const handleSignOut = async () => {
    await signOut();
    navigate("/");
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (searchQuery.trim()) {
      navigate(`/search?q=${encodeURIComponent(searchQuery.trim())}`);
    }
  };

  const handleCheckoutClick = () => {
    if (!cartItems.length) return;
    void Promise.all(
      cartItems.map((item) =>
        logInteraction({
          productId: item.product_id,
          interactionType: 'checkout_start',
          metadata: { source: 'Header', quantity: item.quantity }
        })
      )
    );
  };

  return (
    <header className="sticky top-0 z-50 w-full border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
      <div className="container mx-auto px-4">
        <div className="flex h-16 items-center justify-between">
          {/* Mobile menu button */}
          <Button variant="ghost" size="icon" className="md:hidden">
            <Menu className="h-5 w-5" />
          </Button>

          {/* Logo */}
          <div className="flex-1 md:flex-none">
            <Link to="/">
              <h1 className="text-2xl font-bold tracking-tight text-luxury hover:text-gold transition-colors">LUXE</h1>
            </Link>
          </div>

          {/* Desktop Navigation */}
          <nav className="hidden md:flex items-center space-x-8 md:ml-10">
            <Link to="/search" className="text-sm font-medium transition-colors hover:text-gold">
              All Products
            </Link>
            <Link to="/category/womens-clothing" className="text-sm font-medium transition-colors hover:text-gold">
              Women
            </Link>
            <Link to="/category/mens-clothing" className="text-sm font-medium transition-colors hover:text-gold">
              Men
            </Link>
            <Link to="/category/accessories" className="text-sm font-medium transition-colors hover:text-gold">
              Accessories
            </Link>
            <Link to="/category/sale" className="text-sm font-medium transition-colors hover:text-gold">
              Sale
            </Link>
          </nav>

          {/* Search Bar - Desktop */}
          <div className="hidden md:flex items-center space-x-2 max-w-md mx-8">
            <form onSubmit={handleSearch} className="relative flex-1">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-muted-foreground h-4 w-4" />
              <Input
                type="text"
                placeholder="Search luxury fashion..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-10 pr-4 py-2 bg-background border-border rounded-full focus:ring-2 focus:ring-gold/20 focus:border-gold transition-all"
              />
            </form>
          </div>

          {/* Right side actions */}
          <div className="flex items-center space-x-2">
            <Button variant="ghost" size="icon" onClick={() => navigate('/search')}>
              <Search className="h-5 w-5" />
            </Button>
            
            {isAuthenticated ? (
              <>
                <Button variant="ghost" size="icon" onClick={() => navigate('/wishlist')} className="relative">
                  <Heart className="h-5 w-5" />
                </Button>
                
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button variant="ghost" size="icon" className="text-luxury hover:text-gold">
                      <User className="h-5 w-5" />
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end" className="w-56">
                    <DropdownMenuItem className="font-medium">
                      {user?.user_metadata?.full_name || user?.email}
                    </DropdownMenuItem>
                    <DropdownMenuItem asChild>
                      <Link to="/profile" className="w-full">
                        <User className="mr-2 h-4 w-4" />
                        Profile Settings
                      </Link>
                    </DropdownMenuItem>
                    <DropdownMenuItem asChild>
                      <Link to="/wishlist" className="w-full">
                        <Heart className="mr-2 h-4 w-4" />
                        Wishlist
                      </Link>
                    </DropdownMenuItem>
                    <DropdownMenuItem asChild>
                      <Link to="/checkout" className="w-full" onClick={handleCheckoutClick}>
                        <ShoppingBag className="mr-2 h-4 w-4" />
                        Checkout
                      </Link>
                    </DropdownMenuItem>
                    <DropdownMenuItem onClick={handleSignOut} className="text-destructive">
                      <LogOut className="mr-2 h-4 w-4" />
                      Sign Out
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </>
            ) : (
              <Link to="/auth">
                <Button variant="ghost" size="icon" className="text-luxury hover:text-gold">
                  <User className="h-5 w-5" />
                </Button>
              </Link>
            )}

            <CartSidebar />
          </div>
        </div>
      </div>
    </header>
  );
};

export default Header;