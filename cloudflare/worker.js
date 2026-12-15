import { DurableObject, WorkerEntrypoint } from "cloudflare:workers";
import { apiEnv, internalHost, route, unavailable } from "./router.js";

export default {
  fetch(request, env) { return route(request, env); }
};

// Reachable only through the UI's outbound HTTPS intercept. No public handler for this class.
export class Backend extends WorkerEntrypoint {
  fetch(request) { return route(request, this.env, true); }
}

class Service extends DurableObject {
  async fetch(request) {
    if (this.env.RELEASE_STATUS !== "approved") return unavailable();
    try {
      this.starting ??= this.ready().finally(() => { this.starting = undefined; });
      const port = await this.starting;
      const url = new URL(request.url);
      url.protocol = "http:";
      const forwarded = new Request(url, request);
      forwarded.headers.set("X-Forwarded-Proto", "https");
      return await port.fetch(forwarded);
    } catch {
      return unavailable();
    }
  }

  async ready() {
    const container = this.ctx.container;
    if (!container.running) await this.start(container);
    await container.setInactivityTimeout(10 * 60 * 1000);
    const port = container.getTcpPort(this.port);
    const deadline = Date.now() + 60_000;
    while (Date.now() < deadline && container.running) {
      try {
        const res = await port.fetch("http://container" + this.probe, {signal: AbortSignal.timeout(3000)});
        await res.body?.cancel();
        if (res.ok) return port;
      } catch {
        // The port may not be listening during model initialization.
      }
      await scheduler.wait(750);
    }
    throw new Error("Readiness timeout");
  }
}

export class TrustApi extends Service {
  port = 8080;
  probe = "/ready";
  start(container) {
    container.start({
      image: container.images.base, instance: "standard-3",
      entrypoint: ["python", "/app/cloudflare_start.py"],
      env: apiEnv(this.env), enableInternet: true
    });
  }
}

export class TrustUi extends Service {
  port = 8501;
  probe = "/_stcore/health";
  async start(container) {
    await container.interceptOutboundHttps(internalHost, this.ctx.exports.Backend);
    container.start({
      image: container.images.base, instance: "basic", enableInternet: false,
      env: {
        BACKEND_URL: "https://" + internalHost,
        REQUESTS_CA_BUNDLE: "/etc/cloudflare/certs/cloudflare-containers-ca.crt",
        AUTH_MODE: "apikey",
        STREAMLIT_BROWSER_SERVER_ADDRESS: this.env.ACCESS_HOST
      }
    });
  }
}
