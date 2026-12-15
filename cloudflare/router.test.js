import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { generateKeyPair, SignJWT } from "jose";
import { apiEnv, internalHost, route, verifyAccess } from "./router.js";

const host = "review.example.org";
const request = (path, options) => new Request("https://" + host + path, options);
const accept = async () => {};
function env(fetch) {
  const binding = {getByName(name) { assert.equal(name, "primary"); return {fetch}; }};
  return {ACCESS_HOST: host, API: binding, UI: binding, RELEASE_STATUS: "approved"};
}

test("the committed deployment profile cannot serve public traffic", async () => {
  const cfg = JSON.parse(readFileSync(new URL("../wrangler.jsonc", import.meta.url)));
  assert.equal(cfg.workers_dev, false);
  assert.equal(cfg.preview_urls, false);
  assert.deepEqual(cfg.routes, []);
  assert.equal(cfg.vars.RELEASE_STATUS, "hold");
  assert.equal((await route(request("/"), cfg.vars)).status, 503);
  assert.equal((await route(request("/query"), cfg.vars, true)).status, 503);
  assert.deepEqual(cfg.containers.map(v => v.images.base.build_context), [".","./ui"]);
});

test("Access signature, issuer, expiry and audience are required", async () => {
  const {publicKey, privateKey} = await generateKeyPair("RS256");
  const cfg = {ACCESS_TEAM_DOMAIN: "team.cloudflareaccess.com", ACCESS_AUD: "review"};
  const sign = (aud, exp, issuer) => new SignJWT({}).setProtectedHeader({alg:"RS256"})
    .setAudience(aud).setIssuedAt().setIssuer(issuer).setExpirationTime(exp).sign(privateKey);
  const check = async (aud, exp, domain = "team.cloudflareaccess.com") => {
    const jwt = await sign(aud, exp, "https://" + domain);
    await verifyAccess(request("/", {headers: {"cf-access-jwt-assertion": jwt}}), cfg, publicKey);
  };
  await check("review", "1m");
  await assert.rejects(check("other", "1m"));
  await assert.rejects(check("review", 1));
  await assert.rejects(check("review", "1m", "elsewhere.cloudflareaccess.com"));
  await assert.rejects(verifyAccess(request("/"), cfg, publicKey));
});

test("untrusted routes, missing identity and unavailable upstream fail closed", async () => {
  const cfg = env(async () => { throw Error("private details"); });
  assert.equal((await route(request("/"), cfg)).status, 403);
  assert.equal((await route(request("/api/config"), cfg, false, accept)).status, 401);
  assert.equal((await route(request("/api/graph"), cfg, false, accept)).status, 404);
  assert.equal((await route(request("/config"), cfg, true)).status, 403);
  assert.equal((await route(request("/api/ready"), cfg, false, accept)).status, 503);
  assert.equal((await route(request("/api/v1/chat/stream"), cfg, false, accept)).status, 404);
  assert.throws(() => apiEnv({}));
});

test("container bindings preserve guard modes without forwarding unrelated secrets", () => {
  const cfg = {
    API_KEYS:"fixture", DOCUMENT_POLICY_JSON:"{}", GROQ_API_KEY:"fixture",
    QDRANT_API_KEY:"fixture", QDRANT_COLLECTION:"fixture", QDRANT_CLUSTER_ENDPOINT:"fixture",
    DATABASE_URL:"fixture", CHAT_DATABASE_URL:"fixture", ACCESS_AUD:"edge-only"
  };
  assert.equal(apiEnv(cfg).GUARD_MODE, "single_call");
  for (const GUARD_MODE of ["nemo","combined"]) {
    const values = apiEnv({...cfg, GUARD_MODE});
    assert.equal(values.GUARD_MODE, GUARD_MODE);
    assert.equal(values.ACCESS_AUD, undefined);
  }
  assert.throws(() => apiEnv({...cfg, GUARD_MODE:"off"}));
});

test("API POST preserves its body, authentication and streaming response", async () => {
  let received;
  const stream = new Response("event: done\\n", {headers: {"content-type":"text/event-stream"}});
  const cfg = env(async req => { received = req; return stream; });
  const result = await route(request("/api/v1/chat/stream", {method:"POST", body:"{}", headers:{
    "x-api-key":"fixture", "cf-access-jwt-assertion":"fixture", "cookie":"session=fixture",
    "x-user-id":"untrusted", "x-eval-trace":"true"
  }}), cfg, false, accept);
  assert.equal(result, stream);
  assert.equal(new URL(received.url).pathname, "/v1/chat/stream");
  assert.equal(await received.text(), "{}");
  assert.equal(received.headers.get("x-api-key"), "fixture");
  for (const key of ["cookie","x-user-id","x-eval-trace","cf-access-jwt-assertion"]) {
    assert.equal(received.headers.has(key),false);
  }
});

test("Streamlit upgrades retain origin and XSRF cookies, without the Access cookie", async () => {
  let received;
  const response = {status:101};
  const cfg = env(async req => { received = req; return response; });
  const result = await route(request("/_stcore/stream", {headers:{
    upgrade:"websocket", origin:"https://" + host,
    cookie:"CF_Authorization=fixture; _streamlit_xsrf=fixture", "x-api-key":"fixture"
  }}), cfg, false, accept);
  assert.equal(result,response);
  assert.equal(received.headers.get("upgrade"), "websocket");
  assert.equal(received.headers.get("origin"), "https://" + host);
  assert.equal(received.headers.get("cookie"), "_streamlit_xsrf=fixture");
  assert.equal(received.headers.has("x-api-key"),false);
});

test("only the UI intercept hostname can reach internal API routes", async () => {
  const cfg = env(async req => new Response(new URL(req.url).pathname));
  const res = await route(new Request("https://" + internalHost + "/config", {
    headers: {"x-api-key":"fixture"}
  }), cfg, true);
  assert.equal(await res.text(),"/config");
  assert.equal((await route(new Request("https://" + internalHost + "/docs"), cfg,true)).status,404);
});
