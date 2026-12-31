const tip = document.getElementById('tip'), by = window.PointerEvent ? 'pointer' : 'mouse', kind = e => e.pointerType || 'mouse', shut = () => { tip.style.display = 'none'; tapped = null; }, hide = e => { if (e.relatedTarget ? e.relatedTarget !== tip : kind(e) === 'mouse' || kind(e) === 'pen' && !tapped) shut(); }; // a mouse, or a pen held over the page, goes to something else or out of the window; a finger is only lifted, and before its tap is heard, and so is a pen that tapped. Safari has pointer events since 2019: before that the mouse's stand for them
document.querySelectorAll('[data-tip]').forEach(el => {
  const show = (e, on = el) => {
    tip.textContent = on.dataset.tip; tip.style.display = 'block'; tip.style.left = tip.scrollTop = 0; // from its first word, and as wide as it can be at the left edge
    const x = e.clientX, y = e.clientY, w = tip.offsetWidth, h = tip.offsetHeight, long = tip.scrollHeight > tip.clientHeight; tip.style.pointerEvents = long ? 'auto' : 'none'; // with more words than fit in it, it opens under the pointer, which can scroll it at once, and stays until the pointer leaves it
    tip.style.left = (long ? x - x * w / innerWidth : Math.max(Math.min(x + 14, innerWidth - w - 10), 0)) + 'px'; tip.style.top = (long ? y - y * h / innerHeight : y + 14 + h > innerHeight ? Math.max(y - 14 - h, 0) : y + 14) + 'px'; // over the pointer where it would run off the foot of the window
  };
  el.addEventListener(by + 'leave', hide); el.addEventListener(by + 'move', e => { if (kind(e) !== 'touch') { if (tapped !== el) tapped = null; show(e); } });
  el.addEventListener('click', e => { const on = e.detail && under || el; if (on !== tip) { show(e, on); tapped = on; } }); // a tap is a click on every phone, and one with no finger to it has detail 0
});
tip.addEventListener(by + 'leave', hide); addEventListener('resize', shut); let tapped, under; // what the middle of a finger meets, or the tip where it meets nothing while that is open: the browser takes some taps for one on a mark beside it
document.addEventListener(by + 'down', e => { const at = (document.elementFromPoint(e.clientX, e.clientY) || document.body).closest('[data-tip], .tip'); under = at || tip.style.display === 'block' && tip; if (!at || at !== tip && kind(e) !== 'mouse') shut(); }); // a finger on another mark may go on to scroll the page, and that is no tap
const theme = document.getElementById('theme'); // not on a page whose colours have no set for the night
if (theme) theme.onclick = () => {
  const r = document.documentElement;
  const cur = r.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  r.dataset.theme = cur === 'dark' ? 'light' : 'dark';
};
