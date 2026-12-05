/** A failed write may already have committed. Keep operationId for reconciliation. */
export class VoiceCartError extends Error {
    constructor(message, {status, operationId, outcome = 'unknown', code} = {}) {
        super(message);
        this.name = 'VoiceCartError';
        this.status = status;
        this.operationId = operationId;
        this.outcome = outcome;
        this.code = code;
    }
}
/** Server-side merchant SDK. Keep every credential in the merchant's BFF. */
export class VoiceCartMerchantClient {
    #token;
    #adminToken;
    constructor({
        baseUrl,
        merchant = 'local',
        adminToken,
        integrationToken,
        fetch = globalThis.fetch,
        timeoutMs = 15000
    }) {
        const url = new URL(baseUrl);
        if (url.username || url.password || url.search || url.hash || !['', '/'].includes(url.pathname) || !(url.protocol === 'https:' || (url.protocol === 'http:' && ['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname)))) throw new Error('Use HTTPS or explicit loopback HTTP origin');
        const token = integrationToken || adminToken;
        if (!/^[a-z0-9][a-z0-9-]{0,31}$/.test(merchant) || typeof token !== 'string' || token.length < 32 || !Number.isFinite(timeoutMs) || timeoutMs < 1 || timeoutMs > 120000) throw new Error('Invalid merchant credential/configuration');
        this.base = `${url.origin}/api/${merchant}/`;
        this.#token = token;
        this.#adminToken = adminToken;
        this.fetch = fetch;
        this.timeout = timeoutMs;
    }
    async request(resource, body) {
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), this.timeout);
        try {
            const response = await this.fetch(this.base + resource, {
                method: body === undefined ? 'GET' : 'POST',
                headers: {
                    Authorization: `Bearer ${resource.startsWith('admin/') ? this.#adminToken : this.#token}`,
                    'Content-Type': 'application/json'
                },
                body: body === undefined ? undefined : JSON.stringify(body),
                signal: controller.signal,
                redirect: 'error'
            });
            // Count bytes while reading so an unexpected server/proxy response
            // cannot grow without bound before JSON parsing starts.
            const reader = response.body?.getReader();
            if (!reader) throw new Error('Missing response body');
            const decoder = new TextDecoder('utf-8', {fatal:true});
            let bytes = 0, text = '';
            try {
                while (true) {
                    const {done, value} = await reader.read();
                    if (done) break;
                    bytes += value.byteLength;
                    if (bytes > 4 * 1024 * 1024) throw new Error('Response exceeds 4 MiB');
                    text += decoder.decode(value, {stream:true});
                }
                text += decoder.decode();
            } finally {
                await reader.cancel();
                reader.releaseLock();
            }
            const result = JSON.parse(text);
            if (!response.ok) {
                throw new VoiceCartError(result.error || `VoiceCart HTTP ${response.status}`, {status: response.status, operationId: body?.operation_id, outcome: result.outcome, code: result.code});
            }
            return result;
        } catch (error) {
            if (error instanceof VoiceCartError) throw error;
            throw new VoiceCartError('Transport interrupted; reconcile the original operation ID.', {operationId: body?.operation_id});
        } finally {
            clearTimeout(timer);
        }
    }
    synchronize(snapshot) {
        if (!this.#adminToken) throw new Error('Catalogue synchronization requires a separate adminToken');
        return this.request('admin/import', snapshot);
    }
    createSession() {
        return this.request('merchant/sessions', {});
    }
    search(query, filters = {}) {
        return this.request('merchant/search', {
            ...filters,
            query
        });
    }
    lookup(productId) {
        return this.request('merchant/lookup', {
            product_id: productId
        });
    }
    refreshOffers(variantIds) {
        return this.request('merchant/refresh', {
            variant_ids: variantIds
        });
    }
    cart(sessionId) {
        return this.request('merchant/cart', {
            session_id: sessionId
        });
    }
    addToCart(sessionId, intent) {
        if (!intent.operation_id) throw new Error('Caller must retain a stable operation_id');
        return this.request('merchant/add', {
            ...intent,
            session_id: sessionId
        });
    }
    setQuantity(sessionId, intent) {
        if (!intent.operation_id) throw new Error('Caller must retain a stable operation_id');
        return this.request('merchant/quantity', {
            ...intent,
            session_id: sessionId
        });
    }
    operation(sessionId, operationId) {
        return this.request('merchant/operation', {
            session_id: sessionId,
            operation_id: operationId
        });
    }
}
