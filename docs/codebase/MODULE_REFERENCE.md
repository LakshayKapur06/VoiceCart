# Python module and symbol reference

Source index for first-party Python. Use the linked modules for current signatures and the feature walkthroughs for contracts and tests.

## `__init__.py`

VoiceCart's model-independent Sprint 1 catalogue foundation.

[Source](../../voicecart/__init__.py)


## `__main__.py`

Package entry point.

[Source](../../voicecart/__main__.py)


## `admin.py`

Scoped admin authentication, atomic full-catalogue management and real metrics.

[Source](../../voicecart/admin.py)

- **`authorized(handler, tenant, *, scope='admin')`**: See the module contract and feature walkthrough.
- **`export_catalogue(database)`**: See the module contract and feature walkthrough.
- **`admin(handler, tenant, resource)`**: See the module contract and feature walkthrough.

## `application.py`

Deterministic search/clarify/select/add orchestration; models never own actions.

[Source](../../voicecart/application.py)

- **`display_text(value: str, limit: int=180)`**: See the module contract and feature walkthrough.
- **`money_text(amount: int, currency: str)`**: See the module contract and feature walkthrough.
- **`Interpreter`**: See the module contract and feature walkthrough. Methods: `interpret`.
- **`Response`**: See the module contract and feature walkthrough.
- **`ShoppingApplication`**: See the module contract and feature walkthrough. Methods: `begin`, `forget`, `remember`, `cancellation_event`, `error`, `repeat`, `cancel`, `text`, `confirmed_receipt`, `instruction`, `instruction_status`, `retry`, `present`, `final`.

## `audio.py`

Sprint 2 audio contracts and simulated integration, not device feasibility proof.

[Source](../../voicecart/audio.py)

- **`TurnState`**: See the module contract and feature walkthrough.
- **`TranscriptKind`**: See the module contract and feature walkthrough.
- **`VADState`**: See the module contract and feature walkthrough.
- **`StatusPriority`**: See the module contract and feature walkthrough.
- **`AudioChunk`**: PCM audio buffer chunk with explicit audio format and timing. Methods: `duration_s`.
- **`VADEvent`**: See the module contract and feature walkthrough.
- **`Transcript`**: Spoken transcript event. Methods: `is_final`, `can_authorize_action`.
- **`AssistiveStatusMessage`**: Screen-reader and assistive technology status channel message.
- **`TurnControlOutcome`**: Result of an explicit control action (e.g. stop, repeat).
- **`ArtifactMetadata`**: Declared runtime/voice identity; the host must verify actual artifact bytes. Methods: `is_pinned`.
- **`LatencyTrace`**: Optional monotonic timestamps. Missing/invalid timings never count as zero. Methods: `endpoint_delay_s`, `asr_latency_s`, `tts_to_first_audio_s`, `audible_onset_latency_s`, `has_valid_timing`, `is_successful`, `meets_1500ms_target`.
- **`LatencyBenchmarkSummary`**: Disjoint outcome counts; every recorded turn stays in the denominator.
- **`AudioInputProtocol`**: See the module contract and feature walkthrough. Methods: `start_capture`, `read_chunk`, `stop_capture`.
- **`AudioOutputProtocol`**: Single-owner output. Begin/enqueue/stop must be short and nonblocking. Methods: `begin_playback`, `play_chunk`, `drain`, `stop_playback`, `is_playing`.
- **`VADProtocol`**: See the module contract and feature walkthrough. Methods: `process_frame`, `reset`.
- **`SpeechRecognizerProtocol`**: See the module contract and feature walkthrough. Methods: `metadata`, `transcribe`.
- **`SpeechSynthesizerProtocol`**: See the module contract and feature walkthrough. Methods: `metadata`, `synthesize`.
- **`CachedSpeechPrompt`**: Host-provisioned speech asset. Format checks do not prove intelligibility. Methods: `from_wav`.
- **`HalfDuplexTurnController`**: Turn tokens fence transcript acceptance, output and late completion callbacks. Methods: `state`, `current_turn_id`, `is_capture_gated`, `status_messages`, `bind_output`, `is_active`, `can_receive_transcript`, `is_session_usable`, `set_channel_health`, `start_listening`, `end_turn_manually`, `on_vad_endpoint`, `process_transcript`, `start_system_response`, `start_speaking`, `enqueue_audio`, `finish_speaking`, `fail_turn`, `restart_fallback`, `stop`, `pause`, `resume`, `repeat`.
- **`AudioPipelineSlice`**: Synchronous protocol integration; chunks returned are already sent to output. Methods: `execute_slice`.
- **`LatencyBenchmarkRecorder`**: Snapshot each unique turn, keeping invalid/no-audio samples as failures. Methods: `record`, `traces`, `summarize`.

## `browse.py`

Read-only metadata discovery; unknown historical offers never become cart facts.

[Source](../../voicecart/browse.py)

- **`CatalogueBrowser`**: See the module contract and feature walkthrough. Methods: `search`.

## `cart.py`

Session-scoped local cart transactions, immutable receipts and retry identity.

[Source](../../voicecart/cart.py)

- **`CartError`**: See the module contract and feature walkthrough.
- **`OutcomeUnknown`**: See the module contract and feature walkthrough.
- **`AddCommand`**: See the module contract and feature walkthrough. Methods: `fingerprint`.
- **`decode_command(payload: dict)`**: See the module contract and feature walkthrough.
- **`Receipt`**: See the module contract and feature walkthrough. Methods: `from_row`.
- **`CartService`**: See the module contract and feature walkthrough. Methods: `prepare`, `read_receipt`, `load_command`, `pending`, `add`, `retry`, `items`.

## `cart_management.py`

Target-quantity/removal transactions with immutable idempotent receipts.

[Source](../../voicecart/cart_management.py)

- **`CartManagement`**: See the module contract and feature walkthrough. Methods: `receipt`, `set_quantity`, `overview`.

## `catalogue.py`

Exact and exhaustive structured selection over an immutable authority snapshot.

[Source](../../voicecart/catalogue.py)

- **`Catalogue`**: Later adapters must preserve full-source coverage and snapshot semantics. Methods: `lookup`, `search`.
- **`qualify(item: CatalogueItem, constraints: HardConstraints)`**: Combine predicates as three-valued AND: a known false dominates unknowns.
- **`InMemoryCatalogue`**: Read-only snapshot. COMPLETE means an explicit assertion about this source only. Methods: `revision`, `coverage`, `lookup`, `search`.

## `cli.py`

Accessible local console and explicit administration commands; no data seeding.

[Source](../../voicecart/cli.py)

- **`components(settings: Settings)`**: See the module contract and feature walkthrough.
- **`interactive(settings: Settings, app: ShoppingApplication, *, session_id: str | None, voice: bool, speak: bool)`**: See the module contract and feature walkthrough.
- **`main(argv: list[str] | None=None)`**: See the module contract and feature walkthrough.

## `cloud.py`

Explicit opt-in cloud transports with fixed HTTPS destinations and durable caps.

[Source](../../voicecart/cloud.py)

- **`DatabaseBudget`**: See the module contract and feature walkthrough. Methods: `reserve`.
- **`HTTPSProvider`**: See the module contract and feature walkthrough. Methods: `request`.
- **`GroqInterpreter`**: See the module contract and feature walkthrough. Methods: `interpret`.
- **`DeepgramRecognizer`**: See the module contract and feature walkthrough. Methods: `transcribe`.
- **`DeepgramSynthesizer`**: See the module contract and feature walkthrough. Methods: `synthesize`.

## `composition.py`

One construction point shared by CLI, web and in-process merchant integrations.

[Source](../../voicecart/composition.py)

- **`LazySpeech`**: Loading a large speech model waits until it is actually used. Methods: `load`, `transcribe`, `synthesize`.
- **`components(settings, providers=None)`**: See the module contract and feature walkthrough.

## `contracts.py`

Provider seams for merchant-owned services; implementations are trusted server code.

[Source](../../voicecart/contracts.py)

- **`ValidatedIntentProvider`**: Connect an existing merchant LLM without giving its JSON action authority. Methods: `interpret`.
- **`IntentProvider`**: See the module contract and feature walkthrough. Methods: `interpret`.
- **`SourceProvider`**: See the module contract and feature walkthrough. Methods: `inspect`, `vocabulary`.
- **`CatalogueProvider`**: See the module contract and feature walkthrough. Methods: `search`, `lookup`.
- **`CartProvider`**: An authoritative adapter must preserve original-ID receipts and uncertainty. Methods: `pending`, `prepare`, `add`, `load_command`, `read_receipt`.
- **`StageProviders`**: Override stages independently; None selects the configured reference stage.

## `database.py`

One PostgreSQL authority: versioned migrations and atomic full publications.

[Source](../../voicecart/database.py)

- **`DatabaseUnavailable`**: See the module contract and feature walkthrough.
- **`PublicationConflict`**: See the module contract and feature walkthrough.
- **`Snapshot`**: See the module contract and feature walkthrough.
- **`parse_local_dsn(dsn: str)`**: See the module contract and feature walkthrough.
- **`Database`**: See the module contract and feature walkthrough. Methods: `connect`, `migrate`, `check_ready`, `check_merchant_runtime`, `inspect`, `snapshot_in`, `snapshot`, `vocabulary`, `publish`.

## `dataset.py`

Normalize real Amazon metadata without fabricating commercial truth.

[Source](../../voicecart/dataset.py)

- **`historical_usd(value)`**: See the module contract and feature walkthrough.
- **`normalize(path: Path, manifest: dict, previous_revision: str)`**: See the module contract and feature walkthrough.
- **`main()`**: See the module contract and feature walkthrough.

## `domain.py`

Small validated, immutable contracts; no interpretation or inference lives here.

[Source](../../voicecart/domain.py)

- **`require_text(value: object, field: str)`**: See the module contract and feature walkthrough.
- **`require_integer(value: int, field: str, minimum: int=0)`**: See the module contract and feature walkthrough.
- **`require_currency(value: str)`**: See the module contract and feature walkthrough.
- **`PriceOperator`**: See the module contract and feature walkthrough.
- **`Coverage`**: See the module contract and feature walkthrough.
- **`Freshness`**: See the module contract and feature walkthrough.
- **`RetrievalRoute`**: See the module contract and feature walkthrough.
- **`IdentifierKind`**: See the module contract and feature walkthrough.
- **`Eligibility`**: See the module contract and feature walkthrough.
- **`SearchStatus`**: See the module contract and feature walkthrough.
- **`ClaimScope`**: See the module contract and feature walkthrough.
- **`IssueCode`**: See the module contract and feature walkthrough.
- **`Money`**: See the module contract and feature walkthrough.
- **`PriceLimit`**: See the module contract and feature walkthrough. Methods: `permits`.
- **`Product`**: See the module contract and feature walkthrough.
- **`Variant`**: See the module contract and feature walkthrough.
- **`CatalogueItem`**: See the module contract and feature walkthrough.
- **`HardConstraints`**: See the module contract and feature walkthrough.
- **`ExactIdentifier`**: See the module contract and feature walkthrough.
- **`SearchRequest`**: See the module contract and feature walkthrough.
- **`SearchIssue`**: See the module contract and feature walkthrough.
- **`Qualification`**: See the module contract and feature walkthrough.
- **`SearchResult`**: See the module contract and feature walkthrough. Methods: `overall_match`, `can_claim_catalogue_minimum`, `can_claim_no_match`.

## `embeddings.py`

Explicit local encoder generation. Never mixes same-shaped different spaces.

[Source](../../voicecart/embeddings.py)

- **`validate_vector(values, dimensions: int)`**: See the module contract and feature walkthrough.
- **`vector_literal(vector: tuple[float, ...])`**: See the module contract and feature walkthrough.
- **`EncoderSpec`**: See the module contract and feature walkthrough. Methods: `generation`.
- **`OllamaEncoder`**: See the module contract and feature walkthrough. Methods: `encode`.

## `events.py`

Actual minimal aggregate events; no transcript, query, IP or credentials.

[Source](../../voicecart/events.py)

- **`EventStore`**: See the module contract and feature walkthrough. Methods: `record`, `summary`, `cleanup`.

## `http_security.py`

Server-enforced local capabilities, roles and bounded rate limits.

[Source](../../voicecart/http_security.py)

- **`AccessDenied`**: See the module contract and feature walkthrough.
- **`tenant_id(value)`**: See the module contract and feature walkthrough.
- **`Capabilities`**: See the module contract and feature walkthrough. Methods: `issue`, `verify`, `from_cookie`.
- **`RateLimiter`**: See the module contract and feature walkthrough. Methods: `allow`.

## `ingestion.py`

Owner-supplied full-snapshot JSON validation; no production fixture or seed path.

[Source](../../voicecart/ingestion.py)

- **`ImportValidationError`**: See the module contract and feature walkthrough.
- **`CatalogueImport`**: See the module contract and feature walkthrough.
- **`exact_keys(value: dict, required: set[str], optional: set[str])`**: See the module contract and feature walkthrough.
- **`parse_import(document: dict, *, now: datetime | None=None)`**: See the module contract and feature walkthrough.
- **`load_import(path: Path)`**: See the module contract and feature walkthrough.
- **`search_document(product: Product, variant: Variant)`**: See the module contract and feature walkthrough.
- **`content_hash(document: str)`**: See the module contract and feature walkthrough.

## `local_http.py`

Bounded, loopback-only JSON transport. No proxies, redirects or cloud fallback.

[Source](../../voicecart/local_http.py)

- **`LocalServiceError`**: See the module contract and feature walkthrough.
- **`strict_json(data: str)`**: See the module contract and feature walkthrough.
- **`NoRedirect`**: See the module contract and feature walkthrough. Methods: `redirect_request`.
- **`LocalJSONClient`**: See the module contract and feature walkthrough. Methods: `request`.
- **`verify_model(client: LocalJSONClient, model: str, digest: str)`**: See the module contract and feature walkthrough.

## `merchant.py`

Shared merchant contract and the implemented authoritative local-store adapter.

[Source](../../voicecart/merchant.py)

- **`AddIntent`**: See the module contract and feature walkthrough.
- **`MerchantAdapter`**: An external implementation must revalidate in its own system of record. Methods: `search`, `lookup`, `synchronize`, `refresh_offers`, `add`, `set_quantity`, `cart`, `operation`.
- **`LocalMerchantAdapter`**: PostgreSQL is truth for this local cart only, not for an outside merchant. Methods: `search`, `lookup`, `synchronize`, `refresh_offers`, `add`, `set_quantity`, `cart`, `operation`.

## `merchant_api.py`

Merchant-server API using the same adapter as the local customer workflow.

[Source](../../voicecart/merchant_api.py)

- **`merchant(handler, tenant, resource)`**: See the module contract and feature walkthrough.

## `network.py`

Explicit deployment-only service hostname allowlists; loopback is default.

[Source](../../voicecart/network.py)

- **`trusted_hosts(kind: str)`**: See the module contract and feature walkthrough.

## `nlu.py`

Local schema extraction with independent, conservative critical-field checks.

[Source](../../voicecart/nlu.py)

- **`InterpretationError`**: Ask the user; never guess an action from an unsafe interpretation.
- **`whole_number(text: str)`**: See the module contract and feature walkthrough.
- **`rupees_to_minor(text: str)`**: See the module contract and feature walkthrough.
- **`object_schema(properties: dict)`**: See the module contract and feature walkthrough.
- **`optional(properties: dict)`**: See the module contract and feature walkthrough.
- **`Intent`**: See the module contract and feature walkthrough.
- **`check_shape(value, schema: dict)`**: Validate the exact emitted schema, including bool-vs-integer and extra keys.
- **`validate_interpretation(raw: dict, transcript: str, vocabulary: dict[str, dict[str, str]], *, currency='INR')`**: See the module contract and feature walkthrough.
- **`extraction_schema(transcript: str, vocabulary: dict[str, dict[str, str]])`**: Constrain literal evidence at decoding; still independently validate output.
- **`OllamaInterpreter`**: See the module contract and feature walkthrough. Methods: `interpret`.

## `policy.py`

Bounded model admission and a shared request deadline; commerce is never retried here.

[Source](../../voicecart/policy.py)

- **`remaining(default=30.0)`**: See the module contract and feature walkthrough.
- **`turn_deadline(seconds)`**: See the module contract and feature walkthrough.
- **`StageGate`**: See the module contract and feature walkthrough. Methods: `enter`.
- **`FallbackInterpreter`**: See the module contract and feature walkthrough. Methods: `interpret`.
- **`SpeechStage`**: See the module contract and feature walkthrough. Methods: `transcribe`, `synthesize`.
- **`Circuit`**: After repeated outages, stop hammering a provider for a short cooldown. Methods: `call`.

## `private_files.py`

Create owner-private directories without confusing Unix modes with Windows ACLs.

[Source](../../voicecart/private_files.py)

- **`create_private_directory(path: Path)`**: Create a fresh directory; never silently repair permissions on owner data.

## `ranking.py`

Evaluation seam only: hard eligibility is owned by the catalogue, not a scorer.

[Source](../../voicecart/ranking.py)

- **`RankingContractError`**: A supplied policy violated the qualified-result boundary.
- **`RankingPolicy`**: See the module contract and feature walkthrough. Methods: `version`, `rank`.
- **`rank_qualified(policy: RankingPolicy, request: SearchRequest, qualified: tuple[CatalogueItem, ...])`**: See the module contract and feature walkthrough.

## `request_recovery.py`

Durable request identity; a lost reply is never permission for a fresh add.

[Source](../../voicecart/request_recovery.py)

- **`RequestTurnCancelled`**: The instruction never entered execution because its turn was retired.
- **`decode_response(payload)`**: See the module contract and feature walkthrough.
- **`json_response(response)`**: See the module contract and feature walkthrough.
- **`RequestRecovery`**: See the module contract and feature walkthrough. Methods: `register`, `lookup`, `finish`.

## `search.py`

Snapshot-consistent exact/structured and lexical+dense discovery.

[Source](../../voicecart/search.py)

- **`query_terms(text: str)`**: See the module contract and feature walkthrough.
- **`item_price(item: CatalogueItem)`**: See the module contract and feature walkthrough.
- **`PostgresCatalogue`**: See the module contract and feature walkthrough. Methods: `lookup`, `search`.

## `server.py`

Bounded same-origin HTTP boundary over the existing VoiceCart core.

[Source](../../voicecart/server.py)

- **`Merchant`**: See the module contract and feature walkthrough.
- **`WebApplication`**: See the module contract and feature walkthrough. Methods: `from_env`.
- **`Server`**: See the module contract and feature walkthrough. Methods: `service_actions`, `process_request`, `process_request_thread`.
- **`Handler`**: See the module contract and feature walkthrough. Methods: `setup`, `log_message`, `reply`, `body`, `capture_body`, `handle_request`, `do_GET`, `do_POST`, `do_PUT`, `route`.
- **`main()`**: See the module contract and feature walkthrough.

## `sessions.py`

Expiring local session and presented-result identity, owned by the application.

[Source](../../voicecart/sessions.py)

- **`SessionError`**: See the module contract and feature walkthrough.
- **`uuid_text(value: str)`**: See the module contract and feature walkthrough.
- **`Offer`**: See the module contract and feature walkthrough.
- **`ResultList`**: See the module contract and feature walkthrough.
- **`SessionStore`**: See the module contract and feature walkthrough. Methods: `create`, `require`, `begin_turn`, `claim_final`, `is_active`, `invalidate_results`, `publish_results`, `mark_presented`, `current_list`, `resolve`, `cancel`, `cancel_turn`, `cleanup_expired`.

## `settings.py`

Explicit environment configuration; never seeds data or downloads models.

[Source](../../voicecart/settings.py)

- **`ConfigurationError`**: See the module contract and feature walkthrough.
- **`artifact(prefix: str)`**: See the module contract and feature walkthrough.
- **`Settings`**: See the module contract and feature walkthrough. Methods: `from_env`.

## `telemetry.py`

Opt-in per-request numeric timing, without transcripts, SQL or credentials.

[Source](../../voicecart/telemetry.py)

- **`Trace`**: See the module contract and feature walkthrough.
- **`measurements()`**: See the module contract and feature walkthrough.
- **`span(name: str)`**: See the module contract and feature walkthrough.
- **`timed(name)`**: See the module contract and feature walkthrough.
- **`inference_metrics(response: dict)`**: See the module contract and feature walkthrough.

## `voice.py`

Real optional local speech/device adapters; no implicit downloads or recordings.

[Source](../../voicecart/voice.py)

- **`VoiceError`**: See the module contract and feature walkthrough.
- **`FileArtifact`**: See the module contract and feature walkthrough. Methods: `verify`.
- **`WhisperRecognizer`**: See the module contract and feature walkthrough. Methods: `metadata`, `transcribe`.
- **`PiperSynthesizer`**: See the module contract and feature walkthrough. Methods: `metadata`, `synthesize`.
- **`MicrophoneInput`**: Explicit bounded capture; no continuous ambient listening or file logging. Methods: `start_capture`, `stop_capture`, `read_chunk`, `take_pcm`.
- **`SoundDeviceOutput`**: Blocking device writes run in a worker; controller enqueue stays bounded. Methods: `begin_playback`, `play_chunk`, `drain`, `stop_playback`, `is_playing`.
- **`Delivery`**: See the module contract and feature walkthrough.
- **`ResponseSpeaker`**: All app success/error/clarification responses use this same output path. Methods: `deliver`.

## `web_api.py`

Customer HTTP contracts; every mutation delegates to authoritative services.

[Source](../../voicecart/web_api.py)

- **`minor_units(value)`**: See the module contract and feature walkthrough.
- **`cookie(handler, tenant, role, identity, ttl=3600)`**: See the module contract and feature walkthrough.
- **`session(handler, tenant)`**: See the module contract and feature walkthrough.
- **`customer(handler, tenant, resource)`**: See the module contract and feature walkthrough.
- **`dispatch(handler)`**: See the module contract and feature walkthrough.
