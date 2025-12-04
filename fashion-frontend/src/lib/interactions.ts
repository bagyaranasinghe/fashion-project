import { supabase } from "@/integrations/supabase/client";

const SESSION_KEY = "luxe_session_id";

export const INTERACTION_EVENTS = [
  "view",
  "search_click",
  "wishlist_add",
  "add_to_cart",
  "remove_from_cart",
  "checkout_start",
  "abandon_cart",
  "purchase",
] as const;

export type InteractionType = (typeof INTERACTION_EVENTS)[number];

export function getSessionId(): string {
  let sid = localStorage.getItem(SESSION_KEY);
  if (!sid) {
    if (typeof crypto.randomUUID === "function") {
      sid = crypto.randomUUID();
    } else {
      const template = "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx";
      sid = template.replace(/[xy]/g, (char) => {
        const random = crypto.getRandomValues(new Uint8Array(1))[0] & 15;
        const value = char === "x" ? random : (random & 0x3) | 0x8;
        return value.toString(16);
      });
    }
    localStorage.setItem(SESSION_KEY, sid);
  }
  return sid;
}

type InteractionPayload = {
  productId: string;
  interactionType: InteractionType;
  metadata?: Record<string, unknown> | null;
};

export async function logInteraction({ productId, interactionType, metadata = null }: InteractionPayload): Promise<void> {
  try {
    const { data } = await supabase.auth.getSession();
    const userId = data.session?.user?.id ?? null;
    const sessionId = getSessionId();
    await supabase.from("product_interactions").insert({
      user_id: userId,
      session_id: sessionId,
      product_id: productId,
      interaction_type: interactionType,
      metadata,
    });
  } catch (_) {
    // non-blocking, ignore errors
  }
}

