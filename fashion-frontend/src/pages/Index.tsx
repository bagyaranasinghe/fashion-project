import Header from "@/components/Header";
import Hero from "@/components/Hero";
import UserRecommendations from "@/components/UserRecommendations";
import FeaturedProducts from "@/components/FeaturedProducts";
import Footer from "@/components/Footer";

const Index = () => {
  return (
    <div className="min-h-screen bg-background">
      <Header />
      <Hero />
      <UserRecommendations />
      <FeaturedProducts />
      <Footer />
    </div>
  );
};

export default Index;
