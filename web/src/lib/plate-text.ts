import type { Box } from "./types";

export type OcrWord = {
  text: string;
  confidence: number;
  bbox: { x0: number; y0: number; x1: number; y1: number };
};
export type PlateCandidate = {
  nrkb: string;
  raw: string;
  confidence: number;
  box: Box;
};
export function normalizePlate(text: string) {
  // Never silently replace O/0, I/1 or B/8: these can identify a different vehicle.
  return text
    .toUpperCase()
    .trim()
    .replace(/[\s-]+/g, "");
}
export function isPlate(text: string) {
  return /^[A-Z]{1,2}\d{1,4}[A-Z]{1,3}$/.test(normalizePlate(text));
}
export function clampRegion(box: Box, width: number, height: number): Box {
  const x0 = Math.max(0, Math.min(width - 1, Math.min(box[0], box[2])));
  const y0 = Math.max(0, Math.min(height - 1, Math.min(box[1], box[3])));
  return [
    x0,
    y0,
    Math.max(x0 + 1, Math.min(width, Math.max(box[0], box[2]))),
    Math.max(y0 + 1, Math.min(height, Math.max(box[1], box[3]))),
  ];
}
export function plateCandidates(words: OcrWord[]): PlateCandidate[] {
  const usable = words.filter(
    (word) =>
      word.confidence >= 30 &&
      word.bbox.x1 > word.bbox.x0 &&
      word.bbox.y1 > word.bbox.y0,
  );
  // Group spatial neighbours, rather than joining arbitrary entries from OCR order.
  const rows: OcrWord[][] = [];
  for (const word of usable.sort((a, b) => a.bbox.y0 - b.bbox.y0)) {
    const center = (word.bbox.y0 + word.bbox.y1) / 2;
    const row = rows.find((items) => {
      const first = items[0];
      return (
        Math.abs(center - (first.bbox.y0 + first.bbox.y1) / 2) <=
        Math.max(first.bbox.y1 - first.bbox.y0, word.bbox.y1 - word.bbox.y0) *
          0.55
      );
    });
    if (row) row.push(word);
    else rows.push([word]);
  }
  const output: PlateCandidate[] = [];
  function add(part: OcrWord[]) {
    const raw = part.map((word) => word.text).join(" ");
    if (!isPlate(raw)) return;
    output.push({
      nrkb: normalizePlate(raw),
      raw,
      confidence: Math.min(...part.map((word) => word.confidence)) / 100,
      box: [
        Math.min(...part.map((word) => word.bbox.x0)),
        Math.min(...part.map((word) => word.bbox.y0)),
        Math.max(...part.map((word) => word.bbox.x1)),
        Math.max(...part.map((word) => word.bbox.y1)),
      ],
    });
  }
  for (const row of rows) {
    row.sort((a, b) => a.bbox.x0 - b.bbox.x0);
    for (let start = 0; start < row.length; start++) {
      for (let count = 1; count <= Math.min(3, row.length - start); count++) {
        const part = row.slice(start, start + count);
        if (
          part.some(
            (word, index) =>
              index > 0 &&
              word.bbox.x0 - part[index - 1].bbox.x1 >
                Math.max(
                  word.bbox.y1 - word.bbox.y0,
                  part[index - 1].bbox.y1 - part[index - 1].bbox.y0,
                ) *
                  2.5,
          )
        )
          break;
        add(part);
      }
    }
  }
  // Motorcycle plates may place the letter series below the region and number.
  // Only join a nearby, aligned letter-only row; never append the expiry date.
  for (const row of rows) {
    for (let start = 0; start < row.length; start++) {
      for (const count of [1, 2]) {
        const top = row.slice(start, start + count);
        if (
          top.length !== count ||
          !/^[A-Z]{1,2}\d{1,4}$/.test(
            normalizePlate(top.map((word) => word.text).join(" ")),
          )
        )
          continue;
        if (
          top.length === 2 &&
          top[1].bbox.x0 - top[0].bbox.x1 >
            (top[0].bbox.y1 - top[0].bbox.y0) * 2.5
        )
          continue;
        const x0 = Math.min(...top.map((word) => word.bbox.x0)),
          x1 = Math.max(...top.map((word) => word.bbox.x1));
        const y0 = Math.min(...top.map((word) => word.bbox.y0)),
          y1 = Math.max(...top.map((word) => word.bbox.y1));
        for (const bottom of usable) {
          const center = (bottom.bbox.x0 + bottom.bbox.x1) / 2;
          if (
            /^[A-Z]{1,3}$/.test(bottom.text.trim().toUpperCase()) &&
            bottom.bbox.y0 >= y1 &&
            bottom.bbox.y0 - y1 <= (y1 - y0) * 1.5 &&
            center >= x0 &&
            center <= x1
          )
            add([...top, bottom]);
        }
      }
    }
  }
  return output
    .sort(
      (a, b) => b.confidence - a.confidence || b.nrkb.length - a.nrkb.length,
    )
    .filter(
      (item, index, items) =>
        items.findIndex((other) => other.nrkb === item.nrkb) === index,
    );
}
