// JAKH portal: the optional drawn signature, document frames sized to their content, printing.
for (const canvas of document.querySelectorAll('canvas[data-signature]')) {
  const field = canvas.parentElement.querySelector('input[name=signature]');
  const context = canvas.getContext('2d');
  let drawing = false;
  let drawn = false;
  const point = event => {
    const box = canvas.getBoundingClientRect();
    return [(event.clientX - box.left) * (canvas.width / box.width), (event.clientY - box.top) * (canvas.height / box.height)];
  };
  canvas.addEventListener('pointerdown', event => {
    drawing = true;
    canvas.setPointerCapture(event.pointerId);
    context.lineWidth = 2.4;
    context.lineCap = 'round';
    context.strokeStyle = '#14242f';
    context.beginPath();
    context.moveTo(...point(event));
  });
  canvas.addEventListener('pointermove', event => {
    if (!drawing) return;
    context.lineTo(...point(event));
    context.stroke();
    drawn = true;
  });
  const stop = () => {
    drawing = false;
    if (drawn) field.value = canvas.toDataURL('image/png');
  };
  canvas.addEventListener('pointerup', stop);
  canvas.addEventListener('pointercancel', stop);
  canvas.parentElement.querySelector('[data-clear]').addEventListener('click', () => {
    context.clearRect(0, 0, canvas.width, canvas.height);
    drawn = false;
    field.value = '';
  });
}
for (const frame of document.querySelectorAll('.doc iframe')) {
  frame.addEventListener('load', () => {
    try { frame.style.height = `${frame.contentDocument.documentElement.scrollHeight + 8}px`; } catch { /* keeps its default height */ }
  });
}
for (const button of document.querySelectorAll('[data-print]')) {
  button.addEventListener('click', () => document.querySelector('.doc iframe')?.contentWindow?.print());
}
// Attachments: read the chosen files into the form as base64 before it is sent. Too many, too large or
// unreadable files are refused here with a message, never dropped; Send waits until all are read.
const MAX_FILES = 3;
const MAX_BYTES = 5 * 1024 * 1024;
for (const input of document.querySelectorAll('input[data-files]')) {
  const field = input.parentElement.querySelector('input[name=files_json]');
  const note = input.parentElement.querySelector('.file-note');
  const buttons = [...input.form.querySelectorAll('button:not([name=close])')];
  let latest = 0;
  let reading = false;
  const say = text => { note.textContent = text; note.hidden = !text; };
  const hold = on => { reading = on; for (const button of buttons) button.disabled = on; };
  const read = file => new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({ name: file.name, type: file.type, data: String(reader.result).split(',')[1] || '' });
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
  const refuse = text => { input.value = ''; field.value = ''; hold(false); say(text); };
  input.addEventListener('change', async () => {
    const turn = ++latest;   // a second choice while the first is read: only the last one counts
    const files = [...input.files];
    field.value = '';
    say('');
    if (!files.length) return hold(false);
    if (files.length > MAX_FILES) return refuse(input.dataset.many);
    if (files.some(file => file.size > MAX_BYTES)) return refuse(input.dataset.large);
    hold(true);
    say(input.dataset.wait);
    try {
      const content = await Promise.all(files.map(read));
      if (turn !== latest) return undefined;
      field.value = JSON.stringify(content);
      hold(false);
      return say('');
    } catch {
      return turn === latest ? refuse(input.dataset.read) : undefined;
    }
  });
  input.form.addEventListener('submit', event => { if (reading && event.submitter?.name !== 'close') event.preventDefault(); });
}
