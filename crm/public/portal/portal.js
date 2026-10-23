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
// Attachments: read the chosen files into the form as base64 before it is sent.
for (const input of document.querySelectorAll('input[data-files]')) {
  const field = input.parentElement.querySelector('input[name=files_json]');
  input.addEventListener('change', async () => {
    const files = [...input.files].slice(0, 3);
    const read = file => new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve({ name: file.name, type: file.type, data: String(reader.result).split(',')[1] || '' });
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
    field.value = JSON.stringify(await Promise.all(files.map(read)));
  });
}
