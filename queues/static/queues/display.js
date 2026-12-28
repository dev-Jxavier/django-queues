// Painel: relógio ao vivo e destaque quando uma senha nova é chamada.
(function () {
  var clock = document.querySelector('[data-clock]');
  var date = document.querySelector('[data-date]');

  function tick() {
    var now = new Date();
    if (clock) clock.textContent = now.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
    if (date) date.textContent = now.toLocaleDateString('pt-BR', { weekday: 'short', day: '2-digit', month: '2-digit' });
  }

  document.addEventListener('DOMContentLoaded', function () {
    tick();
    setInterval(tick, 1000);

    // O painel recarrega a cada 3 s; só destaca quando o código mudou.
    var current = document.querySelector('[data-current]');
    if (!current) return;
    var code = current.getAttribute('data-current');
    var last = sessionStorage.getItem('queues:last-called');
    if (last !== null && last !== code) current.classList.add('is-new');
    sessionStorage.setItem('queues:last-called', code);
  });
})();
