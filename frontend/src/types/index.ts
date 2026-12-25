export interface UserProfile {
  user_id: string;
  address: string;
  city: string;
  latitude?: number | null;
  longitude?: number | null;
  diet: "veg" | "nonveg" | "jain" | "eggetarian";
  allergens: string[];
  default_budget?: number | null;
}

export interface User {
  id: string;
  name: string;
  email: string;
  is_eval: boolean;
  profile?: UserProfile | null;
}

export interface CartItem {
  id: string;
  dish_id: string;
  dish_name: string;
  veg_type: string;
  jain_friendly: boolean;
  allergens: string[];
  quantity: number;
  unit_price: number;
  subtotal: number;
}

export interface Cart {
  id: string;
  user_id: string;
  restaurant_id?: string | null;
  restaurant_name?: string | null;
  items: CartItem[];
  subtotal: number;
  delivery_fee: number;
  tax_amount: number;
  total_amount: number;
  estimated_delivery_minutes?: number | null;
  eta_is_exact?: boolean | null;
  warnings: string[];
}

export interface OrderPreview {
  confirmation_id: string;
  cart_id: string;
  restaurant_id: string;
  restaurant_name: string;
  delivery_address: string;
  items: CartItem[];
  subtotal: number;
  delivery_fee: number;
  tax_amount: number;
  total_amount: number;
  estimated_delivery_minutes: number;
  eta_is_exact: boolean;
  expires_at: string;
  requires_high_value_confirmation: boolean;
  confirmation_instructions: string;
}

export interface DeliveryEvent {
  id: string;
  status: string;
  message: string;
  created_at: string;
}

export interface OrderItem {
  id: string;
  dish_id: string;
  dish_name_snapshot: string;
  quantity: number;
  unit_price: number;
  subtotal: number;
}

export interface Order {
  id: string;
  user_id: string;
  restaurant_id: string;
  restaurant_name?: string | null;
  confirmation_id: string;
  subtotal: number;
  delivery_fee: number;
  tax_amount: number;
  total_amount: number;
  delivery_address: string;
  order_status: string;
  estimated_delivery_minutes: number;
  cancellation_reason?: string | null;
  created_at: string;
  updated_at: string;
  items: OrderItem[];
  events: DeliveryEvent[];
}

export interface ToolTrace {
  tool: string;
  args?: Record<string, unknown>;
  status: "running" | "ok" | "error";
  duration_ms?: number;
  result?: unknown;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_calls?: ToolTrace[] | null;
  created_at: string;
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages?: ChatMessage[];
}
