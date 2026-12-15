import { createRemoteJWKSet, jwtVerify } from "jose";

export const internalHost = "api.trustrag.internal";
const secrets = ["API_KEYS", "DOCUMENT_POLICY_JSON", "GROQ_API_KEY", "QDRANT_API_KEY",
  "QDRANT_COLLECTION", "QDRANT_CLUSTER_ENDPOINT", "DATABASE_URL", "CHAT_DATABASE_URL"];

export function unavailable() {
  return new Response("Service unavailable", {status: 503, headers: {
    "Cache-Control": "no-store", "Retry-After": "10"
  }});
}

export function apiEnv(env) {
  const mode = env.GUARD_MODE ?? "single_call";
  if (!["single_call", "nemo", "combined"].includes(mode)) throw new Error("Invalid guard mode");
  const values = {GUARD_MODE: mode};
  for (const key of secrets) {
    const value = env[key];
    if (typeof value !== "string" || !value.trim() || value.includes("\0") ||
        new TextEncoder().encode(key + value).length > 16000) {
      throw new Error("Incomplete container configuration");
    }
    values[key] = value;
  }
  return values;
}

let keySet;
let currentIssuer;
export async function verifyAccess(request, env, keys) {
  const token = request.headers.get("Cf-Access-Jwt-Assertion");
  if (!token || !env.ACCESS_AUD || !/^[a-z0-9-]+\.cloudflareaccess\.com$/.test(env.ACCESS_TEAM_DOMAIN)) {
    throw new Error("Access required");
  }
  const issuer = "https://" + env.ACCESS_TEAM_DOMAIN;
  if (!keys && currentIssuer !== issuer) {
    keySet = createRemoteJWKSet(new URL(issuer + "/cdn-cgi/access/certs"));
    currentIssuer = issuer;
  }
  await jwtVerify(token, keys ?? keySet, {
    issuer, audience: env.ACCESS_AUD, algorithms: ["RS256"], requiredClaims: ["exp", "iat"]
  });
}

function apiRoute(request, path) {
  if (request.method === "GET") return ["/", "/ready", "/config", "/v1/threads"].includes(path)
    || /^\/v1\/threads\/[\w-]+$/.test(path);
  if (request.method === "POST") return ["/query", "/v1/chat/stream", "/v1/feedback"].includes(path);
  return request.method === "DELETE" && /^\/v1\/threads\/[\w-]+$/.test(path);
}

function privateHeaders(request, api) {
  const headers = new Headers(request.headers);
  for (const name of Array.from(headers.keys())) {
    if (name.startsWith("cf-") || name.startsWith("x-forwarded-") ||
        ["authorization", "x-user-id", "x-eval-trace", "forwarded"].includes(name)) headers.delete(name);
  }
  if (api) {
    headers.delete("cookie");
  } else {
    headers.delete("x-api-key");
    const cookies = (headers.get("cookie") || "").split(";")
      .filter(v => v.trim() && !/^cf_authorization=/i.test(v.trim()));
    if (cookies.length) headers.set("cookie", cookies.join(";"));
    else headers.delete("cookie");
  }
  return headers;
}

export async function route(request, env, internal = false, verify = verifyAccess) {
  if (env.RELEASE_STATUS !== "approved") return unavailable();
  const url = new URL(request.url);
  if (internal) {
    if (url.origin !== "https://" + internalHost) return new Response(null, {status: 403});
  } else {
    if (url.protocol !== "https:" || url.host !== env.ACCESS_HOST) return new Response(null, {status: 403});
    try { await verify(request, env); }
    catch { return new Response(null, {status: 403}); }
  }
  const api = internal || url.pathname.startsWith("/api/");
  if (api) {
    if (!internal) url.pathname = url.pathname.slice(4);
    if (!apiRoute(request, url.pathname)) return new Response(null, {status: 404});
    if (!["/", "/ready"].includes(url.pathname) && !request.headers.get("x-api-key")) {
      return new Response(null, {status: 401});
    }
  }
  try {
    const stub = (api ? env.API : env.UI).getByName("primary");
    const forwarded = new Request(url, request);
    for (const name of Array.from(forwarded.headers.keys())) forwarded.headers.delete(name);
    for (const [name, value] of privateHeaders(request, api)) forwarded.headers.set(name, value);
    // Do not buffer, clone, decode or rebuild the response. This preserves SSE and WebSockets.
    return await stub.fetch(forwarded);
  } catch {
    return unavailable();
  }
}
