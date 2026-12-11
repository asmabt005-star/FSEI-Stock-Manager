/* FSEI Stock Manager — interactions côté interface */
document.addEventListener('DOMContentLoaded', () => {
  // Recherche instantanée dans les tableaux de consultation.
  document.querySelectorAll('.panel .scroll, .panel > table').forEach((container, index) => {
    const table = container.matches('table') ? container : container.querySelector('table');
    if (!table || !table.tBodies.length) return;
    const search = document.createElement('input');
    search.type = 'search';
    search.className = 'table-search form-control';
    search.placeholder = 'Rechercher dans ce tableau…';
    search.setAttribute('aria-label', 'Rechercher dans le tableau ' + (index + 1));
    const wrap = document.createElement('div');
    wrap.className = 'table-tools';
    const label = document.createElement('span');
    label.className = 'table-hint';
    label.textContent = 'Filtrer les résultats';
    wrap.append(label, search);
    (container.matches('table') ? container : container).before(wrap);
    search.addEventListener('input', () => {
      const term = search.value.trim().toLocaleLowerCase('fr');
      [...table.tBodies[0].rows].forEach(row => {
        row.hidden = !row.innerText.toLocaleLowerCase('fr').includes(term);
      });
    });
  });

  // Confirmation avant les opérations qui modifient les données.
  document.querySelectorAll('form[method="post"]').forEach(form => {
    if (form.action.endsWith('/logout') || form.classList.contains('login-form')) return;
    const submit = form.querySelector('button[type="submit"], button:not([type])');
    if (!submit) return;
    form.addEventListener('submit', event => {
      if (!form.reportValidity()) return;
      if (!window.confirm('Confirmer cet enregistrement ? Vérifiez les informations avant de continuer.')) event.preventDefault();
    });
  });

  // Graphique alimenté par les opérations réellement renvoyées par le serveur.
  const canvas = document.getElementById('movementChart');
  const data = window.FSEI_CHART_DATA;
  if (canvas && window.Chart && data && data.labels.length) {
    new Chart(canvas, {
      type: 'bar',
      data: {
        labels: data.labels,
        datasets: [{
          label: 'Variation du stock',
          data: data.values,
          backgroundColor: data.types.map(type => type === 'entree' ? '#0d9488' : '#e59a35'),
          borderRadius: 7,
          maxBarThickness: 38
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: item => ` Variation : ${item.raw > 0 ? '+' : ''}${item.raw}` } } },
        scales: {
          x: { grid: { display: false }, ticks: { color: '#64748b' } },
          y: { beginAtZero: true, ticks: { color: '#64748b' }, grid: { color: '#edf2f6' } }
        }
      }
    });
  } else if (canvas) {
    canvas.parentElement.innerHTML = '<div class="chart-empty"><i class="bi bi-bar-chart-line"></i><span>Aucun mouvement enregistré pour afficher le graphique.</span></div>';
  }

  // Fermer le menu mobile après sélection d'une page.
  document.querySelectorAll('#sidebar nav a').forEach(link => link.addEventListener('click', () => document.body.classList.remove('sidebar-open')));
});
