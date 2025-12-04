import { useQuery, UseQueryResult } from "@tanstack/react-query";
import { RECOMMENDATIONS_API_BASE_URL, RECOMMENDATIONS_DEFAULT_LIMIT } from "@/config/recommendations";

export interface RecommendationProduct {
  id: string;
  name: string;
  slug?: string | null;
  price?: number | null;
  compare_at_price?: number | null;
  imageUrl?: string | null;
  images?: string[];
  score?: number;
  metadata?: Record<string, unknown> | null;
}

type RecommendationResponse = unknown;
type RecommendationRecord = Record<string, unknown>;

const isRecord = (value: unknown): value is RecommendationRecord =>
  typeof value === "object" && value !== null;

const getValue = (record: RecommendationRecord, key: string): unknown => record[key];

const toNumberOrNull = (value: unknown): number | null => {
  if (typeof value === "number") {
    return value;
  }
  if (value != null) {
    const parsed = Number(value);
    if (!Number.isNaN(parsed)) {
      return parsed;
    }
  }
  return null;
};

const toStringOrNull = (value: unknown): string | null => {
  if (typeof value === "string") {
    return value;
  }
  if (value != null && typeof value === "number") {
    return String(value);
  }
  return null;
};

const parseStringArray = (value: string): string[] => {
  const trimmed = value.trim();
  if (!trimmed) {
    return [];
  }

  if (trimmed.startsWith("[") && trimmed.endsWith("]")) {
    const urlMatches = trimmed.match(/https?:\/\/[^'"\]]+/g);
    if (urlMatches && urlMatches.length > 0) {
      return urlMatches;
    }

    try {
      const normalized = trimmed
        .replace(/'/g, '"')
        .replace(/,\s*]/g, "]");
      const parsed = JSON.parse(normalized);
      if (Array.isArray(parsed)) {
        return parsed
          .map((entry) => (typeof entry === "string" ? entry : null))
          .filter((entry): entry is string => Boolean(entry?.trim()));
      }
    } catch (error) {
      // swallow parse errors; fall back below
    }

    const quotedMatches = Array.from(
      trimmed.matchAll(/['"]([^'"]+)['"]/g),
      (match) => match[1]
    ).filter(Boolean);
    if (quotedMatches.length > 0) {
      return quotedMatches;
    }
  }

  if (
    (trimmed.startsWith("'") && trimmed.endsWith("'")) ||
    (trimmed.startsWith('"') && trimmed.endsWith('"'))
  ) {
    return [trimmed.slice(1, -1)];
  }

  return [trimmed];
};

const extractImageUrl = (value: unknown): string | null => {
  const directValue = toStringOrNull(value);
  if (directValue) {
    const parsed = parseStringArray(directValue);
    return parsed.length > 0 ? parsed[0] : directValue;
  }

  if (isRecord(value)) {
    const candidateKeys = [
      "url",
      "src",
      "image",
      "image_url",
      "imageUrl",
      "href",
      "path",
    ];
    for (const key of candidateKeys) {
      const nestedValue = toStringOrNull(value[key]);
      if (nestedValue) {
        return nestedValue;
      }
    }
  }

  return null;
};

const toStringArray = (value: unknown): string[] => {
  if (!Array.isArray(value)) {
    if (typeof value === "string") {
      return parseStringArray(value);
    }
    return [];
  }
  const results: string[] = [];
  for (const entry of value) {
    if (typeof entry === "string") {
      const parsed = parseStringArray(entry);
      results.push(...parsed);
    } else {
      const url = extractImageUrl(entry);
      if (url) {
        results.push(url);
      }
    }
  }
  return results;
};

const pickFirstString = (values: unknown[]): string | null => {
  for (const value of values) {
    const url = extractImageUrl(value);
    if (url) {
      return url;
    }
  }
  return null;
};

const normalizeRecommendation = (item: unknown): RecommendationProduct | null => {
  if (!isRecord(item)) {
    return null;
  }

  const itemProduct = getValue(item, "product");
  const source = isRecord(itemProduct) ? itemProduct : item;

  const rawId =
    getValue(source, "id") ?? getValue(source, "product_id") ?? getValue(source, "productId");
  if (!rawId) {
    return null;
  }

  const rawPrice =
    getValue(source, "price") ??
    getValue(source, "product_price") ??
    getValue(source, "sale_price") ??
    getValue(item, "price") ??
    getValue(item, "product_price");
  const price = toNumberOrNull(rawPrice);

  const rawCompare =
    getValue(source, "compare_at_price") ??
    getValue(source, "original_price") ??
    getValue(item, "compare_at_price") ??
    getValue(item, "original_price");
  const compare_at_price = toNumberOrNull(rawCompare);

  const imageCandidate = pickFirstString([
    getValue(source, "image"),
    getValue(source, "image_url"),
    getValue(source, "imageUrl"),
    getValue(source, "primary_image"),
    getValue(item, "image"),
    getValue(item, "image_url"),
    getValue(item, "imageUrl"),
    getValue(item, "primary_image"),
    Array.isArray(getValue(source, "images"))
      ? (getValue(source, "images") as unknown[])[0]
      : null,
    Array.isArray(getValue(item, "images")) ? (getValue(item, "images") as unknown[])[0] : null,
  ]);

  const sourceImages = getValue(source, "images");
  const itemImages = getValue(item, "images");
  const imagesSource = Array.isArray(sourceImages) ? sourceImages : itemImages;
  const images = toStringArray(imagesSource ?? (imageCandidate ? [imageCandidate] : []));

  const nameCandidate =
    getValue(source, "name") ??
    getValue(source, "product_name") ??
    getValue(source, "title") ??
    getValue(item, "name") ??
    getValue(item, "product_name") ??
    "Untitled Product";

  const slugCandidate =
    getValue(source, "slug") ??
    getValue(source, "product_slug") ??
    getValue(source, "handle") ??
    getValue(item, "slug") ??
    getValue(item, "product_slug") ??
    null;

  const scoreCandidate =
    getValue(item, "score") ?? getValue(source, "score");

  const rawMetadata = getValue(item, "metadata") ?? getValue(source, "metadata");

  return {
    id: String(rawId),
    name: String(nameCandidate),
    slug: toStringOrNull(slugCandidate),
    price,
    compare_at_price,
    imageUrl: imageCandidate,
    images,
    score: typeof scoreCandidate === "number" ? scoreCandidate : undefined,
    metadata: isRecord(rawMetadata) ? rawMetadata : null,
  };
};

const extractItems = (response: RecommendationResponse): RecommendationProduct[] => {
  let rawItems: unknown[] = [];

  if (Array.isArray(response)) {
    rawItems = response;
  } else if (isRecord(response)) {
    const possibleKeys = ["items", "data", "recommendations", "results"];
    for (const key of possibleKeys) {
      const candidate = response[key];
      if (Array.isArray(candidate)) {
        rawItems = candidate;
        break;
      }
    }
  }

  return rawItems
    .map(normalizeRecommendation)
    .filter((item): item is RecommendationProduct => item !== null);
};

async function fetchRecommendations(
  path: string,
  limit = RECOMMENDATIONS_DEFAULT_LIMIT
): Promise<RecommendationProduct[]> {
  const url = new URL(`${RECOMMENDATIONS_API_BASE_URL}/${path}`);
  if (limit) {
    url.searchParams.set("limit", String(Math.min(limit, 100)));
  }

  const response = await fetch(url.toString(), {
    headers: {
      Accept: "application/json",
    },
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch recommendations (${response.status})`);
  }

  if (response.status === 204) {
    return [];
  }

  const data = (await response.json()) as RecommendationResponse;
  return extractItems(data);
}

export function useUserRecommendations(
  profileId: string | null | undefined,
  limit = RECOMMENDATIONS_DEFAULT_LIMIT
): UseQueryResult<RecommendationProduct[]> {
  const resolvedProfileId = profileId ?? "guest";
  return useQuery({
    queryKey: ["recommendations", "user", resolvedProfileId, limit],
    queryFn: () => fetchRecommendations(`profiles/${resolvedProfileId}/recommendations`, limit),
    staleTime: 5 * 60 * 1000,
  });
}

export function useProductRecommendations(
  productId: string | null | undefined,
  limit = RECOMMENDATIONS_DEFAULT_LIMIT
): UseQueryResult<RecommendationProduct[]> {
  return useQuery({
    queryKey: ["recommendations", "product", productId, limit],
    queryFn: () => fetchRecommendations(`products/${productId}/recommendations`, limit),
    enabled: Boolean(productId),
    staleTime: 5 * 60 * 1000,
  });
}

