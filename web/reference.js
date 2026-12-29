// Reference pixels live only in this page. Never send a filename, URL or EXIF data.
const MAX_BYTES = 24 * 1024 * 1024;
const MAX_EDGE = 8192;
const MAX_PIXELS = 24_000_000;

function withinBounds(w, h) {
  return w > 0 && h > 0 && w <= MAX_EDGE && h <= MAX_EDGE && w * h <= MAX_PIXELS;
}

// Check declared dimensions before asking the browser to allocate decoded pixels.
// The browser still performs actual decoding, color conversion and EXIF orientation.
function dimensions(buffer) {
  const view = new DataView(buffer);
  const end = view.byteLength;
  const byte = n => view.getUint8(n);
  const u16 = n => view.getUint16(n);
  const u32 = n => view.getUint32(n);
  if (end < 24) return;
  if (u32(0) === 0x89504e47 && u32(4) === 0x0d0a1a0a &&
      u32(8) === 13 && u32(12) === 0x49484452) {
    return [u32(16), u32(20), 'image/png'];
  }
  if (u16(0) === 0xffd8) {
    let pos = 2;
    while (pos < end && byte(pos) === 0xff) {
      while (pos < end && byte(pos) === 0xff) ++pos;
      if (pos + 3 > end) return;
      const marker = byte(pos++);
      if (marker === 0xda || marker === 0xd9) return;
      const length = u16(pos);
      if (length < 2 || pos + length > end) return;
      // SOF markers precede the compressed scan, after any APP/EXIF segments.
      if (marker >= 0xc0 && marker <= 0xcf && ![0xc4,0xc8,0xcc].includes(marker)) {
        if (length < 8) return;
        return [u16(pos+5), u16(pos+3), 'image/jpeg'];
      }
      pos += length;
    }
  }
  if (end < 30 || u32(0) !== 0x52494646 || u32(8) !== 0x57454250) return;
  const little = index => view.getUint16(index, true);
  const u24 = index => little(index) + (byte(index+2) << 16);
  switch (u32(12)) {
    case 0x56503858: // VP8X
      return [u24(24)+1, u24(27)+1, 'image/webp'];
    case 0x5650384c: // VP8L
      if (byte(20) !== 0x2f) return;
      return [(little(21) & 0x3fff)+1, ((u24(22) >> 6) & 0x3fff)+1, 'image/webp'];
    case 0x56503820: // VP8
      if (u24(23) !== 0x2a019d) return;
      return [little(26) & 0x3fff, little(28) & 0x3fff, 'image/webp'];
  }
}

async function decode(blob) {
  if (blob.size > MAX_BYTES) throw new Error('size');
  const header = dimensions(await blob.arrayBuffer());
  if (!header) throw new Error('format');
  const [width,height,mime] = header;
  if (!withinBounds(width,height)) throw new Error('size');
  const bitmap = await createImageBitmap(blob.slice(0, blob.size, mime), {imageOrientation:'from-image'});
  if (!withinBounds(bitmap.width,bitmap.height)) {
    bitmap.close();
    throw new Error('size');
  }
  return bitmap;
}

// Only a library ID or a built-in example may be loaded from the local server.
export async function storedImage(url) {
  if (!/^\/(?:images\/[0-9a-f]{32}|examples\/[a-z0-9_-]+)\.png$/.test(url)) throw new Error('missing');
  const reply = await fetch(url, {mode:'same-origin', redirect:'error', cache:'no-store'});
  if (!reply.ok || reply.headers.get('Content-Type') !== 'image/png') throw new Error('missing');
  if (Number(reply.headers.get('Content-Length')) > MAX_BYTES) throw new Error('size');
  return reply.blob();
}

function crop(source, canvas, width, height) {
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d', {alpha:false});
  const scale = Math.max(width / source.width, height / source.height);
  const w = width / scale, h = height / scale;
  ctx.fillStyle = '#fff';
  ctx.fillRect(0,0,width,height);
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(source, (source.width-w)/2, (source.height-h)/2, w, h, 0, 0, width, height);
}

function rgbBase64(canvas) {
  const {width,height} = canvas;
  const rgba = canvas.getContext('2d').getImageData(0,0,width,height).data;
  const rgb = new Uint8Array(width * height * 3);
  for (let i=0, j=0; i<rgba.length; i+=4) {
    rgb[j++] = rgba[i];
    rgb[j++] = rgba[i+1];
    rgb[j++] = rgba[i+2];
  }
  // A multiple of three avoids padding inside the payload. Chunking also avoids
  // exceeding the engine's argument limit for large canvases.
  const parts = [];
  const size = 3 * 8192;
  for (let i=0; i<rgb.length; i+=size) {
    parts.push(btoa(String.fromCharCode(...rgb.subarray(i,i+size))));
  }
  return parts.join('');
}

export class Reference {
  constructor(preview) {
    this.preview = preview;
    this.serial = 0;
    this.pending = false;
    this.clear();
  }

  clear() {
    ++this.serial;
    this.pending = false;
    this.source?.close();
    this.source = null;
    this.jobs = new Map();
    this.preview.width = this.preview.height = 0;
  }

  async load(getFile) {
    const token = ++this.serial;
    this.pending = true;
    try {
      const file = await getFile();
      if (token !== this.serial) return false;
      const source = await decode(file);
      if (token !== this.serial) {
        source.close();
        return false;
      }
      this.clear();
      this.source = source;
      return true;
    } catch (err) {
      if (token !== this.serial) return false;
      throw err;
    } finally {
      if (token === this.serial) this.pending = false;
    }
  }

  closest(sizes) {
    const aspect = this.source.width / this.source.height;
    let best, error = Infinity;
    for (const [key,[w,h]] of Object.entries(sizes)) {
      const delta = Math.abs(Math.log(aspect / (w / h)));
      if (delta < error) { best = key; error = delta; }
    }
    return best;
  }

  resize(width, height) {
    const c = this.preview;
    if (!this.source || (c.width === width && c.height === height)) return;
    crop(this.source,c,width,height);
  }

  payload(width, height) {
    if (!this.source || this.pending) throw new Error('missing');
    this.resize(width,height);
    return rgbBase64(this.preview);
  }

  // Matching job IDs are local proof that the current bitmap was used. A new
  // reference invalidates all comparisons, even if its dimensions are identical.
  remember(id, width, height) {
    if (this.source && id) this.jobs.set(id, [width,height]);
  }

  matches(item) {
    const size = this.jobs.get(item.job_id);
    return !!size && size[0] === item.width && size[1] === item.height && item.mode === 'img2img';
  }

  paint(canvas, width, height) {
    crop(this.source,canvas,width,height);
  }
}
