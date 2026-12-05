export interface AddIntent {operation_id:string;variant_id:string;quantity:number;currency:string;revision:string;unit_price_minor:number|string;}
export interface QuantityIntent {operation_id:string;variant_id:string;quantity:number;currency:string;}
export interface SearchFilters {currency?:string;brand?:string;category?:string;department?:string;colour?:string;size?:string;minimum_minor?:number|string;under_minor?:number|string;inclusive?:boolean;in_stock?:boolean;sort?:'relevance'|'price-asc'|'price-desc'|'name'|'featured';offset?:number;limit?:number;page_revision?:string;page_ranking?:string;}
export interface SDKOptions {baseUrl:string;merchant?:string;adminToken?:string;integrationToken?:string;fetch?:typeof globalThis.fetch;timeoutMs?:number;}
export class VoiceCartError extends Error {status?:number;operationId?:string;outcome:string;code?:string;}
export class VoiceCartMerchantClient {
 constructor(options:SDKOptions);
 synchronize(snapshot:Record<string,unknown>):Promise<Record<string,unknown>>;
 createSession():Promise<{session_id:string;merchant:string}>;
 search(query:string,filters?:SearchFilters):Promise<{items:Array<Record<string,unknown>>;total:number;revision:string;page_ranking:string}>;
 lookup(productId:string):Promise<Record<string,unknown>>;
 refreshOffers(variantIds:string[]):Promise<{offers:Array<Record<string,unknown>>}>;
 cart(sessionId:string):Promise<Record<string,unknown>>;
 addToCart(sessionId:string,intent:AddIntent):Promise<Record<string,unknown>>;
 setQuantity(sessionId:string,intent:QuantityIntent):Promise<Record<string,unknown>>;
 operation(sessionId:string,operationId:string):Promise<Record<string,unknown>>;
}
