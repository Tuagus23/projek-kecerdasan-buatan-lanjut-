import {
  databaseConfigured,
  readDatabaseHealth,
  logDatabaseError,
} from "@/lib/database";
export const runtime = "nodejs";
export const dynamic = "force-dynamic";
const headers = { "Cache-Control": "no-store" };
export async function GET() {
  if (!databaseConfigured())
    return Response.json(
      { detail: "Database Neon belum dikonfigurasi pada lingkungan ini." },
      { status: 503, headers },
    );
  try {
    return Response.json(await readDatabaseHealth(), { headers });
  } catch (error) {
    logDatabaseError("health", error);
    return Response.json(
      {
        detail:
          "Database Neon belum dapat dihubungi. Coba periksa koneksi kembali.",
      },
      { status: 503, headers },
    );
  }
}
