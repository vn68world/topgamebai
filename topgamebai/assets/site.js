document.querySelector('.menu-toggle')?.addEventListener('click',e=>{const n=document.querySelector('.main-nav'),open=n.classList.toggle('open');e.currentTarget.setAttribute('aria-expanded',String(open))});

document.querySelectorAll('.page-blog-carousel').forEach(carousel => {
  const track = carousel.querySelector('.page-blog-carousel-track');
  if (!track) return;
  carousel.querySelectorAll('[data-move]').forEach(button => {
    button.addEventListener('click', () => {
      const card = track.querySelector('.page-blog-card');
      if (!card) return;
      const gap = parseFloat(getComputedStyle(track).columnGap) || 0;
      const step = card.getBoundingClientRect().width + gap;
      track.scrollBy({left: button.dataset.move === 'prev' ? -step : step, behavior: 'smooth'});
    });
  });
});
