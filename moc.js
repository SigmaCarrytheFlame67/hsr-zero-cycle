'use strict';
async function showMoc() {
  const query = location.search.slice(1);
  const params = new URLSearchParams(query);
  const searching = ['search','settle'].includes(params.get('mode'));
  const state = $id('moc-state');
  const cancel = $id('cancel-moc');
  const t0 = performance.now();
  function tick() {
    const message = !runtimeReady ? 'Loading the browser solver' :
      searching ? 'Searching both waves for a rotation' : 'Replaying actions and rolls';
    state.textContent = message + ' · ' + ((performance.now() - t0)/1000).toFixed(1) + ' s';
  }
  tick();
  const timer = setInterval(tick, 150);
  cancel.addEventListener('click', () => {
    backend?.terminate();
    clearInterval(timer);
    location.replace(searching || query ? 'moc.html' : './');
  });
  try {
    const response = await solverRequest('/api/moc', {body: JSON.stringify({query})});
    const result = await response.json();
    if (result.error || !result.page) throw new Error(result.error || 'No replay available');
    const doc = new DOMParser().parseFromString(result.page, 'text/html');
    const main = doc.querySelector('main');
    document.head.append(doc.querySelector('style'));
    const style = document.createElement('style');
    style.textContent = 'form label{font-size:.875rem}main{font-size:1rem}form button,form input[type=number],form select, .choices, nav, table{font-size:.875rem}form select{appearance:none;background-image:linear-gradient(45deg,transparent 50%,#bcc5e5 50%),linear-gradient(135deg,#bcc5e5 50%,transparent 50%);background-position:calc(100% - 15px) 16px,calc(100% - 10px) 16px;background-size:5px 5px;background-repeat:no-repeat;padding-right:26px}.more{font-size:.825rem}';
    document.head.append(style);
    document.body.replaceChildren(main);
    const form = main.querySelector('form');
    const mode = form.elements.mode;
    const button = form.querySelector('button');
    const isSearch = () => ['search','settle'].includes(mode.value);
    function update() {
      for (const field of [form.elements.condition, form.elements.namedItem('reset')]) {
        field.disabled = mode.value !== 'video';
        field.closest('label').hidden = field.disabled;
      }
      button.disabled = false;
      button.textContent = isSearch() ? 'Search' : 'Replay';
    }
    mode.addEventListener('change', () => {
      if (mode.value.startsWith('plan')) {
        form.elements.seed.value = mode.value.slice(4);
        form.elements.gear.value = 'card';
      }
      update();
    });
    window.addEventListener('pageshow', update);
    form.addEventListener('submit', () => {
      button.disabled = true;
      button.textContent = isSearch() ? 'Searching…' : 'Replaying…';
    });
    update();
    backend?.terminate();
    backend = null;
  } catch(e) {
    state.textContent = 'Could not open this replay. ' + e.message;
    cancel.hidden = true;
    $id('default-moc').hidden = false;
  } finally {
    clearInterval(timer);
  }
}
showMoc();
