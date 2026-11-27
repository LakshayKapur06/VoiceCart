'use strict';
const $ = id => document.getElementById(id);
const tenant = new URLSearchParams(location.search).get('merchant') || 'local';
if (!/^[a-z0-9][a-z0-9-]{0,31}$/.test(tenant)) throw new Error('Invalid merchant');
const base = `/api/${tenant}/`;
let sessionId, offset = 0,
    total = 0,
    lastItems = [],
    pending = null,
    busy = false,
    aborter = null,
    audio = null,
    recorder = null,
    deliveryEpoch = 0,
    speechAbort = null,
    lastListing = null;
const pendingKey = `voicecart-pending-${tenant}`;

function announce(text) {
    $('status').textContent = text;
}

function error(text) {
    $('error').hidden = false;
    $('error').textContent = text;
}

function clearError() {
    $('error').hidden = true;
}

function money(amount, currency) {
    if (amount === null || amount === undefined) return 'Price unknown';
    if (!['INR', 'USD'].includes(currency)) return `${amount} minor units ${currency||''}`;
    const minor = BigInt(amount);
    return `${currency} ${new Intl.NumberFormat(currency==='INR'?'en-IN':'en-US').format(minor/100n)}.${(minor%100n).toString().padStart(2,'0')}`;
}

function el(tag, text, className) {
    const item = document.createElement(tag);
    if (text !== undefined) item.textContent = text;
    if (className) item.className = className;
    return item;
}
async function api(resource, body, method, signal) {
    const response = await fetch(base + resource, {
        method: method || (body === undefined ? 'GET' : 'POST'),
        credentials: 'same-origin',
        headers: body === undefined ? {} : {
            'Content-Type': 'application/json'
        },
        body: body === undefined ? undefined : JSON.stringify(body),
        signal
    });
    const result = await response.json();
    if (!response.ok) {
        const failure = new Error(result.error || `Request failed (${response.status})`);
        failure.outcome = result.outcome;
        throw failure;
    }
    return result;
}
// Keep exactly one unresolved request. Network errors do not tell us whether a
// write committed, so the original ID must survive both retries and page reload.
function pendingView() {
    $('pending').hidden = !pending;
    $('pending-id').textContent = pending?.body.operation_id || pending?.body.request_id || '';
    if (pending) sessionStorage.setItem(pendingKey, JSON.stringify({
        ...pending,
        sessionId
    }));
    else sessionStorage.removeItem(pendingKey);
    document.querySelectorAll('[data-mutation]').forEach(button => button.disabled = Boolean(pending || busy) || button.dataset.eligible === 'false');
}
async function mutate(resource, body) {
    if (busy) return;
    if (pending && (pending.resource !== resource || JSON.stringify(pending.body) !== JSON.stringify(body))) {
        error('Verify the original operation before another cart change.');
        return;
    }
    const epoch = deliveryEpoch;
    busy = true;
    pending = {
        resource,
        body
    };
    pendingView();
    clearError();
    announce('Verifying the original request…');
    try {
        const result = await api(resource, body);
        if (['outcome_unknown', 'outcome_pending', 'request_pending', 'busy', 'database_unavailable'].includes(result.code)) throw new Error(result.text || 'Outcome requires verification');
        pending = null;
        pendingView();
        if (resource === 'query' && epoch === deliveryEpoch) showAssistant(result);
        if (epoch === deliveryEpoch) announce(result.text || 'Cart change committed and verified.');
        try {
            await refreshCart();
        } catch (e) {
            error('The request outcome is known, but the cart display could not refresh. ' + e.message);
        }
    } catch (e) {
        if (e.outcome === 'rejected') {
            pending = null;
            error(e.message);
            return;
        }
        error(`${e.message} Keep original request ${body.operation_id||body.request_id}. Use Retry same operation.`);
    } finally {
        busy = false;
        pendingView();
    }
}

function clearListing() {
    lastListing = null;
    lastItems = [];
    total = 0;
    offset = 0;
    $('ack-list').hidden = true;
    $('cheapest').hidden = true;
    $('result-summary').textContent = '';
}

function showDetails(item) {
    const root = $('detail-content');
    root.replaceChildren(el('h2', item.name), el('p', `Brand: ${item.metadata.brand||'Unknown'}`), el('p', money(item.price_minor, item.currency)), el('p', item.historical ? 'Historical metadata; availability and stock unknown.' : 'Availability is shown only when verified.'));
    const dl = el('dl');
    for (const [key, value] of Object.entries(item.metadata.attributes || {})) {
        dl.append(el('dt', key), el('dd', String(value)));
    }
    root.append(dl, el('h3', 'Provenance'), el('p', `Source record: ${item.metadata.source_record_id||item.product_id}`), el('p', `Revision: ${item.metadata.source_revision||item.revision}`), el('p', item.metadata.variant_semantics || `Variant ${item.variant_id}`));
    $('details').showModal();
}

function renderProducts() {
    const root = $('results');
    root.replaceChildren();
    for (const item of lastItems) {
        const card = el('article', undefined, 'card');
        if (item.historical) card.append(el('span', 'Historical metadata', 'badge'));
        else if (item.price_freshness && item.price_freshness !== 'current') card.append(el('span', 'Unverified current offer', 'badge'));
        if ($('images').checked) {
            const image = (Array.isArray(item.metadata.images) ? item.metadata.images : []).find(x => x && typeof x.large === 'string' && x.large.startsWith('https://m.media-amazon.com/'));
            if (image) {
                const img = el('img');
                img.src = image.large;
                img.alt = item.name;
                img.loading = 'lazy';
                img.referrerPolicy = 'no-referrer';
                card.append(img);
            }
        }
        card.append(el('p', item.metadata.brand || 'Brand unknown', 'brand'), el('h3', item.name), el('p', money(item.price_minor, item.currency), 'price'), el('p', item.historical ? 'Price at crawl time • Stock unknown' : `Availability: ${item.available===true?'Known available':item.available===false?'Unavailable':'Unknown'}`, 'meta'), el('p', [item.colour, item.size].filter(Boolean).join(' / ') || 'Variant attributes not verified', 'meta'));
        const details = el('button', 'Product details');
        details.type = 'button';
        details.onclick = () => showDetails(item);
        card.append(details);
        const add = el('button', item.can_add ? 'Add to local cart' : 'Current offer required');
        add.type = 'button';
        add.dataset.mutation = 'true';
        add.dataset.eligible = String(Boolean(item.can_add));
        add.disabled = !item.can_add || Boolean(pending || busy);
        add.onclick = () => mutate('cart/add', {
            operation_id: crypto.randomUUID(),
            variant_id: item.variant_id,
            quantity: 1,
            currency: item.currency,
            revision: item.revision,
            unit_price_minor: item.price_minor
        });
        card.append(add);
        root.append(card);
    }
    if (!lastItems.length) root.append(el('p', 'No matching imported records. Try a broader term or remove a filter; this is not proof of no real-world product.', 'empty'));
    $('previous').disabled = offset === 0;
    $('next').disabled = offset + 24 >= total;
    $('page-label').textContent = `${total?offset+1:0}–${Math.min(offset+24,total)} of ${total}`;
}
async function search(reset = true) {
    if (pending || busy) {
        error("Resolve the pending operation with its original ID before a new search.");
        return;
    }
    if ($("assistant-mode").checked) {
        return assistantSearch();
    }
    clearError();
    lastListing = null;
    $('ack-list').hidden = true;
    if (reset) offset = 0;
    announce('Searching the imported catalogue…');
    aborter?.abort();
    const controller = new AbortController();
    aborter = controller;
    const epoch = ++deliveryEpoch;
    try {
        const registration = await api('turns', {}, undefined, controller.signal);
        if (epoch !== deliveryEpoch) return;
        const raw = $('budget').value;
        const result = await api('search', {
            turn_id: registration.turn_id,
            query: $('query').value,
            currency: $('currency').value,
            brand: $('brand').value,
            under_minor: raw === '' ? null : priceLimit(raw),
            inclusive: $('bound').value === 'lte',
            offset,
            limit: 24
        }, undefined, controller.signal);
        if (epoch !== deliveryEpoch) return;
        lastItems = result.items;
        total = result.total;
        $('result-summary').textContent = `${total} matching records • ${result.coverage} catalogue coverage`;
        $('cheapest').hidden = !result.cheapest;
        if (result.cheapest) $('cheapest').textContent = `Lowest known matching ${result.cheapest.historical?'historical ':''}price: ${money(result.cheapest.price_minor,result.cheapest.currency)} — ${result.cheapest.name}. ${result.cheapest_scope}`;
        renderProducts();
        announce(result.message);
        if ($('speak').checked) await speak();
    } catch (e) {
        if (e.name !== 'AbortError' && epoch === deliveryEpoch) error(e.message);
    } finally {
        if (aborter === controller) aborter = null;
    }
}
async function refreshCart() {
    const result = await api('cart');
    $('cart-count').textContent = result.items.reduce((sum, x) => sum + x.quantity, 0);
    const root = $('cart-lines');
    root.replaceChildren();
    for (const item of result.items) {
        const line = el('div', undefined, 'cart-line');
        line.append(el('h3', item.name), el('p', money(item.line_total_minor, item.currency)));
        const input = el('input');
        input.type = 'number';
        input.min = '1';
        input.max = '99';
        input.value = item.quantity;
        input.setAttribute('aria-label', `Quantity for ${item.name}`);
        const update = el('button', 'Update quantity');
        update.dataset.mutation = 'true';
        update.disabled = Boolean(pending || busy);
        update.onclick = () => mutate('cart/quantity', {
            operation_id: crypto.randomUUID(),
            variant_id: item.variant_id,
            quantity: Number(input.value),
            currency: item.currency || $('currency').value
        });
        const remove = el('button', 'Remove');
        remove.dataset.mutation = 'true';
        remove.disabled = Boolean(pending || busy);
        remove.onclick = () => mutate('cart/quantity', {
            operation_id: crypto.randomUUID(),
            variant_id: item.variant_id,
            quantity: 0,
            currency: item.currency || $('currency').value
        });
        line.append(input, update, remove);
        root.append(line);
    }
    if (!result.items.length) root.append(el('p', 'Your cart is empty.'));
    $('cart-totals').replaceChildren(...Object.entries(result.subtotals_minor).map(([currency, amount]) => el('p', `Subtotal (${currency}): ${money(amount,currency)}`)), el('p', result.totals_complete ? 'All displayed lines have verified current prices.' : 'Some lines have no verified current price; totals are incomplete.'), el('p', result.scope));
    const history = await api('operations');
    $('operations').replaceChildren(...history.operations.map(row => {
        const line = el('p', `${row.operation_id}: ${row.status}`);
        const verify = el('button', 'Verify this operation');
        verify.type = 'button';
        verify.onclick = () => mutate('cart/retry', {
            operation_id: row.operation_id
        });
        line.append(verify);
        return line;
    }));
}
// One playback owner releases every blob, including interrupted responses.
let audioUrl = null;

function releaseAudio() {
    if (audio) {
        audio.onended = null;
        audio.onerror = null;
        audio.pause();
        audio = null;
    }
    if (audioUrl) {
        URL.revokeObjectURL(audioUrl);
        audioUrl = null;
    }
}
async function speak() {
    const epoch = deliveryEpoch;
    speechAbort?.abort();
    speechAbort = new AbortController();
    releaseAudio();
    const response = await fetch(base + 'speak', {
        method: 'POST',
        credentials: 'same-origin',
        signal: speechAbort.signal
    });
    if (!response.ok) {
        const result = await response.json();
        throw new Error(result.error);
    }
    const blob = await response.blob();
    if (epoch !== deliveryEpoch) return;
    audioUrl = URL.createObjectURL(blob);
    audio = new Audio(audioUrl);
    audio.onended = releaseAudio;
    audio.onerror = releaseAudio;
    try {
        await audio.play();
    } catch (e) {
        releaseAudio();
        throw e;
    }
}
window.addEventListener('pagehide', () => {
    speechAbort?.abort();
    releaseAudio();
    if (recorder) finishRecording(true);
});

async function stop() {
    if (recorder) await finishRecording(true);
    releaseAudio();
    deliveryEpoch++;
    speechAbort?.abort();
    aborter?.abort();
    aborter = null;
    clearListing();
    renderProducts();
    try {
        await api('cancel', {});
        if (pending?.resource === 'query') {
            const result = await api('query/status', {
                request_id: pending.body.request_id,
                cancel: true
            });
            if (!['request_pending', 'outcome_unknown'].includes(result.code)) {
                pending = null;
                pendingView();
                announce(result.text);
                await refreshCart();
                return;
            }
        }
        announce('Stopped. Any already committed cart change remains committed.');
    } catch (e) {
        error(e.message + ' Keep any original pending operation.');
    }
}

async function startRecording() {
    if (recorder) return finishRecording(false);
    if (aborter) await stop();
    deliveryEpoch++;
    speechAbort?.abort();
    const epoch = deliveryEpoch;
    clearError();
    releaseAudio();
    try {
        const stream = await navigator.mediaDevices.getUserMedia({
            audio: true
        });
        if (epoch !== deliveryEpoch) {
            stream.getTracks().forEach(track => track.stop());
            return;
        }
        const context = new AudioContext();
        const source = context.createMediaStreamSource(stream);
        const processor = context.createScriptProcessor(4096, 1, 1);
        const frames = [];
        source.connect(processor);
        processor.connect(context.destination);
        processor.onaudioprocess = e => frames.push(new Float32Array(e.inputBuffer.getChannelData(0)));
        recorder = {
            stream,
            context,
            source,
            processor,
            frames,
            epoch,
            timer: setTimeout(() => finishRecording(false), 30000)
        };
        $('record').textContent = 'End voice input';
        $('record').setAttribute('aria-pressed', 'true');
        $('record-state').textContent = 'Recording. End the turn when ready; maximum 30 seconds.';
    } catch (e) {
        error('Microphone unavailable or permission denied. Use text input.');
    }
}
async function finishRecording(discard) {
    const rec = recorder;
    if (!rec) return;
    recorder = null;
    clearTimeout(rec.timer);
    rec.processor.disconnect();
    rec.source.disconnect();
    rec.stream.getTracks().forEach(track => track.stop());
    const rate = rec.context.sampleRate;
    await rec.context.close();
    $('record').textContent = 'Start voice input';
    $('record').setAttribute('aria-pressed', 'false');
    if (discard) {
        $('record-state').textContent = 'Recording discarded.';
        return;
    }
    const length = rec.frames.reduce((n, x) => n + x.length, 0);
    const input = new Float32Array(length);
    let at = 0;
    for (const frame of rec.frames) {
        input.set(frame, at);
        at += frame.length;
    }
    const output = new Int16Array(Math.floor(length * 16000 / rate));
    for (let i = 0; i < output.length; i++) {
        const position = i * rate / 16000;
        const lower = Math.floor(position);
        const value = input[lower] * (1 - (position - lower)) + (input[Math.min(lower + 1, input.length - 1)] || 0) * (position - lower);
        output[i] = Math.round(Math.max(-1, Math.min(1, value)) * 32767);
    }
    const bytes = new Uint8Array(output.buffer);
    let binary = '';
    for (let i = 0; i < bytes.length; i += 8192) binary += String.fromCharCode(...bytes.subarray(i, i + 8192));
    announce('Transcribing locally; no cart action has been sent.');
    const controller = new AbortController();
    aborter = controller;
    try {
        const result = await api('transcribe', {
            pcm_base64: btoa(binary)
        }, undefined, controller.signal);
        if (rec.epoch !== deliveryEpoch) return;
        $('transcript').value = result.text;
        $('review').hidden = false;
        $('transcript').focus();
        $('record-state').textContent = 'Review or discard the final transcript.';
    } catch (e) {
        if (e.name !== 'AbortError' && rec.epoch === deliveryEpoch) error(e.message);
    } finally {
        if (aborter === controller) aborter = null;
    }
}
$('search-form').onsubmit = e => {
    e.preventDefault();
    search();
};
$('record').onclick = startRecording;
$('stop').onclick = stop;
$('repeat').onclick = async () => {
    try {
        const result = await api('repeat', {});
        announce(result.text);
        if ($('speak').checked) await speak();
    } catch (e) {
        error(e.message);
    }
};
$('use-transcript').onclick = () => {
    $('query').value = $('transcript').value;
    $('review').hidden = true;
    search();
};
$('discard-transcript').onclick = () => {
    $('review').hidden = true;
    $('transcript').value = '';
    $('query').focus();
};
$('images').onchange = renderProducts;
$('cart-open').onclick = async () => {
    try {
        await refreshCart();
        $('cart').showModal();
    } catch (e) {
        error(e.message);
    }
};
$('help-open').onclick = () => $('help').showModal();
document.querySelectorAll('[data-close]').forEach(button => button.onclick = () => $(button.dataset.close).close());
$('previous').onclick = () => {
    offset = Math.max(0, offset - 24);
    search(false);
};
$('next').onclick = () => {
    offset += 24;
    search(false);
};
$('retry').onclick = () => {
    if (pending) mutate(pending.resource, pending.body);
};
document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
        if (!document.querySelector('dialog[open]')) stop();
        return;
    }
    if (!e.altKey || !$('shortcuts').checked) return;
    const actions = {
        s: startRecording,
        r: () => $('repeat').click(),
        c: () => $('cart-open').click(),
        h: () => $('help-open').click()
    };
    if (actions[e.key.toLowerCase()]) {
        e.preventDefault();
        actions[e.key.toLowerCase()]();
    }
});
(async () => {
    try {
        const result = await api('sessions', {});
        sessionId = result.session_id;
        $('currency').value = result.currency;
        try {
            const capabilities = await api('capabilities');
            $('profile').textContent = capabilities.profile === 'demo-hybrid' ? 'Hybrid demo' : 'Local core';
            if (capabilities.environment === 'test') $('profile').textContent += ' · Test catalogue';
            $('provider-notice').textContent = capabilities.cloud_stt || capabilities.cloud_tts ?
                'Cloud speech is enabled. Reviewed audio/text may leave this device for the configured provider. Keys stay on the server.' :
                'Local profile. Models suggest intent; verified merchant facts control cart changes.';
            $('record-state').textContent = capabilities.speech_input ?
                (capabilities.cloud_stt ? 'Voice input uses the configured cloud service. Review the transcript before submitting.' : 'Voice input uses the local speech service. Review the transcript before submitting.') :
                'Speech input is not configured. Use text, or configure a speech adapter.';
        } catch {
            $('profile').textContent = 'Service connected';
        }
        const stored = JSON.parse(sessionStorage.getItem(pendingKey) || 'null');
        if (stored && stored.sessionId === sessionId) {
            pending = stored;
            pendingView();
        } else sessionStorage.removeItem(pendingKey);
        await refreshCart();
        await search();
    } catch (e) {
        error(e.message);
        announce('Connection unavailable. Check the local backend and database.');
    }
})();

function showAssistant(result) {
    clearListing();
    if (result.listing) {
        lastItems = result.listing.offers.map(offer => ({
            ...offer,
            name: offer.product_name,
            price_minor: offer.unit_price_minor,
            revision: offer.catalogue_revision,
            metadata: {},
            can_add: true,
            historical: false,
            available: true
        }));
        total = lastItems.length;
        lastListing = result.listing;
        $('result-summary').textContent = 'Verified eligible results; read the complete response for its claim scope.';
        $('ack-list').hidden = false;
    }
    renderProducts();
}
async function assistantSearch() {
    if (pending || busy) {
        error('Resolve the original request first.');
        return;
    }
    clearError();
    clearListing();
    renderProducts();
    announce('Interpreting the reviewed instruction…');
    aborter?.abort();
    const epoch = ++deliveryEpoch;
    try {
        const registration = await api('turns', {});
        if (epoch !== deliveryEpoch) return;
        // Persist the ID and original text before a request that might mutate a cart.
        await mutate('query', {
            request_id: crypto.randomUUID(),
            turn_id: registration.turn_id,
            text: $('query').value
        });
        if (epoch === deliveryEpoch && !pending && $('speak').checked) await speak();
    } catch (e) {
        if (epoch === deliveryEpoch) error(e.message);
    }
}

$("ack-list").onclick = async () => {
    if (lastListing) {
        try {
            const result = await api("ack", {
                list_id: lastListing.list_id,
                turn_id: lastListing.turn_id
            });
            announce(result.acknowledged ? "Current complete list acknowledged." : "This list expired. Search again.");
            $("ack-list").hidden = true;
        } catch (e) {
            error(e.message);
        }
    }
};

function priceLimit(raw) {
    if (!/^\d+(?:\.\d{1,2})?$/.test(raw)) throw new Error('Enter a nonnegative price with at most two decimal places.');
    const [whole, fraction = ''] = raw.split('.');
    const value = BigInt(whole) * 100n + BigInt(fraction.padEnd(2, '0'));
    if (value > 9223372036854775807n) throw new Error('Price exceeds the supported limit.');
    return value.toString();
}

const adminLink = document.querySelector('a[href="/admin"]');
if (adminLink) adminLink.href = `/admin?merchant=${encodeURIComponent(tenant)}`;
