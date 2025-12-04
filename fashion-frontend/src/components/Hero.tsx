import { Button } from "@/components/ui/button";
import { useNavigate } from "react-router-dom";
import heroImage from "@/assets/hero-image.jpg";

const Hero = () => {
  const navigate = useNavigate();

  return (
    <section className="relative h-[70vh] min-h-[500px] flex items-center justify-center overflow-hidden">
      {/* Background Image */}
      <div 
        className="absolute inset-0 bg-cover bg-center bg-no-repeat"
        style={{ backgroundImage: `url(${heroImage})` }}
      >
        <div className="absolute inset-0 bg-luxury/40"></div>
      </div>
      
      {/* Content */}
      <div className="relative z-10 text-center text-white px-4 max-w-3xl mx-auto">
        <h2 className="text-5xl md:text-7xl font-light tracking-wide mb-6 animate-fade-up">
          Timeless
          <span className="block font-normal text-gold">Elegance</span>
        </h2>
        <p className="text-xl md:text-2xl mb-8 text-white/90 font-light animate-fade-up" style={{ animationDelay: '0.2s' }}>
          Discover our curated collection of premium fashion
        </p>
        <div className="flex flex-col sm:flex-row gap-4 justify-center animate-fade-up" style={{ animationDelay: '0.4s' }}>
          <Button size="lg" className="bg-white text-luxury hover:bg-white/90 font-medium px-8" onClick={() => navigate('/category/womens-clothing')}>
            Shop Women
          </Button>
          <Button size="lg" className="bg-white text-luxury hover:bg-white/90 font-medium px-8" onClick={() => navigate('/category/mens-clothing')}>
            Shop Men
          </Button>
        </div>
      </div>
    </section>
  );
};

export default Hero;