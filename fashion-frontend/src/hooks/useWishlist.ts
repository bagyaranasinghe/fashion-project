import { useState, useEffect, useCallback } from 'react';
import { supabase } from '@/integrations/supabase/client';
import { useAuth } from './useAuth';
import { useToast } from '@/hooks/use-toast';
import { logInteraction } from '@/lib/interactions';

export interface WishlistItem {
  id: string;
  user_id: string;
  product_id: string;
  created_at: string;
  product?: {
    id: string;
    name: string;
    price: number;
    images: string[];
    slug: string;
  };
}

interface UseWishlistOptions {
  autoFetch?: boolean;
}

export const useWishlist = (options: UseWishlistOptions = {}) => {
  const { autoFetch = true } = options;
  const [wishlistItems, setWishlistItems] = useState<WishlistItem[]>([]);
  const [loading, setLoading] = useState(false);
  const { user, isAuthenticated } = useAuth();
  const { toast } = useToast();

  const fetchWishlistItems = useCallback(async () => {
    if (!isAuthenticated || !user) return;

    try {
      setLoading(true);
      const { data, error } = await supabase
        .from('wishlist_items')
        .select(`
          *,
          product:products(id, name, price, images, slug)
        `)
        .eq('user_id', user.id)
        .order('created_at', { ascending: false });

      if (error) throw error;
      setWishlistItems(data || []);
    } catch (err) {
      console.error('Error fetching wishlist items:', err);
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated, user]);

  const addToWishlist = async (productId: string) => {
    if (!isAuthenticated || !user) {
      toast({
        title: "Please sign in",
        description: "You need to be signed in to add items to your wishlist.",
        variant: "destructive"
      });
      return;
    }

    try {
      const { error } = await supabase
        .from('wishlist_items')
        .insert({
          user_id: user.id,
          product_id: productId
        });

      if (error) throw error;

      await fetchWishlistItems();
      toast({
        title: "Added to wishlist",
        description: "Item has been added to your wishlist."
      });

      // Track interaction
      await logInteraction({
        productId,
        interactionType: 'wishlist_add',
        metadata: { source: 'wishlist', action: 'add' }
      });

    } catch (err) {
      console.error('Error adding to wishlist:', err);
      if (err instanceof Error && err.message.includes('duplicate')) {
        toast({
          title: "Already in wishlist",
          description: "This item is already in your wishlist.",
          variant: "destructive"
        });
      } else {
        toast({
          title: "Error",
          description: "Failed to add item to wishlist. Please try again.",
          variant: "destructive"
        });
      }
    }
  };

  const removeFromWishlist = async (productId: string) => {
    if (!user) return;

    try {
      const { error } = await supabase
        .from('wishlist_items')
        .delete()
        .eq('user_id', user.id)
        .eq('product_id', productId);

      if (error) throw error;
      await fetchWishlistItems();
      toast({
        title: "Removed from wishlist",
        description: "Item has been removed from your wishlist."
      });

      // Track interaction
      await logInteraction({
        productId,
        interactionType: 'wishlist_add',
        metadata: { source: 'wishlist', action: 'remove' }
      });
    } catch (err) {
      console.error('Error removing from wishlist:', err);
      toast({
        title: "Error",
        description: "Failed to remove item from wishlist.",
        variant: "destructive"
      });
    }
  };

  const isInWishlist = (productId: string) => {
    return wishlistItems.some(item => item.product_id === productId);
  };

  useEffect(() => {
    if (!autoFetch) return;
    if (isAuthenticated) {
      void fetchWishlistItems();
    } else {
      setWishlistItems([]);
    }
  }, [isAuthenticated, user, autoFetch, fetchWishlistItems]);

  // Realtime wishlist sync
  useEffect(() => {
    if (!user) return;
    const channel = supabase
      .channel(`wishlist_changes_${user.id}`)
      .on(
        'postgres_changes',
        { event: '*', schema: 'public', table: 'wishlist_items', filter: `user_id=eq.${user.id}` },
        () => {
          void fetchWishlistItems();
        }
      )
      .subscribe();
    return () => {
      supabase.removeChannel(channel);
    };
  }, [user, fetchWishlistItems]);

  return {
    wishlistItems,
    loading,
    addToWishlist,
    removeFromWishlist,
    isInWishlist,
    fetchWishlistItems
  };
};