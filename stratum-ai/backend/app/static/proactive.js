/* Read-only intelligence derived from overview's authenticated data. */
window.Proactive = (() => {
  const make = (tag, value, cls) => {
    const node = document.createElement(tag);
    if (value !== undefined) node.textContent = value;
    if (cls) node.className = cls;
    return node;
  };
  const delta = value => value == null ? 'Not available' :
    (value > 0 ? '+' : '') + fmt(value);
  const severity = {high: 'High', medium: 'Medium', info: 'Info'};
  function metric(label, value, sub) {
    const box = make('div', undefined, 'pi-metric');
    box.append(make('span', label), make('strong', value), make('small', sub));
    return box;
  }
  function heading(title, desc) {
    const h = make('div', undefined, 'pi-heading');
    h.append(make('h2', title), make('p', desc));
    return h;
  }
  function section(title, description) {
    const node = make('section', undefined, 'pi-section');
    node.append(heading(title, description));
    return node;
  }
  function scoreBox(r) {
    if (!r.health) return metric('Health indicator', 'Not available', 'Needs two consecutive months with positive revenue.');
    const box = metric('Health indicator', r.health.score + ' / 100', 'Record-based, illustrative');
    const bar = make('progress');
    bar.value = r.health.score; bar.max = 100;
    bar.setAttribute('aria-label', 'Business health indicator');
    box.append(bar);
    return box;
  }
  function summary(r) {
    const host = document.getElementById('proactive-summary');
    host.replaceChildren();
    host.hidden = !r || !r.current && !r.excluded_rows;
    if (host.hidden) return;
    host.append(heading('Business signals', r.month ? r.month + ' · Latest recorded calendar-ended month' : 'No calendar-ended month with records yet'));
    const grid = make('div', undefined, 'pi-grid');
    const high = r.alerts.filter(a => a.severity === 'high').length;
    const medium = r.alerts.filter(a => a.severity === 'medium').length;
    grid.append(scoreBox(r), metric('Attention signals', String(high + medium),
      high ? high + ' high · ' + medium + ' medium' : medium ? medium + ' medium' : 'None flagged by current rules'),
      metric('Profit change', r.bridge ? delta(r.bridge.profit_change) : 'Not available',
        r.previous ? 'vs ' + r.previous_month : 'Needs prior consecutive month'));
    host.append(grid);
    if (r.alerts.length) {
      const a = r.alerts[0], line = make('p', undefined, 'pi-highlight');
      line.append(make('span', severity[a.severity], 'pi-badge ' + a.severity),
        document.createTextNode(' ' + a.title + '. ' + a.reason));
      host.append(line);
    }
    if (r.excluded_rows) host.append(make('p', r.excluded_rows + ' current/future-month rows excluded from these signals.', 'pi-note'));
    host.append(make('p', 'Independent of the Business Pulse date filter. Reporting coverage is not verified.', 'pi-note'));
    const link = make('button', 'View risk intelligence →', 'secondary small');
    link.type = 'button'; link.addEventListener('click', safe(() => show('risks')));
    host.append(link);
  }
  function detail(r) {
    const host = document.getElementById('proactive-detail');
    host.hidden = !r;
    host.replaceChildren();
    if (!r) return;
    host.append(heading('Proactive intelligence', r.month ? r.month + ' · Latest recorded calendar-ended month (UTC)' : 'Add recorded historical months to begin.'));
    host.append(make('p', r.note, 'pi-note'));
    if (r.excluded_rows) host.append(make('p', r.excluded_rows + ' current/future-month rows excluded.', 'pi-note'));
    if (!r.current) return;
    const health = section('Health indicator', 'Transparent scoring from recorded revenue and operating margin.');
    health.append(scoreBox(r));
    if (r.health) {
      const components = make('ul', undefined, 'pi-list');
      for (const p of r.health.components) {
        const li = make('li');
        li.append(make('strong', p.label + ' · ' + p.points + ' / ' + p.max), make('small', p.rule));
        components.append(li);
      }
      health.append(components, make('p', r.health.note, 'pi-note'));
    }
    host.append(health);
    const signals = section('Signals & next actions', r.anomaly_ready
      ? 'Historical anomaly baseline: six preceding consecutive recorded months.'
      : 'Historical anomaly baseline unavailable. Six preceding consecutive recorded months are required.');
    if (!r.alerts.length) signals.append(make('p', 'No signals triggered by the available rules. This does not confirm business health.'));
    for (const a of r.alerts) {
      const article = make('article', undefined, 'pi-signal');
      const title = make('h3');
      title.append(make('span', severity[a.severity], 'pi-badge ' + a.severity),
        document.createTextNode(' ' + a.title));
      article.append(title, make('p', a.reason));
      if (a.anomaly) article.append(make('p', 'Recorded: ' + fmt(a.anomaly.actual) + ' · Historical median: ' + fmt(a.anomaly.baseline), 'pi-note'));
      article.append(make('p', a.action, 'pi-action'));
      signals.append(article);
    }
    host.append(signals);
    const bridge = section('What changed profit?', 'Accounting contributions, not proof of causation.');
    if (!r.bridge) {
      bridge.append(make('p', 'No comparison: no records for ' + r.previous_month + '. Missing periods are not treated as zero.'));
    } else {
      const b = r.bridge;
      const grid = make('div', undefined, 'pi-grid pi-bridge');
      grid.append(metric('Previous profit', fmt(b.previous_profit), r.previous_month),
        metric('Revenue change', delta(b.revenue), 'Contribution to profit'),
        metric('Direct costs', delta(b.direct_cost), 'Contribution to profit'),
        metric('Operating expenses', delta(b.expense), 'Contribution to profit'),
        metric('Current profit', fmt(b.current_profit), r.month));
      bridge.append(grid, make('p', r.previous.rows + ' prior rows · ' + r.current.rows + ' current rows · Net change: ' + delta(b.profit_change), 'pi-note'));
      const drivers = make('ul', undefined, 'pi-list pi-drivers');
      for (const d of r.contributors) {
        const li = make('li');
        let label = d.other ? 'Remaining products (net)' : d.product;
        if (!d.other && !d.recorded_previous) label += ' · Not recorded in prior month';
        if (!d.other && !d.recorded_current) label += ' · Not recorded in current month';
        li.append(make('span', label), make('strong', delta(d.change), d.change < 0 ? 'pi-down' : 'pi-up'));
        drivers.append(li);
      }
      bridge.append(make('h3', 'Recorded product contributions'),
        r.contributors.length ? drivers : make('p', 'No net change by recorded product.'));
    }
    host.append(bridge);
  }
  return {render(r) { summary(r); detail(r); }};
})();
