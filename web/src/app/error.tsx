"use client";
import { Button } from "@animate-ui/react/primitives/buttons/button";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <section className="error-page">
      <h1>Ruang kerja belum dapat dibuka</h1>
      <p>
        Coba muat ulang ruang kerja. Berkas asli di perangkatmu tetap tersedia.
      </p>
      <Button className="button primary" onClick={reset}>
        Coba lagi
      </Button>
    </section>
  );
}
