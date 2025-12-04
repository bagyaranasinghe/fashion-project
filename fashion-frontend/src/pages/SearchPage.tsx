import { useState, useEffect, useCallback } from "react";
import { useSearchParams, Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Search, ArrowLeft, SlidersHorizontal } from "lucide-react";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import ProductCard from "@/components/ProductCard";
import { useProducts, Product } from "@/hooks/useProducts";
import { useWishlist } from "@/hooks/useWishlist";
import { useCart } from "@/hooks/useCart";
import { supabase } from "@/integrations/supabase/client";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet";
import { logInteraction } from "@/lib/interactions";

const SearchPage = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const [searchQuery, setSearchQuery] = useState(searchParams.get('q') || '');
  const [products, setProducts] = useState<Product[]>([]);
  const [filteredProducts, setFilteredProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [sortBy, setSortBy] = useState('relevance');
  const [priceMin, setPriceMin] = useState<string>('');
  const [priceMax, setPriceMax] = useState<string>('');
  const [showFilters, setShowFilters] = useState(false);
  const { wishlistItems, addToWishlist, removeFromWishlist } = useWishlist();
  const { addToCart } = useCart({ autoFetch: false });

  type Category = { id: string; name: string; slug: string };
  const [categories, setCategories] = useState<Category[]>([]);
  const [tags, setTags] = useState<string[]>([]);
  const [selectedCategories, setSelectedCategories] = useState<string[]>([]);
  const [selectedTags, setSelectedTags] = useState<string[]>([]);
  const [inStockOnly, setInStockOnly] = useState<boolean>(false);
  const [featuredOnly, setFeaturedOnly] = useState<boolean>(false);

  const fetchProducts = useCallback(async () => {
    try {
      setLoading(true);
      let query = supabase
        .from('products')
        .select('*')
        .eq('is_active', true);

      const q = searchQuery.trim();
      if (q) {
        const like = `%${q}%`;
        query = query.or(`name.ilike.${like},description.ilike.${like},short_description.ilike.${like}`);
      }

      if (selectedCategories.length > 0) {
        query = query.in('category_id', selectedCategories);
      }

      if (selectedTags.length > 0) {
        query = query.overlaps('tags', selectedTags);
      }

      const min = Number(priceMin);
      const max = Number(priceMax);
      if (!Number.isNaN(min) && priceMin !== '') {
        query = query.gte('price', min);
      }
      if (!Number.isNaN(max) && priceMax !== '') {
        query = query.lte('price', max);
      }

      if (inStockOnly) query = query.gt('inventory_quantity', 0);
      if (featuredOnly) query = query.eq('is_featured', true);

      switch (sortBy) {
        case 'price-low':
          query = query.order('price', { ascending: true });
          break;
        case 'price-high':
          query = query.order('price', { ascending: false });
          break;
        case 'name':
          query = query.order('name', { ascending: true });
          break;
        case 'newest':
          query = query.order('created_at', { ascending: false });
          break;
        default:
          query = query.order('created_at', { ascending: false });
      }

      const { data, error } = await query;
      if (error) throw error;
      const results = (data || []) as Product[];
      setProducts(results);
      setFilteredProducts(results);
    } catch (error) {
      console.error('Error fetching products:', error);
    } finally {
      setLoading(false);
    }
  }, [
    searchQuery,
    selectedCategories,
    selectedTags,
    priceMin,
    priceMax,
    inStockOnly,
    featuredOnly,
    sortBy
  ]);

  useEffect(() => {
    const loadFilters = async () => {
      const [{ data: cats }, { data: tagRows }] = await Promise.all([
        supabase.from('categories').select('id, name, slug').order('name', { ascending: true }),
        supabase.from('products').select('tags').eq('is_active', true)
      ]);
      setCategories(cats || []);
      const tagSet = new Set<string>();
      const tagEntries = (tagRows ?? []) as Array<{ tags: string[] | null }>;
      tagEntries.forEach((row) => {
        (row.tags ?? []).forEach((tag) => tagSet.add(tag));
      });
      setTags(Array.from(tagSet).sort((a, b) => a.localeCompare(b)));
    };
    void loadFilters();
  }, [fetchProducts]);

  useEffect(() => {
    void fetchProducts();
  }, [fetchProducts]);

  const applyFilters = async () => {
    await fetchProducts();
    setShowFilters(false);
  };

  const handleSearchResultClick = (productId: string) => {
    const q = searchQuery.trim();
    if (!q) return;
    void logInteraction({
      productId,
      interactionType: 'search_click',
      metadata: { query: q }
    });
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setSearchParams({ q: searchQuery });
    void fetchProducts();
  };

  const clearSearch = () => {
    setSearchQuery('');
    setSearchParams({});
    void fetchProducts();
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-background">
        <Header />
        <div className="container mx-auto px-4 py-20">
          <div className="animate-pulse space-y-8">
            <div className="bg-muted rounded-lg h-12 w-full max-w-md"></div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {[1, 2, 3, 4, 5, 6].map((i) => (
                <div key={i} className="bg-muted rounded-lg h-80"></div>
              ))}
            </div>
          </div>
        </div>
      </div>
    );
  }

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
                Back to Home
              </Button>
            </Link>
            
            <h1 className="text-3xl font-light text-luxury mb-6">Search Products</h1>
            
            {/* Search Bar */}
            <form onSubmit={handleSearch} className="flex gap-4 mb-6">
              <div className="relative flex-1 max-w-lg">
                <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-muted-foreground h-4 w-4" />
                <Input
                  type="text"
                  placeholder="Search for products..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="pl-10 pr-4 py-3"
                />
              </div>
              <Button type="submit" className="bg-luxury hover:bg-luxury/90 text-luxury-foreground">
                Search
              </Button>
              {searchQuery && (
                <Button variant="outline" onClick={clearSearch}>
                  Clear
                </Button>
              )}
            </form>

            {/* Current Search */}
            {searchQuery && (
              <div className="flex items-center gap-2 mb-6">
                <span className="text-muted-foreground">Searching for:</span>
                <Badge variant="secondary" className="text-sm">
                  "{searchQuery}" ({filteredProducts.length} results)
                </Badge>
              </div>
            )}
          </div>

          {/* Filters and Sort */}
          <div className="mb-8">
            <div className="flex items-center justify-between gap-4">
              {/* Mobile: Filters trigger opens vertical slide sheet */}
              <Sheet open={showFilters} onOpenChange={setShowFilters}>
                <SheetTrigger asChild>
                  <Button variant="outline" className="lg:hidden">
                    <SlidersHorizontal className="w-4 h-4 mr-2" /> Filters
                  </Button>
                </SheetTrigger>
                <SheetContent side="left" className="w-full sm:max-w-md p-0">
                  <div className="h-full flex flex-col">
                    <div className="p-4 border-b"><h3 className="text-lg font-medium">Filters</h3></div>
                    <div className="flex-1 overflow-auto p-4 space-y-6">
                      {/* Categories */}
                      <div>
                        <h4 className="font-medium mb-3">Categories</h4>
                        <div className="space-y-2">
                          {categories.map((c) => (
                            <label key={c.id} className="flex items-center gap-2">
                              <Checkbox
                                checked={selectedCategories.includes(c.id)}
                                onCheckedChange={(checked) => {
                                  setSelectedCategories((prev) => (checked ? [...prev, c.id] : prev.filter((id) => id !== c.id)));
                                }}
                              />
                              <span className="text-sm">{c.name}</span>
                            </label>
                          ))}
                        </div>
                      </div>
                      {/* Tags */}
                      <div>
                        <h4 className="font-medium mb-3">Tags</h4>
                        <div className="space-y-2">
                          {tags.map((t) => (
                            <label key={t} className="flex items-center gap-2">
                              <Checkbox
                                checked={selectedTags.includes(t)}
                                onCheckedChange={(checked) => {
                                  setSelectedTags((prev) => (checked ? [...prev, t] : prev.filter((x) => x !== t)));
                                }}
                              />
                              <span className="text-sm capitalize">{t}</span>
                            </label>
                          ))}
                        </div>
                      </div>
                      {/* Price */}
                      <div>
                        <h4 className="font-medium mb-3">Price</h4>
                        <div className="grid grid-cols-2 gap-3">
                          <div>
                            <Label htmlFor="min-m">Min</Label>
                            <Input id="min-m" type="number" value={priceMin} onChange={(e) => setPriceMin(e.target.value)} placeholder="0" />
                          </div>
                          <div>
                            <Label htmlFor="max-m">Max</Label>
                            <Input id="max-m" type="number" value={priceMax} onChange={(e) => setPriceMax(e.target.value)} placeholder="9999" />
                          </div>
                        </div>
                      </div>
                      {/* Options */}
                      <div>
                        <h4 className="font-medium mb-3">Options</h4>
                        <div className="flex items-center justify-between py-2">
                          <span className="text-sm">In stock only</span>
                          <Switch checked={inStockOnly} onCheckedChange={setInStockOnly} />
                        </div>
                        <div className="flex items-center justify-between py-2">
                          <span className="text-sm">Featured</span>
                          <Switch checked={featuredOnly} onCheckedChange={setFeaturedOnly} />
                        </div>
                      </div>
                    </div>
                    <div className="p-4 border-t flex gap-2">
                      <Button className="flex-1 bg-luxury hover:bg-luxury/90 text-luxury-foreground" onClick={applyFilters}>Apply</Button>
                      <Button variant="outline" onClick={() => { setSelectedCategories([]); setSelectedTags([]); setPriceMin(''); setPriceMax(''); setInStockOnly(false); setFeaturedOnly(false); fetchProducts(); }}>Reset</Button>
                    </div>
                  </div>
                </SheetContent>
              </Sheet>

              {/* Sort selector */}
              <Select value={sortBy} onValueChange={setSortBy}>
                <SelectTrigger className="w-44">
                  <SelectValue placeholder="Sort by" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="relevance">Relevance</SelectItem>
                  <SelectItem value="newest">Newest First</SelectItem>
                  <SelectItem value="price-low">Price: Low to High</SelectItem>
                  <SelectItem value="price-high">Price: High to Low</SelectItem>
                  <SelectItem value="name">Name A-Z</SelectItem>
                </SelectContent>
              </Select>
            </div>

            {/* Desktop: persistent left sidebar with results on the right */}
            <div className="mt-6 grid grid-cols-1 lg:grid-cols-[280px,1fr] gap-8">
              <aside className="hidden lg:block">
                <div className="sticky top-24 space-y-6 p-4 border rounded-lg bg-cream/30">
                  <div>
                    <h4 className="font-medium mb-3">Categories</h4>
                    <div className="space-y-2 max-h-60 overflow-auto pr-2">
                      {categories.map((c) => (
                        <label key={c.id} className="flex items-center gap-2">
                          <Checkbox
                            checked={selectedCategories.includes(c.id)}
                            onCheckedChange={(checked) => {
                              setSelectedCategories((prev) => (checked ? [...prev, c.id] : prev.filter((id) => id !== c.id)));
                            }}
                          />
                          <span className="text-sm">{c.name}</span>
                        </label>
                      ))}
                    </div>
                  </div>
                  <div>
                    <h4 className="font-medium mb-3">Tags</h4>
                    <div className="space-y-2 max-h-60 overflow-auto pr-2">
                      {tags.map((t) => (
                        <label key={t} className="flex items-center gap-2">
                          <Checkbox
                            checked={selectedTags.includes(t)}
                            onCheckedChange={(checked) => {
                              setSelectedTags((prev) => (checked ? [...prev, t] : prev.filter((x) => x !== t)));
                            }}
                          />
                          <span className="text-sm capitalize">{t}</span>
                        </label>
                      ))}
                    </div>
                  </div>
                  <div>
                    <h4 className="font-medium mb-3">Price</h4>
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <Label htmlFor="min-d">Min</Label>
                        <Input id="min-d" type="number" value={priceMin} onChange={(e) => setPriceMin(e.target.value)} placeholder="0" />
                      </div>
                      <div>
                        <Label htmlFor="max-d">Max</Label>
                        <Input id="max-d" type="number" value={priceMax} onChange={(e) => setPriceMax(e.target.value)} placeholder="9999" />
                      </div>
                    </div>
                  </div>
                  <div>
                    <h4 className="font-medium mb-3">Options</h4>
                    <div className="flex items-center justify-between py-2">
                      <span className="text-sm">In stock only</span>
                      <Switch checked={inStockOnly} onCheckedChange={setInStockOnly} />
                    </div>
                    <div className="flex items-center justify-between py-2">
                      <span className="text-sm">Featured</span>
                      <Switch checked={featuredOnly} onCheckedChange={setFeaturedOnly} />
                    </div>
                    <div className="flex gap-2 pt-2">
                      <Button className="flex-1 bg-luxury hover:bg-luxury/90 text-luxury-foreground" onClick={applyFilters}>Apply</Button>
                      <Button variant="outline" onClick={() => { setSelectedCategories([]); setSelectedTags([]); setPriceMin(''); setPriceMax(''); setInStockOnly(false); setFeaturedOnly(false); fetchProducts(); }}>Reset</Button>
                    </div>
                  </div>
                </div>
              </aside>

              <div>
                {/* Results */}
                {searchQuery && filteredProducts.length === 0 ? (
                  <div className="text-center py-16">
                    <Search className="w-16 h-16 text-muted-foreground mx-auto mb-4" />
                    <h2 className="text-2xl font-light text-luxury mb-2">No results found</h2>
                    <p className="text-muted-foreground mb-6">
                      Try adjusting your search terms or browse our collections
                    </p>
                    <Button onClick={clearSearch} className="bg-luxury hover:bg-luxury/90 text-luxury-foreground">
                      Clear Search
                    </Button>
                  </div>
                ) : (
                  <>
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
                      {(searchQuery ? filteredProducts : products).map((product, index) => (
                        <div
                          key={product.id}
                          className="animate-scale-in"
                          style={{ animationDelay: `${index * 0.1}s` }}
                        >
                          <ProductCard
                            id={product.id}
                            image={product.images?.[0] || '/placeholder.svg'}
                            title={product.name}
                            price={`$${product.price.toFixed(2)}`}
                            originalPrice={product.compare_at_price ? `$${product.compare_at_price.toFixed(2)}` : undefined}
                            isNew={product.is_featured}
                            slug={product.slug}
                            isInWishlist={wishlistItems.some(w => w.product_id === product.id)}
                            onAddToCart={(id) => addToCart(id)}
                            onToggleWishlist={(id, inWl) => inWl ? removeFromWishlist(id) : addToWishlist(id)}
                            onProductClick={handleSearchResultClick}
                          />
                        </div>
                      ))}
                    </div>

                    {!searchQuery && (
                      <div className="text-center mt-12">
                        <p className="text-muted-foreground">
                          Showing {products.length} product{products.length === 1 ? '' : 's'}. Use the filters to refine your results.
                        </p>
                      </div>
                    )}
                  </>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>

      <Footer />
    </div>
  );
};

export default SearchPage;
