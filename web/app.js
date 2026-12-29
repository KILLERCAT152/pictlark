'use strict';

import {Reference, storedImage} from './reference.js';

// Translate only the fixed interface. Prompts and filenames always stay as entered.
const english = {
  'PictLark · 本地创作': 'PictLark · Local Studio',
  '收起侧栏':'Close sidebar', '创作导航':'Navigation', '收起创作导航':'Close navigation',
  '新建创作':'New creation', '作品库':'Library', '最近创作':'Recent creations',
  '打开网页版':'Open in browser', '打开作品目录':'Open output folder', '本机设置':'Local settings',
  '切换创作导航':'Toggle navigation', '创作空间':'Studio', '查看本机设置':'View local settings',
  '正在连接':'Connecting', '切换生成参数':'Toggle controls', '灵感示例':'Inspiration',
  '放大示例':'Preview example', '正在加载示例…':'Loading examples…', '使用示例':'Use example',
  '创作记录':'Creation history','返回创作':'Back','全部作品':'All images','收藏':'Favorites',
  '仅续写选中的提示词，不使用原图':'Continue the selected prompt without using its image.',
  '独立生成':'Start fresh', '隐藏提示':'Dismiss', '生成进度':'Generation progress',
  '描述想要的画面':'Image prompt', '描述你想生成的画面，试试用中文输入…':'Describe the image you want to create…',
  '编辑生成参数':'Edit generation settings', '生成图片':'Generate', '取消生成':'Cancel',
  '支持':'Supports', '参考图':'Reference', '添加参考图':'Add a reference image',
  '选择、拖入或粘贴本地图片':'Choose, drop or paste a local image',
  '松开鼠标，将图片用作参考图':'Drop to use as a reference',
  '移除参考图':'Remove reference', '放大参考图':'Enlarge reference',
  '参考图裁切预览':'Reference crop preview', '调整比例':'Change ratio',
  '仅在本窗口使用，参考图不会存入作品库。':'Only in this window. The reference stays out of the library.',
  '重绘强度':'Strength', '保留更多原图':'Keep more', '更多变化':'Change more',
  '改用文生图':'Use text only', '选择模型':'Choose a model',
  '对比':'Compare', '左右对比':'Split view', '生成结果':'Result',
  '调整参考图和成图的分界线':'Move the divider between the reference and result',
  '生成参数':'Generation settings', '恢复默认参数':'Reset to defaults', '收起生成参数':'Close controls',
  '本地模型':'Local model', '管理模型':'Manage models', '正在读取模型…':'Loading models…', '画面风格':'Style', '默认':'Default',
  '可用内存或显存可能不足，生成时系统可能卡顿。':'Free RAM or VRAM may be too low. Generating could freeze your computer.',
  '画面比例':'Aspect ratio', '生成数量':'Image count', '低显存模式':'Low VRAM mode',
  '减少显存占用，速度可能变慢':'Uses less VRAM, may run slower', '高级设置':'Advanced',
  '随机种子':'Seed', '−1 为随机':'−1 for random', '随机':'Random', '采样步数':'Sampling steps',
  '提示词引导强度 (CFG)':'Guidance (CFG)', '反向提示词':'Negative prompt',
  '不希望出现的内容，例如模糊、文字':'What to avoid, e.g. blur, text',
  '画质优化负面词':'Quality negative prompt',
  '写入 PNG 参数元数据':'Embed settings in PNG',
  '分享图片时，他人可读取提示词、模型名和生成参数':'Anyone with the image can read your prompt, model name and settings.',
  '本机硬件':'Hardware', '正在读取硬件信息…':'Reading hardware…', '显存占用':'VRAM usage',
  '运行环境':'Environment', '图片模型':'Image models', '离线翻译':'Offline translation',
  '关闭设置':'Close settings', 'ComfyUI 目录':'ComfyUI folder', '包含 main.py 的文件夹':'Folder containing main.py',
  '浏览':'Browse', 'ComfyUI 的 Python 解释器':'ComfyUI Python', '用于运行 ComfyUI 的 python.exe':'python.exe used by ComfyUI',
  '配置图片模型':'Set up image models', '单文件模型目录':'Checkpoint folders', '每行一个文件夹':'One folder per line', '添加':'Add',
  '分离式模型根目录':'Split model roots', '可选，每行一个文件夹':'Optional, one per line',
  '例如 ComfyUI 的 models 目录':'For example, the models folder in ComfyUI',
  '自动扫描 ComfyUI/models、与 ComfyUI 并列的 comfy-models 和与 checkpoints 并列的组件目录。可额外添加包含 diffusion_models 或 unet、text_encoders 或 clip、vae 的根目录。':'PictLark scans ComfyUI/models, comfy-models next to ComfyUI, and folders next to checkpoints. Extra roots can contain diffusion_models or unet, text_encoders or clip, and vae.',
  '重新扫描':'Rescan', '自定义模型组合':'Custom combinations', '添加组合':'Add combination',
  '组件匹配且唯一时会自动组合。多个组件可选时，请手动搭配。':'Unique matches are paired automatically. Choose components manually when several match.',
  '模型架构':'Architecture', '主模型':'Diffusion model', '图像解码器 (VAE)':'Image decoder (VAE)',
  '无法自动核实版本。我确认主模型是 Turbo 版本。':'Version unclear. I confirm this is a Turbo model.',
  '组合名称':'Combination name', '可选':'Optional', '留空使用主模型名称':'Defaults to the diffusion model name',
  '加入列表':'Add to list',
  '保存设置后，模型即可在创作页切换。移除组合不会删除本地文件。':'Save settings to switch models in the studio. Removing a combination keeps all files on disk.',
  '中文提示词翻译':'Chinese prompt translation',
  '为 SD 和 FLUX 系列提供中译英。原生支持中文的模型直接使用原文。':'Translate Chinese prompts into English for SD and FLUX. Models with native Chinese support receive the original prompt.',
  '系统 Python 3.12+':'System Python 3.12+', '留空自动查找系统 Python':'Leave blank to detect system Python',
  '需要带 venv 和 pip 的完整版 Python。如未找到，请安装或选择现有解释器。翻译依赖将独立安装，不会修改 ComfyUI 环境。':'Requires a full Python install with venv and pip. Install Python or select an existing interpreter if detection fails. Translation uses a separate environment and leaves ComfyUI unchanged.',
  '本地翻译模型':'Local translation model', '选择官方中译英 1.9 .argosmodel 文件':'Official Chinese-to-English 1.9 .argosmodel',
  '已有模型和依赖时可离线配置。只有确认联网后，才会下载所需依赖和缺少的翻译模型（约 74.5 MB）。':'Use offline setup if you already have the model and dependencies. Only after confirmation will PictLark download dependencies and, if needed, the translation model (about 74.5 MB).',
  '离线安装时，可将依赖的 .whl 文件放入 02-Runtime/translation/wheels。':'For offline installation, place dependency .whl files in 02-Runtime/translation/wheels.',
  '仅用本地文件':'Use local files only', '一键配置…':'Set up…',
  '翻译配置完成后立即生效。其他设置需要另行保存。':'Translation is available immediately after setup. Save other settings separately.',
  '翻译配置进度':'Translation setup progress',
  '成图保存目录':'Output folder', '默认模型':'Default model',
  '测试环境':'Test environment',
  '当前为简易词典模式，部分中文细节未识别，可改用英文关键词或启用离线翻译':'The built-in dictionary missed some Chinese details. Try English keywords or enable offline translation.',
  '取消':'Cancel', '保存设置':'Save settings', '图片预览':'Image preview', '关闭预览':'Close preview',
  '从历史中移除这张作品？':'Remove this image from history?',
  '作品库和最近创作会同步更新，电脑上的成图文件会保留。':'This removes the image from your library and recent creations. The generated PNG stays on disk.',
  '确认移除':'Remove'
};
const $ = id => document.getElementById(id);
const all = selector => document.querySelectorAll(selector);
const fixed = [];
for (const element of all('body *, title')) {
  for (const attr of ['title', 'aria-label', 'placeholder']) {
    const original = element.getAttribute(attr);
    if (english[original]) fixed.push(() => element.setAttribute(attr, t(original, english[original])));
  }
  for (const node of element.childNodes) {
    if (node.nodeType !== Node.TEXT_NODE) continue;
    const original = node.data.trim();
    if (english[original]) fixed.push(() => { node.data = t(original, english[original]); });
  }
}
let language = navigator.language.toLowerCase().startsWith('zh') ? 'zh' : 'en';
let languagePicked = false;
const t = (zh, en) => language === 'zh' ? zh : en;
const text = (id, value) => { $(id).textContent = value; };
const show = (id, enabled) => { $(id).hidden = !enabled; };
const click = (id, action) => $(id).addEventListener('click', action);
const pressed = (el, value) => el.setAttribute('aria-pressed', String(value));
const dom = (tag, cls = '', label = '') => {
  const el = document.createElement(tag);
  el.className = cls;
  el.textContent = label;
  return el;
};
function icon(name) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.classList.add('icon');
  svg.setAttribute('aria-hidden', 'true');
  const use = document.createElementNS(ns, 'use');
  use.setAttribute('href', '#i-' + name);
  svg.append(use);
  return svg;
}
for (const el of all('[data-icon]')) el.prepend(icon(el.dataset.icon));
function button(label, symbol, run, cls = 'icon-button') {
  const el = dom('button', cls, cls === 'icon-button' ? '' : label);
  el.type = 'button';
  el.setAttribute('aria-label', label);
  el.title = label;
  if (symbol) el.prepend(icon(symbol));
  el.addEventListener('click', run);
  return el;
}
let toastTimer;
function toast(message) {
  clearTimeout(toastTimer);
  text('toast', message);
  show('toast', true);
  toastTimer = setTimeout(() => show('toast', false), 3500);
}
function error(message) {
  if (message && $('gallery').hidden === false) return toast(message);
  text('error-message', message);
  show('problem', Boolean(message));
}
click('hide-error', () => error(''));
async function api(route, data) {
  const headers = {'Accept-Language': t('zh-CN', 'en')};
  const opts = {headers, cache: 'no-store'};
  if (data !== undefined) {
    Object.assign(headers, {'Content-Type':'application/json', 'X-PictLark':'1'});
    Object.assign(opts, {method:'POST', body:JSON.stringify(data)});
  }
  let response, body;
  try {
    response = await fetch('/api/' + route, opts);
    body = await response.json();
  } catch {
    throw new Error(t('无法连接本地服务，请确认 PictLark 仍在运行。','Cannot reach the local service. Check that PictLark is running.'));
  }
  if (!response.ok) {
    const err = new Error(body.error || t('请求失败，请重试。','Request failed. Please retry.'));
    err.skipped = body.skipped;
    throw err;
  }
  return body;
}
// The order matches profiles.py. The fallback also describes the bundled 0.1 examples.
const exampleSizes = {'1:1':[512,512], '4:3':[640,480], '3:4':[480,640], '3:2':[768,512], '2:3':[512,768], '16:9':[768,432], '9:16':[432,768]};
const fallback = {label:'SD 1.5', sizes:Object.values(exampleSizes), steps:20, cfg:7, auto_negative:true};
let sizes = exampleSizes, qualityPreference = true;
const styles = {none:['默认','Default'], photo:['摄影','Photo'], anime:['动漫','Anime'], cinematic:['电影','Film'],
  illustration:['插画','Illustration'], oil:['油画','Oil'], '3d':['3D','3D']};
let style = 'none', ratio = '1:1', count = 1;
let status = null, historyItems = [], current = null, library = false, favorites = false, disconnected = false;
let parent = null, pendingRemoval = null, job = null, submitting = false;
let missingModel = '';
const reference = new Reference($('reference-preview'));
let needsReference = false;
const imageMode = () => !!reference.source || needsReference;
const isRunning = j => j && ['queued','running'].includes(j.status);
const selectedModel = () => status?.models.find(m => m.id === $('model').value);
const profile = (model = selectedModel()) => status?.profiles?.[model?.architecture] || fallback;
const negativePrompt = () => $('negative').disabled ? '' : $('negative').value.trim();
const sliders = ['steps','cfg','guidance'];

function buildControls() {
  $('styles').replaceChildren();
  for (const [key, names] of Object.entries(styles)) {
    if (key === 'none') continue;
    const el = button(t(...names), key, () => { style = key; sync(); }, 'option');
    el.dataset.value = key;
    $('styles').append(el);
  }
  $('counts').replaceChildren();
  for (const n of [1,2,3,4]) {
    const el = button(String(n), '', () => { count = n; sync(); }, 'option');
    el.dataset.value = String(n);
    $('counts').append(el);
  }
  buildRatios();
}
function buildRatios() {
  const dimensions = profile().sizes;
  sizes = Object.fromEntries(Object.keys(exampleSizes).map((label,i) => [label,dimensions[i]]));
  $('ratios').replaceChildren();
  for (const [key, size] of Object.entries(sizes)) {
    const el = button(key, '', () => { ratio = key; sync(); }, 'option');
    el.dataset.value = key;
    el.title = size.join(' × ');
    el.prepend(dom('span', 'aspect'));
    $('ratios').append(el);
  }
  sync();
}
function sync() {
  for (const [id, key] of [['styles',style],['ratios',ratio],['counts',count]]) {
    for (const child of $(id).children) pressed(child, child.dataset.value === String(key));
  }
  pressed($('none'), style === 'none');
  text('resolution', sizes[ratio].join(' × '));
  text('summary-text', [ratio, t(count+' 张',count+(count === 1?' image':' images')), t(...styles[style])].join('  ·  '));
  for (const field of sliders) $(field+'-value').value = $(field).value;
  updateReference();
}
function qualityHint() {
  const p = profile();
  const manual = !!negativePrompt();
  $('auto_negative').disabled = !p.auto_negative || manual;
  $('auto_negative').checked = qualityPreference && !$('auto_negative').disabled;
  text('negative-note',p.fixed_cfg
    ? t('当前模型固定 CFG 为 1，不使用负面词。','This model fixes CFG at 1 and ignores negative prompts.')
    : !p.auto_negative ? t('仅适用于 SD 1.5 和 SDXL。','Available for SD 1.5 and SDXL.')
    : manual ? t('已使用手填内容，不会追加负面词。','Your own negative prompt takes priority.')
    : t('反向提示词留空时，自动减少模糊、失真等问题。','When blank, add terms to reduce blur and distortion.'));
}
function modelInfo() {
  const model = selectedModel(), p = profile(model);
  show('model-info',!!model);
  text('model-family',p.label);
  text('model-language',p.native ? t('原生中文','Native Chinese') : status?.translation === 'local'
    ? t('离线中译英','Offline translator') : t('内置词典','Built-in dictionary'));
  show('model-warning',!!model?.risk);
}
function matchProfile(item = {}) {
  const p = profile();
  $('steps').value = item.steps ?? p.steps;
  $('cfg').disabled = !!p.fixed_cfg;
  $('cfg').value = p.fixed_cfg ? p.cfg : (item.cfg ?? p.cfg);
  show('guidance-field',p.guidance != null);
  $('guidance').value = item.guidance ?? p.guidance ?? 0;
  $('negative').disabled = !!p.fixed_cfg;
  modelInfo();
  qualityHint();
  buildRatios();
  checkPrompt();
}
function parameters(item = {}) {
  style = Object.hasOwn(styles, item.style) ? item.style : 'none';
  count = 1;
  $('seed').value = item.seed ?? -1;
  $('low').checked = item.low_vram ?? status?.recommend_low ?? true;
  // Reusing a public example or a history entry must never opt in to sharing metadata.
  $('png_metadata').checked = false;
  qualityPreference = item.auto_negative ?? true;
  const models = status?.models || [];
  const active = selectedModel();
  const match = item.model ? models.find(m => m.id === item.model)
    : item.kind && active && active.architecture !== 'sd15' ? active
    : models.find(m => m.kind === item.kind);
  if (status) fillModels($('model'),item.model || match?.id || defaultModel());
  const p = profile();
  const example = !item.model && !!item.kind;
  const sourceSizes = example ? Object.values(exampleSizes) : p.sizes;
  const index = sourceSizes.findIndex(([w,h]) => item.width === w && item.height === h);
  ratio = Object.keys(exampleSizes)[index] || '1:1';
  // Examples use SD 1.5 steps, CFG and negative prompts. Keep only the composition on other families.
  const keepSettings = !example || selectedModel()?.architecture === 'sd15';
  $('negative').value = keepSettings ? item.negative || '' : '';
  matchProfile(keepSettings ? item : {});
  return !match && (item.model || item.kind);
}
function defaultModel() {
  return status?.models.find(m => m.id === status.settings.default_model)?.id || status?.models[0]?.id || '';
}
click('none', () => { style = 'none'; sync(); });
click('defaults', () => {
  parameters({model:missingModel || $('model').value});
  $('denoise').value = '0.55';
  if (reference.source) ratio = reference.closest(sizes);
  sync();
  if (missingModel) return missingWarning();
  toast(t('已恢复默认参数','Defaults restored'));
});
click('random', () => { $('seed').value = -1; });
for (const id of sliders) $(id).addEventListener('input', sync);
$('auto_negative').addEventListener('change',() => { qualityPreference = $('auto_negative').checked; });
$('advanced').addEventListener('toggle',() => {
  if ($('advanced').open) $('advanced').scrollIntoView({block:'nearest'});
});

const drawer = {sidebar: matchMedia('(max-width:1190px)'), options: matchMedia('(max-width:900px)')};
const trigger = {sidebar:'nav-trigger', options:'options-trigger'};
function updatePanels() {
  const active = Object.keys(drawer).find(id => drawer[id].matches && !$(id).hidden);
  show('scrim', !!active);
  $('studio').inert = !!active;
  for (const id of Object.keys(drawer)) {
    $(id).inert = !!active && active !== id;
    $(trigger[id]).setAttribute('aria-expanded', String(!$(id).hidden));
  }
}
function closeDrawers() {
  for (const id of Object.keys(drawer)) if (drawer[id].matches) show(id, false);
  updatePanels();
}
function panel(id, open) {
  if (drawer[id].matches) closeDrawers();
  show(id, open);
  updatePanels();
  if (drawer[id].matches) {
    if (open) $(id).querySelector('.drawer-close').focus();
    else $(trigger[id]).focus();
  }
}
for (const id of Object.keys(drawer)) {
  const refresh = () => { show(id, !drawer[id].matches); updatePanels(); };
  drawer[id].addEventListener('change', refresh);
  refresh();
  click(trigger[id], () => panel(id, $(id).hidden));
  $(id).querySelector('.drawer-close').addEventListener('click', () => panel(id, false));
}
click('scrim', closeDrawers);
click('summary', () => { panel('options',true); $('model').focus(); });
for (const el of all('.dismiss')) el.addEventListener('click', () => el.closest('dialog').close());
for (const modal of all('dialog')) modal.addEventListener('click', event => {
  if (event.target !== modal) return;
  const r = modal.getBoundingClientRect();
  if (event.clientX < r.left || event.clientY < r.top || event.clientX > r.right || event.clientY > r.bottom) modal.close();
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && !document.querySelector('dialog[open]')) closeDrawers();
});
click('accept',() => $('permission').close('accept'));
function confirmAction(title, note, action) {
  const modal = $('permission');
  if (modal.open) return Promise.resolve(false);
  text('permission-title',title);
  text('permission-note',note);
  text('accept',action);
  modal.returnValue = '';
  return new Promise(resolve => {
    modal.addEventListener('close',() => resolve(modal.returnValue === 'accept'),{once:true});
    modal.showModal();
  });
}

function imageURL(item) {
  const url = new URL(item.url, location.origin);
  if (url.origin !== location.origin || !/^\/(images|examples)\//.test(url.pathname)) return '';
  return url.href;
}
function picture(item, lazy = true) {
  const image = new Image();
  image.alt = item.title || item.prompt;
  image.loading = lazy ? 'lazy' : 'eager';
  image.src = imageURL(item);
  return image;
}

// The submitted image is exactly the crop shown in the composer. A reference
// replaces prompt continuation. No source path or thumbnail goes into history.
const strength = value => Math.round(Number(value)*100) + '%';
const imageUnsupported = () => !!(imageMode() && selectedModel() && !profile().img2img);
function updateGenerate() {
  $('generate').disabled = submitting || !status || disconnected || setupRunning || setupStarting ||
    reference.pending || needsReference || imageUnsupported();
}
function updateStrength() {
  $('denoise-value').value = strength($('denoise').value);
  $('denoise').setAttribute('aria-valuetext', $('denoise-value').value);
}
function updateReference() {
  const active = !!reference.source;
  const stage = active && !$('welcome').hidden;
  const unsupported = imageUnsupported();
  show('reference-strip',active);
  show('inspiration',!active);
  show('reference-stage',stage);
  $('welcome').setAttribute('aria-label', active ? t('参考图裁切预览','Reference crop preview') : t('灵感示例','Inspiration'));
  if (!stage && $('stage-crop').width) $('stage-crop').width = $('stage-crop').height = 0;
  show('text-only',needsReference && !reference.pending);
  show('reference-model',unsupported && !reference.pending);
  show('reference-alert',reference.pending || needsReference || unsupported);
  text('reference-warning',reference.pending
    ? t('正在读取本地图片…','Reading local image…')
    : needsReference
      ? t('历史记录不含原参考图，请重新添加。','The original reference was not saved. Add it again to redraw.')
      : unsupported ? t('当前模型不支持图生图，请切换模型或移除参考图。','Choose a model that supports image-to-image or remove the reference.') : '');
  $('add-reference').setAttribute('aria-label',active
    ? t('更换参考图','Replace reference image') : t('添加参考图','Add a reference image'));
  text('reference-label',active ? t('更换','Replace') : t('参考图','Reference'));
  text('generate-label',imageMode() ? t('重绘图片','Redraw') : t('生成图片','Generate'));
  updateGenerate();
  if (!active) return;
  const [width,height] = sizes[ratio];
  const thumb = $('reference-preview'), canvas = $('stage-crop');
  const repaint = thumb.width !== width || thumb.height !== height;
  reference.resize(width,height);
  if (stage && (repaint || canvas.width !== width || canvas.height !== height)) {
    canvas.width = width;
    canvas.height = height;
    canvas.getContext('2d').drawImage(thumb,0,0);
  }
  const cropped = reference.source.width*height !== reference.source.height*width;
  const crop = cropped ? t('居中裁切','Center crop') : t('完整画面','Full frame');
  const detail = crop+' · '+width+' × '+height;
  text('crop-hint',t('参考图 · ','Reference · ')+detail);
  $('preview-reference').title = detail+' · '+t('放大参考图','Enlarge reference');
  updateStrength();
}
function clearReference() {
  ++compareRequest;
  reference.clear();
  needsReference = false;
  $('stage-crop').width = $('stage-crop').height = 0;
  $('denoise').value = '0.55';
}
function textOnly() {
  clearReference();
  context();
  render(true);
  error('');
  $('prompt').focus();
  checkPrompt();
}
async function readReference(getFile, item) {
  if (submitting) return;
  if ($('viewer').open) $('viewer').close();
  const loading = reference.load(getFile);
  updateReference();
  try {
    if (!await loading) return;
    // Reusing settings from a previous job should restore the chosen strength
    // and framing. Fresh imports instead match the best available aspect ratio.
    if (!needsReference) {
      ratio = reference.closest(sizes);
      $('denoise').value = '0.55';
    }
    needsReference = false;
    if (item && library) {
      library = false;
      current = item.session;
    }
    context();
    if (item && !$('prompt').value.trim()) {
      draft(item.parent_id ? item.description || item.prompt : item.prompt);
    }
    error('');
    sync();
    render(true);
    checkPrompt();
    if (!document.querySelector('dialog[open]')) $('prompt').focus();
    if (missingModel) missingWarning();
    else toast(t('已添加参考图','Reference added')+' · '+ratio);
  } catch (err) {
    const message = err.message === 'size'
      ? t('图片过大。请选择 24 MiB、2400 万像素以内且单边不超过 8192 的图片。',
          'Choose an image up to 24 MiB, 24 megapixels and 8192 pixels per side.')
      : err.message === 'missing'
        ? t('无法读取图片，请确认文件还在。','Cannot load this image. Check that the file still exists.')
        : t('图片读取失败，请选择有效的 PNG、JPEG 或 WebP。','Choose a valid PNG, JPEG or WebP image.');
    error(message+(reference.source ? t('已保留之前的参考图。',' The previous reference is still selected.') : ''));
  } finally { updateReference(); }
}
function chooseReference(files) {
  if (files.length !== 1) {
    error(t('每次请选择一张本地图片。','Choose one local image at a time.'));
    return;
  }
  const file = files[0];
  readReference(() => file);
}
click('add-reference',() => $('reference-file').click());
$('reference-file').addEventListener('change',e => {
  if (e.target.files.length) chooseReference(e.target.files);
  e.target.value = '';
});
click('remove-reference',textOnly);
click('text-only',textOnly);
click('reference-model',() => { panel('options',true); $('model').focus(); });
click('crop-ratio',() => {
  panel('options',true);
  $('ratios').querySelector('[aria-pressed=true]')?.focus();
});
$('denoise').addEventListener('input',updateStrength);

const canImport = () => !library && !submitting && !$('studio').inert && !document.querySelector('dialog[open]');
const hasFiles = transfer => transfer?.types.includes('Files');
document.addEventListener('paste',e => {
  if (!hasFiles(e.clipboardData) || !canImport()) return;
  e.preventDefault();
  chooseReference(e.clipboardData.files);
});
document.addEventListener('dragover',e => {
  const files = hasFiles(e.dataTransfer);
  if (!files && !e.dataTransfer.types.includes('text/uri-list')) return;
  e.preventDefault();
  const ready = files && canImport();
  e.dataTransfer.dropEffect = ready ? 'copy' : 'none';
  show('drop-guide',ready);
});
document.addEventListener('dragleave',e => {
  if (!e.relatedTarget) show('drop-guide',false);
});
document.addEventListener('dragend',() => show('drop-guide',false));
document.addEventListener('drop',e => {
  e.preventDefault();
  show('drop-guide',false);
  if (!canImport()) return;
  if (hasFiles(e.dataTransfer)) chooseReference(e.dataTransfer.files);
  else if (e.dataTransfer.types.includes('text/uri-list'))
    error(t('请拖入本地图片文件，不能使用图片网址。','Drop a local file. Image URLs are not supported.'));
});

// The divider reveals the input crop over the generated image. Never use
// whatever happens to be in the current preview for a different job.
let compareRequest = 0;
function reveal(percent) {
  $('compare-range').value = percent;
  $('compare-range').setAttribute('aria-valuetext',t('参考图 ','Reference ')+percent+'%');
  $('compare-frame').style.setProperty('--split',percent+'%');
  show('compare-line',percent > 0 && percent < 100);
  for (const [id,n] of [['show-before',100],['show-split',50],['show-after',0]]) pressed($(id),percent === n);
}
async function compare(item) {
  const n = ++compareRequest;
  if (!reference.source || (item && !reference.matches(item))) return;
  const [width,height] = item ? [item.width,item.height] : sizes[ratio];
  const result = $('compare-result');
  if (item) {
    result.src = imageURL(item);
    result.alt = item.prompt;
    try { await result.decode(); }
    catch {
      if (n === compareRequest) {
        $('viewer').close();
        error(t('无法加载生成结果，请确认成图文件还在。','Cannot load the result. Check that it still exists.'));
      }
      return;
    }
    if (n !== compareRequest || !reference.matches(item)) return;
    if (result.naturalWidth !== width || result.naturalHeight !== height) {
      $('viewer').close();
      return error(t('图片尺寸与记录不一致，无法对比。','The file dimensions do not match this result.'));
    }
  }
  reference.paint($('compare-reference'),width,height);
  $('compare-frame').style.setProperty('--ratio',String(width / height));
  for (const id of ['compare-result','compare-options','compare-line','compare-range']) show(id,!!item);
  text('compare-title',item ? t('参考图与生成结果','Reference and result') : t('参考图预览','Reference preview'));
  text('compare-caption',item
    ? t('拖动分界线对比 · 重绘强度 ','Drag to compare · Strength ')+strength(item.denoise)+' · '+width+' × '+height
    : $('crop-hint').textContent);
  reveal(item ? 50 : 100);
  $('comparison').showModal();
  if (item) $('compare-range').focus();
}
$('comparison').addEventListener('close',() => {
  ++compareRequest;
  $('compare-result').removeAttribute('src');
  $('compare-reference').width = $('compare-reference').height = 0;
});
$('compare-range').addEventListener('input',e => reveal(Number(e.target.value)));
click('show-before',() => reveal(100));
click('show-after',() => reveal(0));
click('show-split',() => reveal(50));
click('preview-reference',() => compare());
click('expand-reference',() => compare());

let featured;
async function examples() {
  const locale = language;
  try {
    const {items} = await api('examples');
    if (language !== locale) return;
    featured = items.find(item => item.id === 'landscape') || items[0];
    if (!featured) throw new Error(t('暂时没有可用示例。','No examples available.'));
    $('cover').src = imageURL(featured);
    $('cover').alt = featured.title;
    text('cover-title', featured.title);
    text('cover-prompt', featured.prompt);
    $('expand').disabled = $('apply-example').disabled = false;
    $('suggestions').replaceChildren();
    for (const item of items.filter(x => x !== featured).slice(0,2)) {
      const card = dom('article', 'suggestion');
      const preview = button(t('预览','Preview ') + item.title, '', () => view(item,true), 'thumbnail');
      preview.replaceChildren(picture(item,false));
      const use = button(t('使用示例','Use example ') + item.title, '', () => reuse(item), 'fill');
      const info = dom('span');
      info.append(dom('strong','',item.title),dom('small','',item.prompt));
      use.replaceChildren(info,icon('use'));
      card.append(preview,use);
      $('suggestions').append(card);
    }
  } catch (err) {
    text('cover-prompt', err.message);
  }
}
click('expand', () => view(featured,true));
click('apply-example', () => reuse(featured));
function draft(value) {
  $('prompt').value = value;
  lengthHint();
  checkPrompt();
}
let hintTimer, hintRequest = 0;
function checkPrompt() {
  const request = ++hintRequest;
  clearTimeout(hintTimer);
  show('dictionary-hint',false);
  const prompt = $('prompt').value, negative = negativePrompt();
  if (profile().native || status?.translation !== 'dictionary' || !/[\u3400-\u9fff]/.test(prompt+negative)) return;
  hintTimer = setTimeout(async () => {
    try {
      const hint = await api('prompt-check',{prompt,negative,followup:!!parent,model:$('model').value});
      if (hintRequest === request) show('dictionary-hint',hint.dictionary_warning);
    } catch { /* The render response carries the same flag if the preview is unavailable. */ }
  },350);
}
$('prompt').addEventListener('input',checkPrompt);
$('negative').addEventListener('input',() => { qualityHint(); checkPrompt(); });
function lengthHint() {
  const n = $('prompt').value.length;
  text('char-count', n + ' / 1000');
  show('char-count', n >= 800);
}
$('prompt').addEventListener('input', lengthHint);
function context(item = null) {
  if (imageMode()) item = null;
  parent = item;
  show('context', !!item && !library);
  $('context-label').title = item?.prompt || '';
  $('prompt').placeholder = imageMode()
    ? t('描述重绘后的画面，例如清晨的山谷，水彩风格…','Describe the result, e.g. a valley at dawn in watercolor…')
    : item
    ? t('继续描述想添加的细节，例如远处多一座灯塔…','Add more detail, e.g. a lighthouse in the distance…')
    : t('描述你想生成的画面，试试用中文输入…','Describe the image you want to create…');
}
click('disconnect', () => { context(); $('prompt').focus(); });
function reuse(item) {
  $('viewer').close();
  const known = reference.matches(item);
  if (!known) clearReference();
  if (library) {
    current = item.session;
    library = false;
  }
  needsReference = item.mode === 'img2img' && !known;
  if (item.mode === 'img2img') $('denoise').value = item.denoise ?? 0.55;
  // A follow-up stores only its extra detail in prompt. Keep the original context
  // when possible, or use its full description if the earlier record is gone.
  const base = item.parent_id && historyItems.find(x => x.id === item.parent_id && x.session === current);
  context(base || null);
  draft(item.parent_id && !base ? (item.description || item.prompt) : item.prompt);
  const missing = parameters(item);
  render(true);
  checkPrompt();
  $('prompt').focus();
  if (missingModel) missingWarning();
  else if (missing) error(t('示例模型不可用，请检查当前选择的模型。','Example model unavailable. Check the selected model.'));
  else if (item.parent_id && !base) {
    error(t('原记录已移除，请核对完整描述。','Earlier record removed. Check the full prompt before generating.'));
  } else {
    error('');
    if (!needsReference) toast(t('已填入提示词和参数，可直接修改。','Prompt and settings loaded. Edit them as you like.'));
  }
}
function openSession(id = null) {
  closeDrawers();
  show('toast',false);
  clearReference();
  library = false;
  current = id;
  const last = id && historyItems.find(x => x.session === id);
  draft('');
  error('');
  parameters(last ? {...last, seed:-1} : undefined);
  context(last || null);
  checkPrompt();
  render(true);
  if (missingModel) missingWarning();
}
click('new', () => { openSession(); $('prompt').focus(); });
click('library', () => {
  closeDrawers();
  show('toast',false);
  library = true;
  favorites = false;
  render();
});
click('back', () => { library = false; render(true); $('prompt').focus(); });
click('all', () => { favorites = false; renderWorks(); });
click('favorites', () => { favorites = true; renderWorks(); });

function renderSessions() {
  const groups = new Map();
  for (const item of historyItems) {
    if (!groups.has(item.session)) groups.set(item.session, {last:item});
    groups.get(item.session).first = item;
  }
  const children = [];
  for (const [id,group] of groups) {
    const el = button(group.first.prompt, '', () => openSession(id), 'session');
    const thumb = picture(group.last);
    thumb.alt = '';
    el.replaceChildren(thumb, dom('span','',group.first.prompt));
    if (!library && current === id) el.setAttribute('aria-current','page');
    children.push(el);
  }
  if (!children.length) children.push(dom('p','',t('还没有创作记录','No recent creations')));
  $('sessions').replaceChildren(...children);
}
function artwork(item) {
  const el = button(t('查看成图','View image'), '', () => view(item), 'art');
  const image = picture(item);
  image.width = item.width;
  image.height = item.height;
  el.replaceChildren(image);
  return el;
}
function renderWorks() {
  pressed($('favorites'),favorites);
  pressed($('all'),!favorites);
  const items = historyItems.filter(x => !favorites || x.favorite);
  text('total',t('共 '+items.length+' 张',items.length + (items.length === 1 ? ' image' : ' images')));
  const gallery = $('works');
  gallery.replaceChildren();
  if (!items.length) {
    const empty = dom('div','empty');
    empty.append(icon(favorites?'heart':'image'), dom('p','',favorites
      ? t('点击作品旁的爱心即可收藏。','Click the heart on an image to save it here.')
      : t('生成的作品将显示在这里。','Your generated images will appear here.')));
    empty.append(button(t('新建创作','New creation'),'plus',() => openSession(),'button'));
    gallery.append(empty);
  }
  for (const item of items) {
    const work = dom('article','work');
    work.append(artwork(item),dom('span','work-name',item.prompt),actions(item,true));
    gallery.append(work);
  }
}
function caption(item) {
  const modelName = item.model_name || item.model || status?.models.find(m => m.kind === item.kind && m.architecture === 'sd15')?.name;
  const family = status?.profiles?.[item.architecture || 'sd15']?.label;
  return [modelName, family !== modelName && family, item.width+' × '+item.height, t(...(styles[item.style] || styles.none)),
    item.mode === 'img2img' && t('重绘 ','Redraw ')+strength(item.denoise),
    item.duration == null ? null : Number(item.duration).toFixed(1) + t(' 秒',' s')].filter(Boolean).join('  ·  ');
}
// Anchor a newly completed image and its actions when the window, language or
// composer height changes. Leave the scroll position alone when reading older turns.
const timeline = $('timeline');
let pinned = true;
timeline.addEventListener('scroll',() => {
  if (timeline.clientHeight) pinned = timeline.scrollHeight - timeline.clientHeight - timeline.scrollTop < 5;
},{passive:true});
const timelineLayout = new ResizeObserver(() => {
  if (pinned && timeline.clientHeight) timeline.scrollTop = timeline.scrollHeight;
});
timelineLayout.observe(timeline);
timelineLayout.observe($('thread'));
function render(scroll = false) {
  renderSessions();
  const items = current ? historyItems.filter(x => x.session === current).reverse() : [];
  const creating = !library && !items.length;
  show('welcome',creating);
  show('timeline',!library && !creating);
  show('gallery',library);
  show('compose',!library);
  updateReference();
  if (library) $('library').setAttribute('aria-current','page');
  else $('library').removeAttribute('aria-current');
  text('page-title',library ? t('作品库','Library') : items[0]?.prompt ||
    (imageMode() ? t('图生图','Image to image') : t('创作空间','Studio')));
  if (library) return renderWorks();
  context(parent);
  const thread = $('thread');
  thread.replaceChildren();
  for (const item of items) {
    const turn = dom('article','turn');
    const result = dom('div','result'+ (item.width > item.height ? ' wide' : item.width < item.height ? ' tall' : ''));
    result.style.setProperty('--image-ratio', String(item.width / item.height));
    result.append(artwork(item),dom('p','caption',caption(item)));
    turn.append(dom('p','utterance',item.prompt),result,actions(item));
    thread.append(turn);
  }
  // Keep the latest result and its actions visible even after a long first prompt.
  if (scroll) pinned = true;
  if (pinned) timeline.scrollTop = timeline.scrollHeight;
}
let historyVersion = 0;
async function loadHistory(scroll = false, follow = false) {
  const n = ++historyVersion;
  try {
    const reply = await api('history');
    if (n !== historyVersion) return;
    historyItems = reply.items;
    if (follow && current && !imageMode()) {
      const last = historyItems.find(x => x.session === current);
      context(last?.mode === 'img2img' ? null : last);
    }
    if (parent && !historyItems.some(x => x.id === parent.id)) context();
    render(scroll);
  } catch (e) { error(e.message); }
}

function setHeart(el, item) {
  const label = item.favorite ? t('取消收藏','Remove from favorites') : t('收藏','Favorite');
  el.title = label;
  el.setAttribute('aria-label', label);
  pressed(el, item.favorite);
}
async function favorite(item, el) {
  const next = !item.favorite;
  el.disabled = true;
  try {
    await api('favorite', {id:item.id, favorite:next});
    item.favorite = next;
    const stored = historyItems.find(x => x.id === item.id);
    if (stored) stored.favorite = next;
    for (const heart of all('.favorite')) if (heart.dataset.id === item.id) setHeart(heart,item);
    if (library && favorites) renderWorks();
  } catch (e) {
    if ($('viewer').open) $('viewer').close();
    error(e.message);
  } finally { el.disabled = false; }
}
function confirmRemove(item) {
  pendingRemoval = item;
  show('remove-error',false);
  $('confirmation').showModal();
}
click('remove',async () => {
  if (!pendingRemoval) return;
  $('remove').disabled = true;
  try {
    await api('remove',{id:pendingRemoval.id});
    $('confirmation').close();
    $('viewer').close();
    if (parent?.id === pendingRemoval.id) context();
    if (current === pendingRemoval.session && !historyItems.some(x => x.session === current && x.id !== pendingRemoval.id)) current = null;
    pendingRemoval = null;
    await loadHistory();
    toast(t('已移除记录，成图文件已保留。','History updated. The generated PNG remains on disk.'));
  } catch (e) { text('remove-error',e.message); show('remove-error',true); }
  finally { $('remove').disabled = false; }
});
function referenceButton(item, compact = false) {
  const label = t('用作参考图','Use as reference');
  const control = button(label,'image',() => readReference(() => storedImage(item.url),item),
    compact ? 'icon-button' : 'button');
  control.classList.add('use-reference');
  return control;
}
function actions(item, compact = false) {
  const row = dom('div','actions');
  const saveLabel = t('下载成图','Download');
  const save = dom('a',compact?'icon-button':'button',compact?'':saveLabel);
  save.prepend(icon('save'));
  save.href = imageURL(item);
  save.download = 'PictLark-'+item.id+'.png';
  save.title = saveLabel;
  save.setAttribute('aria-label',saveLabel);
  const heart = button('', 'heart', e => favorite(item,e.currentTarget));
  heart.classList.add('favorite');
  heart.dataset.id = item.id;
  setHeart(heart,item);
  if (!compact && reference.matches(item)) {
    const control = button(t('对比','Compare'),'compare',() => compare(item),'button');
    control.classList.add('compare-reference');
    row.append(control);
  }
  row.append(referenceButton(item,compact),save,
    button(t('复用参数','Reuse'),'edit',() => reuse(item),compact?'icon-button':'button'),
    button(t('继续描述','Continue prompt'),'reply',() => {
      $('viewer').close();
      openSession(item.session);
      context(item);
      parameters({...item,seed:-1});
      if (missingModel) missingWarning();
      else error('');
      $('prompt').focus();
    }),heart);
  if (!compact) row.append(button(t('复制提示词','Copy prompt'),'copy',async () => {
    try {
      await navigator.clipboard.writeText(item.prompt);
      if ($('viewer').open) $('viewer').close();
      toast(t('提示词已复制','Prompt copied'));
    } catch {
      if ($('viewer').open) $('viewer').close();
      toast(t('无法使用剪贴板，请手动复制。','Clipboard unavailable. Copy the prompt manually.'));
    }
  }));
  row.append(button(t('移除历史记录','Remove from history'),'trash',() => confirmRemove(item)));
  return row;
}
function view(item, sample = false) {
  $('full').src = imageURL(item);
  $('full').alt = item.title || item.prompt;
  text('full-title',sample ? item.title : t('作品详情','Image details'));
  text('full-description',item.prompt);
  const metadata = [caption(item), t('随机种子 ','Seed ')+item.seed+' · '+item.steps+t(' 步',' steps')+' · CFG '+item.cfg+
    (item.guidance == null ? '' : ' · FluxGuidance '+item.guidance)];
  if (item.negative || item.negative_en) metadata.push(t('反向提示词　','Negative prompt · ')+(item.negative || item.negative_en));
  if (item.english && item.english !== item.prompt) metadata.push(t('模型提示词　','Model prompt · ')+item.english);
  if (item.png_metadata) metadata.push(t('PNG 文件已包含提示词和生成参数。','The PNG includes your prompt and settings.'));
  if (item.mode === 'img2img' && !reference.matches(item)) {
    metadata.push(t('历史记录只保存重绘参数，复用时需重新添加参考图。','Only the redraw settings were saved. Add the original reference again to reuse them.'));
  }
  if (item.dictionary_warning) metadata.push($('dictionary-hint').textContent);
  else if (item.translator === 'dictionary') metadata.push(t('已用内置词典提取关键词。','Used the built-in dictionary.'));
  if (item.created_at) metadata.push(new Date(item.created_at).toLocaleString(t('zh-CN','en')));
  text('full-meta',metadata.join('\n'));
  $('full-actions').replaceChildren(...(sample
    ? [button(t('使用示例','Use example'),'use',()=>reuse(item),'button primary'),referenceButton(item)]
    : actions(item).children));
  $('viewer').showModal();
  $('viewer').querySelector('.viewer-panel').scrollTop = 0;
}

const gb = amount => (amount / 1024).toFixed(1) + ' GB';
function missingWarning() {
  error(t('原模型不可用，请在「本地模型」中手动选择替代模型。','Original model unavailable. Choose a replacement under Local model.'));
}
$('default_model').addEventListener('change',e => { e.target.title = e.target.selectedOptions[0]?.text || ''; });
$('model').addEventListener('change',() => {
  if (!status?.models.some(m => m.id === $('model').value)) return;
  if (missingModel) error('');
  missingModel = '';
  $('model').title = $('model').selectedOptions[0]?.title || '';
  $('model').querySelector('option[value=""]')?.remove();
  matchProfile();
});
function fillModels(select, selected, blank = false, models = status.models) {
  const options = models.map(m => {
    const family = profile(m).label;
    const label = m.name === family ? family : m.name+' · '+family;
    const opt = new Option(m.source ? label+' · '+m.source : label, m.id);
    opt.title = opt.text;
    return opt;
  });
  if (blank && (options.length || selected)) {
    options.unshift(new Option(t('自动选择','Automatic'),''));
    if (selected && !models.some(m => m.id === selected)) {
      options.unshift(new Option(t('原模型不可用，请重新选择','Missing model · Choose a replacement'),selected));
    }
  }
  if (!blank) {
    missingModel = selected && !models.some(m => m.id === selected) ? selected : '';
    if (missingModel && options.length) {
      const placeholder = new Option(t('请选择替代模型','Choose a replacement'),'');
      placeholder.disabled = true;
      options.unshift(placeholder);
    }
  }
  if (!options.length) options.push(new Option(t('请在本机设置添加模型','Add a model in Settings'),''));
  select.replaceChildren(...options);
  select.value = !blank && missingModel ? '' : options.some(opt => opt.value === selected) ? selected : defaultModel();
  select.disabled = !models.length && !(blank && selected);
  select.title = select.selectedOptions[0]?.title || '';
}
function updateStatus(data, reset = false) {
  const previous = status;
  const before = selectedModel();
  status = data;
  const {gpu,ready,models} = data;
  if (!previous || reset) $('low').checked = data.recommend_low ?? true;
  if (previous && previous.revision !== data.revision && !isRunning(job) && !isRunning(data.job)) loadHistory();
  if (reset || !previous || models.length !== previous.models.length || models.some((m,i) =>
    ['id','name','architecture'].some(key => m[key] !== previous.models[i][key]))) {
    const old = $('model').value;
    const changeDefault = reset && data.settings.default_model !== previous?.settings.default_model;
    fillModels($('model'),changeDefault ? defaultModel() : missingModel || old || defaultModel());
    if (!previous || old !== $('model').value || before?.architecture !== selectedModel()?.architecture) matchProfile();
    if (missingModel) missingWarning();
  }
  modelInfo();
  if (previous && previous.translation !== data.translation) checkPrompt();
  showTranslation(data.translation_setup);
  $('connection').dataset.ready = String(ready);
  text('status-label',setupRunning ? t('配置翻译','Translation setup')+' '+Math.round(data.translation_setup.progress)+'%'
    : ready ? t('本地就绪','Local · Ready') : t('需要配置','Setup required'));
  $('connection').title = data.message || t('查看本机设置','View local settings');
  show('browser', data.desktop);
  text('gpu-title',gpu.name || t('未检测到显卡','No GPU detected'));
  const hasVRAM = gpu.total_mb > 0;
  show('vram',hasVRAM);
  const used = Math.max(0,gpu.total_mb - gpu.free_mb);
  if (hasVRAM) $('vram').value = used * 100 / gpu.total_mb;
  text('gpu-meta',hasVRAM
    ? t('显存占用　','VRAM used · ') + gb(used) + ' / ' + gb(gpu.total_mb)
    : t('无法读取显存信息','VRAM unavailable'));
  const translation = data.translation === 'local'
    ? t('本地翻译','Local translation') : t('内置词典','Built-in dictionary');
  const memory = data.ram_free_mb > 0 ? gb(data.ram_free_mb) : t('未知','Unknown');
  text('system-info', [data.message, $('gpu-title').textContent, $('gpu-meta').textContent,
    t('可用内存　','Free RAM · ')+memory, t('中文提示词　','Chinese prompts · ')+translation,
    data.recommend_low ? t('建议开启低显存模式，先生成一张图片。','Use low VRAM mode and start with one image.') : ''
  ].filter(Boolean).join('\n'));
  updateGenerate();
}
function skippedText(skipped) {
  if (!skipped?.total) return '';
  const names = {
    not_sd15: t('不支持的单文件模型','unsupported checkpoint'),
    unsupported: t('不支持的模型架构','unsupported architecture'),
    missing_vae: t('缺少内置 VAE','missing built-in VAE'),
    missing_encoder: t('缺少内置文本编码器','missing built-in text encoder'),
    invalid_file: t('文件头异常或文件不完整','invalid header or incomplete file'),
    unreadable: t('文件不可读','unreadable file')
  };
  const counts = Object.entries(skipped.reasons).map(([key,n]) => n+' × '+(names[key] || names.unsupported));
  return t('已跳过 '+skipped.total+' 个 .safetensors 文件','Skipped '+skipped.total+' .safetensors file'+(skipped.total===1?'':'s'))+
    ' · '+counts.join(' · ');
}
function reportScan(skipped) {
  text('scan-report',skippedText(skipped));
  show('scan-report',!!skipped?.total);
}
// Changes to model folders and combinations stay in a draft until Save succeeds.
let combinations = [], scanResult = null;
let scanRevision = 0, probeRevision = 0;
let scanning = false, probing = false, saving = false, browsing = false;
const settingsTabs = [...all('#preferences [role="tab"]')];
function switchTab(tab) {
  for (const element of settingsTabs) {
    const active = element === tab;
    element.setAttribute('aria-selected', String(active));
    element.tabIndex = active ? 0 : -1;
    show(element.getAttribute('aria-controls'),active);
  }
  const translate = tab.id === 'translation-tab';
  show('test-env',tab.id === 'env-tab');
  show('save-prefs',!translate);
  text('cancel-prefs',translate ? t('关闭','Close') : t('取消','Cancel'));
  show('prefs-error',false);
  tab.focus();
  if (tab.id === 'models-tab' && !scanResult && !scanning) scanModels();
  prefsButtons();
}
settingsTabs.forEach((tab,i) => {
  click(tab.id,() => switchTab(tab));
  tab.addEventListener('keydown',e => {
    const n = settingsTabs.length;
    const index = {ArrowLeft:(i+n-1)%n, ArrowRight:(i+1)%n, Home:0, End:n-1}[e.key];
    if (index != null) {
      e.preventDefault();
      switchTab(settingsTabs[index]);
    }
  });
});
function prefsButtons() {
  const editor = !$('combo-editor').hidden;
  const busy = probing || saving || browsing || setupStarting || setupRunning;
  $('save-prefs').disabled = scanning || busy || editor;
  $('test-env').disabled = busy;
  $('new-combo').disabled = scanning || saving;
  $('scan-models').disabled = scanning || saving || editor;
}
function preferences(tab = 'env-tab') {
  if (!status) { toast(t('请等待本地服务连接。','Waiting for the local service.')); return; }
  closeDrawers();
  const settings = status.settings;
  for (const key of ['comfy_dir','python_exe','output_dir']) $(key).value = settings[key];
  for (const key of ['checkpoint_dirs','model_dirs']) $(key).value = (settings[key] || []).join('\n');
  combinations = [...(settings.combinations || [])];
  scanResult = null;
  closeEditor();
  $('missing').open = false;
  for (const page of all('#preferences [role="tabpanel"]')) page.scrollTop = 0;
  fillModels($('default_model'),settings.default_model,true);
  reportScan(status.skipped);
  show('env-report',false);
  $('preferences').showModal();
  switchTab($(tab));
}
click('settings',() => preferences());
click('connection',() => preferences(setupRunning ? 'translation-tab' : 'env-tab'));
click('manage-models',() => preferences('models-tab'));
click('supported-models',() => preferences('models-tab'));
click('open-models',() => switchTab($('models-tab')));
for (const [id,route] of [['output','open-output'],['browser','open-browser']]) {
  click(id, async () => {
    try { await api(route,{}); closeDrawers(); }
    catch (err) { closeDrawers(); toast(err.message); }
  });
}
function directories(field) {
  return $(field).value.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
}
function prefsError(e) {
  text('prefs-error',e.message);
  if (e.skipped) {
    reportScan(e.skipped);
    if (e.skipped.total) text('prefs-error',e.message+' '+skippedText(e.skipped));
  }
  show('prefs-error',true);
}
function readSettings() {
  const data = {checkpoint_dirs:directories('checkpoint_dirs'),model_dirs:directories('model_dirs'),combinations};
  for (const field of ['comfy_dir','python_exe','output_dir','default_model']) data[field] = $(field).value.trim();
  return data;
}
function editedSettings(field) {
  ++probeRevision;
  show('env-report',false);
  show('prefs-error',false);
  if (!['comfy_dir','checkpoint_dirs','model_dirs'].includes(field)) return;
  ++scanRevision;
  scanResult = null;
  scanning = false;
  closeEditor();
  renderCombinations();
  show('missing',false);
  show('scan-report',false);
  text('scan-summary',t('目录已更改，请重新扫描。','Folders changed. Rescan to update.'));
}
for (const field of ['comfy_dir','python_exe','checkpoint_dirs','model_dirs','output_dir']) {
  $(field).addEventListener('input',() => editedSettings(field));
}
$('preferences').addEventListener('close',() => {
  ++probeRevision;
  ++scanRevision;
  scanning = false;
});
async function scanModels() {
  const revision = ++scanRevision;
  scanning = true;
  scanResult = null;
  prefsButtons();
  show('prefs-error',false);
  show('missing',false);
  show('scan-report',false);
  text('scan-summary',t('正在读取模型文件头…','Reading model headers…'));
  renderCombinations();
  try {
    const result = await api('scan-models',readSettings());
    if (revision !== scanRevision) return;
    scanResult = result;
    fillModels($('default_model'),$('default_model').value,true,result.models);
    const count = result.models.length;
    text('scan-summary',t('可用模型 '+count+' 个',count+' model'+(count===1?'':'s')+' available'));
    reportScan(result.skipped);
    show('missing',!!result.missing.length);
    text('missing-title',t('需补齐或手动选择的组件','Missing or ambiguous components')+' · '+result.missing.length);
    $('missing-items').replaceChildren(...result.missing.map(m => {
      const parts = m.parts.map(part => part === 'Turbo' ? t('请确认是 Turbo 版本','Confirm the Turbo variant') : part);
      const label = status.profiles[m.architecture]?.label;
      return dom('li','',[m.name, label, parts.join(', ')].filter(Boolean).join(' · '));
    }));
    return true;
  } catch (err) {
    if (revision !== scanRevision) return;
    text('scan-summary',t('扫描未完成','Scan incomplete'));
    prefsError(err);
  } finally {
    if (revision === scanRevision) {
      scanning = false;
      renderCombinations();
      prefsButtons();
    }
  }
}
click('scan-models',scanModels);
function renderCombinations() {
  $('combo-list').replaceChildren(...combinations.map((c,i) => {
    const row = dom('div','combo-item');
    const label = status.profiles[c.architecture]?.label || c.architecture;
    const name = c.name || scanResult?.components.main.find(m => m.id === c.main)?.name || label;
    const info = dom('div');
    info.append(dom('strong','',name));
    if (name !== label) info.append(dom('small','',label));
    if (scanResult?.invalid.includes(i)) {
      info.append(dom('small','warning',t('组件不可用，请移除或重新配置。','Unavailable components. Remove or reconfigure.')));
    }
    const remove = button(t('移除组合 ','Remove combination ')+name,'trash',() => {
      combinations.splice(i,1);
      closeEditor();
      scanModels();
    });
    remove.disabled = scanning || saving;
    row.append(info,remove);
    return row;
  }));
}
function closeEditor() {
  show('combo-editor',false);
  show('new-combo',true);
  $('new-combo').setAttribute('aria-expanded','false');
  prefsButtons();
}
click('new-combo',async () => {
  if (!scanResult && !await scanModels()) return;
  if (!scanResult || $('models-page').hidden) return;
  const options = Object.entries(status.profiles).filter(([,p]) => p.roles.length);
  $('architecture').replaceChildren(...options.map(([key,p]) => new Option(p.label,key)));
  const candidate = options.find(([key]) => scanResult.components.main.some(m => m.architectures.includes(key)));
  if (candidate) $('architecture').value = candidate[0];
  $('combo-name').value = '';
  show('combo-editor',true);
  show('new-combo',false);
  $('new-combo').setAttribute('aria-expanded','true');
  fillComponents();
  prefsButtons();
  $('architecture').focus();
  $('combo-editor').scrollIntoView({block:'start'});
});
click('cancel-combo',() => { closeEditor(); $('new-combo').focus(); });
function fillComponents() {
  const arch = $('architecture').value;
  const {main,encoders,vae} = scanResult.components;
  const missing = [];
  function load(select,options,label) {
    const choices = options.map(part => new Option(part.source ? part.name+' · '+part.source : part.name,part.id));
    if (!choices.length) missing.push(label);
    if (choices.length !== 1) {
      const prompt = choices.length ? t('请选择','Choose a file') : t('未找到匹配文件','No matching file');
      choices.unshift(new Option(prompt,''));
    }
    select.disabled = !options.length;
    select.replaceChildren(...choices);
  }
  load($('main-model'),main.filter(m => m.architectures.includes(arch)),t('主模型','Diffusion model'));
  $('turbo-confirmed').checked = false;
  load($('vae'),vae.filter(m => m.architectures.includes(arch)),'VAE');
  $('encoder-fields').replaceChildren(...status.profiles[arch].roles.map((role,i) => {
    const row = dom('div');
    const label = dom('label','label',t('文本编码器 · ','Text encoder · ')+role);
    const wrapper = dom('div','select');
    const select = dom('select');
    label.htmlFor = select.id = 'encoder-'+i;
    load(select,encoders.filter(m => m.roles.includes(role)),role);
    const arrow = dom('span');
    arrow.append(icon('down'));
    wrapper.append(select,arrow);
    row.append(label,wrapper);
    return row;
  }));
  show('parts-hint',!!missing.length);
  text('parts-hint',t('缺少匹配组件，请检查模型目录。','Check your folders for missing components.')+' '+missing.join(', '));
  validateSelection();
}
function validateSelection() {
  const fields = [...all('#combo-editor select')];
  for (const select of fields) select.title = select.selectedOptions[0]?.text || '';
  const main = scanResult?.components.main.find(part => part.id === $('main-model').value);
  const checkTurbo = $('architecture').value.endsWith('_turbo') && !!main && !/turbo/i.test(main.name);
  show('turbo-confirmation',checkTurbo);
  $('add-combo').disabled = fields.some(select => !select.value) || (checkTurbo && !$('turbo-confirmed').checked);
}
$('architecture').addEventListener('change',fillComponents);
$('main-model').addEventListener('change',() => { $('turbo-confirmed').checked = false; });
$('combo-editor').addEventListener('change',validateSelection);
click('add-combo',async () => {
  const architecture = $('architecture').value;
  const main = $('main-model').value, vae = $('vae').value;
  const encoders = [...all('#encoder-fields select')].map(el => el.value);
  const name = $('combo-name').value.trim();
  if (/[/\\:\x00-\x1f]/.test(name)) {
    text('parts-hint',t('组合名称不能包含斜杠、反斜杠或冒号。','Use a name without slashes, backslashes or colons.'));
    show('parts-hint',true);
    $('combo-name').focus();
    return;
  }
  if (combinations.some(c => c.architecture === architecture && c.main === main && c.vae === vae &&
      c.encoders.join(',') === encoders.join(','))) {
    text('parts-hint',t('该组合已在列表中。','This combination is already listed.'));
    show('parts-hint',true);
    return;
  }
  combinations.push({architecture,main,vae,encoders,name});
  closeEditor();
  if (await scanModels()) $('default_model').focus();
});
function envReport(message, pass) {
  const report = $('env-report');
  report.dataset.pass = String(pass);
  report.textContent = message;
  report.hidden = false;
  report.parentElement.scrollTop = 0;
}
click('test-env',async () => {
  const current = ++probeRevision;
  probing = true;
  prefsButtons();
  show('prefs-error',false);
  envReport(t('正在检查本机环境，不会加载模型…','Checking the local environment without loading a model…'),true);
  try {
    const r = await api('test-environment',readSettings());
    if (current !== probeRevision) return;
    reportScan(r.skipped);
    const tips = {
      missing_python: t('请选择 ComfyUI 的 python.exe。','Choose the Python executable used by ComfyUI.'),
      python_failed: t('解释器无法启动，请检查路径。','Python could not start. Check its path.'),
      old_python: t('请选用 Python 3.12 或更新版本。','Select Python 3.12 or newer.'),
      timeout: t('检查超时，请关闭占用资源的程序后重试。','Check timed out. Close busy applications and retry.'),
      no_torch: t('无法导入 PyTorch，请选择能运行 ComfyUI 的解释器。','Cannot import PyTorch. Select the interpreter used by ComfyUI.'),
      no_cuda: t('CUDA 不可用，请检查显卡驱动和 PyTorch 的 CUDA 支持。','CUDA is unavailable. Check your NVIDIA driver and PyTorch build.')
    };
    const mark = ok => ok ? '✓ ' : '✗ ';
    const lines = [
      [mark(r.comfy)+'ComfyUI', mark(r.python)+'Python '+r.version,
       (r.python ? mark(r.torch) : '– ')+'PyTorch', (r.torch ? mark(r.cuda) : '– ')+'CUDA'].join('   '),
      !r.comfy && t('请选择含 main.py、nodes.py 和 comfy 的目录。','Choose the folder containing main.py, nodes.py and comfy.'),
      tips[r.issue],
      !r.folders ? t('请检查模型目录。','Check the model folders.') :
        t('可用模型 '+r.compatible+' 个','Compatible models · '+r.compatible),
      skippedText(r.skipped),
    ];
    envReport(lines.filter(Boolean).join('\n'),r.ok && r.folders && r.compatible>0);
  } catch (err) {
    if (current === probeRevision) envReport(err.message,false);
  } finally {
    probing = false;
    prefsButtons();
  }
});
for (const el of all('[data-picker]')) el.addEventListener('click',async () => {
  if (browsing) return;
  const target = el.dataset.picker;
  browsing = true;
  prefsButtons();
  translationButtons();
  el.disabled = true;
  show('prefs-error',false);
  try {
    const {path} = await api('browse',{target});
    if (path) {
      $(target).value = ['checkpoint_dirs','model_dirs'].includes(target)
        ? Array.from(new Set([...directories(target),path])).join('\n') : path;
      $(target).dispatchEvent(new Event('input'));
    }
  } catch (e) { prefsError(e); }
  finally {
    browsing = false;
    el.disabled = false;
    prefsButtons();
    translationButtons();
  }
});
$('prefs-form').addEventListener('submit',async event => {
  event.preventDefault();
  if ($('save-prefs').disabled || $('save-prefs').hidden) return;
  saving = true;
  prefsButtons();
  show('prefs-error',false);
  const data = readSettings();
  try {
    const reply = await api('settings',data);
    updateStatus(reply,true);
    $('preferences').close();
    if (missingModel) missingWarning();
    else error('');
    toast([t('已保存本机设置','Local settings saved'),skippedText(reply.skipped)].filter(Boolean).join(' · '));
    refresh();
  } catch (e) { prefsError(e); }
  finally { saving = false; prefsButtons(); }
});

let setupStarting = false, setupRunning = false;
function translationButtons() {
  const busy = setupStarting || setupRunning || browsing;
  $('translation_python').disabled = $('translation_archive').disabled = busy;
  $('setup-translation').disabled = busy;
  $('use-local').disabled = busy || !$('translation_archive').value.trim();
  for (const picker of all('#translation-page [data-picker]')) picker.disabled = busy;
  prefsButtons();
}
function showTranslation(info) {
  const installed = status.translation === 'local';
  text('translation-state',installed ? t('已启用离线翻译','Offline translator ready') : t('内置词典','Built-in dictionary'));
  setupRunning = info?.status === 'running';
  translationButtons();
  const visible = info && info.status !== 'idle';
  show('translation-result',visible);
  if (!visible) return;
  const percent = Math.round(info.progress || 0);
  $('translation-result').dataset.state = info.status;
  const report = [info.message,setupRunning && percent+'%'].filter(Boolean).join(' · ');
  if ($('translation-report').textContent !== report) text('translation-report',report);
  $('translation-progress').value = percent;
  show('translation-progress',setupRunning);
}
$('translation_archive').addEventListener('input',translationButtons);
async function setupTranslation(download) {
  if (setupStarting || setupRunning) return;
  const archive = $('translation_archive').value.trim();
  const python = $('translation_python').value.trim();
  if (download) {
    const note = archive
      ? t('将使用你选择的本地翻译模型，联网下载所需的 Python 依赖。','Use the selected local translation model and download the required Python dependencies.')
      : t('将联网下载中译英翻译模型（约 74.5 MB）及额外的 Python 依赖。','Download the Chinese-to-English translation model (about 74.5 MB) and additional Python dependencies.');
    if (!await confirmAction(t('允许联网配置离线翻译？','Allow online setup?'),note,
      t('允许下载','Allow download'))) return;
  } else if (!archive) return;
  setupStarting = true;
  translationButtons();
  show('prefs-error',false);
  try {
    const info = await api('translation-setup',{archive,python,download});
    showTranslation(info);
    $('translation-result').scrollIntoView({block:'nearest'});
    refresh();
  } catch (err) { prefsError(err); }
  finally { setupStarting = false; translationButtons(); }
}
click('use-local',() => setupTranslation(false));
click('setup-translation',() => setupTranslation(true));

let pollTimer, requestNumber = 0, started = false;
let submission = null;
function busy(active) {
  show('generate',!active);
  show('cancel',active);
  show('job',active);
  updateGenerate();
}
async function updateJob(next) {
  const prior = job;
  job = next;
  if (isRunning(next)) {
    const first = !prior || prior.id !== next.id;
    if (first) $('cancel').disabled = false;
    if (!started && !current && !library && !$('prompt').value) current = next.session;
    busy(true);
    if (next.dictionary_warning && next.session === current && !profile().native) show('dictionary-hint',true);
    const percent = Math.round(next.progress || 0);
    text('job-text', (next.count > 1 ? next.done+'/'+next.count+' · ' : '') +
      (next.message || t('正在生成…','Generating…')));
    text('job-percent',percent+'%');
    $('progress').value = percent;
    if (next.done && (first || next.done !== prior.done)) {
      const follow = current === next.session;
      await loadHistory(follow,follow);
    }
  } else {
    busy(false);
    if (isRunning(prior)) {
      const follow = current === prior.session;
      if (next?.status === 'failed') error(next.message || t('生成失败。','Generation failed.'));
      else if (next?.status === 'cancelled') toast(t('已取消生成','Generation cancelled'));
      else toast(t('生成完成，成图已保存。','Done. Generated image saved.'));
      if (follow && !imageMode() && !submission?.withImage && submission?.id === prior.id &&
          $('prompt').value === submission.prompt &&
          (next?.status === 'completed' || next?.done)) {
        draft('');
        $('seed').value = -1;
      }
      submission = null;
      await loadHistory(follow,follow);
    }
  }
}
function locale() {
  document.documentElement.lang = t('zh-CN','en');
  for (const translate of fixed) translate();
  const label = t('Switch to English','切换至中文');
  $('language').title = label;
  $('language').setAttribute('aria-label',label);
  text('language',t('EN','中文'));
  $('seed').setCustomValidity('');
  buildControls();
  modelInfo();
  qualityHint();
  render();
}
async function refresh() {
  clearTimeout(pollTimer);
  const n = ++requestNumber;
  try {
    const reply = await api('status');
    if (n !== requestNumber || submitting) return;
    if (!started && !languagePicked && ['zh','en'].includes(reply.language) && reply.language !== language) {
      language = reply.language;
      locale();
      return refresh();
    }
    disconnected = false;
    updateStatus(reply);
    if (!started) {
      examples();
      loadHistory();
    }
    await updateJob(reply.job);
    started = true;
  } catch (err) {
    if (n !== requestNumber) return;
    $('connection').dataset.ready = 'false';
    disconnected = true;
    text('status-label', t('连接中断','Disconnected'));
    $('connection').title = err.message;
    $('generate').disabled = true;
    if (!started) text('cover-prompt',err.message);
  } finally {
    if (n === requestNumber) pollTimer = setTimeout(refresh,setupRunning ? 750 : isRunning(job) ? 1000 : 6000);
  }
}
click('language', async () => {
  languagePicked = true;
  language = t('en','zh');
  show('toast',false);
  error('');
  locale();
  if (status) fillModels($('model'),missingModel || $('model').value);
  if (missingModel) missingWarning();
  $('language').disabled = true;
  try { await api('language',{language}); }
  catch (err) { toast(err.message); }
  finally {
    $('language').disabled = false;
    examples();
    refresh();
  }
});
async function generate() {
  if (submitting || isRunning(job) || !status || disconnected || reference.pending) return;
  if (needsReference || imageUnsupported()) {
    $(needsReference ? 'add-reference' : 'reference-model').focus();
    return;
  }
  if (setupRunning || setupStarting) return preferences('translation-tab');
  if (!status.ready) return preferences();
  if (missingModel || !$('model').value) {
    missingWarning();
    panel('options',true);
    $('model').focus();
    return;
  }
  const prompt = $('prompt').value.trim();
  if (!prompt || prompt.length > 1000) {
    error(t('请输入 1 至 1000 字的画面描述。','Enter a prompt of 1–1,000 characters.'));
    $('prompt').focus();
    return;
  }
  $('seed').setCustomValidity('');
  if (!$('seed').validity.valid) {
    panel('options',true);
    $('advanced').open = true;
    $('seed').setCustomValidity(t('请输入 −1 至 4294967295 的整数。','Enter an integer between −1 and 4294967295.'));
    $('seed').focus();
    $('seed').reportValidity();
    return;
  }
  const selected = selectedModel();
  const token = reference.serial;
  if (selected?.risk) {
    const proceed = await confirmAction(t('可用资源可能不足','Low memory warning'),
      t('加载此模型可能耗尽可用内存或显存，导致电脑长时间卡顿。建议保存工作，或改用较小的模型。','Loading this model may exhaust RAM or VRAM and freeze your computer. Save your work or use a smaller model.'),
      t('仍要生成','Generate anyway'));
    if (!proceed || selectedModel()?.id !== selected.id || submitting || isRunning(job) || reference.serial !== token || imageUnsupported()) return;
  }
  error('');
  const [width,height] = sizes[ratio];
  const session = current || crypto.randomUUID();
  const request = {
    session, prompt, width, height, style, count,
    model:$('model').value, negative:negativePrompt(),
    steps:Number($('steps').value), cfg:Number($('cfg').value), seed:Number($('seed').value),
    low_vram:$('low').checked, auto_negative:$('auto_negative').checked, png_metadata:$('png_metadata').checked
  };
  if (profile().guidance != null) request.guidance = Number($('guidance').value);
  if (reference.source) {
    try {
      request.reference = reference.payload(width,height);
      request.denoise = Number($('denoise').value);
    } catch {
      return error(t('参考图读取失败，请重新添加。','Unable to prepare the reference. Add it again.'));
    }
  } else if (parent) request.parent_id = parent.id;
  current = session;
  clearTimeout(pollTimer);
  ++requestNumber;
  submitting = true;
  $('generate').disabled = true;
  const original = $('prompt').value;
  try {
    const next = await api('generate',request);
    show('dictionary-hint',!!next.dictionary_warning && !profile().native);
    submission = {id:next.id,prompt:original,withImage:!!request.reference};
    if (request.reference && reference.serial === token) reference.remember(next.id,width,height);
    if (!isRunning(next)) job = {...next,status:'queued'};
    await updateJob(next);
  } catch (e) { error(e.message); }
  finally {
    submitting = false;
    updateGenerate();
    refresh();
  }
}
click('generate',generate);
$('prompt').addEventListener('keydown', event => {
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && !event.isComposing) {
    event.preventDefault();
    generate();
  }
});
click('cancel',async () => {
  if (!isRunning(job)) return;
  $('cancel').disabled = true;
  try { await api('cancel',{id:job.id}); refresh(); }
  catch (e) { $('cancel').disabled = false; error(e.message); }
});
locale();
refresh();
