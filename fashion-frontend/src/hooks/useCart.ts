import { useState, useEffect, useCallback } from 'react';
import { supabase } from '@/integrations/supabase/client';
import { useAuth } from './useAuth';
import { useToast } from '@/hooks/use-toast';
import { logInteraction } from '@/lib/interactions';

export interface CartItem {
  id: string;
  user_id: string;
  product_id: string;
  variant_id?: string;
  quantity: number;
  created_at: string;
  updated_at: string;
  product?: {
    id: string;
    name: string;
    price: number;
    images: string[];
  };
  variant?: {
    id: string;
    name: string;
    value: string;
    price_adjustment: number;
  };
}

interface UseCartOptions {
  autoFetch?: boolean;
}

export const useCart = (options: UseCartOptions = {}) => {
  const { autoFetch = true } = options;
  const [cartItems, setCartItems] = useState<CartItem[]>([]);
  const [loading, setLoading] = useState(false);
  const { user, isAuthenticated } = useAuth();
  const { toast } = useToast();

  const fetchCartItems = useCallback(async () => {
    if (!isAuthenticated || !user) return;

    try {
      setLoading(true);
      const { data, error } = await supabase
        .from('cart_items')
        .select(`
          *,
          product:products(id, name, price, images),
          variant:product_variants(id, name, value, price_adjustment)
        `)
        .eq('user_id', user.id)
        .order('created_at', { ascending: false });

      if (error) throw error;
      setCartItems(data || []);
    } catch (err) {
      console.error('Error fetching cart items:', err);
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated, user]);

  const addToCart = async (productId: string, variantId?: string, quantity: number = 1) => {
    if (!isAuthenticated || !user) {
      toast({
        title: "Please sign in",
        description: "You need to be signed in to add items to your cart.",
        variant: "destructive"
      });
      return;
    }

    try {
      // Check if item already exists in cart
      let query = supabase
        .from('cart_items')
        .select('*')
        .eq('user_id', user.id)
        .eq('product_id', productId);

      // Handle null variant_id correctly
      if (variantId) {
        query = query.eq('variant_id', variantId);
      } else {
        query = query.is('variant_id', null);
      }

      const { data: existingItem } = await query.maybeSingle();

      const previousQuantity = existingItem?.quantity ?? 0;
      const newQuantity = previousQuantity + quantity;

      if (existingItem) {
        const { error } = await supabase
          .from('cart_items')
          .update({ quantity: newQuantity })
          .eq('id', existingItem.id);

        if (error) throw error;
      } else {
        const { error } = await supabase
          .from('cart_items')
          .insert({
            user_id: user.id,
            product_id: productId,
            variant_id: variantId || null,
            quantity
          });

        if (error) throw error;
      }

      await fetchCartItems();
      toast({
        title: "Added to cart",
        description: "Item has been added to your cart successfully."
      });

      await logInteraction({
        productId,
        interactionType: 'add_to_cart',
        metadata: {
          variant_id: variantId || null,
          quantity_added: quantity,
          previous_quantity: previousQuantity,
          new_quantity: newQuantity,
          source: 'cart'
        }
      });

    } catch (err) {
      console.error('Error adding to cart:', err);
      toast({
        title: "Error",
        description: "Failed to add item to cart. Please try again.",
        variant: "destructive"
      });
    }
  };

  const updateCartItemQuantity = async (itemId: string, quantity: number) => {
    const existing = cartItems.find(item => item.id === itemId);
    if (!existing) return;

    if (quantity <= 0) {
      await removeFromCart(itemId);
      return;
    }

    try {
      const { error } = await supabase
        .from('cart_items')
        .update({ quantity })
        .eq('id', itemId);

      if (error) throw error;
      await fetchCartItems();

      const quantityChange = quantity - existing.quantity;
      if (quantityChange !== 0) {
        await logInteraction({
          productId: existing.product_id,
          interactionType: quantityChange > 0 ? 'add_to_cart' : 'remove_from_cart',
          metadata: {
            variant_id: existing.variant_id ?? null,
            quantity_change: Math.abs(quantityChange),
            previous_quantity: existing.quantity,
            new_quantity: quantity,
            source: 'cart_quantity_update'
          }
        });
      }
    } catch (err) {
      console.error('Error updating cart item:', err);
      toast({
        title: "Error",
        description: "Failed to update item quantity.",
        variant: "destructive"
      });
    }
  };

  const removeFromCart = async (itemId: string) => {
    const existing = cartItems.find(item => item.id === itemId);

    try {
      const { error } = await supabase
        .from('cart_items')
        .delete()
        .eq('id', itemId);

      if (error) throw error;
      await fetchCartItems();
      toast({
        title: "Removed from cart",
        description: "Item has been removed from your cart."
      });

      if (existing) {
        await logInteraction({
          productId: existing.product_id,
          interactionType: 'remove_from_cart',
          metadata: {
            variant_id: existing.variant_id ?? null,
            quantity: existing.quantity,
            source: 'cart_remove'
          }
        });
      }
    } catch (err) {
      console.error('Error removing from cart:', err);
      toast({
        title: "Error",
        description: "Failed to remove item from cart.",
        variant: "destructive"
      });
    }
  };

  const clearCart = async () => {
    if (!user) return;

    try {
      const { error } = await supabase
        .from('cart_items')
        .delete()
        .eq('user_id', user.id);

      if (error) throw error;
      setCartItems([]);
    } catch (err) {
      console.error('Error clearing cart:', err);
    }
  };

  const getCartTotal = () => {
    return cartItems.reduce((total, item) => {
      const basePrice = item.product?.price || 0;
      const variantAdjustment = item.variant?.price_adjustment || 0;
      return total + ((basePrice + variantAdjustment) * item.quantity);
    }, 0);
  };

  const getCartItemCount = () => {
    return cartItems.reduce((count, item) => count + item.quantity, 0);
  };

  useEffect(() => {
    if (!autoFetch) return;
    if (isAuthenticated) {
      void fetchCartItems();
    } else {
      setCartItems([]);
    }
  }, [isAuthenticated, user, autoFetch, fetchCartItems]);

  // Realtime updates for cart items across the app
  useEffect(() => {
    if (!user) return;
    const channel = supabase
      .channel(`cart_items_changes_${user.id}`)
      .on(
        'postgres_changes',
        {
          event: '*',
          schema: 'public',
          table: 'cart_items',
          filter: `user_id=eq.${user.id}`,
        },
        () => {
          // Refresh cart on any change
          void fetchCartItems();
        }
      )
      .subscribe();

    return () => {
      supabase.removeChannel(channel);
    };
  }, [user, fetchCartItems]);

  return {
    cartItems,
    loading,
    addToCart,
    updateCartItemQuantity,
    removeFromCart,
    clearCart,
    getCartTotal,
    getCartItemCount,
    fetchCartItems
  };
};