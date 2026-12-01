import { NextRequest } from "next/server";
export const runtime = "nodejs";
export const dynamic = "force-dynamic";
type Context = { params: Promise<{ path: string[] }> };
async function proxy(request: NextRequest, context: Context) {
  const { path } = await context.params;
  if (
    !/^(health|research|analyze|verify|jobs\/[a-zA-Z0-9_-]+)$/.test(
      path.join("/"),
    )
  ) {
    return Response.json({ detail: "Rute tidak tersedia." }, { status: 404 });
  }
  const base =
    process.env.RESEARCH_API_URL ??
    (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : "");
  if (!base)
    return Response.json(
      {
        detail:
          "Server riset belum terhubung. Deteksi foto tetap tersedia di browser.",
      },
      { status: 503 },
    );
  try {
    const headers = new Headers();
    const contentType = request.headers.get("content-type");
    if (contentType) headers.set("content-type", contentType);
    const options: RequestInit & { duplex?: "half" } = {
      method: request.method,
      headers,
      cache: "no-store",
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(30000)]),
    };
    if (!["GET", "HEAD"].includes(request.method)) {
      options.body = request.body;
      options.duplex = "half";
    }
    const response = await fetch(
      `${base.replace(/\/$/, "")}/api/${path.join("/")}`,
      options,
    );
    return new Response(response.body, {
      status: response.status,
      headers: {
        "content-type":
          response.headers.get("content-type") ?? "application/json",
      },
    });
  } catch {
    return Response.json(
      {
        detail:
          "Server riset tidak merespons. Periksa koneksinya lalu coba lagi.",
      },
      { status: 503 },
    );
  }
}
export { proxy as GET, proxy as POST, proxy as DELETE };
