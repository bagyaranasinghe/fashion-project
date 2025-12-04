import { useState, useEffect, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { User, Package, Heart, MapPin, CreditCard, Trash2 } from "lucide-react";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { useAuth } from "@/hooks/useAuth";
import { useCart } from "@/hooks/useCart";
import { useWishlist } from "@/hooks/useWishlist";
import { supabase } from "@/integrations/supabase/client";
import { useToast } from "@/hooks/use-toast";
import { Navigate } from "react-router-dom";
import type { Tables } from "@/integrations/supabase/types";

type ProfileRow = Tables<"profiles">;
type OrderRow = Tables<"orders">;
type OrderItemRow = Tables<"order_items">;

type OrderWithItems = OrderRow & {
  order_items: Array<
    OrderItemRow & {
      product: {
        name: string | null;
        images: string[] | null;
      } | null;
    }
  > | null;
};

interface AddressForm {
  street: string;
  city: string;
  state: string;
  zip: string;
  country: string;
}

interface ProfileFormData {
  display_name: string;
  phone: string;
  shipping_address: AddressForm;
}

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null;

const getStringFromRecord = (
  record: Record<string, unknown> | undefined,
  key: string,
  fallback = ""
): string => {
  const value = record?.[key];
  return typeof value === "string" ? value : fallback;
};

const ProfilePage = () => {
  const { user, isAuthenticated, loading: authLoading } = useAuth();
  const { cartItems, clearCart } = useCart();
  const { wishlistItems, removeFromWishlist } = useWishlist();
  const { toast } = useToast();
  
  const [profile, setProfile] = useState<ProfileRow | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [orders, setOrders] = useState<OrderWithItems[]>([]);

  const [formData, setFormData] = useState<ProfileFormData>({
    display_name: "",
    phone: "",
    shipping_address: {
      street: "",
      city: "",
      state: "",
      zip: "",
      country: ""
    }
  });

  const fetchProfile = useCallback(async () => {
    if (!user) return;
    try {
      const { data, error } = await supabase
        .from('profiles')
        .select('*')
        .eq('id', user.id)
        .single();

      if (error && error.code !== 'PGRST116') {
        throw error;
      }

      if (data) {
        const profileData = data as ProfileRow;
        const shippingRecord = isRecord(profileData.shipping_address)
          ? profileData.shipping_address
          : undefined;

        setProfile(profileData);
        setFormData({
          display_name: profileData.display_name || "",
          phone: profileData.phone || "",
          shipping_address: {
            street: getStringFromRecord(shippingRecord, "street"),
            city: getStringFromRecord(shippingRecord, "city"),
            state: getStringFromRecord(shippingRecord, "state"),
            zip: getStringFromRecord(shippingRecord, "zip"),
            country: getStringFromRecord(shippingRecord, "country"),
          }
        });
      }
    } catch (error) {
      console.error('Error fetching profile:', error);
    } finally {
      setLoading(false);
    }
  }, [user]);

  const fetchOrders = useCallback(async () => {
    if (!user) return;
    try {
      const { data, error } = await supabase
        .from('orders')
        .select(`
          *,
          order_items (
            *,
            product:products(name, images)
          )
        `)
        .eq('user_id', user.id)
        .order('created_at', { ascending: false });

      if (error) throw error;
      setOrders((data || []) as OrderWithItems[]);
    } catch (error) {
      console.error('Error fetching orders:', error);
    }
  }, [user]);

  useEffect(() => {
    if (isAuthenticated && user) {
      void fetchProfile();
      void fetchOrders();
    } else if (!authLoading) {
      setLoading(false);
    }
  }, [user, isAuthenticated, authLoading, fetchProfile, fetchOrders]);

  const handleSaveProfile = async () => {
    if (!user) return;

    setSaving(true);
    try {
      const { error } = await supabase
        .from('profiles')
        .upsert({
          id: user.id,
          display_name: formData.display_name,
          phone: formData.phone,
          shipping_address: formData.shipping_address
        });

      if (error) throw error;

      toast({
        title: "Profile updated",
        description: "Your profile has been saved successfully."
      });

      fetchProfile();
    } catch (error) {
      console.error('Error saving profile:', error);
      toast({
        title: "Error",
        description: "Failed to save profile. Please try again.",
        variant: "destructive"
      });
    } finally {
      setSaving(false);
    }
  };

  if (authLoading || loading) {
    return (
      <div className="min-h-screen bg-background">
        <Header />
        <div className="container mx-auto px-4 py-20">
          <div className="animate-pulse space-y-8">
            <div className="bg-muted rounded-lg h-32"></div>
            <div className="bg-muted rounded-lg h-64"></div>
          </div>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/auth" replace />;
  }

  return (
    <div className="min-h-screen bg-background">
      <Header />
      
      <div className="container mx-auto px-4 py-12">
        <div className="max-w-4xl mx-auto">
          {/* Profile Header */}
          <Card className="mb-8">
            <CardContent className="pt-6">
              <div className="flex items-center gap-6">
                <Avatar className="w-20 h-20">
                  <AvatarImage src={profile?.avatar_url || undefined} />
                  <AvatarFallback className="bg-luxury text-luxury-foreground text-2xl">
                    {user?.email?.[0]?.toUpperCase() || 'U'}
                  </AvatarFallback>
                </Avatar>
                <div>
                  <h1 className="text-2xl font-light text-luxury">
                    {profile?.display_name || 'Welcome'}
                  </h1>
                  <p className="text-muted-foreground">{user?.email}</p>
                  <div className="flex gap-4 mt-2">
                    <Badge variant="outline" className="gap-1">
                      <Package className="w-3 h-3" />
                      {orders.length} Orders
                    </Badge>
                    <Badge variant="outline" className="gap-1">
                      <Heart className="w-3 h-3" />
                      {wishlistItems.length} Wishlist
                    </Badge>
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Profile Tabs */}
          <Tabs defaultValue="profile" className="space-y-6">
            <TabsList className="grid w-full grid-cols-4">
              <TabsTrigger value="profile" className="gap-2">
                <User className="w-4 h-4" />
                Profile
              </TabsTrigger>
              <TabsTrigger value="orders" className="gap-2">
                <Package className="w-4 h-4" />
                Orders
              </TabsTrigger>
              <TabsTrigger value="wishlist" className="gap-2">
                <Heart className="w-4 h-4" />
                Wishlist
              </TabsTrigger>
              <TabsTrigger value="addresses" className="gap-2">
                <MapPin className="w-4 h-4" />
                Addresses
              </TabsTrigger>
            </TabsList>

            <TabsContent value="profile">
              <Card>
                <CardHeader>
                  <CardTitle>Personal Information</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <Label htmlFor="display_name">Display Name</Label>
                      <Input
                        id="display_name"
                        value={formData.display_name}
                        onChange={(e) => setFormData({
                          ...formData,
                          display_name: e.target.value
                        })}
                        placeholder="Your display name"
                      />
                    </div>
                    <div>
                      <Label htmlFor="phone">Phone Number</Label>
                      <Input
                        id="phone"
                        value={formData.phone}
                        onChange={(e) => setFormData({
                          ...formData,
                          phone: e.target.value
                        })}
                        placeholder="Your phone number"
                      />
                    </div>
                  </div>
                  <div>
                    <Label htmlFor="email">Email</Label>
                    <Input
                      id="email"
                      value={user?.email || ""}
                      disabled
                      className="bg-muted"
                    />
                  </div>
                  <Button onClick={handleSaveProfile} disabled={saving}>
                    {saving ? "Saving..." : "Save Changes"}
                  </Button>
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="orders">
              <Card>
                <CardHeader>
                  <CardTitle>Order History</CardTitle>
                </CardHeader>
                <CardContent>
                  {orders.length === 0 ? (
                    <p className="text-muted-foreground text-center py-12">
                      No orders yet. Start shopping to see your orders here.
                    </p>
                  ) : (
                    <div className="space-y-4">
                      {orders.map((order) => (
                        <div key={order.id} className="border rounded-lg p-4">
                          <div className="flex justify-between items-start mb-3">
                            <div>
                              <p className="font-medium">Order #{order.order_number}</p>
                              <p className="text-sm text-muted-foreground">
                                {new Date(order.created_at).toLocaleDateString()}
                              </p>
                            </div>
                            <div className="text-right">
                              <p className="font-medium">${order.total_amount.toFixed(2)}</p>
                              <Badge variant={order.status === 'delivered' ? 'default' : 'secondary'}>
                                {order.status}
                              </Badge>
                            </div>
                          </div>
                          <div className="text-sm text-muted-foreground">
                            {order.order_items?.length || 0} items
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="wishlist">
              <Card>
                <CardHeader>
                  <CardTitle>Your Wishlist</CardTitle>
                </CardHeader>
                <CardContent>
                  {wishlistItems.length === 0 ? (
                    <p className="text-muted-foreground text-center py-12">
                      Your wishlist is empty. Add some products to save them for later.
                    </p>
                  ) : (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      {wishlistItems.map((item) => (
                        <div key={item.id} className="border rounded-lg p-4 flex gap-4 items-start">
                          <img
                            src={item.product?.images?.[0] || '/placeholder.svg'}
                            alt={item.product?.name}
                            className="w-16 h-16 object-cover rounded"
                          />
                          <div className="flex-1">
                            <h4 className="font-medium">{item.product?.name}</h4>
                            <p className="text-luxury font-light">
                              ${item.product?.price?.toFixed(2)}
                            </p>
                          </div>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="text-muted-foreground hover:text-destructive"
                            onClick={() => removeFromWishlist(item.product_id)}
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>
                      ))}
                    </div>
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="addresses">
              <Card>
                <CardHeader>
                  <CardTitle>Shipping Address</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="md:col-span-2">
                      <Label htmlFor="street">Street Address</Label>
                      <Input
                        id="street"
                        value={formData.shipping_address.street}
                        onChange={(e) => setFormData({
                          ...formData,
                          shipping_address: {
                            ...formData.shipping_address,
                            street: e.target.value
                          }
                        })}
                        placeholder="123 Main Street"
                      />
                    </div>
                    <div>
                      <Label htmlFor="city">City</Label>
                      <Input
                        id="city"
                        value={formData.shipping_address.city}
                        onChange={(e) => setFormData({
                          ...formData,
                          shipping_address: {
                            ...formData.shipping_address,
                            city: e.target.value
                          }
                        })}
                        placeholder="New York"
                      />
                    </div>
                    <div>
                      <Label htmlFor="state">State</Label>
                      <Input
                        id="state"
                        value={formData.shipping_address.state}
                        onChange={(e) => setFormData({
                          ...formData,
                          shipping_address: {
                            ...formData.shipping_address,
                            state: e.target.value
                          }
                        })}
                        placeholder="NY"
                      />
                    </div>
                    <div>
                      <Label htmlFor="zip">ZIP Code</Label>
                      <Input
                        id="zip"
                        value={formData.shipping_address.zip}
                        onChange={(e) => setFormData({
                          ...formData,
                          shipping_address: {
                            ...formData.shipping_address,
                            zip: e.target.value
                          }
                        })}
                        placeholder="10001"
                      />
                    </div>
                    <div>
                      <Label htmlFor="country">Country</Label>
                      <Input
                        id="country"
                        value={formData.shipping_address.country}
                        onChange={(e) => setFormData({
                          ...formData,
                          shipping_address: {
                            ...formData.shipping_address,
                            country: e.target.value
                          }
                        })}
                        placeholder="United States"
                      />
                    </div>
                  </div>
                  <Button onClick={handleSaveProfile} disabled={saving}>
                    {saving ? "Saving..." : "Save Address"}
                  </Button>
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
        </div>
      </div>

      <Footer />
    </div>
  );
};

export default ProfilePage;