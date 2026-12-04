const controls = document.querySelector('#highlight');
const chart = document.querySelector('.years');
const reading = document.querySelector('#reading');
const original = reading.textContent;
const buttons = [...controls.querySelectorAll('button')];
const names = {pipeline: 'Pipeline', marine: 'Ship', rail: 'Rail'};

function showMode(mode) {
  for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.mode === mode));
  for (const year of chart.querySelectorAll('.year')) {
    for (const glyph of year.querySelectorAll('svg > use')) {
      glyph.classList.toggle('dim', mode !== 'all' && glyph.getAttribute('href') !== '#drum-' + mode);
    }
  }
  if (mode === 'all') {
    reading.textContent = original;
    return;
  }
  const shares = [...chart.querySelectorAll('.year')].map(year => {
    const count = year.querySelector('.' + mode).nextElementSibling.textContent;
    return count + '% in ' + year.querySelector('h3').textContent;
  });
  reading.textContent = names[mode] + ' share of Canadian crude exports · ' + shares.join(', ') +
    '. Each highlighted barrel is one percentage point.';
}
for (const button of buttons) button.addEventListener('click', () => showMode(button.dataset.mode));
controls.hidden = false;

function revealMonth() {
  const target = document.getElementById(location.hash.slice(1));
  if (!target?.matches('details.month')) return;
  target.open = true;
  target.scrollIntoView({block: 'start'});
}
window.addEventListener('hashchange', revealMonth);
revealMonth();
