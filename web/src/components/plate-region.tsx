"use client";
import { useRef, useState, type PointerEvent } from "react";
import { Crop, RotateCcw } from "lucide-react";
import { Button } from "@animate-ui/react/primitives/buttons/button";
import { clampRegion } from "@/lib/plate-text";
import type { Box } from "@/lib/types";

type Props = {
  url: string;
  width: number;
  height: number;
  region: Box | null;
  disabled: boolean;
  onChange: (region: Box | null) => void;
};
export function PlateRegion({
  url,
  width,
  height,
  region,
  disabled,
  onChange,
}: Props) {
  const [open, setOpen] = useState(false);
  const drag = useRef<{ x: number; y: number } | null>(null);
  const preview = region ?? [0, 0, width, height];
  function point(event: PointerEvent<HTMLDivElement>) {
    const bounds = event.currentTarget.getBoundingClientRect();
    return {
      x: Math.max(
        0,
        Math.min(width, ((event.clientX - bounds.left) / bounds.width) * width),
      ),
      y: Math.max(
        0,
        Math.min(
          height,
          ((event.clientY - bounds.top) / bounds.height) * height,
        ),
      ),
    };
  }
  function move(event: PointerEvent<HTMLDivElement>) {
    if (!drag.current || disabled) return;
    const end = point(event);
    if (
      Math.abs(end.x - drag.current.x) < 4 &&
      Math.abs(end.y - drag.current.y) < 4
    )
      return;
    onChange(
      clampRegion(
        [drag.current.x, drag.current.y, end.x, end.y],
        width,
        height,
      ),
    );
  }
  function edit(index: number, value: number) {
    const next = [...preview] as Box;
    next[index] = Math.round((value / 100) * (index % 2 ? height : width));
    onChange(clampRegion(next, width, height));
  }
  return (
    <div className="plate-region-controls">
      <div className="plate-region-heading">
        <div>
          <strong>
            {region
              ? "Area pelat sudah dipilih"
              : "Nomor pelat kecil atau sulit dibaca?"}
          </strong>
          <p>
            {region
              ? "Hanya area ini yang akan dibaca. Jenis kendaraan tidak disimpulkan dari potongan pelat."
              : "Pilih bagian foto yang berisi pelat agar pembacaan lebih terarah."}
          </p>
        </div>
        <Button
          className="button secondary"
          disabled={disabled}
          aria-expanded={open}
          aria-controls="plate-region-editor"
          onClick={() => setOpen(!open)}
        >
          <Crop aria-hidden="true" />
          {open ? "Tutup pemilihan" : "Pilih area pelat"}
        </Button>
        {region && (
          <Button
            className="text-button"
            disabled={disabled}
            onClick={() => onChange(null)}
          >
            <RotateCcw aria-hidden="true" />
            Seluruh foto
          </Button>
        )}
      </div>
      {open && (
        <div id="plate-region-editor" className="plate-region-editor">
          <p id="plate-region-help">
            Seret kotak mengelilingi nomor utama pelat. Sisakan sedikit tepi dan
            hindari baris masa berlaku. Untuk keyboard, atur empat batas dalam
            persen.
          </p>
          <div
            className="plate-region-image"
            style={{ maxWidth: Math.min(660, (300 * width) / height) }}
            onPointerDown={(event) => {
              if (disabled || event.button !== 0) return;
              drag.current = point(event);
              event.currentTarget.setPointerCapture(event.pointerId);
            }}
            onPointerMove={move}
            onPointerUp={(event) => {
              if (!drag.current) return;
              move(event);
              drag.current = null;
              if (event.currentTarget.hasPointerCapture(event.pointerId))
                event.currentTarget.releasePointerCapture(event.pointerId);
            }}
            onPointerCancel={() => {
              drag.current = null;
            }}
            aria-describedby="plate-region-help"
          >
            <img
              src={url}
              width={width}
              height={height}
              alt="Foto untuk memilih area pelat"
              draggable={false}
            />
            <span
              aria-hidden="true"
              className="plate-region-box"
              style={{
                left: `${(preview[0] / width) * 100}%`,
                top: `${(preview[1] / height) * 100}%`,
                width: `${((preview[2] - preview[0]) / width) * 100}%`,
                height: `${((preview[3] - preview[1]) / height) * 100}%`,
              }}
            />
          </div>
          <fieldset className="plate-region-fields" disabled={disabled}>
            <legend>Batas area dalam persen dari foto</legend>
            {["Kiri", "Atas", "Kanan", "Bawah"].map((label, index) => (
              <label key={label}>
                {label} (%)
                <input
                  type="number"
                  min={0}
                  max={100}
                  step={1}
                  value={Math.round(
                    (preview[index] / (index % 2 ? height : width)) * 100,
                  )}
                  onChange={(event) => {
                    if (event.target.value !== "")
                      edit(index, Number(event.target.value));
                  }}
                />
              </label>
            ))}
          </fieldset>
        </div>
      )}
    </div>
  );
}
