import type { NextRequest } from "next/server";

export const runtime = "nodejs";

const backend = (
  process.env.INTERNAL_API_URL ?? process.env.API_PROXY_TARGET ?? "http://127.0.0.1:8000"
).replace(/\/$/, "");

type RouteCtx = { params: Promise<{ path?: string[] }> };

async function forward(request: NextRequest, method: string, segments: string[]) {
  const subpath = segments.length ? segments.join("/") : "";
  const url = `${backend}/api/v1/${subpath}${request.nextUrl.search}`;
  try {
    const headers: Record<string, string> = {};
    const ct = request.headers.get("content-type");
    if (ct) {
      headers["Content-Type"] = ct;
    }
    const init: RequestInit = {
      method,
      headers,
      cache: "no-store",
    };
    if (method !== "GET" && method !== "HEAD") {
      init.body = await request.arrayBuffer();
    }
    const res = await fetch(url, init);
    const out = new Headers();
    const outCt = res.headers.get("content-type");
    if (outCt) {
      out.set("Content-Type", outCt);
    }
    return new Response(res.body, { status: res.status, headers: out });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    if (/ECONNREFUSED|fetch failed|ENOTFOUND|ECONNRESET|ECONNABORTED/i.test(message)) {
      return Response.json(
        {
          detail:
            "Backend API is not running on port 8000. In a separate terminal: cd into the project, `source .venv/bin/activate`, then run `earnings-tone-api`.",
        },
        { status: 503 },
      );
    }
    return Response.json({ detail: `Proxy error: ${message.slice(0, 300)}` }, { status: 502 });
  }
}

async function handle(method: string, request: NextRequest, ctx: RouteCtx) {
  const { path } = await ctx.params;
  return forward(request, method, path ?? []);
}

export const GET = (req: NextRequest, ctx: RouteCtx) => handle("GET", req, ctx);
export const HEAD = (req: NextRequest, ctx: RouteCtx) => handle("HEAD", req, ctx);
export const POST = (req: NextRequest, ctx: RouteCtx) => handle("POST", req, ctx);
export const PUT = (req: NextRequest, ctx: RouteCtx) => handle("PUT", req, ctx);
export const PATCH = (req: NextRequest, ctx: RouteCtx) => handle("PATCH", req, ctx);
export const DELETE = (req: NextRequest, ctx: RouteCtx) => handle("DELETE", req, ctx);
