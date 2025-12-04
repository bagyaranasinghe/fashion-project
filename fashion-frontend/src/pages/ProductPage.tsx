import { useParams, Link } from "react-router-dom";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { ChevronLeft } from "lucide-react";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import ProductGallery from "@/components/ProductGallery";
import ProductInfo from "@/components/ProductInfo";
import ProductRecommendations from "@/components/ProductRecommendations";
import FeaturedProducts from "@/components/FeaturedProducts";
import { useProducts, Product } from "@/hooks/useProducts";
import { useCart } from "@/hooks/useCart";
import { logInteraction } from "@/lib/interactions";

const ProductPage = () => {
  const { slug } = useParams();
  const [product, setProduct] = useState<Product | null>(null);
  const [loading, setLoading] = useState(true);
  const { getProductBySlug, getProductVariants } = useProducts({ autoFetch: false });
  const { addToCart } = useCart({ autoFetch: false });

  useEffect(() => {
    const fetchProduct = async () => {
      if (!slug) return;

      setLoading(true);
      const productData = await getProductBySlug(slug);
      if (productData) {
        logInteraction({ productId: productData.id, interactionType: 'view', metadata: { slug } });
        const variants = await getProductVariants(productData.id);
        setProduct({ ...productData, variants } as Product);
      }
      setLoading(false);
    };

    fetchProduct();
  }, [slug, getProductBySlug, getProductVariants]);

  if (loading) {
    return (
      <div className="min-h-screen bg-background">
        <Header />
        <div className="container mx-auto px-4 py-20">
          <div className="animate-pulse">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-12">
              <div className="aspect-square bg-muted rounded-lg"></div>
              <div className="space-y-6">
                <div className="bg-muted rounded h-8 w-3/4"></div>
                <div className="bg-muted rounded h-6 w-1/2"></div>
                <div className="bg-muted rounded h-20 w-full"></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (!product) {
    return (
      <div className="min-h-screen bg-background">
        <Header />
        <div className="container mx-auto px-4 py-20 text-center">
          <h1 className="text-2xl font-light text-luxury mb-4">Product Not Found</h1>
          <Link to="/">
            <Button variant="outline">Return to Collection</Button>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background">
      <Header />
      
      {/* Breadcrumb */}
      <div className="container mx-auto px-4 py-6">
        <Link to="/">
          <Button variant="ghost" className="mb-6 pl-0">
            <ChevronLeft className="w-4 h-4 mr-2" />
            Back to Collection
          </Button>
        </Link>
      </div>

      {/* Product Details */}
      <div className="container mx-auto px-4 pb-12">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-12">
          {/* Product Gallery */}
          <div className="animate-fade-up">
            <ProductGallery images={product.images} />
          </div>

          {/* Product Information */}
          <div className="animate-fade-up" style={{ animationDelay: "0.2s" }}>
            <ProductInfo
              product={product}
              onAddToCart={(variantId?: string) => addToCart(product.id, variantId)}
            />
          </div>
        </div>
      </div>

      {/* Related Products */}
      <div className="border-t bg-cream/30">
        <ProductRecommendations
          productId={product.id}
          title="You May Also Like"
          subtitle="Pairs beautifully with other favorites from our community."
          fallback={
            <div className="container mx-auto px-4 py-16">
              <h2 className="text-3xl font-light text-luxury text-center mb-12">
                You May Also Like
              </h2>
              <FeaturedProducts />
            </div>
          }
        />
      </div>

      <Footer />
    </div>
  );
};

export default ProductPage;