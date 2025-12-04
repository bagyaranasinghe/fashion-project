import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Link } from "react-router-dom";

const Footer = () => {
  return (
    <footer className="bg-luxury text-luxury-foreground">
      <div className="container mx-auto px-4 py-16">
        <div className="grid grid-cols-1 lg:grid-cols-5 gap-8">
          {/* Brand */}
          <div className="lg:col-span-2">
            <h3 className="text-2xl font-bold mb-4 text-gold">LUXE</h3>
            <p className="text-luxury-foreground/80 mb-6 max-w-md">
              Elevating your style with timeless elegance and premium quality fashion.
            </p>
            <div className="flex gap-2 max-w-md">
              <Input placeholder="Subscribe to our newsletter" className="bg-white text-black" />
              <Button className="bg-gold text-black hover:bg-gold/90">Subscribe</Button>
            </div>
          </div>

          {/* Quick Links */}
          <div>
            <h4 className="font-semibold mb-4">Quick Links</h4>
            <ul className="space-y-2 text-luxury-foreground/80">
              <li><Link to="/search" className="hover:text-gold transition-colors">All Products</Link></li>
              <li><Link to="/category/womens-clothing" className="hover:text-gold transition-colors">Women</Link></li>
              <li><Link to="/category/mens-clothing" className="hover:text-gold transition-colors">Men</Link></li>
              <li><Link to="/category/accessories" className="hover:text-gold transition-colors">Accessories</Link></li>
              <li><Link to="/category/sale" className="hover:text-gold transition-colors">Sale</Link></li>
            </ul>
          </div>

          {/* Customer Service */}
          <div>
            <h4 className="font-semibold mb-4">Customer Service</h4>
            <ul className="space-y-2 text-luxury-foreground/80">
              <li><a href="#" className="hover:text-gold transition-colors">Help Center</a></li>
              <li><a href="#" className="hover:text-gold transition-colors">Returns</a></li>
              <li><a href="#" className="hover:text-gold transition-colors">Privacy Policy</a></li>
              <li><a href="#" className="hover:text-gold transition-colors">Terms of Service</a></li>
            </ul>
          </div>

          {/* Contact */}
          <div>
            <h4 className="font-semibold mb-4">Contact</h4>
            <ul className="space-y-2 text-luxury-foreground/80">
              <li>Email: support@luxe.example</li>
              <li>Phone: +1 (555) 123-4567</li>
              <li>Mon–Fri 9:00–18:00</li>
            </ul>
          </div>
        </div>

        <div className="border-t border-luxury-foreground/20 mt-12 pt-8 flex flex-col md:flex-row items-center justify-between gap-4">
          <p className="text-luxury-foreground/60">© 2024 LUXE. All rights reserved.</p>
          <div className="flex gap-6 text-sm text-luxury-foreground/70">
            <a href="#" className="hover:text-gold">Privacy</a>
            <a href="#" className="hover:text-gold">Terms</a>
            <a href="#" className="hover:text-gold">Cookies</a>
          </div>
        </div>
      </div>
    </footer>
  );
};

export default Footer;