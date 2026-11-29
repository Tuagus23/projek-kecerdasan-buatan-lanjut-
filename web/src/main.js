import '@fontsource-variable/instrument-sans';
import './style.css';
import { analyze } from './inference.js';

const LABELS = { bus: 'Bus', car: 'Mobil', motorbike: 'Motor' };
const MODES = {
  detection: {
    help: 'Tandai setiap bus, mobil, dan motor di dalam foto.',
    model: 'SSDLite · COCO',
  },
  classification: {
    help: 'Gunakan foto yang berfokus pada satu kendaraan.',
    model: 'MobileNetV3 Small',
  },
};
const EXAMPLE = { name: 'Foto contoh', url: '/media/jalan-jakarta.webp', example: true };
const MAX_BYTES = 10 * 1024 * 1024;
const PERCENT = new Intl.NumberFormat('id-ID', { style: 'percent', maximumFractionDigits: 1 });
const find = (id) => document.getElementById(id);
const input = find('photo-input');
const dropZone = find('drop-zone');
const preview = find('photo-preview');
const photoFrame = find('photo-frame');
const overlays = find('overlays');
const status = find('analysis-status');
const progress = find('analysis-progress');
const list = find('result-list');
const exampleButton = find('run-example');
const retry = find('retry-analysis');

let mode = 'detection';
let photo = EXAMPLE;
let hasStarted = false;
let runId = 0;
let exampleFile;

function setStatus(message, kind = 'idle') {
  status.textContent = message;
  status.dataset.kind = kind;
  const busy = kind === 'busy';
  progress.hidden = !busy;
  exampleButton.disabled = busy;
  retry.hidden = kind !== 'error';
}

function clearResults() {
  list.replaceChildren();
  list.hidden = true;
  overlays.replaceChildren();
  overlays.classList.remove('has-selection');
}

function showPhoto(next) {
  if (photo !== next && !photo.example) URL.revokeObjectURL(photo.url);
  photo = next;
  preview.src = next.url;
  preview.alt = next.example ? 'Lalu lintas di Jalan Casablanca, Jakarta' : 'Foto kendaraan yang dipilih';
  find('photo-title').textContent = next.name;
  find('photo-credit').hidden = !next.example;
}

function updateDimensions(width, height) {
  if (!width || !height) return;
  find('photo-size').textContent = `${width} × ${height}`;
  photoFrame.style.setProperty('--max-photo-width', `${Math.min(940, 510 * width / height)}px`);
}

function makeBox(detection, number) {
  const [left, top, right, bottom] = detection.box;
  const box = document.createElement('div');
  box.className = 'object-box';
  Object.assign(box.style, {
    left: `${left * 100}%`,
    top: `${top * 100}%`,
    width: `${(right - left) * 100}%`,
    height: `${(bottom - top) * 100}%`,
  });
  const label = document.createElement('span');
  label.textContent = `${number} ${LABELS[detection.label]}`;
  if (left > 0.8) label.classList.add('pin-end');
  box.append(label);
  return box;
}

function highlightBox(index) {
  const buttons = [...list.querySelectorAll('button')];
  const isSelected = buttons[index].getAttribute('aria-pressed') !== 'true';
  overlays.classList.toggle('has-selection', isSelected);
  buttons.forEach((button, i) => {
    const highlighted = isSelected && i === index;
    button.setAttribute('aria-pressed', String(highlighted));
    overlays.children[i].classList.toggle('is-selected', highlighted);
  });
}

function renderResultRow(detection, index, isDetection) {
  const item = document.createElement('li');
  const row = document.createElement(isDetection ? 'button' : 'div');
  row.className = isDetection ? 'result-item' : 'result-item is-score';
  if (isDetection) {
    row.type = 'button';
    row.setAttribute('aria-pressed', 'false');
    row.addEventListener('click', () => highlightBox(index));
    const number = document.createElement('span');
    number.className = 'result-id';
    number.textContent = String(index + 1);
    row.append(number);
  }
  const label = document.createElement('span');
  label.textContent = LABELS[detection.label];
  const score = document.createElement('span');
  score.className = 'result-score';
  score.textContent = PERCENT.format(detection.score);
  row.append(label, score);
  item.append(row);
  return item;
}

function showResult(result) {
  updateDimensions(result.width, result.height);
  if (result.mode === 'detection') {
    const detections = result.detections;
    if (!detections.length) {
      setStatus('Belum ada bus, mobil, atau motor dengan skor minimal 50%.');
      return;
    }
    const counts = {};
    detections.forEach((item, index) => {
      counts[item.label] = (counts[item.label] ?? 0) + 1;
      overlays.append(makeBox(item, index + 1));
      list.append(renderResultRow(item, index, true));
    });
    setStatus(Object.entries(counts).map(([label, count]) => `${count} ${LABELS[label].toLowerCase()}`).join(' · '));
  } else {
    setStatus(`Prediksi ${LABELS[result.scores[0].label]}`);
    result.scores.forEach((item, index) => list.append(renderResultRow(item, index, false)));
  }
  list.hidden = false;
}

async function fetchExample() {
  if (!exampleFile) {
    const response = await fetch(EXAMPLE.url);
    if (!response.ok) throw new Error('Foto contoh gagal dimuat. Coba lagi.');
    exampleFile = await response.blob();
  }
  return exampleFile;
}

async function runAnalysis(next = photo) {
  const id = ++runId;
  const selectedMode = mode;
  hasStarted = true;
  clearResults();
  setStatus('Membuka foto…', 'busy');
  try {
    const source = next.example ? await fetchExample() : next.file;
    if (id !== runId) return;
    if (next !== photo) showPhoto(next);
    const result = await analyze(source, selectedMode, {
      onStatus(phase) {
        if (id !== runId) return;
        const message = phase === 'loading' ? 'Memuat model ke browser…' : 'Menganalisis foto…';
        setStatus(message, 'busy');
      },
    });
    if (id === runId) showResult(result);
  } catch (error) {
    if (id === runId) setStatus(error instanceof Error ? error.message : 'Analisis gagal. Coba lagi.', 'error');
  }
}

async function acceptPhoto(file) {
  if (!file) return;
  const id = ++runId;
  clearResults();
  if (!/\.(jpe?g|png|webp)$/i.test(file.name) && !/^image\/(jpeg|png|webp)$/i.test(file.type)) {
    setStatus('Gunakan foto JPG, PNG, atau WebP.', 'invalid');
    return;
  }
  if (file.size > MAX_BYTES) {
    setStatus('Ukuran foto melebihi 10 MB. Pilih file yang lebih kecil.', 'invalid');
    return;
  }

  const url = URL.createObjectURL(file);
  const candidate = new Image();
  candidate.src = url;
  setStatus('Membuka foto…', 'busy');
  try {
    await candidate.decode();
    if (id !== runId) {
      URL.revokeObjectURL(url);
      return;
    }
    if (candidate.naturalWidth * candidate.naturalHeight > 32_000_000) {
      throw new Error('Gunakan foto dengan resolusi maksimal 32 megapiksel.');
    }
    showPhoto({ name: file.name, url, file, example: false });
    updateDimensions(candidate.naturalWidth, candidate.naturalHeight);
    await runAnalysis();
  } catch (error) {
    URL.revokeObjectURL(url);
    if (id === runId) {
      const message = error instanceof DOMException ? 'Foto tidak dapat dibuka. Pilih file yang valid.' : error.message;
      setStatus(message, 'invalid');
    }
  }
}

find('choose-photo').addEventListener('click', () => input.click());
input.addEventListener('change', () => {
  const file = input.files[0];
  input.value = '';
  void acceptPhoto(file);
});
preview.addEventListener('load', () => updateDimensions(preview.naturalWidth, preview.naturalHeight));
exampleButton.addEventListener('click', () => void runAnalysis(EXAMPLE));
retry.addEventListener('click', () => void runAnalysis());

document.querySelectorAll('input[name="mode"]').forEach((radio) => {
  radio.addEventListener('change', () => {
    if (!radio.checked) return;
    mode = radio.value;
    find('mode-hint').textContent = MODES[mode].help;
    find('result-model').textContent = MODES[mode].model;
    if (hasStarted) void runAnalysis();
  });
});

for (const eventName of ['dragenter', 'dragover']) {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.add('is-dragging');
  });
}
dropZone.addEventListener('dragleave', (event) => {
  if (!dropZone.contains(event.relatedTarget)) dropZone.classList.remove('is-dragging');
});
dropZone.addEventListener('drop', (event) => {
  event.preventDefault();
  dropZone.classList.remove('is-dragging');
  void acceptPhoto(event.dataTransfer.files[0]);
});
