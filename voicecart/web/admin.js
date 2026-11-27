'use strict';
const $ = id => document.getElementById(id);
const tenant = new URLSearchParams(location.search).get('merchant') || 'local';
if (!/^[a-z0-9][a-z0-9-]{0,31}$/.test(tenant)) throw new Error('Invalid merchant');
const base = `/api/${tenant}/admin/`;
let snapshot, editing = null,
    offset = 0;

function el(tag, text) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    return node;
}

function status(text) {
    $('status').textContent = text;
}

function error(text) {
    $('error').hidden = false;
    $('error').textContent = text;
}
async function api(path, body) {
    const response = await fetch(base + path, {
        method: body === undefined ? 'GET' : 'POST',
        credentials: 'same-origin',
        headers: body === undefined ? {} : {
            'Content-Type': 'application/json'
        },
        body: body === undefined ? undefined : JSON.stringify(body)
    });
    const result = await response.json();
    if (!response.ok) throw new Error([result.error, ...(result.issues || [])].join('\n'));
    return result;
}
async function refresh() {
    try {
        snapshot = (await api('export')).snapshot;
        const analytics = await api('analytics');
        $('environment').textContent = `Actual ${analytics.environment} activity. Test/development databases are separate from merchant activity.`;
        const root = $('metrics');
        root.replaceChildren();
        for (const [name, value] of [
                ['Products', snapshot.products.length],
                ['Variants', analytics.coverage.variants],
                ['Known prices', analytics.coverage.priced],
                ['Committed local adds', analytics.committed_local_adds]
            ]) {
            const card = el('div');
            card.className = 'metric';
            card.append(el('strong', String(value)), el('span', name));
            root.append(card);
        }
        const table = el('table'),
            head = el('tr');
        for (const text of ['Event', 'Outcome', 'Count', 'Mean ms']) {
            const th = el('th', text);
            th.scope = 'col';
            head.append(th);
        }
        table.append(head);
        for (const row of analytics.events) {
            const tr = el('tr');
            for (const key of ['kind', 'outcome', 'count', 'mean_ms']) tr.append(el('td', String(row[key])));
            table.append(tr);
        }
        $('event-table').replaceChildren(table);
        const history = await api('imports');
        $('imports').replaceChildren(...history.imports.map(row => el('p', `${row.revision}: ${row.product_count} products, ${row.variant_count} variants • ${row.published_at}`)));
        $('source').value = snapshot.source;
        $('valid-until').value = snapshot.valid_until;
        await list();
        $('admin-content').hidden = false;
        $('login-panel').hidden = true;
        $('logout').hidden = false;
        status('Authenticated. Actual catalogue and event data loaded.');
    } catch (e) {
        error(e.message);
    }
}
async function list() {
    const result = await api('catalogue', {
        query: $('query').value,
        offset,
        limit: 20
    });
    $('catalogue-summary').textContent = `${result.total} records • revision ${result.revision} • ${result.coverage} coverage`;
    const root = $('records');
    root.replaceChildren();
    for (const row of result.items) {
        const section = el('div');
        section.className = 'cart-line';
        const button = el('button', `Edit ${row.name}`);
        button.onclick = () => select(row.product_id);
        section.append(el('p', `${row.product_id} • ${row.currency||'Currency unknown'} ${row.price_minor??'Price unknown'} minor units • ${row.price_freshness}`), button);
        root.append(section);
    }
    $('previous').disabled = offset === 0;
    $('next').disabled = offset + 20 >= result.total;
}

function select(id) {
    const product = snapshot.products.find(row => row.product_id === id);
    editing = id;
    $('product-id').value = id;
    $('product-id').readOnly = true;
    $('name').value = product.name;
    $('category').value = product.category || '';
    $('active').checked = product.active;
    $('variants').value = JSON.stringify(snapshot.variants.filter(row => row.product_id === id), null, 2);
    $('deactivate').disabled = false;
    $('provenance').textContent = JSON.stringify(snapshot.metadata?.[id] || {
        status: 'No supplemental source metadata'
    }, null, 2);
    $('name').focus();
}
async function publish(document) {
    document.previous_revision = snapshot.revision;
    document.revision = 'admin-' + crypto.randomUUID();
    document.source = $('source').value;
    document.valid_until = $('valid-until').value;
    status('Validating and publishing atomically…');
    const result = await api('import', document);
    status(`Committed revision ${result.revision}.`);
    await refresh();
}
$('login').onsubmit = async e => {
    e.preventDefault();
    $('error').hidden = true;
    try {
        await api('login', {
            token: $('token').value
        });
        $('token').value = '';
        await refresh();
    } catch (err) {
        $('token').value = '';
        error(err.message);
    }
};
$('logout').onclick = async () => {
    await api('logout', {});
    snapshot = null;
    $('admin-content').hidden = true;
    $('login-panel').hidden = false;
    $('logout').hidden = true;
    status('Signed out.');
};
$('reload').onclick = refresh;
$('filter').onsubmit = async e => {
    e.preventDefault();
    offset = 0;
    try {
        await list();
    } catch (err) {
        error(err.message);
    }
};
$('previous').onclick = async () => {
    offset = Math.max(0, offset - 20);
    await list();
};
$('next').onclick = async () => {
    offset += 20;
    await list();
};
$('new-product').onclick = () => {
    editing = null;
    $('product-id').readOnly = false;
    $('product-id').value = '';
    $('name').value = '';
    $('category').value = '';
    $('variants').value = '[]';
    $('active').checked = true;
    $('deactivate').disabled = true;
    $('product-id').focus();
};
$('product-form').onsubmit = async e => {
    e.preventDefault();
    try {
        const id = $('product-id').value;
        if (!editing && snapshot.products.some(row => row.product_id === id)) throw new Error('Product ID already exists; select Edit instead.');
        const document = structuredClone(snapshot);
        const product = {
            ...(editing ? snapshot.products.find(row => row.product_id === editing) : {
                description: '',
                model_number: null
            }),
            product_id: id,
            name: $('name').value,
            category: $('category').value || null,
            active: $('active').checked
        };
        document.products = document.products.filter(row => row.product_id !== id);
        document.products.push(product);
        const variants = JSON.parse($('variants').value);
        if (!Array.isArray(variants) || variants.some(row => row.product_id !== id)) throw new Error('Each variant must belong to this product.');
        document.variants = document.variants.filter(row => row.product_id !== id).concat(variants);
        await publish(document);
    } catch (err) {
        error(err.message);
    }
};
$('deactivate').onclick = async () => {
    if (!editing || !confirm('Deactivate this product? Existing cart receipts remain unchanged; new offers will be unavailable.')) return;
    try {
        const document = structuredClone(snapshot);
        document.products.find(row => row.product_id === editing).active = false;
        await publish(document);
    } catch (err) {
        error(err.message);
    }
};
$('export').onclick = () => {
    const blob = new Blob([JSON.stringify(snapshot, null, 2)], {
        type: 'application/json'
    });
    const url = URL.createObjectURL(blob);
    const link = el('a');
    link.href = url;
    link.download = 'owner-catalogue-snapshot.json';
    link.click();
    URL.revokeObjectURL(url);
};
$('import-form').onsubmit = async e => {
    e.preventDefault();
    try {
        const file = $('import-file').files[0];
        if (file.size > 2 * 1024 * 1024) throw new Error('Use CLI import for files larger than 2 MiB.');
        const document = JSON.parse(await file.text());
        await api('import', document);
        await refresh();
    } catch (err) {
        error(err.message);
    }
};
$('health-refresh').onclick = async () => {
    try {
        $('health').textContent = JSON.stringify(await api('health'), null, 2);
    } catch (err) {
        error(err.message);
    }
};

for (const link of document.querySelectorAll('a[href="/"]')) link.href = `/?merchant=${encodeURIComponent(tenant)}`;
