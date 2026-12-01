import '@fontsource-variable/manrope';
import '@fontsource/ibm-plex-mono/latin-400.css';
import '@fontsource/ibm-plex-mono/latin-500.css';
import './style.css';
import { analyze } from './inference.js';

const LABELS = { bus: 'Bus', car: 'Mobil', motorbike: 'Motor', truck: 'Truk', unknown: 'Belum teridentifikasi' };
const COLORS = { white: 'Putih', black: 'Hitam', blue: 'Biru', silver: 'Perak', red: 'Merah', unknown: 'Belum diketahui' };
const find = (id) => document.getElementById(id);
const percent = (score) => score == null ? 'Belum tersedia' : new Intl.NumberFormat('id-ID', { style: 'percent', maximumFractionDigits: 1 }).format(score);
const timecode = (seconds) => `${Math.floor(seconds / 60)}:${Math.floor(seconds % 60).toString().padStart(2, '0')}`;
const EXAMPLE = { name: 'Foto contoh · Jakarta', url: '/media/jalan-jakarta.webp', example: true };
const preview = find('photo-preview'), video = find('video-preview'), overlays = find('overlays');
const list = find('result-list'), input = find('photo-input');
let view = 'photo', mode = 'research', photo = EXAMPLE, videoFile, exampleFile;
let runId = 0, activeJob, result, objects = [], selected, frameIndex = -1, verificationRevision = 0;
let engineChosen = false, connectionResolved = false, modelRequest = 0;
const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
const scanLine = document.createElement('div');
scanLine.className = 'scan-line'; scanLine.hidden = true; scanLine.setAttribute('aria-hidden', 'true');
document.querySelector('.stage').append(scanLine);

function revealState(element) {
  if (reduceMotion.matches) return;
  element.getAnimations().forEach((animation) => animation.cancel());
  element.animate([{ opacity: 0.65 }, { opacity: 1 }], { duration: 180, easing: 'cubic-bezier(.16,1,.3,1)' });
}

function status(message, kind = 'idle') {
  find('analysis-status').textContent = message;
  find('analysis-status').dataset.kind = kind;
  const busy = kind === 'busy';
  find('analysis-progress').hidden = !busy;
  find('cancel-analysis').hidden = !busy;
  find('retry-analysis').hidden = kind !== 'error';
  find('run-example').disabled = busy;
  find('choose-photo').disabled = busy;
  find('result-skeleton').hidden = !busy;
  find('result-empty').hidden = busy || objects.length > 0;
  const emptyMessage = find('result-empty').querySelector('p');
  emptyMessage.firstChild.textContent = view === 'video' && result?.tracks?.length ? 'Jejak kendaraan tersedia di bawah.' : 'Setiap kendaraan akan muncul di sini.';
  emptyMessage.querySelector('span').textContent = view === 'video' && result?.tracks?.length ? 'Pilih “Lihat frame” untuk memeriksa kendaraan pada sampel video.' : 'Pilih temuan untuk menyorot kendaraan dan memeriksa buktinya.';
  scanLine.hidden = !busy;
  list.setAttribute('aria-busy', String(busy));
}

async function api(path, options = {}) {
  let response;
  try { response = await fetch(path, { ...options, signal: AbortSignal.timeout(10000) }); }
  catch { throw new Error('Server riset belum terhubung. Periksa koneksi server atau gunakan deteksi foto di browser.'); }
  if (!(response.headers.get('content-type') ?? '').includes('application/json')) throw new Error('Server riset belum tersedia. Deteksi dan klasifikasi foto tetap dapat dijalankan di browser.');
  const payload = await response.json();
  if (!response.ok) throw new Error(typeof payload.detail === 'string' ? payload.detail : 'Permintaan tidak dapat diproses. Periksa berkas dan pilihan analisis.');
  return payload;
}

function resetVerification() {
  verificationRevision += 1;
  find('administration-details').replaceChildren();
  find('administration-details').hidden = true;
  find('verification-status').textContent = 'Belum ada pencocokan. Sumber ini bukan data pemerintah.';
  find('verification-status').dataset.kind = '';
  find('confirm-nrkb').checked = false;
}

function clearResults() {
  result = undefined; selected = undefined; frameIndex = -1; objects = [];
  list.replaceChildren(); list.hidden = true;
  find('result-count').textContent = '—'; find('result-count').hidden = false;
  find('result-title').textContent = 'Hasil analisis';
  find('result-empty').hidden = false;
  overlays.replaceChildren(); overlays.classList.remove('has-selection');
  find('export-results').hidden = true;
  find('tracks-section').hidden = true;
  find('evidence-content').hidden = true;
  find('evidence-empty').hidden = false;
  find('nrkb').value = '';
  resetVerification();
}

function dimensions(width, height) {
  if (!width || !height) return;
  find('photo-size').textContent = `${width} × ${height}`;
  find('photo-frame').style.setProperty('--max-photo-width', `${Math.min(940, 510 * width / height)}px`);
}

function showPhoto(next) {
  if (photo !== next && !photo.example) URL.revokeObjectURL(photo.url);
  photo = next; preview.src = next.url;
  preview.alt = next.example ? 'Lalu lintas di Jalan Casablanca, Jakarta' : 'Foto kendaraan yang dipilih';
  find('photo-title').textContent = next.name;
  find('photo-credit').hidden = !next.example;
  find('viewer-note').textContent = next.example ? 'Foto contoh untuk deteksi kendaraan. Pelat kecil dapat sulit dibaca; foto ini bukan dataset uji Bali.' : 'Pilih baris temuan untuk memeriksa kendaraan dan bukti bacaan pelat.';
}

function detail(parent, label, value) {
  const row = document.createElement('div'), term = document.createElement('dt'), description = document.createElement('dd');
  term.textContent = label; description.textContent = value;
  row.append(term, description); parent.append(row);
}

function selectObject(index) {
  selected = objects[index];
  if (!selected) return;
  overlays.classList.add('has-selection');
  [...list.querySelectorAll('button')].forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)));
  [...overlays.children].forEach((box, i) => box.classList.toggle('is-selected', i === index));
  find('evidence-content').hidden = false; find('evidence-empty').hidden = true;
  const plate = selected.plate;
  find('observed-plate').textContent = plate?.nrkb ?? 'NRKB belum terbaca';
  find('nrkb').value = plate?.nrkb ?? '';
  find('plate-evidence').hidden = !plate?.evidence;
  if (plate?.evidence) find('plate-evidence').src = plate.evidence;
  const details = find('observed-attributes'); details.replaceChildren();
  detail(details, 'Jenis kendaraan', LABELS[selected.label]);
  detail(details, 'Skor kendaraan', percent(selected.score));
  detail(details, 'Skor OCR', percent(plate?.confidence));
  detail(details, 'Lokalisasi pelat', plate?.method ?? 'Pelat belum ditemukan');
  for (const [key, label] of [['make', 'Merek'], ['model', 'Model'], ['color', 'Warna']]) {
    const attribute = selected.attributes?.[key];
    detail(details, label, attribute ? `${COLORS[attribute.label] ?? attribute.label} · ${percent(attribute.confidence)}` : 'Model belum dilatih');
  }
  const consensus = result?.tracks?.find((track) => track.id === selected.track_id)?.consensus ?? selected.consensus;
  if (consensus) detail(details, 'Konsensus track', `${consensus.nrkb} · ${consensus.count} bacaan · ${percent(consensus.share)} bobot suara`);
  resetVerification();
  if (view === 'photo') revealState(find('evidence-content'));
}

function renderObjects(entries, width, height, classification = false) {
  objects = entries; selected = undefined;
  list.replaceChildren(); overlays.replaceChildren(); overlays.classList.remove('has-selection');
  find('result-count').textContent = String(entries.length);
  find('result-count').hidden = classification;
  find('result-title').textContent = classification ? 'Prediksi kelas' : 'Hasil analisis';
  find('result-empty').hidden = entries.length > 0;
  entries.forEach((entry, index) => {
    if (!classification && entry.box) {
      const [left, top, right, bottom] = entry.box, box = document.createElement('div');
      box.className = 'object-box';
      Object.assign(box.style, { left: `${left / width * 100}%`, top: `${top / height * 100}%`, width: `${(right - left) / width * 100}%`, height: `${(bottom - top) / height * 100}%` });
      const label = document.createElement('span');
      label.textContent = `${entry.track_id ? `T${entry.track_id}` : index + 1} ${LABELS[entry.label]}`;
      if (left / width > 0.75) label.classList.add('pin-end');
      box.append(label); overlays.append(box);
    }
    const item = document.createElement('li'), row = document.createElement(classification ? 'div' : 'button');
    row.className = `result-item${classification ? ' is-score' : ''}`;
    if (!classification) {
      row.type = 'button'; row.setAttribute('aria-pressed', 'false'); row.addEventListener('click', () => selectObject(index));
      const number = document.createElement('span'); number.className = 'result-id'; number.textContent = entry.track_id ? `T${entry.track_id}` : String(index + 1); row.append(number);
    }
    const label = document.createElement('span'); label.className = 'result-label'; label.textContent = LABELS[entry.label];
    if (!classification) { const sub = document.createElement('small'); sub.textContent = entry.plate?.nrkb ?? (mode === 'research' || view === 'video' ? 'NRKB belum terbaca' : 'Pilih untuk menyorot'); label.append(sub); }
    const score = document.createElement('span'); score.className = 'result-score'; score.textContent = entry.score == null ? 'Tinjau' : percent(entry.score);
    if (Number.isFinite(entry.score)) {
      const meter = document.createElement('span'), fill = document.createElement('i');
      meter.className = 'score-meter'; meter.setAttribute('aria-hidden', 'true');
      fill.style.setProperty('--confidence', String(Math.max(0, Math.min(1, entry.score))));
      meter.append(fill); score.append(meter);
    }
    row.append(label, score); item.append(row); list.append(item);
  });
  list.hidden = !entries.length;
  if (!classification && entries.length) selectObject(0);
  else { find('evidence-content').hidden = true; find('evidence-empty').hidden = false; find('nrkb').value = ''; resetVerification(); }
}

async function stopJob() {
  const key = activeJob; activeJob = undefined;
  if (key) await api(`/api/jobs/${key}`, { method: 'DELETE' }).catch(() => {});
}

async function serverAnalysis(file, kind, id) {
  const data = new FormData();
  data.append('file', file, kind === 'photo' ? 'photo.jpg' : videoFile.file.name);
  data.append('kind', kind); data.append('sample_fps', find('sample-fps').value);
  status('Mengirim berkas ke server riset…', 'busy');
  const job = await api('/api/analyze', { method: 'POST', body: data });
  if (id !== runId) { void api(`/api/jobs/${job.id}`, { method: 'DELETE' }).catch(() => {}); return; }
  activeJob = job.id; find('cancel-analysis').hidden = false;
  while (id === runId) {
    const current = await api(`/api/jobs/${job.id}`);
    if (id !== runId) return;
    status(current.message, 'busy');
    const progress = find('analysis-progress');
    if (current.progress) {
      progress.max = current.progress.duration; progress.value = current.progress.timestamp;
      find('analysis-status').textContent = `${current.message} ${timecode(current.progress.timestamp)} / ${timecode(current.progress.duration)} · ${current.progress.samples} frame sampel`;
    } else progress.removeAttribute('value');
    if (['done', 'error', 'cancelled'].includes(current.state)) {
      activeJob = undefined;
      if (current.state === 'error') throw new Error(current.message);
      if (current.state === 'cancelled') { status('Analisis dibatalkan. Pilih berkas atau jalankan kembali.'); return; }
      return current.result;
    }
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
}

async function fetchExample() {
  if (!exampleFile) {
    const response = await fetch(EXAMPLE.url);
    if (!response.ok) throw new Error('Foto contoh gagal dimuat. Muat ulang halaman lalu coba lagi.');
    exampleFile = await response.blob();
  }
  return exampleFile;
}

function showVideoFrame(timestamp) {
  if (!result?.frames?.length) return;
  if (video.error) {
    overlays.replaceChildren();
    find('viewer-note').textContent = 'Analisis server tersedia, tetapi codec video tidak dapat diputar di browser ini. Konversikan ke MP4 H.264 atau WebM VP8 untuk meninjau frame.';
    return;
  }
  // Bounding boxes describe sampled frames only, not motion between samples.
  let index = result.frames.findLastIndex((frame) => frame.timestamp <= timestamp + 0.02);
  if (index < 0) index = 0;
  const frame = result.frames[index], stale = timestamp - frame.timestamp > 0.15;
  if (index === frameIndex && !stale) return;
  frameIndex = stale ? -1 : index;
  renderObjects(stale ? [] : frame.objects, frame.width, frame.height);
  find('viewer-note').textContent = `Frame sampel ${timecode(frame.timestamp)} · ${frame.objects.length} temuan. Kotak hanya ditampilkan dekat waktu frame sampel.`;
}

function renderTracks() {
  const body = find('track-rows'); body.replaceChildren();
  result.tracks.forEach((track) => {
    const row = document.createElement('tr');
    const values = [`T${track.id}`, LABELS[track.label], `${timecode(track.first_seen)} – ${timecode(track.last_seen)}`, String(track.observations), track.consensus ? `${track.consensus.nrkb} (${track.consensus.count} bacaan)` : 'Belum terbaca'];
    values.forEach((value) => { const cell = document.createElement('td'); cell.textContent = value; row.append(cell); });
    const cell = document.createElement('td'), jump = document.createElement('button');
    jump.className = 'text-button'; jump.type = 'button'; jump.textContent = 'Lihat frame'; jump.setAttribute('aria-label', `Lihat frame track T${track.id}`);
    jump.addEventListener('click', () => {
      const frame = result.frames.find((entry) => entry.objects.some((object) => object.track_id === track.id && object.plate?.nrkb === track.consensus?.nrkb)) ?? result.frames.find((entry) => entry.objects.some((object) => object.track_id === track.id));
      if (!video.paused) video.pause();
      if (!video.error) video.currentTime = frame.timestamp;
      renderObjects(frame.objects, frame.width, frame.height);
      selectObject(objects.findIndex((object) => object.track_id === track.id));
    });
    cell.append(jump); row.append(cell); body.append(row);
  });
  find('tracks-section').hidden = false;
}

async function runAnalysis(next = photo) {
  const id = ++runId; await stopJob(); clearResults(); status('Membuka berkas…', 'busy');
  find('analysis-progress').removeAttribute('value');
  const selectedMode = mode;
  try {
    if (view === 'video') {
      if (!videoFile) throw new Error('Pilih video terlebih dahulu.');
      const output = await serverAnalysis(videoFile.file, 'video', id);
      if (id !== runId || !output) return;
      result = output; renderTracks(); showVideoFrame(video.currentTime);
      status(`${output.tracks.length} ID track · ${output.frames.length} frame sampel · ${output.sample_fps.toFixed(2)} sampel/detik`);
    } else {
      const source = next.example ? await fetchExample() : next.file;
      if (id !== runId) return;
      if (next !== photo) showPhoto(next);
      const output = selectedMode === 'research' ? await serverAnalysis(source, 'photo', id) : await analyze(source, selectedMode, {
        onStatus: (phase) => { if (id === runId) status(phase === 'loading' ? 'Memuat model ke browser…' : 'Menganalisis foto…', 'busy'); },
      });
      if (id !== runId || !output) return;
      result = output; dimensions(output.width, output.height);
      if (selectedMode === 'research') {
        renderObjects(output.objects, output.width, output.height);
        const count = output.objects.filter((object) => object.plate).length;
        status(output.objects.length ? `${output.objects.length} temuan · ${count} kandidat NRKB · ${(output.latency_ms / 1000).toFixed(1)} detik${output.limited ? ' · 12 kendaraan teratas' : ''}` : 'Belum ada kendaraan atau NRKB terbaca. Gunakan foto lebih dekat dan terang.');
      } else if (selectedMode === 'detection') {
        renderObjects(output.detections.map((entry) => ({ ...entry, box: entry.box.map((value, index) => value * (index % 2 ? output.height : output.width)) })), output.width, output.height);
        status(`${output.detections.length} kendaraan dengan skor minimal 50%.`);
      } else { renderObjects(output.scores, output.width, output.height, true); status(`Prediksi ${LABELS[output.scores[0].label]}. Klasifikasi mendukung bus, mobil, dan motor.`); }
    }
    find('export-results').hidden = false;
  } catch (error) { if (id === runId) { activeJob = undefined; status(error instanceof Error ? error.message : 'Analisis gagal. Pilih berkas lain lalu coba lagi.', 'error'); } }
}

async function acceptFile(file) {
  if (!file) return;
  const isVideo = view === 'video', valid = isVideo ? /\.(mp4|mov|webm)$/i.test(file.name) : /\.(jpe?g|png|webp)$/i.test(file.name);
  if (!valid || file.size > (isVideo ? 100 : 10) * 1024 * 1024) { status(isVideo ? 'Gunakan MP4, MOV, atau WebM maksimal 100 MB.' : 'Gunakan JPG, PNG, atau WebP maksimal 10 MB.', 'error'); return; }
  const id = ++runId; await stopJob(); clearResults();
  const url = URL.createObjectURL(file);
  try {
    if (isVideo) {
      if (videoFile) URL.revokeObjectURL(videoFile.url);
      videoFile = { file, url }; video.src = url; video.hidden = false;
      find('photo-frame').hidden = false; find('video-empty').hidden = true; find('photo-title').textContent = file.name;
    } else {
      const image = new Image(); image.src = url; await image.decode();
      if (id !== runId) { URL.revokeObjectURL(url); return; }
      if (image.naturalWidth * image.naturalHeight > 32_000_000) throw new Error('Gunakan foto maksimal 32 megapiksel.');
      showPhoto({ name: file.name, url, file, example: false }); dimensions(image.naturalWidth, image.naturalHeight);
    }
    await runAnalysis();
  } catch (error) { URL.revokeObjectURL(url); if (id === runId) status(error.message || 'Berkas tidak dapat dibuka.', 'error'); }
}

function updateModeHint() {
  const hints = { research: 'Bus, mobil, motor, truk, dan kandidat NRKB. Foto dikirim ke server riset untuk diproses.', detection: 'Tandai bus, mobil, motor, dan truk. Piksel foto diproses di browser; model diunduh saat diperlukan.', classification: 'Satu kendaraan per foto: bus, mobil, atau motor. Piksel foto diproses di browser.' };
  find('mode-hint').textContent = view === 'video' ? 'Deteksi, OCR, ID track, dan konsensus bacaan pelat. Video dikirim ke server riset.' : hints[mode];
  find('result-model').textContent = view === 'video' || mode === 'research' ? 'SSDLite + EasyOCR' : mode === 'detection' ? 'SSDLite · COCO' : 'MobileNetV3 Small';
  find('privacy-note').textContent = view === 'video' ? 'Video dikirim ke server riset. Periksa konsensus bacaan pada frame bukti.' : mode === 'research' ? 'Foto dikirim ke server untuk OCR. Periksa bacaan pelat sebelum pencocokan.' : 'Piksel foto diproses di perangkat ini. Model diunduh saat pertama kali digunakan.';
}

function changeView(next) {
  ++runId; void stopJob();
  if (!video.paused) video.pause();
  view = next; clearResults();
  const headings = {
    photo: ['Ruang analisis foto', 'Temukan kendaraan, telusuri bacaan pelat, dan periksa bukti dalam satu ruang kerja.', 'Foto & identifikasi'],
    video: ['Telusuri setiap kendaraan', 'Ikuti jejak kendaraan dan periksa konsensus bacaan pelat pada frame sampel.', 'Video & pelacakan'],
    research: ['Model & eksperimen', 'Periksa kesiapan model, siapkan pelatihan, dan gunakan protokol evaluasi yang konsisten.', 'Pelatihan & evaluasi'],
  };
  find('page-title').textContent = headings[view][0]; find('page-description').textContent = headings[view][1];
  document.querySelector('.workspace-label').textContent = headings[view][2];
  document.querySelectorAll('[data-view]').forEach((button) => button.setAttribute('aria-pressed', String(button.dataset.view === view)));
  find('media-workspace').hidden = view === 'research'; find('research-workspace').hidden = view !== 'research';
  revealState(view === 'research' ? find('research-workspace') : find('media-workspace'));
  if (view === 'research') { void loadModels(); return; }
  const isVideo = view === 'video';
  find('photo-options').hidden = isVideo; find('video-options').hidden = !isVideo; find('video-limit').hidden = !isVideo;
  find('control-title').textContent = isVideo ? 'Analisis video' : 'Analisis foto'; find('choose-label').textContent = isVideo ? 'Pilih video' : 'Pilih foto';
  find('drop-hint').textContent = isVideo ? 'Seret video ke sini' : 'Seret foto ke sini'; find('file-limit').textContent = isVideo ? 'MP4, MOV, WebM · Maks. 100 MB' : 'JPG, PNG, WebP · Maks. 10 MB';
  input.accept = isVideo ? '.mp4,.mov,.webm' : '.jpg,.jpeg,.png,.webp';
  find('run-example').hidden = isVideo; preview.hidden = isVideo; video.hidden = !isVideo || !videoFile;
  document.querySelector('.example-option').hidden = isVideo;
  find('video-empty').hidden = !isVideo || Boolean(videoFile); find('photo-frame').hidden = isVideo && !videoFile;
  find('photo-credit').hidden = isVideo || !photo.example;
  if (!isVideo) showPhoto(photo); else find('photo-title').textContent = videoFile?.file.name ?? 'Video belum dipilih';
  if (isVideo) {
    find('photo-size').textContent = videoFile ? find('photo-size').textContent : 'Belum ada video';
    find('viewer-note').textContent = 'Unggah video untuk melihat frame sampel, ID track, dan konsensus bacaan NRKB.';
  }
  status(isVideo ? 'Pilih video untuk memulai pelacakan.' : 'Pilih foto atau gunakan contoh untuk memulai.'); updateModeHint();
}

function download(payload, filename, type = 'application/json') {
  const url = URL.createObjectURL(new Blob([payload], { type })), anchor = document.createElement('a');
  anchor.href = url; anchor.download = filename; anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}

find('choose-photo').addEventListener('click', () => input.click());
input.addEventListener('change', () => { const file = input.files[0]; input.value = ''; void acceptFile(file); });
preview.addEventListener('load', () => { if (view === 'photo') dimensions(preview.naturalWidth, preview.naturalHeight); });
video.addEventListener('loadedmetadata', () => { dimensions(video.videoWidth, video.videoHeight); if (video.duration > 120) { ++runId; void stopJob(); status('Video melebihi 2 menit. Potong video sebelum dianalisis.', 'error'); } });
video.addEventListener('error', () => {
  if (view === 'video' && videoFile) {
    find('photo-size').textContent = 'Codec tidak didukung';
    find('viewer-note').textContent = 'Codec video tidak dapat diputar di browser ini. Analisis server dapat berlanjut; gunakan MP4 H.264 atau WebM VP8 untuk meninjau frame.';
  }
});
video.addEventListener('timeupdate', () => showVideoFrame(video.currentTime));
find('run-example').addEventListener('click', () => void runAnalysis(EXAMPLE));
find('retry-analysis').addEventListener('click', () => void runAnalysis());
find('cancel-analysis').addEventListener('click', async () => { const serverJob = Boolean(activeJob); ++runId; await stopJob(); status(serverJob ? 'Pembatalan dikirim. Proses server yang sedang berjalan akan diselesaikan dahulu.' : 'Analisis dibatalkan. Pilih foto atau jalankan kembali.'); });
find('export-results').addEventListener('click', () => { if (result) download(JSON.stringify({ source: 'Lajur research', verification_source: 'synthetic', result }, null, 2), 'lajur-hasil.json'); });
find('engine').addEventListener('change', () => { engineChosen = true; ++runId; void stopJob(); mode = find('engine').value; clearResults(); updateModeHint(); status('Metode diperbarui. Pilih foto atau analisis contoh.'); });
document.querySelectorAll('[data-view]').forEach((button) => button.addEventListener('click', () => void changeView(button.dataset.view)));
const dropZone = find('drop-zone');
for (const name of ['dragenter', 'dragover']) dropZone.addEventListener(name, (event) => { event.preventDefault(); dropZone.classList.add('is-dragging'); });
dropZone.addEventListener('dragleave', (event) => { if (!dropZone.contains(event.relatedTarget)) dropZone.classList.remove('is-dragging'); });
dropZone.addEventListener('drop', (event) => { event.preventDefault(); dropZone.classList.remove('is-dragging'); void acceptFile(event.dataTransfer.files[0]); });

find('nrkb').addEventListener('input', resetVerification);
document.querySelectorAll('[data-nrkb]').forEach((button) => button.addEventListener('click', () => { find('nrkb').value = button.dataset.nrkb; resetVerification(); find('nrkb').focus(); }));
find('verification-form').addEventListener('submit', async (event) => {
  event.preventDefault(); const revision = ++verificationRevision, button = find('verify-button');
  button.disabled = true; find('verification-status').textContent = 'Mencocokkan NRKB dengan data sintetis…';
  try {
    const observed = selected ? { vehicle_type: selected.label, ...Object.fromEntries(Object.entries(selected.attributes ?? {}).map(([key, value]) => [key, value.label])) } : null;
    const output = await api('/api/verify', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ nrkb: find('nrkb').value, confirmed: find('confirm-nrkb').checked, observed }) });
    if (revision !== verificationRevision) return;
    find('verification-status').textContent = output.reason; find('verification-status').dataset.kind = output.decision;
    const details = find('administration-details'); details.replaceChildren(); details.hidden = !output.record;
    if (output.record) {
      const record = output.record, date = (value) => new Intl.DateTimeFormat('id-ID', { dateStyle: 'medium', timeZone: 'UTC' }).format(new Date(`${value}T00:00:00Z`));
      detail(details, 'Kendaraan di data sintetis', `${record.make} ${record.model} · ${LABELS[record.vehicle_type]} · ${COLORS[record.color] ?? record.color}`);
      detail(details, 'PKB tahunan', `${record.annual_tax_status === 'ACTIVE' ? 'Aktif' : 'Lewat jatuh tempo'} · ${date(record.annual_tax_due)}`);
      detail(details, 'Pengesahan tahunan', `${record.annual_validation_status === 'ACTIVE' ? 'Aktif sampai' : 'Berakhir pada'} ${date(record.annual_validation_until)}`);
      detail(details, 'Masa berlaku STNK', `${record.stnk_status === 'VALID' ? 'Berlaku sampai' : 'Berakhir pada'} ${date(record.stnk_valid_until)}`);
      if (output.mismatches.length) detail(details, 'Perlu tinjauan', `Ketidaksesuaian: ${output.mismatches.join(', ')}`);
      detail(details, 'Sumber', 'Database penelitian sintetis. Bukan data pemerintah.');
    }
  } catch (error) { if (revision === verificationRevision) find('verification-status').textContent = error.message; }
  finally { button.disabled = false; }
});

async function loadModels() {
  const request = ++modelRequest;
  find('retry-server').disabled = true; find('refresh-models').disabled = true;
  find('research-status').textContent = 'Memeriksa ketersediaan model di server riset…';
  try {
    const [health, data] = await Promise.all([api('/api/health'), api('/api/research')]);
    if (request !== modelRequest) return;
    find('server-status').textContent = `Server riset terhubung · ${health.device.toUpperCase()}`; find('server-status').dataset.connected = 'true';
    find('server-notice').hidden = true;
    find('research-status').textContent = 'Checkpoint khusus akan dimuat otomatis pada analisis berikutnya setelah diaktifkan.';
    const rows = [['Deteksi kendaraan', 'SSDLite320 · bobot COCO', 'Siap · bus, mobil, motor, truk'], ['OCR baseline', 'CRAFT + CRNN · EasyOCR', 'Siap · unduhan saat pertama dipakai'], ['Pelacakan video', 'IoU + Hungarian', 'Siap · konsensus berbobot per track'], ['Detektor TNKB khusus', 'SSDLite320 fine-tuning', data.checkpoints.find((entry) => entry.id === 'plate').ready ? 'Checkpoint tersedia' : 'Belum dilatih · perlu bbox pelat'], ['Merek / model / warna', 'MobileNetV3 · single atau multi-task', data.checkpoints.find((entry) => entry.id === 'attributes').ready ? 'Checkpoint tersedia' : 'Belum dilatih · perlu label atribut'], ['Administrasi', 'VerificationService · sintetis', 'Siap · tiga rekaman buatan']];
    find('model-rows').replaceChildren();
    renderModelRows(rows);
  } catch (error) {
    if (request !== modelRequest) return;
    find('server-status').textContent = 'Server belum terhubung'; find('server-status').dataset.connected = 'false';
    find('server-notice').hidden = false; find('research-status').textContent = error.message;
    renderModelRows([
      ['Deteksi kendaraan', 'SSDLite320 · bobot COCO', 'Siap di browser · bus, mobil, motor, truk'],
      ['Klasifikasi foto', 'MobileNetV3 Small', 'Siap di browser · bus, mobil, motor'],
      ['OCR baseline', 'CRAFT + CRNN · EasyOCR', 'Memerlukan server riset'],
      ['Pelacakan video', 'IoU + Hungarian', 'Memerlukan server riset'],
      ['Detektor TNKB khusus', 'SSDLite320 fine-tuning', 'Belum diperiksa · server offline'],
      ['Merek / model / warna', 'MobileNetV3 · single atau multi-task', 'Belum diperiksa · server offline'],
      ['Administrasi', 'VerificationService · sintetis', 'Memerlukan server riset'],
    ]);
    if (!connectionResolved && !engineChosen && runId === 0 && view === 'photo' && !activeJob && !result && mode === 'research') {
      mode = 'detection'; find('engine').value = mode; updateModeHint();
      status('Mode deteksi browser siap. Pilih foto atau analisis contoh.');
    }
  } finally {
    if (request === modelRequest) { connectionResolved = true; find('retry-server').disabled = false; find('refresh-models').disabled = false; }
  }
}

function renderModelRows(rows) {
  find('model-rows').replaceChildren();
  rows.forEach((values) => {
    const row = document.createElement('tr');
    values.forEach((value, index) => {
      const cell = document.createElement('td');
      if (index === 2) {
        const state = document.createElement('span'); state.className = 'model-state';
        state.dataset.ready = String(value.startsWith('Siap') || value.startsWith('Checkpoint tersedia'));
        state.textContent = value; cell.append(state);
      } else cell.textContent = value;
      row.append(cell);
    });
    find('model-rows').append(row);
  });
}

function trainingCommand() {
  const target = find('training-task').value, epochs = Math.max(1, Math.min(1000, Number(find('training-epochs').value) || 10));
  const task = target === 'plate' ? 'plate' : 'attributes', heads = ['make', 'model', 'color'].includes(target) ? ` --heads ${target}` : '';
  find('training-command').textContent = `python -m research.training train --task ${task}${heads} --data data/bali --manifest data/bali/manifest.jsonl --output artifacts/research/runs/${target}-${Date.now()} --epochs ${epochs}`;
}
find('training-task').addEventListener('change', trainingCommand); find('training-epochs').addEventListener('input', trainingCommand);
find('copy-command').addEventListener('click', async () => { try { await navigator.clipboard.writeText(find('training-command').textContent); find('copy-status').textContent = 'Perintah disalin. Siapkan dataset dan manifest sebelum menjalankannya.'; } catch { find('copy-status').textContent = 'Clipboard tidak tersedia. Pilih dan salin teks perintah di atas.'; } });
find('download-schema').addEventListener('click', () => download(JSON.stringify({ path: 'images/frame_001.jpg', group: 'camera01_session01_track01', vehicle_bbox: [20, 30, 600, 450], vehicle_type: 'car', make: 'Toyota', model: 'Avanza', color: 'white', plate_bbox: [180, 320, 360, 380], plate_text: 'DK1234ABC', quality_flags: ['day'], example_only: true }) + '\n', 'contoh-anotasi.jsonl', 'application/x-ndjson'));
find('refresh-models').addEventListener('click', () => void loadModels());
find('retry-server').addEventListener('click', () => void loadModels());
window.addEventListener('pagehide', () => { if (!photo.example) URL.revokeObjectURL(photo.url); if (videoFile) URL.revokeObjectURL(videoFile.url); });
trainingCommand(); void loadModels();
