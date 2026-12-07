// Adds a progress bar, your handle and the slide number to every carousel .slide.
// Usage: <script src="../_shared/chrome.js" data-handle="@yourhandle" data-icon="logo.png"></script>
const opts = document.currentScript.dataset;
const slides = [...document.querySelectorAll('.slide:not(.story):not(.square)')];
slides.forEach((s, i) => {
  const bar = document.createElement('div'); bar.className = 'bar';
  bar.innerHTML = slides.map((_, j) => `<i class="${j <= i ? 'on' : ''}"></i>`).join('');
  const foot = document.createElement('div'); foot.className = 'foot';
  const icon = opts.icon ? `<img src="${opts.icon}">` : '';
  foot.innerHTML = `<span class="h">${icon}${opts.handle || ''}</span><span class="num">${i + 1}/${slides.length}</span>`;
  s.append(bar, foot);
});
