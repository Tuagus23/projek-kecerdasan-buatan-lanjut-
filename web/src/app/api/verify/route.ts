import {
  databaseConfigured,
  findSyntheticVehicle,
  logDatabaseError,
} from "@/lib/database";
import { parseVerificationInput, verifyPlate } from "@/lib/verification";
export const runtime = "nodejs";
export const dynamic = "force-dynamic";
const headers = { "Cache-Control": "no-store" };
export async function POST(request: Request) {
  const contentType = request.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json"))
    return Response.json(
      { detail: "Gunakan JSON untuk permintaan pencocokan." },
      { status: 415, headers },
    );
  if (Number(request.headers.get("content-length")) > 4096)
    return Response.json(
      { detail: "Permintaan pencocokan terlalu besar." },
      { status: 413, headers },
    );
  let input;
  try {
    const text = await request.text();
    if (new TextEncoder().encode(text).length > 4096)
      return Response.json(
        { detail: "Permintaan pencocokan terlalu besar." },
        { status: 413, headers },
      );
    input = parseVerificationInput(JSON.parse(text));
  } catch {
    return Response.json(
      { detail: "Permintaan JSON tidak valid." },
      { status: 400, headers },
    );
  }
  if (!input)
    return Response.json(
      { detail: "Isi NRKB lengkap dan konfirmasi dengan format yang benar." },
      { status: 400, headers },
    );
  if (!databaseConfigured())
    return Response.json(
      {
        detail:
          "Data contoh belum tersedia. Coba lagi sebentar untuk mencocokkan nomor pelat.",
      },
      { status: 503, headers },
    );
  try {
    return Response.json(await verifyPlate(input, findSyntheticVehicle), {
      headers,
    });
  } catch (error) {
    logDatabaseError("verify", error);
    return Response.json(
      {
        detail:
          "Data contoh belum dapat diakses. Tunggu sebentar, lalu coba cocokkan kembali.",
      },
      { status: 503, headers },
    );
  }
}
