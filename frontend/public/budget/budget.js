/* Runs without a build and without the API: with the site paused, this folder is all that is left. */
(() => {
  const TEXTS = {
    es: {
      open: 'El presupuesto no se ha alcanzado. El Atlas funciona con normalidad.',
      near: 'Queda poco presupuesto, pero el Atlas sigue abierto.',
      paused: 'Se ha alcanzado el límite de gasto de este mes. El Atlas está en pausa hasta el día 1.',
      stopped: 'El Atlas está en pausa para proteger el presupuesto. Volverá en cuanto sea posible.',
      unknown: 'Ahora mismo no podemos mostrar el gasto de este mes. Vuelve a intentarlo en unos minutos.',
      note: (percent, pause) => `${percent} % del presupuesto. La web se pausa al llegar a ${pause}.`,
      updated: date => `Actualizado el ${date}.`,
      costs: {
        compute: 'Servidores',
        database: 'Base de datos',
        delivery: 'Envío de páginas y correos',
        storage: 'Almacenamiento y copias de seguridad',
        other: 'Otros gastos de la factura',
      },
    },
    en: {
      open: 'The budget has not been reached. The Atlas is working normally.',
      near: 'There is little budget left, but the Atlas is still open.',
      paused: 'This month’s spending limit has been reached. The Atlas is paused until the 1st.',
      stopped: 'The Atlas is paused to protect the budget. It will be back as soon as possible.',
      unknown: 'We cannot show this month’s spending right now. Please try again in a few minutes.',
      note: (percent, pause) => `${percent}% of the budget. The site pauses at ${pause}.`,
      updated: date => `Updated on ${date}.`,
      costs: {
        compute: 'Servers',
        database: 'Database',
        delivery: 'Page and email delivery',
        storage: 'Storage and backups',
        other: 'Other charges in the bill',
      },
    },
  };
  const NEAR = 0.75;

  const root = document.documentElement;
  const language = root.lang === 'en' ? 'en' : 'es';
  const text = TEXTS[language];
  const byId = id => document.getElementById(id);

  let theme = null;
  try {
    theme = localStorage.getItem('theme');
  } catch {
    // Storage can be disabled.
  }
  const dark = theme === 'dark' || (theme !== 'light' && matchMedia('(prefers-color-scheme: dark)').matches);
  root.classList.toggle('dark', dark);

  const money = value => new Intl.NumberFormat(language, { style: 'currency', currency: 'EUR' }).format(value);

  function show(data) {
    const paused = data.level !== 'open';
    const near = data.spent >= data.pause_at * NEAR;
    const reached = data.spent >= data.pause_at;
    document.body.dataset.level = paused ? 'paused' : near ? 'near' : 'open';
    byId('status').textContent = paused ? (reached ? text.paused : text.stopped) : near ? text.near : text.open;
    byId('home').hidden = paused;

    const percent = Math.round((data.spent / data.budget) * 100);
    byId('spent').textContent = money(data.spent);
    byId('budget').textContent = money(data.budget);
    byId('bar').setAttribute('aria-valuenow', String(Math.min(percent, 100)));
    byId('fill').style.width = `${Math.min(percent, 100)}%`;
    byId('note').textContent = text.note(percent, money(data.pause_at));
    byId('costs').replaceChildren(
      ...Object.entries(text.costs).map(([key, label]) => {
        const row = document.createElement('div');
        const term = document.createElement('dt');
        const value = document.createElement('dd');
        term.textContent = label;
        value.textContent = money(data.costs[key] ?? 0);
        row.append(term, value);
        return row;
      }),
    );
    const updated = new Date(data.updated_at);
    byId('updated').textContent = Number.isNaN(updated.getTime())
      ? ''
      : text.updated(new Intl.DateTimeFormat(language, { dateStyle: 'long', timeStyle: 'short' }).format(updated));
    byId('figures').hidden = false;
  }

  fetch('status.json')
    .then(response => {
      if (!response.ok) throw new Error(String(response.status));
      return response.json();
    })
    .then(show)
    .catch(() => {
      byId('status').textContent = text.unknown;
    });
})();
