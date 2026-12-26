import assert from "node:assert/strict";
import { test } from "node:test";

import { apiUrl, getBackendStatus } from "./backend.ts";

const replyWith = (body: string, status = 200): typeof fetch =>
  async () => new Response(body, { status });

test("apiUrl uses the local default when unset or empty", () => {
  assert.equal(apiUrl({}), "http://127.0.0.1:8000");
  assert.equal(apiUrl({ WORKSPACE_API_URL: "" }), "http://127.0.0.1:8000");
});

test("apiUrl removes trailing slashes", () => {
  assert.equal(apiUrl({ WORKSPACE_API_URL: "http://api.test/" }), "http://api.test");
});

test("a healthy API is connected", async () => {
  let requested = "";
  const fetchImpl: typeof fetch = async (input) => {
    requested = String(input);
    return new Response('{"status":"ok"}');
  };
  assert.equal(await getBackendStatus("http://api.test", fetchImpl), "connected");
  assert.equal(requested, "http://api.test/health");
});

test("errors and unexpected replies are unreachable", async () => {
  const failing: typeof fetch = async () => {
    throw new TypeError("connection refused");
  };
  assert.equal(await getBackendStatus("http://api.test", failing), "unreachable");
  for (const reply of [
    replyWith('{"status":"ok"}', 503),
    replyWith("<html>another service</html>"),
    replyWith('{"status":"starting"}'),
    replyWith("null"),
  ]) {
    assert.equal(await getBackendStatus("http://api.test", reply), "unreachable");
  }
});
