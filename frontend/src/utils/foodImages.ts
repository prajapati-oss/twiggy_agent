const FOOD_IMAGE_MAP: Array<[RegExp, string]> = [
  [/dosa|uttapam|idli|vada|pongal/i, "https://images.unsplash.com/photo-1630383249896-424e482df921?auto=format&fit=crop&w=500&q=80"],
  [/biryani|pulao|rice/i, "https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?auto=format&fit=crop&w=500&q=80"],
  [/paneer|tikka|kadai|masala|makhani/i, "https://images.unsplash.com/photo-1631452180519-c014fe946bc7?auto=format&fit=crop&w=500&q=80"],
  [/chaat|samosa|kachori|pani puri|bhel|pakora/i, "https://images.unsplash.com/photo-1601050690597-df0568f70950?auto=format&fit=crop&w=500&q=80"],
  [/noodle|hakka|chowmein/i, "https://images.unsplash.com/photo-1585032226651-759b368d7246?auto=format&fit=crop&w=500&q=80"],
  [/manchurian|momos|dimsum|chilli/i, "https://images.unsplash.com/photo-1534422298391-e4f8c172dddb?auto=format&fit=crop&w=500&q=80"],
  [/gulab|jamun|halwa|kheer|rasmalai|laddu|sweet|jalebi/i, "https://images.unsplash.com/photo-1589119908995-c6837fa14848?auto=format&fit=crop&w=500&q=80"],
  [/cake|brownie|ice cream|dessert|pastry|waffle/i, "https://images.unsplash.com/photo-1551024601-bec78aea704b?auto=format&fit=crop&w=500&q=80"],
  [/salad|bowl|healthy|quinoa|oats|sprout/i, "https://images.unsplash.com/photo-1512621776951-a57141f2eefd?auto=format&fit=crop&w=500&q=80"],
  [/fish|prawn|shrimp|crab|seafood/i, "https://images.unsplash.com/photo-1565557623262-b51c2513a641?auto=format&fit=crop&w=500&q=80"],
  [/chicken|mutton|kebab|tandoori/i, "https://images.unsplash.com/photo-1599487488170-d11ec9c172f0?auto=format&fit=crop&w=500&q=80"],
  [/naan|roti|paratha|kulcha|dal|curry/i, "https://images.unsplash.com/photo-1585937421612-70a008356fbe?auto=format&fit=crop&w=500&q=80"],
];

const FALLBACK_FOOD_IMG =
  "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=500&q=80";

export function getDishImageUrl(dishName: string): string {
  for (const [pattern, url] of FOOD_IMAGE_MAP) {
    if (pattern.test(dishName)) {
      return url;
    }
  }
  return FALLBACK_FOOD_IMG;
}
