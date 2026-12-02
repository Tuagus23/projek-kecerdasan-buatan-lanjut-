export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      ...options,
      signal: options.signal
        ? AbortSignal.any([
            options.signal,
            AbortSignal.timeout(options.method === "POST" ? 120000 : 15000),
          ])
        : AbortSignal.timeout(15000),
    });
  } catch (error) {
    if (options.signal?.aborted)
      throw new DOMException("Dibatalkan", "AbortError");
    throw new Error(
      "Layanan tidak merespons. Periksa koneksi internet, lalu coba lagi.",
    );
  }
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json"))
    throw new Error(
      "Layanan belum tersedia. Coba lagi sebentar; pemeriksaan foto di perangkat tetap bisa digunakan.",
    );
  const payload: T & { detail?: unknown } = await response.json();
  if (!response.ok)
    throw new Error(
      typeof payload.detail === "string"
        ? payload.detail
        : "Permintaan belum dapat diproses. Periksa berkas lalu coba lagi.",
    );
  return payload;
}
export function downloadFile(
  content: string,
  filename: string,
  type = "application/json",
) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
