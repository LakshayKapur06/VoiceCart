'use strict';
const $ = id => document.getElementById(id);
const expandedStore = document.documentElement.dataset.storefront === 'expanded';
const tenant = new URLSearchParams(location.search).get('merchant') || (expandedStore ? 'expanded' : 'local');
if (!/^[a-z0-9][a-z0-9-]{0,31}$/.test(tenant)) throw new Error('Invalid merchant');
const base = `/api/${tenant}/`;
let sessionId, offset = 0,
    total = 0,
    lastItems = [],
    catalogueCurrency = 'INR',
    pending = null,
    busy = false,
    aborter = null,
    audio = null,
    recorder = null,
    deliveryEpoch = 0,
    speechAbort = null,
    lastListing = null;
const pendingKey = `voicecart-pending-${tenant}`;
const unverifiedCodes = new Set(['outcome_unknown', 'outcome_pending', 'request_pending', 'busy', 'database_unavailable']);
let mutationAbort = null;
let checkingRequest = false;
let openingMic = false;
let readingTranscript = false;
let lastSearch = null;
let transcribing = false;
let registeringAssistant = false;
let confirmingList = false;
let confirmedListId = null;
let searchChoices = [];
let openingCart = false;
let storeReady = false;
let resultReadback = '';
let nextCartAudioOffset = null;
let cartRefresh = 0;

function assistantStatus(text, failed = false) {
    const status = $('assistant-status');
    status.hidden = !text;
    status.dataset.error = String(failed);
    status.textContent = text;
}

function announce(text) {
    $('status').textContent = text;
    showCartStatus(text, false);
    showDetailStatus(text, false);
    if ($('assistant-tools').open) assistantStatus(text);
}

function error(text) {
    $('error').hidden = false;
    $('error').textContent = text;
    showCartStatus(text, true);
    showDetailStatus(text, true);
    if ($('assistant-tools').open) assistantStatus(text, true);
}

function showDetailStatus(text, failed) {
    const status = $('detail-status');
    if (!$('details').open || !status) return;
    status.dataset.error = String(failed);
    status.textContent = text;
    status.hidden = false;
}

function showCartStatus(text, failed) {
    if (!$('cart').open) return;
    const status = $('cart-status');
    status.hidden = false;
    status.dataset.error = String(failed);
    status.textContent = text;
}

function clearError() {
    $('error').hidden = true;
    assistantStatus('');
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
        failure.code = result.code;
        failure.outcome = result.outcome;
        throw failure;
    }
    return result;
}
// Keep exactly one unresolved request. Network errors do not tell us whether a
// write committed, so the original ID must survive both retries and page reload.
function pendingView() {
    const needsRecovery = Boolean(pending && !busy && !checkingRequest);
    const needsQueryRecovery = needsRecovery && pending.resource === 'query';
    $('pending').hidden = !needsRecovery;
    $('stop-pending').hidden = !needsQueryRecovery;
    $('assistant-recovery').hidden = !needsQueryRecovery;
    $('pending-id').textContent = pending?.body.operation_id || pending?.body.request_id || '';
    try {
        if (pending) {
            // A reload can check the durable request by identity. Store no draft
            // transcript in the browser once the submission has been attempted.
            const {request_id, turn_id} = pending.body;
            const body = pending.resource === 'query' ? {request_id, turn_id} : pending.body;
            sessionStorage.setItem(pendingKey, JSON.stringify({resource:pending.resource, body, sessionId}));
        } else sessionStorage.removeItem(pendingKey);
    } catch {
        // Some browser privacy settings disable storage. The open tab can
        // still resolve its operation from the original in-memory identity.
    }
    $('search-submit').disabled = !storeReady || busy || checkingRequest || confirmingList;
    $('cart-open').disabled = $('assistant-cart').disabled = !storeReady;
    $('assistant-submit').disabled = !storeReady || Boolean(busy || pending || checkingRequest || confirmingList);
    $('use-transcript').disabled = $('assistant-submit').disabled;
    document.querySelectorAll('[data-mutation]').forEach(button => button.disabled = Boolean(pending || busy || checkingRequest || confirmingList) || button.dataset.eligible === 'false');
}
async function mutate(resource, body) {
    if (busy || checkingRequest || confirmingList) return;
    if (pending && (pending.resource !== resource || JSON.stringify(pending.body) !== JSON.stringify(body))) {
        error('Verify the original operation before another cart change.');
        return;
    }
    const epoch = deliveryEpoch;
    busy = true;
    const retrying = Boolean(pending);
    pending = {resource, body};
    const controller = resource === 'query' ? new AbortController() : null;
    mutationAbort = controller;
    pendingView();
    clearError();
    announce(retrying ? 'Checking the original request…' : 'Processing your request…');
    let result;
    try {
        result = await api(resource === 'query' && !Object.hasOwn(body, 'text') ? 'query/status' : resource,
            body, undefined, controller?.signal);
        if (unverifiedCodes.has(result.code)) throw new Error(result.text || 'Outcome requires verification');
        pending = null;
    } catch (e) {
        if (controller?.signal.aborted) return;
        if (e.outcome === 'rejected') {
            pending = null;
            error(e.message);
            return;
        }
        const recovery = resource === 'query' ? ' Retry the same operation, or choose Stop and check request.' : ' Use Retry same operation.';
        error(`${e.message} Keep original request ${body.operation_id||body.request_id}.${recovery}`);
        return;
    } finally {
        if (mutationAbort === controller) mutationAbort = null;
        busy = false;
        pendingView();
        if (pending?.resource === 'query' && !checkingRequest && activeDialog()?.id === 'assistant-tools') {
            $('assistant-retry').focus();
        }
    }
    // A verified receipt is enough to accept another instruction. Refresh the
    // cart UI independently so slow operation history cannot block the microphone.
    if (epoch === deliveryEpoch) {
        if (resource === 'query') showAssistant(result);
        else if (retrying && !lastItems.length) resultsState('Operation verified. Search to continue shopping.');
        announce(requestMessage(result));
    }
    void refreshCart().catch(e => {
        if (epoch === deliveryEpoch) error('The request outcome is known, but the cart display could not refresh. ' + e.message);
    });
    return result;
}

function requestMessage(result) {
    if (result.text) return result.text;
    if (result.code === 'cancelled') return 'The request was stopped. No new add was verified.';
    return 'Cart change committed and verified.';
}

function clearListing() {
    showSearchChoices([]);
    lastListing = null;
    confirmedListId = null;
    resultReadback = '';
    lastItems = [];
    total = 0;
    offset = 0;
    $('result-actions').hidden = true;
    $('cheapest').hidden = true;
    $('result-summary').textContent = '';
    $('active-filters').hidden = true;
    $('sort').disabled = false;
}

function resultsState(message, loading = false) {
    $('results').replaceChildren(el('p', message, 'empty'));
    $('results').setAttribute('aria-busy', String(loading));
    $('pagination').hidden = true;
}

function beginResults(reset) {
    const pageOffset = offset;
    clearListing();
    if (!reset) offset = pageOffset;
    resultsState('Looking up products…', true);
}

function showDetails(item) {
    const root = $('detail-content');
    $('details-heading').textContent = item.name;
    if (expandedStore) {
        showExpandedDetails(item, root);
        $('details').showModal();
        return;
    }
    root.replaceChildren(el('p', money(item.price_minor, item.currency), 'cart-line-price'), el('p', `Brand: ${item.metadata.brand||'Unknown'}`), el('p', availability(item)));
    const image = productImage(item);
    if (image) root.prepend(image);
    const dl = el('dl');
    for (const [key, value] of Object.entries(item.metadata.attributes || {})) {
        dl.append(el('dt', key), el('dd', String(value)));
    }
    root.append(dl, el('h3', 'Provenance'), el('p', `Source record: ${item.metadata.source_record_id||item.product_id}`), el('p', `Revision: ${item.metadata.source_revision||item.revision}`), el('p', item.metadata.variant_semantics || `Variant ${item.variant_id}`));
    $('details').showModal();
}

function showExpandedDetails(item, root) {
    root.replaceChildren();
    const photos = el('div', undefined, 'detail-gallery');
    const main = demoPhoto(item.metadata.images?.[0]?.large, item.name, true);
    photos.append(main);
    const choices = (item.metadata.images || []).filter(entry => isDemoImage(entry.large));
    if (choices.length > 1) {
        const picker = el('div', undefined, 'gallery-picker');
        for (const [index, entry] of choices.entries()) {
            const button = el('button', undefined, 'secondary');
            button.type = 'button';
            button.setAttribute('aria-label', `View product photo ${index + 1}`);
            button.setAttribute('aria-pressed', String(index === 0));
            button.append(demoPhoto(entry.thumb));
            button.onclick = () => {
                main.replaceChildren(...demoPhoto(entry.large, `Product photo ${index + 1} of ${item.name}`, true).childNodes);
                for (const option of picker.children) option.setAttribute('aria-pressed', String(option === button));
            };
            picker.append(button);
        }
        photos.append(picker);
    }
    const information = el('div', undefined, 'detail-information');
    if (item.metadata.brand) information.append(el('p', item.metadata.brand, 'brand'));
    information.append(el('p', money(item.price_minor, item.currency), 'cart-line-price'),
        el('p', availability(item)), el('p', 'Demo price and stock', 'meta'));
    information.append(productAddButton(item));
    const status = el('p', undefined, 'feedback');
    status.id = 'detail-status';
    status.setAttribute('aria-live', 'polite');
    status.hidden = true;
    information.append(status);
    const dl = el('dl');
    for (const [label, value] of Object.entries(item.metadata.attributes || {})) {
        dl.append(el('dt', label), el('dd', String(value)));
    }
    if (dl.childElementCount) information.append(dl);
    const points = item.metadata.detail_points;
    if (Array.isArray(points) && points.length) {
        const list = el('ul');
        for (const point of points) list.append(el('li', point));
        information.append(el('h3', 'From the source listing'), list);
    }
    information.append(el('p', `Amazon Berkeley Objects · ${item.metadata.source_record_id || item.product_id}`, 'meta'));
    root.append(photos, information);
}

function availability(item) {
    if (item.historical) return 'Historical price · Stock unknown';
    if (item.available === false) return 'Out of stock';
    if (item.available === true && (item.stock_quantity > 0 || item.can_add)) return 'In stock';
    return 'Stock unknown';
}

function isDemoImage(url) {
    return typeof url === 'string' && /^\/demo-media\/abo-[a-f0-9]{24}\.webp$/.test(url);
}

function demoPhoto(url, alt = '', priority = false) {
    const frame = el('div', undefined, 'demo-photo');
    if (!isDemoImage(url)) {
        frame.append(el('span', 'Photo unavailable', 'meta'));
        return frame;
    }
    const image = el('img');
    image.alt = alt;
    image.loading = priority ? 'eager' : 'lazy';
    image.decoding = 'async';
    if (priority) image.fetchPriority = 'high';
    image.addEventListener('error', () => frame.replaceChildren(el('span', 'Photo unavailable', 'meta')), {once:true});
    image.src = url;
    frame.append(image);
    return frame;
}

function productImage(item) {
    const images = item.metadata.images;
    if (expandedStore) return demoPhoto(images?.[0]?.thumb);
    if (!Array.isArray(images)) return null;
    const source = images.flatMap(image => [image?.large, image?.hi_res, image?.thumb]).find(url =>
        typeof url === 'string' && (/^\/media\/[a-z0-9-]{1,64}\.webp$/.test(url) ||
            ($('images').checked && url.startsWith('https://m.media-amazon.com/'))));
    if (!source) return null;
    const image = el('img', undefined, 'product-photo');
    // The adjacent heading already names the product. Keep that name once for screen readers.
    image.alt = '';
    image.loading = 'lazy';
    image.decoding = 'async';
    image.referrerPolicy = 'no-referrer';
    image.addEventListener('error', () => image.remove(), { once: true });
    image.src = source;
    return image;
}

function productAddButton(item) {
    const label = item.can_add ? (expandedStore ? 'Add to cart' : 'Add to local cart') :
        (expandedStore && item.available === false ? 'Sold out' : 'Current offer required');
    const add = el('button', label);
    add.type = 'button';
    add.dataset.mutation = 'true';
    add.dataset.eligible = String(Boolean(item.can_add));
    add.disabled = !item.can_add || Boolean(pending || busy || checkingRequest || confirmingList);
    add.onclick = () => mutate('cart/add', {
        operation_id: crypto.randomUUID(),
        variant_id: item.variant_id,
        quantity: 1,
        currency: item.currency,
        revision: item.revision,
        unit_price_minor: item.price_minor
    });
    return add;
}

function renderProducts() {
    const root = $('results');
    root.replaceChildren();
    for (const [index, item] of lastItems.entries()) {
        const card = el('article', undefined, 'card');
        const image = productImage(item);
        if (image) card.append(image);
        if (item.historical) card.append(el('span', 'Historical metadata', 'badge'));
        else if (item.price_freshness && item.price_freshness !== 'current') card.append(el('span', 'Unverified current offer', 'badge'));
        if (item.metadata.brand) card.append(el('p', item.metadata.brand, 'brand'));
        const heading = el('h3', lastListing ? `${index + 1}. ${item.name}` : item.name);
        const price = el('p', money(item.price_minor, item.currency), 'price');
        heading.id = `product-${index + 1}-name`;
        heading.tabIndex = -1;
        price.id = `product-${index + 1}-price`;
        card.append(heading, price, el('p', availability(item), 'meta'));
        const attributes = [item.colour, item.size].filter(Boolean).join(' / ');
        if (attributes) card.append(el('p', attributes, 'meta'));
        const actions = el('div', undefined, 'actions');
        const details = el('button', 'Product details', 'secondary');
        details.type = 'button';
        details.onclick = () => showDetails(item);
        const add = productAddButton(item);
        add.setAttribute('aria-describedby', `${heading.id} ${price.id}`);
        if (lastListing && index < 9) add.setAttribute('aria-keyshortcuts', `Alt+${index + 1}`);
        actions.append(details, add);
        card.append(actions);
        root.append(card);
    }
    if (!lastItems.length) {
        const empty = el('div', undefined, 'empty');
        empty.append(el('h3', 'No matching imported records.'), el('p', 'Try a broader term or remove a filter. Results cover the imported catalogue.', 'meta'));
        root.append(empty);
    }
    $('results').setAttribute('aria-busy', 'false');
    $('pagination').hidden = total <= 24;
    $('previous').disabled = offset === 0;
    $('next').disabled = offset + 24 >= total;
    $('page-label').textContent = `${total?offset+1:0}–${Math.min(offset+24,total)} of ${total}`;
}
async function search(reset = true) {
    if (!storeReady) return;
    if (confirmingList) {
        error('Wait for the list confirmation before starting another search.');
        return;
    }
    if (pending || busy || checkingRequest) {
        error("Resolve the pending operation with its original ID before a new search.");
        return;
    }
    clearError();
    aborter?.abort();
    stopSpeech();
    const epoch = ++deliveryEpoch;
    beginResults(reset);
    const controller = new AbortController();
    aborter = controller;
    $('stop').hidden = false;
    announce('Searching the imported catalogue…');
    try {
        const filters = reset ? searchFilters() : lastSearch;
        const registration = await api('turns', {}, undefined, controller.signal);
        if (epoch !== deliveryEpoch) return;
        const result = await api('search', {
            ...filters.body,
            ...(reset || !filters.page ? {} : filters.page),
            turn_id: registration.turn_id,
            offset,
            limit: 24
        }, undefined, controller.signal);
        if (epoch !== deliveryEpoch) return;
        lastSearch = filters;
        filters.page = {page_revision:result.revision, page_ranking:result.page_ranking};
        lastItems = result.items;
        total = result.total;
        $('active-filters').hidden = filters.labels.length === 0;
        $('active-filters').textContent = filters.labels.join(' · ');
        $('cheapest').hidden = !result.cheapest || !(filters.body.query || filters.body.under_minor);
        if (!$('cheapest').hidden) $('cheapest').textContent = `Lowest known matching ${result.cheapest.historical?'historical ':''}price: ${money(result.cheapest.price_minor,result.cheapest.currency)} — ${result.cheapest.name}. ${result.cheapest_scope}`;
        renderProducts();
        announce(`Found ${total} matching ${total === 1 ? 'product' : 'products'}.`);
        if ($('speak').checked) await speak();
    } catch (e) {
        if (e.name !== 'AbortError' && epoch === deliveryEpoch) {
            if (e.code === 'browse_changed' && !reset) {
                announce('The catalogue or ranking changed. Returning to the first page.');
                return await search(true);
            }
            if ($('results').getAttribute('aria-busy') === 'true') {
                resultsState('Search unavailable. Check the message above and try again.');
            }
            error(e.message);
        }
    } finally {
        if (aborter === controller) aborter = null;
        if (epoch === deliveryEpoch) $('stop').hidden = true;
    }
}

function searchFilters() {
    const body = {
        query: $('query').value.trim(),
        [expandedStore ? 'department' : 'category']: $('department').value,
        currency: $('currency').value,
        brand: $('brand').value.trim(),
        inclusive: $('bound').value === 'lte'
    };
    const labels = [];
    if (body.query) labels.push(`Search: ${body.query}`);
    if (body.category || body.department) labels.push($('department').selectedOptions[0].textContent);
    for (const [id, key, label] of [['price-min', 'minimum_minor', 'From'], ['budget', 'under_minor', body.inclusive ? 'At most' : 'Below']]) {
        const value = $(id).value.trim();
        if (!value) continue;
        body[key] = priceLimit(value);
        labels.push(`${label} ${money(body[key], body.currency)}`);
    }
    for (const id of ['colour', 'size']) {
        const value = $(id).value.trim();
        if (value) body[id] = value;
    }
    if (body.brand) labels.push(body.brand);
    if (body.colour) labels.push(`Colour: ${body.colour}`);
    if (body.size) labels.push(`Size: ${body.size}`);
    if ($('in-stock').checked) {
        body.in_stock = true;
        labels.push('In stock only');
    }
    const sort = $('sort').value;
    if (sort !== 'relevance' && !(sort === 'featured' && body.query)) body.sort = sort;
    if (body.currency !== catalogueCurrency) labels.push(body.currency);
    return { body, labels };
}
async function refreshCart() {
    const refresh = ++cartRefresh;
    const result = await api('cart');
    if (refresh !== cartRefresh) return;
    nextCartAudioOffset = null;
    $('read-more-cart').hidden = true;
    $('cart-count').textContent = result.items.reduce((sum, x) => sum + x.quantity, 0);
    const root = $('cart-lines');
    root.replaceChildren();
    for (const item of result.items) {
        const line = el('div', undefined, 'cart-line');
        const heading = el('div', undefined, 'cart-line-heading');
        heading.append(el('h3', item.name), el('p', money(item.line_total_minor, item.currency), 'cart-line-price'));
        const controls = el('div', undefined, 'actions');
        const quantity = el('div', undefined, 'quantity-field');
        const label = el('label', 'Quantity');
        const input = el('input');
        input.id = `cart-quantity-${root.childElementCount}`;
        label.htmlFor = input.id;
        input.type = 'number';
        input.min = '1';
        input.max = '99';
        input.value = item.quantity;
        input.setAttribute('aria-label', `Quantity for ${item.name}`);
        const update = el('button', 'Update quantity');
        update.dataset.mutation = 'true';
        update.disabled = Boolean(pending || busy);
        input.required = true;
        update.onclick = () => {
            if (!input.reportValidity()) return;
            return mutate('cart/quantity', {
                operation_id: crypto.randomUUID(),
                variant_id: item.variant_id,
                quantity: input.valueAsNumber,
                currency: item.currency || $('currency').value
            });
        };
        const remove = el('button', 'Remove', 'secondary remove-button');
        remove.dataset.mutation = 'true';
        remove.disabled = Boolean(pending || busy);
        remove.onclick = () => mutate('cart/quantity', {
            operation_id: crypto.randomUUID(),
            variant_id: item.variant_id,
            quantity: 0,
            currency: item.currency || $('currency').value
        });
        quantity.append(label, input);
        controls.append(quantity, update, remove);
        line.append(heading, controls);
        root.append(line);
    }
    if (!result.items.length) root.append(el('p', 'Your cart is empty.'));
    $('cart-totals').hidden = !result.items.length;
    $('cart-totals').replaceChildren(...Object.entries(result.subtotals_minor).map(([currency, amount]) => el('p', `Subtotal (${currency}): ${money(amount,currency)}`, 'subtotal')), el('p', result.totals_complete ? 'All displayed lines have verified current prices.' : 'Some lines have no verified current price. Totals are incomplete.', 'meta'), el('p', result.scope, 'meta'));
    const history = await api('operations');
    if (refresh !== cartRefresh) return;
    const operations = history.operations.map(row => {
        // Keep the full ID in a wrapping column beside a separate button.
        const line = el('li', undefined, 'operation-row');
        const metadata = el('div', undefined, 'operation-meta');
        metadata.append(el('strong', row.status), el('code', row.operation_id));
        const verify = el('button', 'Verify this operation', 'secondary');
        verify.type = 'button';
        verify.onclick = () => mutate('cart/retry', {
            operation_id: row.operation_id
        });
        line.append(metadata, verify);
        return line;
    });
    $('operations').replaceChildren(...(operations.length ? operations : [el('li', 'No recent operations.', 'meta')]));
}
// One playback owner releases every blob, including interrupted responses.
let audioUrl = null;
let systemUtterance = null;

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
function stopSpeech() {
    speechAbort?.abort();
    speechAbort = null;
    releaseAudio();
    if (systemUtterance) {
        systemUtterance = null;
        window.speechSynthesis.cancel();
    }
    if (readingTranscript) {
        readingTranscript = false;
        $('review-status').textContent = '';
    }
    $('cart-speech-status').textContent = '';
    $('stop-cart-audio').hidden = true;
    $('stop-results-audio').hidden = true;
}

function isSpeechActive() {
    return Boolean(audio || speechAbort || systemUtterance);
}

async function speak(resource = 'speak', body, controller = new AbortController(), finished) {
    stopSpeech();
    speechAbort = controller;
    let player;
    try {
        const response = await fetch(base + resource, {
            method: 'POST',
            credentials: 'same-origin',
            headers: body ? { 'Content-Type': 'application/json' } : {},
            body: body ? JSON.stringify(body) : undefined,
            signal: controller.signal
        });
        if (!response.ok) {
            const result = await response.json();
            throw new Error(result.error);
        }
        const blob = await response.blob();
        if (controller.signal.aborted) return;
        audioUrl = URL.createObjectURL(blob);
        player = new Audio(audioUrl);
        audio = player;
        player.onended = player.onerror = (event) => {
            if (audio === player) {
                releaseAudio();
                finished?.(event.type === 'error');
            }
        };
        await player.play();
        return response.headers;
    } catch (e) {
        if (audio === player) releaseAudio();
        if (!controller.signal.aborted) throw e;
    } finally {
        if (speechAbort === controller) speechAbort = null;
    }
}

async function readTranscript() {
    const text = $('transcript').value.trim();
    if (!text) {
        $('review-status').textContent = 'Enter some words to read aloud.';
        return;
    }
    const controller = new AbortController();
    const playback = speak('transcript/speak', { text }, controller);
    readingTranscript = true;
    $('review-status').textContent = 'Preparing transcript readback…';
    try {
        await playback;
        if (!controller.signal.aborted) $('review-status').textContent = '';
    } catch {
        if (controller.signal.aborted) return;
        // A local system voice is useful when the configured speech service cannot play.
        const voice = window.speechSynthesis?.getVoices().find(voice => voice.localService && voice.lang.startsWith('en'));
        if (voice) {
            const utterance = new SpeechSynthesisUtterance(`I heard: ${text}. Choose Submit transcript when you are ready, or press Control Enter.`);
            systemUtterance = utterance;
            utterance.voice = voice;
            utterance.onerror = () => {
                if (systemUtterance === utterance) {
                    systemUtterance = null;
                    $('review-status').textContent = 'Readback unavailable. Try Read transcript aloud again or review the editable transcript with your screen reader.';
                }
            };
            utterance.onend = () => {
                if (systemUtterance === utterance) systemUtterance = null;
            };
            $('review-status').textContent = '';
            window.speechSynthesis.speak(utterance);
        } else {
            $('review-status').textContent = 'Readback unavailable. Try Read transcript aloud again or review the editable transcript with your screen reader.';
        }
    }
}
window.addEventListener('pagehide', () => {
    stopSpeech();
    if (recorder) finishRecording(true);
});

async function stop() {
    if (checkingRequest) return;
    const original = pending?.resource === 'query' ? pending : null;
    checkingRequest = true;
    pendingView();
    clearError();
    const interrupted = $('results').getAttribute('aria-busy') === 'true';
    deliveryEpoch++;
    stopSpeech();
    aborter?.abort();
    aborter = null;
    $('stop').hidden = true;
    if (recorder) await finishRecording(true);
    $('record-state').textContent = 'Voice input stopped.';
    if (interrupted) resultsState('Search stopped. Send a new request to see products.');
    try {
        if (original) {
            // Aborting the browser request cannot undo a write. The server
            // fences the original request and checks its receipt by the same ID.
            mutationAbort?.abort();
            announce('Stopping and checking the original request…');
            const result = await api('query/status', {
                request_id: original.body.request_id,
                turn_id: original.body.turn_id,
                cancel: true
            });
            if (unverifiedCodes.has(result.code)) throw new Error(result.text || 'The request still needs verification.');
            pending = null;
            announce(requestMessage(result));
            await refreshCart();
        } else {
            await api('cancel', {});
            announce('Stopped. Any already committed cart change remains committed.');
        }
    } catch (e) {
        error(pending ? e.message + ' Keep the original pending operation.' : e.message);
    } finally {
        checkingRequest = false;
        pendingView();
        if (original && activeDialog()?.id === 'assistant-tools') {
            $(pending ? 'assistant-retry' : 'assistant-query').focus();
        }
    }
}

async function startRecording() {
    if (recorder) return finishRecording(false);
    if (!storeReady || openingMic || $('record').disabled) return;
    if (busy || pending || checkingRequest || aborter) {
        $('record-state').textContent = pending && !busy && !checkingRequest ?
            'Check the outstanding request before recording again.' :
            'Wait for the current request to finish before recording again.';
        return;
    }
    openingMic = true;
    deliveryEpoch++;
    const epoch = deliveryEpoch;
    clearError();
    hideReview();
    stopSpeech();
    $('record-state').textContent = 'Waiting for microphone permission…';
    let stream, context;
    try {
        stream = await navigator.mediaDevices.getUserMedia({
            audio: true
        });
        if (epoch !== deliveryEpoch) {
            stream.getTracks().forEach(track => track.stop());
            return;
        }
        context = new AudioContext();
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
        $('record-label').textContent = 'End voice input';
        $('record').dataset.recording = 'true';
        $('record-state').textContent = 'Recording. Choose End voice input when ready. The limit is 30 seconds.';
    } catch (e) {
        stream?.getTracks().forEach(track => track.stop());
        if (context && context.state !== 'closed') await context.close().catch(() => {});
        if (epoch === deliveryEpoch) {
            $('record-state').textContent = 'Microphone unavailable or permission denied. Use text input.';
            $('assistant-query').focus();
        }
    } finally {
        openingMic = false;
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
    $('record-label').textContent = 'Start voice input';
    $('record').dataset.recording = 'false';
    rec.context.close().catch(() => {});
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
    if (!bytes.length) {
        $('record-state').textContent = 'Nothing was recorded. Try again or type a request.';
        return;
    }
    $('record-state').textContent = 'Transcribing. No shopping request has been sent.';
    const controller = new AbortController();
    aborter = controller;
    transcribing = true;
    try {
        const result = await api('transcribe', {
            pcm_base64: btoa(binary)
        }, undefined, controller.signal);
        if (rec.epoch !== deliveryEpoch) return;
        if (!result.text.trim()) throw new Error('No speech was recognized. Try again or type a request.');
        $('transcript').value = result.text;
        $('review').hidden = false;
        updateCurrencySuggestion();
        $('assistant-form').hidden = true;
        $('transcript').focus();
        $('record-state').textContent = 'Transcript ready for review.';
        void readTranscript();
    } catch (e) {
        if (e.name !== 'AbortError' && rec.epoch === deliveryEpoch) {
            $('record-state').textContent = e.message;
        }
    } finally {
        transcribing = false;
        if (aborter === controller) aborter = null;
    }
}
$('search-form').onsubmit = e => {
    e.preventDefault();
    search();
};
function openAssistant() {
    if (document.querySelector('dialog[open]')) return;
    if (pending && !busy) {
        assistantStatus('Verify the original request before sending another one. Choose Retry same operation or Stop and check request.', true);
    } else if (confirmingList) {
        assistantStatus('Confirming the result list. You can prepare your next request while you wait.');
    }
    $('assistant-tools').showModal();
    if (!$('assistant-recovery').hidden) $('assistant-retry').focus();
    else if ($('record').disabled) $('assistant-query').focus();
}

function activeDialog() {
    // Help can sit above VoiceCart or the cart. Keys go to the topmost dialog.
    return [...document.querySelectorAll('dialog[open]')].at(-1);
}

function hideReview() {
    if (readingTranscript) stopSpeech();
    $('review').hidden = true;
    $('assistant-form').hidden = false;
    $('transcript').value = '';
    updateCurrencySuggestion();
    $('review-status').textContent = '';
}

$('assistant-open').onclick = $('continue-voicecart').onclick = openAssistant;
$('assistant-tools').onclose = () => {
    hideReview();
    if (openingMic || recorder || transcribing || registeringAssistant) void stop();
};
$('assistant-form').onsubmit = e => {
    e.preventDefault();
    void assistantSearch($('assistant-query').value);
};
function syncDepartments() {
    for (const department of document.querySelectorAll('[data-category]')) {
        department.setAttribute('aria-pressed', String(department.dataset.category === $('department').value));
    }
}

function resetFilters() {
    for (const id of ['department', 'brand', 'price-min', 'budget', 'colour', 'size']) $(id).value = '';
    $('in-stock').checked = false;
    $('currency').value = catalogueCurrency;
    $('bound').value = 'lt';
    $('sort').value = expandedStore ? 'featured' : 'relevance';
    syncDepartments();
}

$('department').onchange = syncDepartments;
$('filter-toggle').onclick = () => {
    const panel = $('filter-controls').closest('aside');
    const expand = panel.dataset.collapsed === 'true';
    panel.dataset.collapsed = String(!expand);
    $('filter-toggle').setAttribute('aria-expanded', String(expand));
    $('filter-toggle').textContent = expand ? 'Hide filters' : 'Show filters';
};
$('clear-filters').onclick = () => {
    resetFilters();
    search();
};
$('sort').onchange = () => $('search-form').requestSubmit();
$('images').onchange = () => {
    if (lastItems.length) renderProducts();
};
function browseDepartment(event) {
    const button = event.target.closest('button[data-category]');
    if (!button) return;
    $('department').value = button.dataset.category;
    syncDepartments();
    $('query').value = '';
    $('search-form').requestSubmit();
    if (expandedStore) $('results-heading').focus();
}
document.querySelector('.departments').addEventListener('click', browseDepartment);
$('department-tiles').addEventListener('click', browseDepartment);
$('record').onclick = startRecording;
$('stop').onclick = stop;
$('assistant-stop').onclick = () => {
    if (recorder || openingMic || transcribing || registeringAssistant || busy || pending?.resource === 'query') void stop();
    else {
        stopSpeech();
        assistantStatus('Playback stopped.');
    }
};
$('repeat').onclick = async () => {
    try {
        const result = await api('repeat', {});
        announce(result.text);
        await speak();
    } catch (e) {
        error(e.message);
    }
};
const misheardINR = /(\b(?:under|below|less than|at most|up to|no more than)\s+[\d.,]+\s+)rubies\b/i;
function updateCurrencySuggestion() {
    const available = catalogueCurrency === 'INR' && misheardINR.test($('transcript').value);
    $('correct-currency').hidden = !available;
    $('currency-hint').textContent = available ? 'Check the currency. Did you mean rupees?' : '';
}
$('transcript').addEventListener('input', updateCurrencySuggestion);
$('correct-currency').onclick = () => {
    const input = $('transcript');
    input.value = input.value.replace(misheardINR, '$1rupees');
    updateCurrencySuggestion();
    $('currency-hint').textContent = 'Changed rubies to rupees. Review and submit when ready.';
    input.focus();
};

$('use-transcript').onclick = () => {
    const text = $('transcript').value.trim();
    if (!text) {
        $('review-status').textContent = 'Enter a request before submitting.';
        $('transcript').focus();
        return;
    }
    $('assistant-query').value = text;
    hideReview();
    $('assistant-query').focus();
    // VoiceCart submits reviewed speech as an assistant request. The fallback
    // keeps basic search working on installations with no configured interpreter.
    if (assistantAvailable) assistantSearch(text);
    else {
        resetFilters();
        $('query').value = text;
        $('assistant-tools').close();
        $('query').focus();
        search();
    }
};
$('discard-transcript').onclick = () => {
    hideReview();
    $('record-state').textContent = 'Transcript discarded. You can record again or type a request.';
    $('record').focus();
};
$('read-transcript').onclick = readTranscript;
$('transcript').oninput = stopSpeech;
async function openCart() {
    if (!storeReady || openingCart || $('cart').open) return;
    const dialog = activeDialog();
    if (dialog && dialog.id !== 'assistant-tools') return;
    openingCart = true;
    try {
        await refreshCart();
        if (activeDialog() !== dialog) return;
        stopSpeech();
        dialog?.close();
        $('cart-status').hidden = true;
        $('cart-status').textContent = '';
        $('cart').showModal();
        $('read-cart').focus();
    } catch (e) {
        error(e.message);
    } finally {
        openingCart = false;
    }
}
$('cart-open').onclick = $('assistant-cart').onclick = openCart;
$('cart').onclose = () => {
    if ($('cart').open) return;
    if (!$('stop-cart-audio').hidden) stopSpeech();
    if (document.activeElement === document.body) $('cart-open').focus();
};
async function readCart(offset) {
    const status = $('cart-speech-status');
    const failure = 'Cart playback unavailable. Your screen reader can read the verified cart below.';
    const controller = new AbortController();
    const playback = speak('cart/speak', {offset}, controller, failed => {
        $('stop-cart-audio').hidden = true;
        status.textContent = failed ? failure : '';
    });
    $('stop-cart-audio').hidden = false;
    status.textContent = 'Preparing the verified cart for playback…';
    try {
        const headers = await playback;
        if (!controller.signal.aborted && !$('stop-cart-audio').hidden) {
            const next = headers?.get('X-VoiceCart-More');
            nextCartAudioOffset = next ? Number(next) : null;
            if (!next && document.activeElement === $('read-more-cart')) $('read-cart').focus();
            $('read-more-cart').hidden = !next;
            status.textContent = 'Reading the verified cart.';
        }
    } catch {
        $('stop-cart-audio').hidden = true;
        status.textContent = failure;
    }
}
$('read-cart').onclick = () => readCart(0);
$('read-more-cart').onclick = () => {
    if (nextCartAudioOffset !== null) void readCart(nextCartAudioOffset);
};
$('stop-cart-audio').onclick = () => {
    stopSpeech();
    $('read-cart').focus();
};
$('help-open').onclick = () => {
    if ($('help').open) $('help').close();
    else {
        stopSpeech();
        $('help').showModal();
    }
};
document.querySelectorAll('[data-help]').forEach(button => button.onclick = $('help-open').onclick);
document.querySelectorAll('[data-close]').forEach(button => button.onclick = () => $(button.dataset.close).close());
document.querySelectorAll('dialog').forEach(dialog => dialog.addEventListener('cancel', e => {
    if (!isSpeechActive()) return;
    e.preventDefault();
    if (document.activeElement === $('stop-cart-audio')) $('read-cart').focus();
    stopSpeech();
}));
$('previous').onclick = () => {
    offset = Math.max(0, offset - 24);
    search(false);
};
$('next').onclick = () => {
    offset += 24;
    search(false);
};
$('retry').onclick = $('assistant-retry').onclick = () => {
    if (pending) mutate(pending.resource, pending.body);
};
$('stop-pending').onclick = $('assistant-stop-pending').onclick = stop;
document.addEventListener('keydown', e => {
    if (e.defaultPrevented || e.isComposing) return;
    if (e.repeat && (e.key === 'Enter' || e.key === ' ') && e.target instanceof Element && e.target.closest('button[data-mutation]')) {
        e.preventDefault();
        return;
    }
    const dialog = activeDialog();
    if (e.key === 'Escape') {
        if (dialog) return; // Native dialog cancellation can stop playback without also closing.
        if (isSpeechActive()) {
            e.preventDefault();
            stopSpeech();
        } else if (!dialog && (aborter || busy)) stop();
        return;
    }
    if (!$('shortcuts').checked || e.metaKey || e.shiftKey) return;
    let button;
    if (e.key === 'Enter' && e.ctrlKey && !e.altKey && dialog?.id === 'assistant-tools') {
        button = $($('review').hidden ? 'assistant-submit' : 'use-transcript');
    } else if (e.altKey && !e.ctrlKey) {
        const key = e.key.toLowerCase();
        if (key === 'h') button = $('help-open');
        else if (key === 'v' && !dialog) button = $('assistant-open');
        else if (key === 'c' && (!dialog || dialog.id === 'assistant-tools')) button = $('cart-open');
        else if (key === 'n' && dialog?.id === 'cart' && !$('read-more-cart').hidden) button = $('read-more-cart');
        else if (key === 'x' && dialog?.id === 'assistant-tools' && !$('review').hidden) button = $('discard-transcript');
        else if (key === 'l' && !dialog && lastListing) button = $('ack-list');
        else if (key === 'r') {
            if (dialog?.id === 'assistant-tools') button = $($('review').hidden ? 'repeat' : 'read-transcript');
            else if (dialog?.id === 'cart') button = $('read-cart');
            else if (!dialog) button = lastListing ? $('read-results') : $('repeat');
        } else if (key === 's' && (!dialog || dialog.id === 'assistant-tools')) {
            e.preventDefault();
            if (!e.repeat) {
                openAssistant();
                $('record').click();
            }
            return;
        } else if (!dialog && lastListing && /^[1-9]$/.test(key)) {
            const card = $('results').children[Number(key) - 1];
            if (!card) return;
            e.preventDefault();
            if (!e.repeat) {
                const add = card.querySelector('[data-mutation]:enabled');
                (add || card.querySelector('h3')).focus();
            }
            return;
        }
    }
    if (!button) return;
    // A held key should never submit a second shopping action.
    e.preventDefault();
    if (!e.repeat) button.click();
});
let assistantAvailable = false;
if (expandedStore) {
    $('expanded-search').append($('search-form'));
    $('expanded-search').hidden = false;
    $('query').placeholder = 'Search products and brands';
    $('demo-cart-notice').hidden = false;
    $('abo-attribution').hidden = false;
    $('sort').add(new Option('Recommended', 'featured', true, true), 0);
}

async function loadExpandedNavigation() {
    const response = await fetch('/demo-storefront.json');
    if (!response.ok) throw new Error('Could not open the expanded catalogue.');
    const config = await response.json();
    const navigation = document.querySelector('.departments');
    document.querySelector('.hero').before(navigation);
    const all = el('button', 'All products', 'secondary');
    all.type = 'button';
    all.dataset.category = '';
    navigation.replaceChildren(all);
    $('department').replaceChildren(new Option('All products', ''));
    for (const department of config.departments) {
        const tab = el('button', department.label, 'secondary');
        tab.type = 'button';
        tab.dataset.category = department.id;
        navigation.append(tab);
        $('department').add(new Option(department.label, department.id));
        const tile = el('button', undefined, 'department-tile');
        tile.type = 'button';
        tile.dataset.category = department.id;
        const title = el('span', department.label, 'tile-title');
        const count = el('span', `${department.count} products`, 'tile-count');
        tile.append(demoPhoto(department.image), title, count);
        $('department-tiles').append(tile);
    }
    syncDepartments();
    $('department-shelf').hidden = false;
    $('shop-heading').textContent = 'Good finds for every day.';
    document.querySelector('.hero .intro').textContent =
        'Shop across seven departments, or ask VoiceCart to find what fits.';
    $('profile').textContent = 'Demo prices and stock';
    $('profile').hidden = false;
    const hero = $('expanded-hero-photos');
    const featured = ['furniture', 'lighting', 'bags']
        .map(id => config.departments.find(group => group.id === id)).filter(Boolean);
    for (const department of featured) hero.append(demoPhoto(department.detail, '', hero.childElementCount === 0));
    hero.hidden = false;
    for (const [name, options] of Object.entries(config.facets)) {
        const list = el('datalist');
        list.id = `store-${name}-options`;
        list.append(...options.map(option => new Option(option, option)));
        $(name).setAttribute('list', list.id);
        $('filter-controls').append(list);
    }
}

(async () => {
    try {
        const result = await api('sessions', {});
        sessionId = result.session_id;
        catalogueCurrency = result.currency;
        $('currency').value = catalogueCurrency;
        try {
            const capabilities = await api('capabilities');
            assistantAvailable = capabilities.intent;
            if (!expandedStore) {
                $('profile').hidden = capabilities.environment !== 'test';
                $('profile').textContent = 'Demo catalogue';
            }
            const providerNotes = [];
            if (capabilities.cloud_intent) providerNotes.push('General assistant requests use Groq for intent. Clear numbered adds use your confirmed list directly.');
            if (capabilities.cloud_stt) providerNotes.push('Microphone audio is sent to the configured speech provider.');
            if (capabilities.cloud_tts) providerNotes.push('Transcripts and responses are sent to the configured speech provider for playback.');
            if (capabilities.cloud_intent && !capabilities.cloud_stt && !capabilities.cloud_tts) providerNotes.push('Speech processing stays local.');
            $('provider-notice').textContent = providerNotes.join(' ') || 'Verified catalogue facts control cart changes.';
            $('cart-speech-notice').hidden = !capabilities.cloud_tts;
            $('record').disabled = !capabilities.speech_input;
            $('record-state').textContent = capabilities.speech_input ?
                (capabilities.cloud_stt ? 'Voice input uses the configured cloud service. Review the transcript before submitting.' : 'Voice input uses the local speech service. Review the transcript before submitting.') :
                'Speech input is not configured. Use text, or configure a speech adapter.';
        } catch {
            $('provider-notice').textContent = 'Provider configuration could not be checked.';
        }
        if (expandedStore) await loadExpandedNavigation();
        let stored = null;
        try {
            stored = JSON.parse(sessionStorage.getItem(pendingKey) || 'null');
        } catch {
            // Checkout-free browsing remains available when storage is blocked.
        }
        const resumingOperation = stored?.sessionId === sessionId;
        storeReady = true;
        if (resumingOperation) {
            pending = stored.resource === 'query' ? {
                resource:'query', body:{request_id:stored.body.request_id, turn_id:stored.body.turn_id}
            } : stored;
            resultsState('Verify the original request to continue shopping.');
        }
        pendingView();
        await refreshCart();
        // A quick retry can finish during the initial cart refresh. In that
        // case leave its verified receipt visible instead of auto-searching.
        if (!resumingOperation && !pending && deliveryEpoch === 0) await search();
    } catch (e) {
        resultsState('The catalogue is unavailable. Check the connection and try again.');
        error(e.message);
        announce('Connection unavailable. Check the local backend and database.');
    }
})();

function showSearchChoices(choices) {
    searchChoices = choices;
    const container = $('search-choices');
    container.replaceChildren();
    for (const [label, query] of choices) {
        const button = el('button', label, 'secondary');
        button.type = 'button';
        button.onclick = () => void assistantSearch(query);
        container.append(button);
    }
    container.hidden = !choices.length;
}

function showAssistant(result) {
    clearListing();
    if (result.search_choices?.length) showSearchChoices(result.search_choices);
    if (result.listing) {
        lastItems = result.listing.offers.map(offer => ({
            ...offer,
            name: offer.product_name,
            price_minor: offer.unit_price_minor,
            revision: offer.catalogue_revision,
            product_id: result.display?.[offer.variant_id]?.product_id || offer.variant_id,
            metadata: result.display?.[offer.variant_id] || {},
            colour: result.display?.[offer.variant_id]?.attributes?.colour,
            size: result.display?.[offer.variant_id]?.attributes?.size,
            can_add: true,
            historical: false,
            available: true
        }));
        total = lastItems.length;
        lastListing = result.listing;
        resultReadback = result.text;
        $('result-summary').textContent = `${total} verified ${total === 1 ? 'match' : 'matches'} from VoiceCart`;
        $('result-actions').hidden = false;
        $('ack-list').disabled = false;
        $('continue-voicecart').hidden = true;
        $('list-review-status').textContent = 'After reviewing the complete list, confirm it to use result numbers in VoiceCart.';
        $('sort').disabled = true;
        renderProducts();
    } else {
        resultsState(result.code === 'added' ?
            'Item added. Open your cart to review the verified change.' :
            'VoiceCart returned no product list. You can send another request or browse the catalogue.');
    }
}
async function assistantSearch(text) {
    // Starting a new turn before /ack completes can make that confirmation stale.
    if (confirmingList) {
        assistantStatus('Wait for the list confirmation before sending the next request.');
        return;
    }
    if (!storeReady || pending || busy || checkingRequest || registeringAssistant) {
        error('Resolve the original request first.');
        return;
    }
    text = text.trim();
    if (!text) {
        $('assistant-query').focus();
        error('Enter a request for VoiceCart.');
        return;
    }
    // A short answer in this tab selects the offered search with its original
    // budget and description. Fresh or more detailed requests are separate.
    const reply = text.toLowerCase().replace(/^(?:i mean |the )/, '').replace(/[.!?]+$/, '');
    const choice = searchChoices.find(([label]) => label.toLowerCase() === reply);
    if (choice) text = choice[1];
    // Capture the list shown in this tab before clearing it for the next result.
    const listId = confirmedListId;
    // The typed or reviewed request defines its own constraints.
    resetFilters();
    $('query').value = '';
    clearError();
    $('assistant-browse').hidden = true;
    hideReview();
    stopSpeech();
    aborter?.abort();
    if (recorder) void finishRecording(true);
    const epoch = ++deliveryEpoch;
    beginResults(true);
    announce('Interpreting your request…');
    const controller = new AbortController();
    aborter = controller;
    registeringAssistant = true;
    try {
        const registration = await api('turns', {}, undefined, controller.signal);
        if (epoch !== deliveryEpoch) return;
        aborter = null;
        registeringAssistant = false;
        // Persist the ID and original text before a request that might mutate a cart.
        const result = await mutate('query', {
            request_id: crypto.randomUUID(),
            turn_id: registration.turn_id,
            list_id: listId,
            text
        });
        if (epoch !== deliveryEpoch) return;
        // A successful numbered add does not replace the list this tab reviewed.
        if (result?.code === 'added') confirmedListId = listId;
        if (result && ['inference_unavailable', 'model_unconfigured', 'clarify'].includes(result.code)) {
            $('assistant-browse').hidden = false;
        }
        if (result?.listing || result?.code === 'added') $('assistant-query').value = '';
        if (result?.listing && $('assistant-tools').open) {
            $('assistant-tools').close();
            $('results-heading').focus();
        }
        if (result && $('speak').checked) {
            if (result.listing) $('read-results').click();
            else await speak();
        }
    } catch (e) {
        if (epoch === deliveryEpoch && e.name !== 'AbortError') error(e.message);
    } finally {
        registeringAssistant = false;
        if (aborter === controller) aborter = null;
        if (epoch === deliveryEpoch && $('results').getAttribute('aria-busy') === 'true') {
            resultsState(pending ? 'Verify the original request before starting another search.' : 'No new results. Try another request.');
        }
    }
}

$('read-results').onclick = async () => {
    if (!resultReadback) return;
    const stopButton = $('stop-results-audio');
    const failure = 'Result playback unavailable. The full response and numbered products can be read with a screen reader.';
    try {
        const hint = ' Choose Confirm list or press Alt L after reviewing.';
        const text = resultReadback.length + hint.length <= 3000 ? resultReadback + hint : resultReadback;
        const playback = speak('results/speak', {text}, new AbortController(), failed => {
            if (document.activeElement === stopButton) $('read-results').focus();
            stopButton.hidden = true;
            if (failed) error(failure);
        });
        stopButton.hidden = false;
        await playback;
    } catch {
        stopButton.hidden = true;
        error(failure);
    }
};

$('assistant-browse').onclick = () => {
    $('assistant-tools').close();
    $('query').focus();
};
$('stop-results-audio').onclick = () => {
    stopSpeech();
    $('read-results').focus();
};
$('ack-list').onclick = async () => {
    const listing = lastListing;
    if (listing && !$('ack-list').disabled) {
        const button = $('ack-list');
        button.disabled = true;
        confirmingList = true;
        clearError();
        $('list-review-status').textContent = 'Confirming the result list…';
        pendingView();
        try {
            const result = await api("ack", {
                list_id: listing.list_id,
                turn_id: listing.turn_id
            });
            if (lastListing !== listing) return;
            const message = result.acknowledged ?
                'List confirmed. Choose a product below, or ask VoiceCart to add an item by number.' :
                'This list is no longer current. Search again before adding by number.';
            $('list-review-status').textContent = message;
            confirmedListId = result.acknowledged ? listing.list_id : null;
            $('continue-voicecart').hidden = !result.acknowledged;
            if ($('assistant-tools').open) assistantStatus(message, !result.acknowledged);
            if (!activeDialog()) {
                $(result.acknowledged ? 'continue-voicecart' : 'product-1-name')?.focus();
            }
        } catch (e) {
            if (lastListing === listing) {
                button.disabled = false;
                $('list-review-status').textContent = 'Confirmation unavailable. Choose Confirm list again before adding by number.';
                error(e.message);
            }
        } finally {
            confirmingList = false;
            pendingView();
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
